# pvz-control · Linux 在线控制单仓

[代码与启动说明](https://github.com/pvz-agent-lab/pvz-control) · [Daemon 重启实测](../../evidence/daemon-restart/README.md) · [已确认判负的恢复语义](../../evidence/loss-restore/README.md)

最新入口包括 `observe --brief`、`policy run`、`compare` 和固定第 2 槽的模仿冰。[实操报告](../../evidence/llm-20261217/README.md) 记录了已通过的范围及终局、租约限制。

[框架](../../README.md) · [12 月决议](../../sources/workspace/NAMING-AND-DECISIONS.md) · [冲突筛选](../../review.md)

**CLI 和 SDK 经同一个 Daemon 访问一局，游戏由独立在线 worker 托管。** 本机 `pvz-control` 已有 Linux 单会话实现。首版由 `pvz daemon` 启动。[初版在线验收](../../evidence/control-20261217/README.md) 与下表目标分开维护。Python 包目前按文件组织职责，未为每个职责建目录。

| 单仓目录 | 职责 | 最小交付 |
| --- | --- | --- |
| protocol/ | `pvz-control.v1` 请求、回执、错误、能力声明 | 同一输入在两个入口得到相同业务结果 |
| cli/ | 人和 LLM 的命令行入口 | stdout 一个版本化 JSON，stderr 诊断，长任务返回 task_id |
| sdk/ | Linux 原生 Python 同步接口，外部 REPL 可导入 | 持久连接，逐项使用实际返回的边界 |
| pvz_control/trajectory/ | [公共轨迹读写](../trajectory-recorder/README.md)、校验与离线导出 | 仅安装 `pvz-control` 即可读取实录。上层的 [pvz-events](../pvz-events/README.md) 独立维护 |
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

## 历史分支与在线位置

沿用[对象与分支引用](../../sources/online-control/avz/backend/01_对象与分支引用.md)的分工。Daemon 管理在线引用和实际执行位置，[recorder](../trajectory-recorder/README.md#帧引用与继承)保存可离线核验的历史。在线写入要带当前 `BoundaryRef`。历史中的 `FrameRef = (record_id, segment_id, boundary_index)` 可跨代次查阅，段内编号从 1 开始，不能用它取得写权限。

**设计约定**　按[推进段中间分叉示例](../../README.md#从推进段中间分叉)，A 从 tick 5876 推进 500 次到 6376。要在第 234 次更新后另走一路，按以下顺序处理。

1. **登记来源。** 为 B 分配独立身份，固定父分支 A 和父边界 `(R, S, 234)`（tick 6110）。B 的初始 tip 指向这个边界。A 保留其余 266 帧和自己的 tip。登记本身不捕获检查点、不改活动位置、不换代。
2. **切换执行。** 若要在 B 出手，先校验控制权和当前预期边界，按允许的路径[恢复或重算](../trajectory-loader/README.md#从目标帧建立执行起点)。核验成功才公布新的活动位置和 generation，拒绝旧代次的写入。新在线边界的状态版本可以重新计数，B 的父引用保持不变。
3. **推进 tip。** 以本支预期旧 tip 为条件，按回执把 tip 更新到最后确认的实际边界。同一次执行只更新一次。排队、超时、结果未知时保留原 tip，先查证回执。部分推进后已确认的终局可成为新 tip。执行确认、记录写入和封存分别报告。

**当前在线实现**　成功从有效检查点 checkout 时，Daemon 一并新建分支并换代。独立登记任意历史帧、从任意段内位置重建均属后续工作。波次变化只更新游戏状态，释放检查点只回收恢复材料。

在[判负恢复实测](../../evidence/loss-restore/README.md)中，原路线最后一次请求推进 70 次，实际更新 31 次后判负。`checkout.before` 指向刚离开的 tick 7267，原路线的 tip 留在那里。新分支的父边界来自 tick 4696 的检查点，generation 从 1 变为 2。导出历史时按检查点身份关联捕获与恢复回执，不能从 `checkout.before`、相同 tick 或相同状态摘要反推父边界。

## 部署边界

| 位置 | 实际职责 | 寿命 |
| --- | --- | --- |
| Linux CLI / Python SDK | 通过私有 UDS 访问 Daemon，4 字节小端长度前缀和 UTF-8 JSON | 客户端可随时断开 |
| 宿主 Linux Daemon | 通过 Docker CLI 调用同机 Docker Engine，创建、发现和核对容器。维护路由、写租约、逻辑分支与 SQLite 请求日志 | `--state` 和 socket 分别加独占锁。停止服务时释放控制连接及写权限 |
| Docker Engine | 按完整容器 ID、名称、session / worker / prefix 标签和私有挂载定位后台容器 | 在线容器独立于 Daemon 进程运行，显式关闭会话后移除 |
| 容器内 Wine worker | 启动 Xvfb、Wine、专属 WINEPREFIX、临时用户档和 PvZ，管理子进程与清理 | 在线模式没有控制端心跳销毁。一次性 ABA / BAB 夹具完成或超时即退出 |
| 游戏内 AvZ Runtime | 在游戏线程执行有界操作，管理活动棋盘、分支切换和内存检查点 | 收到命令才推进，已接受的命令在约定终点或提前判负处停住。原进程结束时句柄失效 |

默认一容器、一 worker、一 prefix、一局。容器 ID、worker ID、prefix ID 和游戏实例 ID 分开记录。当前每个状态目录允许一个活动会话，同一 worker 按次序切换多个逻辑分支，一次只执行一个分支。将来可以在同一容器内为各局分别分配独立 prefix、显示、用户档和端点，再按 worker / prefix 路由。届时关闭一局只回收它占用的资源。单容器多局、跨机调度和长期并行吞吐均未实现。

## 停机、接回与关闭

1. 在线 worker 有独立的私有文件通道 `/var/tmp/pvz-live-<session_id>`，挂载为容器内 `/out`。Daemon 在发送原生命令前用 SQLite 登记请求 ID、参数及预期边界，随后原子发布带序号的请求。AvZ 在完成后原子发布带实例、序号和请求 ID 的回执。控制端提交日志后才能清理该次交换文件。
2. CLI 退出不改变租约。30 秒租约过期允许重新取得控制权。Daemon 正常停机或异常退出都会撤销旧写权限。重启时使用原状态目录和 Docker Engine，核对容器与挂载，再向游戏线程发送带一次性随机值的只读检查。它会等已接收的命令完成，返回实例身份、最后一次请求、活动分支、边界、完整状态投影和可用检查点句柄。Daemon 根据投影算摘要，与日志逐项核对，校验完成才开始提供服务。
3. 如果断线前存在未完成的日志条目，先按实例、序号、请求 ID 查证原始回执。恢复时仅补记结果，禁止重发游戏命令。无法确证则保留 `unknown`。若实例已前进但证据不完整，阻止游戏写入和 checkout。客户端先用 `request show` 查询，再读取当前边界。新租约与旧租约相互独立。
4. 重新连接不会增加 generation。成功 checkout 才从目标检查点建立子分支、换代，并拒绝旧代次的写入。显式 `session close` 关闭这一实例，回收容器和私有通道，保留历史记录。游戏重启、宿主重启和从持久轨迹重建游戏另行处理。

## 历史决议与范围

[早期短程实测](../../sources/workspace/headless-exploration/issue-8-headless-pvz/transport-study/issue-log-5.md) 使用容器内常驻 owner。当前 Daemon 在 Linux 宿主运行。30 秒租约和 SQLite 请求日志已实现，默认 7 天留存仍是规划。原文见 [CLI](../../sources/online-control/avz/02_在线CLI.md)、[SDK](../../sources/online-control/avz/03_在线SDK与REPL.md)、[后端](../../sources/online-control/avz/04_共享控制后端.md)、[执行契约](../../sources/online-control/avz/05_session与执行契约.md)、[对象引用](../../sources/online-control/avz/backend/01_对象与分支引用.md)、[checkout](../../sources/online-control/avz/backend/02_Checkout与恢复编排.md) 与 [资源生命周期](../../sources/online-control/avz/backend/03_任务记录与资源生命周期.md)。
