# pvz-control · Linux 在线控制单仓

[代码与启动说明](https://github.com/pvz-agent-lab/pvz-control) · [已确认判负的恢复语义](../../evidence/loss-restore/README.md)

最新入口包括 `observe --brief`、`policy run`、`compare` 和固定第 2 槽的模仿冰。[实操报告](../../evidence/llm-20261217/README.md) 记录了已通过的范围及终局、租约限制。

[框架](../../README.md) · [12 月决议](../../sources/workspace/NAMING-AND-DECISIONS.md) · [冲突筛选](../../review.md)

**Daemon 管理一局，CLI 和 SDK 访问同一局。** 本机 `pvz-control` 已有 Linux 单会话实现。首版由 `pvz daemon` 启动。[在线验收范围](../../evidence/control-20261217/README.md) 与下表目标分开维护。Python 包目前按文件组织职责，未为每个职责建目录。

| 单仓目录 | 职责 | 最小交付 |
| --- | --- | --- |
| protocol/ | `pvz-control.v1` 请求、回执、错误、能力声明 | 同一输入在两个入口得到相同业务结果 |
| cli/ | 人和 LLM 的命令行入口 | stdout 一个版本化 JSON，stderr 诊断，长任务返回 task_id |
| sdk/ | Linux 原生 Python 同步接口，外部 REPL 可导入 | 持久连接，逐项使用实际返回的边界 |
| backend/ | Daemon、session、控制权、分支、任务和请求日志 | CLI 退出后 SDK 可继续同一个 session |
| workers/wine/ | pvz-worker-wine 管理隔离与进程生命周期 | 一个 worker 对应一个活动游戏实例 |
| adapters/openenv/ | pvz-openenv 训练适配 | 经 SDK 请求 reset、step、state，复用会话语义 |
| tests/ | 假 worker、契约用例、真实 Wine 对照 | 分开报告协议验证和真实执行 |

## 两个入口怎样配合

```text
LLM → pvz session create → session_id
LLM → pvz observe        → Observation + BoundaryRef
SDK → commit(plant, expected_boundary, request_id) → 新边界与回执
CLI → pvz observe        → 同一 tick 内可见新的状态版本
SDK → advance(n)         → 已完成更新数、结束原因和实际边界
```

这是语义示意，变更前需取得写控制权。[决议第 41–61 行](../../sources/workspace/NAMING-AND-DECISIONS.md) 列出 session、observe、commit、advance、branch、checkout、checkpoint、script、task、record 和 dataset 命令组。离线 dataset 命令直接调用离线包。C++ 的检查与构建委托工具链，在线单步操作无需编译。

## Daemon 最小状态与行为

1. **会话。** 维护 session 绑定的 worker、prefix、活动分支与 generation。同一 session 同时一个写拥有者，一个活动执行位置。原生脚本和外部逐步控制在 v1 互斥。
2. **动作。** `BoundaryRef = (session, generation, tick, phase, state_version)`。游戏线程核对预期边界后提交一个动作。commit 不请求 tick 更新。同 tick 铲与种按序执行并返回各自边界。advance 才推进，报告实际完成量、部分执行与终止原因。
3. **重投与超时。** 同一有效作用域下相同 ID、相同规范请求返回原回执，异体冲突。旧 generation 写入拒绝并返回 `stale_generation`。建议历史回执通过只读查询取得。结果未知先查，无法确认时保持 unknown。
4. **分支。** 创建 BranchRef 只登记父边界与 tip。checkout 显式携带目标、预期代次、控制权、fork_strategy 与 fallback_policy。成功后返回新代次、新边界、实际恢复路径和成本。部分恢复后状态不明时阻止继续写。
5. **材料。** FrameRef 指向历史事实。CheckpointHandle 指向有生命周期的运行时材料。ArtifactRef 指向持久材料。后端管理捕获、复用与释放，真实 payload 归 AvZ。持久轨迹交给 loader，已有 live checkpoint 可直接使用。

## 部署和实施顺序

Linux CLI / SDK → 私有 Unix 域套接字 → Daemon → Wine worker → bridge → 游戏线程。沿用 4 字节小端长度前缀与 UTF-8 JSON。worker 管理 WINEPREFIX、存档与临时目录、Xvfb、音频、进程与清理。可同机部署多个隔离 worker。

[短程实测](../../sources/workspace/headless-exploration/issue-8-headless-pvz/transport-study/issue-log-5.md) 覆盖宿主 CLI/SDK、容器内常驻 owner、铲子操作、幂等、旧观察拒绝及 10 tick 推进。将整个后端搬到宿主仍是部署选择。完整服务、任意 DLL 热替换和长期并行吞吐尚未验收。

正式 v1 的 30 秒租约、SQLite 请求日志和默认 7 天留存保留为决议。假 worker 阶段可先模拟行为。原文见 [CLI](../../sources/online-control/avz/02_在线CLI.md)、[SDK](../../sources/online-control/avz/03_在线SDK与REPL.md)、[后端](../../sources/online-control/avz/04_共享控制后端.md)、[执行契约](../../sources/online-control/avz/05_session与执行契约.md)、[对象引用](../../sources/online-control/avz/backend/01_对象与分支引用.md)、[checkout](../../sources/online-control/avz/backend/02_Checkout与恢复编排.md) 与 [资源生命周期](../../sources/online-control/avz/backend/03_任务记录与资源生命周期.md)。
