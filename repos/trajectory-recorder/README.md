# trajectory-recorder · 记录发生过的事

[框架](../../README.md) · [原始契约](../../sources/online-control/04_状态轨迹录制_trajectory-recorder.md) · [加载](../trajectory-loader/README.md) · [数据集](../trajectory-dataset/README.md)

Runtime 产生游戏线程上的动作、实际状态和原生回执。Daemon 补充任务、分支、generation 及生命周期。recorder 统一定义公共记录，供人工、CLI、SDK、模型和搜索共用。旧 trajectory-core 仅作历史格式参考。

| 层次 | 最少需要保留什么 |
| --- | --- |
| Episode / BranchRecord | 根、构建与任务版本、父 FrameRef、执行或探索用途、结束原因 |
| Frame | 边界身份、tick、阶段、状态版本和语义状态 S。策略可见的 observation 另列 |
| ActionRecord / TransitionRecord | 实际有序输入、前后边界、请求身份、计划与真实推进量、部分执行、失败或未知 |
| Receipt / ArtifactRef | 原生 RNG、时钟与浮点核对信息，以及外部材料的类型、版本、位置与内容身份 |

**记录范围**　完整轨迹保存每个约定边界的状态和真实顺序，同 tick 的多次动作各自成条。搜索中的临时诊断可仅存摘要和分支引用，标出缺口与覆盖范围，只能用作诊断。选中路线、对照与重点失败分支优先保留完整轨迹。搜索树、模型参数、视频文件由各自模块管理。

**验收**　记录同 tick 先铲后种、推进、终局时钟未动三种情况。断掉一段写入时，能分辨“游戏已执行”“记录已写入”“证据已封存”。离线检查应定位缺失的具体边界，不能把未封存材料当作已完成记录。
