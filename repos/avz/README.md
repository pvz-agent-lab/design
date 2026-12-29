# AsmVsZombies · 单个游戏进程的高精度控制

[框架](../../README.md) · [执行计划 E0 / E1](../../priority.md) · [Runtime 设计](../../sources/online-control/avz/01_Runtime与原生脚本SDK.md)

[组织 fork](https://github.com/pvz-agent-lab/AsmVsZombies) 直接派生自 [vector-wlc/AsmVsZombies](https://github.com/vector-wlc/AsmVsZombies)。沿用 AvZ 脚本接口，扩展随机状态控制、精确推进、同进程检查点和游戏线程钩子。[首轮实测](../../evidence/avz-20261217/README.md)和[判负恢复](../../evidence/loss-restore/README.md)仅适用于对应副本。

## 上游协作和分发

- [薄 fork 维护](https://github.com/pvz-agent-lab/AsmVsZombies/issues/1)（见 [FORK.md](https://github.com/pvz-agent-lab/AsmVsZombies/blob/master/FORK.md)）要求保持普通脚本的默认行为。补丁选取和合入后的同步步骤见[向 AvZ 上游贡献](https://github.com/pvz-agent-lab/convention#向-avz-上游贡献)。
- [通用构建](https://github.com/pvz-agent-lab/AsmVsZombies/issues/2)（见[独立构建说明](https://github.com/pvz-agent-lab/AsmVsZombies/blob/master/tools/en1051/README.md)）提供可固定的源码、编译约束、注入器和自检。构建无需在线协议、具体阵型或游戏文件。实机验收另用自备副本。
- 早期[发布物](https://github.com/pvz-agent-lab/pvz-api/releases)（`v0.3.1` 及之前）的 `avz-source.tar.gz` 含当时的 `runtime/online`。迁移后 [pvz-api](../pvz-api/README.md#分发产物) 编译和发布在线 DLL，维护运行时场景适配、文件通信、Wine 与容器生命周期。阵型仓提供场景数据。

保留原版出怪与战斗分布，让同一起点和相同输入产生可比较的后继。不同种子仍需覆盖不同对局。固定出怪表只适合专门的测试任务。

## 可复用基础

| 远端引用 | 可以利用的东西 | 限制 |
| --- | --- | --- |
| `上游基线 c42676c` | AvZ 2.9.2、原生 C++ SDK、编译和注入能力 | 该提交没有合入下面的 RNG 补丁 |
| [lvz/l1-determinism-primitives · e266e18](../../sources/avz/e266e18/LVZ-FORK-NOTES.md) | 全局 MT19937 的 624 个字和游标、线程 CRT 随机状态、MjClock 与 AppUpdateCount 访问原语 | 说明记录了 57 项离线自检。只对指定版本有证据，未由该分支证明真实游戏恢复 |
| [codex/issue1-governance · 26fce07](../../sources/avz/26fce07/docs/lvz/patch-registry.md) | 已有差异项和旧 overlay 核查清单 | 当时的四仓职责与迁移建议已经过时 |
| [本地 v28](../search/evidence.md) | 棋盘序列化、部分策略状态及游戏随机流的预测副本经验 | 局部摘要和四次预测偏差，需按版本逐项对照 |

`AsmVsZombies` `master` 已基于 `c42676c` 与 `e266e18` 落地独立 EN 1051 构建、`AAsm::CollectItem` 与[私有快照流重载](https://github.com/pvz-agent-lab/AsmVsZombies/blob/master/tools/en1051/checkpoint-1051.md)（`pvz-api` `main` / `v0.4.0-rc.1` 锁定 `85fc7bc`）。保留原版随机算法，实际通过范围见[当前基线状态](../../acceptance.md#当前基线状态)与上方历史实测，旧分支说明只作历史证据。

## 首个支持范围

建议固定游戏和构建版本、同一 Wine session、稳定边界、外部逐步控制及串行探索。原生脚本的调度队列、静态变量、外部资源另外声明支持范围。

| 检查项 | 第一轮核对 | 分歧时追到哪里 |
| --- | --- | --- |
| RNG | 实例、种子、完整状态、游标、参与执行的线程流 | 首次随机调用的次序与结果 |
| 时基与浮点 | GameClock、MjClock、App 更新计数、x87/SSE 环境 | 第一次多推进、少推进或浮点状态改变 |
| 游戏和调度 | 棋盘、对象池、冷却、植物本体与壳、僵尸、出怪、AvZ 回调和动作游标 | 首个不同对象或未清空队列。动画等只要会改变未来也要纳入 |
| 观察与权限 | Runtime 导出语义状态及回执，按任务投影策略可见字段 | 内部 RNG 用于复现，策略是否可看由任务决定 |

## 两种 fork 都保留

- **recompute** 用可重建 root 加有序动作和推进重算。先以它建立短后缀对照。成本随前缀工作量增长。
- **native_restore** 用同 session 的完整 live checkpoint 反复回到父边界。恢复成本目标相对历史长度近似常数。另报复制、重建、校验和内存开销。files-v5 在固定构建与输入下另行验证了[私有流的新进程重载](../../acceptance.md#当前基线状态)。原内存句柄不可移植。

对照 A → 恢复 → B、干净起点 B、B → 恢复 → A 及同动作重复。检查每个受支持边界的语义字段与原生回执，定位首次差异。允许会话与代次标识变化。捕获快照无需知道搜索树或搜索批次。
