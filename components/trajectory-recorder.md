# trajectory-recorder · 记录发生过的事

[框架](../README.md) · [加载](trajectory-loader.md) · [数据集](trajectory-dataset.md)

Runtime 产生游戏线程上的动作、实际状态和原生回执。Daemon 补充任务、分支、generation 及生命周期。recorder 统一定义公共记录，供人工、CLI、SDK、模型和搜索共用。[旧 trajectory-core](https://github.com/pvz-agent-lab/trajectory-core) 服务于历史格式。

**交付边界**　pvz-api 通过 [pvz_api.trajectory](https://github.com/pvz-agent-lab/pvz-api/tree/main/pvz_api/trajectory)（保留 [pvz_control.trajectory](https://github.com/pvz-agent-lab/pvz-api/tree/main/pvz_control/trajectory) 兼容入口）提供新版公共读写。[私有日志导出器](https://github.com/pvz-agent-lab/pvz-api/blob/main/pvz_api/trajectory/export_native.py) 可以核对会话目录、SQLite 和原生回执。下游只经公开 Reader 和封存文件读取，不依赖私有目录或在线进程。Reader 可在禁止导入在线客户端时读取样例，见[离线依赖检查](../acceptance.md#离线依赖检查)。

**拒绝与未知**　请求审计保留每次尝试。明确拒绝的操作若能核实请求与原生回执相符、实际推进为零、前后边界和状态摘要一致，则保留拒绝证据并允许继续导出，不能将其当成成功动作。丢失回执、部分执行和证据矛盾分别标明，不能跳过未知区间拼接完整历史。核实的拒绝写入可选的 `header.metadata.rejections`，详见[验收项 09](../acceptance.md#十项约束)。

| 层次 | 最少需要保留什么 |
| --- | --- |
| Episode / BranchRecord | 根、构建与任务版本、父 FrameRef、执行或探索用途、结束原因 |
| Frame | 边界身份、tick、阶段、状态版本和语义状态 S。策略可见的 observation 另列 |
| ActionRecord / TransitionRecord | 实际有序输入、前后边界、请求身份、计划与真实推进量、部分执行、失败或未知 |
| Receipt / ArtifactRef | 原生 RNG、时钟与浮点核对信息，以及外部材料的类型、版本、位置与内容身份 |

**记录范围**　完整轨迹保存每个约定边界的状态和真实顺序，同 tick 的多次动作各自成条。搜索中的临时诊断可仅存摘要和分支引用，标出缺口与覆盖范围，只能用作诊断。选中路线、对照与重点失败分支优先保留完整轨迹。搜索树、模型参数、视频文件由各自模块管理。

## 帧引用与继承

[公共读写协议 v0.1](https://github.com/pvz-agent-lab/pvz-api/blob/main/trajectory.md)沿用[历史与分支模型](../README.md#从推进段中间分叉)。操作历史按实际顺序记录单次动作和推进段，完整采集的推进段内保留逐次更新后的状态。段内边界可独立引用，无需逐帧建分支、提交或捕获快照。

`FrameRef = (record_id, segment_id, boundary_index)`

- `record_id` 标识一份记录。`segment_id` 在记录内稳定，不能随过滤、重排或追加历史而重新编号。
- `boundary_index` 是段内从 1 开始的边界序号。一次完整的 `advance(500)` 中，第 234 次更新后的边界编号为 234。段前状态通过前驱边界定位。tick、波次、采样阶段属于状态或采样信息，多条边界可以有相同 tick。
- 父引用固定到确切的历史边界。只凭相同种子、状态摘要、动作前缀或路线名无法建立同父关系。独立重跑保留各自的记录身份。

**读一条路线**　设记录 R 的原路线 A 在段 S 从 tick 5876 推进到 6376。B 的父边界为 `(R, S, 234)`（tick 6110）。读 B 时，沿父链读取到这个边界（含），再读 B 自己的后缀。B 只继承 S 的前 234 帧，余下 266 帧和 A 以后追加的操作均不在 B 中。原段无需物理切开，请求量、实际完成量、全部 500 帧及摘要均保持原值。

**封存与补充**　已确认事实只追加。封存后保留原段、清单、摘要和已发布引用。新后缀、迟到的回执、核验后的重放补采分别记录来源并关联原边界。新版[事件解释](../repos/pvz-events/README.md)另存规则版本与证据引用。释放在线检查点不改变记录。普通离线读取不启动游戏或触发[恢复](trajectory-loader.md#从目标帧建立执行起点)。`files-v5` 新增按实例普通铲除 `commit.shovel`，并在跨进程重载后以带 `external_root` 来源信息的独立根导出，需配套更新 Reader（见 [pvz-api/trajectory.md](https://github.com/pvz-agent-lab/pvz-api/blob/main/trajectory.md)）。

## 离线验收

| 用例 | 预期读数 |
| --- | --- |
| [两仪同 tick 动作](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/fixtures/trajectory/README.md) | tick 4431 先荷叶后核，能单独读到荷叶已种、核尚未种的边界。 |
| [判负和恢复](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/loss_restore.py) | 请求 70 次更新，实际 31 次。末两帧同为 tick 7267，先战斗后判负。子分支的父边界在 4696，原判负后缀仍可读。 |
| [段内分叉与分歧](https://github.com/pvz-agent-lab/pvz-api/issues/2) | 校验原段未变、父引用固定、B 只继承到第 234 帧。分别报告首个动作差异和首个游戏状态差异，忽略分支名、代次、请求 ID 等控制信息。证据不足时标明缺口。 |
| 中断写入或移除一段 | 分别核对执行回执、已写数据和封存结果。区分未封存、截断、缺段与损坏，尽可能定位受影响的边界。 |

前两项使用[公开实录样例](https://github.com/pvz-agent-lab/pvz-api/tree/main/tests/fixtures/trajectory)。同 tick 先铲后种、段内另试的后缀和故障用例可以构造，须标明来源。通过这些检查只证明历史可读及其覆盖范围。
