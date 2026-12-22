# PvZ API · 一局游戏的控制权

[项目总览与进程图](../../README.md#两个入口一个执行系统) · [安装与第一局](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/README.md) · [验收清单](../../acceptance.md) · [设计议题 #11](https://github.com/pvz-agent-lab/design/issues/11)

独立 Agent 在 Linux 或 WSL2 上调用 `pvz play --game GAME.zip --scenario FILE --seed random`。受管模式按工作目录保存上下文，CLI 退出后 Worker 停在最后确认的边界。程序也可自行启动 `pvz daemon`，显式传 socket、会话、写租约和预期位置。详见[场景与会话说明](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/scenarios.md)。

## 接口与实现

[仓库 `pvz-api`](https://github.com/pvz-agent-lab/pvz-api) 维护公开协议、会话控制器和两个客户端。原名 `pvz-control`。更名保留协议标识 `pvz-control.v1`、Python 发行名 `pvz-control`、导入名 `pvz_control` 和状态目录 `pvz-control-go`。

| 位置 | 职责 |
| --- | --- |
| Go CLI 和 Python SDK | 独立实现公开协议。人或 LLM 可逐次调用 CLI，程序或 RL 环境可用 SDK 循环操作。特征、奖励和策略由调用者定义。 |
| Session Controller | 每局独立仲裁写入、代次、请求重试、分支与历史。当前 Go 程序以 `pvz daemon` 运行控制器。受管模式按工作目录找到本局，无需全局 PvZ 服务。 |
| [AvZ fork](../avz/README.md) | 沿用 AvZ 的游戏内 C++ 接口，补充随机状态、精确推进、检查点与私有桥接。原版游戏执行规则。 |
| Docker 与 Worker | Docker 管理容器，Worker 启动和看护游戏。控制器通过私有文件与游戏内桥接通信。 |

直接编写 AvZ C++ 脚本是另一种游戏内用法。外部客户端只依赖公开协议，无需读取 Worker 文件或链接 AvZ。

## 两个入口怎样配合

Go CLI 和 Python SDK 分别实现同一套请求与回执。两者用私有 Unix socket 连接 Go Daemon。普通 CLI 操作不会启动解释器。Daemon 维护活动位置、分支、写租约与请求日志。AvZ 在游戏线程核对预期边界并执行操作。客户端缓存只帮助找到原局、恢复名称、保存最近边界和追查未决请求。

```mermaid
sequenceDiagram
    participant C as Go CLI
    participant D as Session Controller
    participant W as Worker 内的 AvZ
    participant S as Python SDK
    C->>D: play 发出 session.create
    D->>W: 创建实例并传入起点与种子
    W-->>D: 开局回执和首帧
    D-->>C: 会话、边界、租约
    C->>D: lease.release
    S->>D: observe，再用当前边界申请 lease.acquire
    D-->>S: 写租约
    S->>D: advance 带预期边界和请求 ID
    D->>D: 先记入请求日志
    D->>W: 执行有界推进
    W-->>D: 实际次数、结果和末帧
    D-->>S: 确认后返回新边界
    S->>D: lease.release
    C->>D: observe 同步边界，再显式申请租约
```

图中两个入口共用同一 socket 和会话 ID。受管 CLI 将租约保存在私有上下文，普通输出不包含令牌。交接后，原操作者若要重新写入，需同步局面、重新决策并显式领取租约。跨入口用例见[重连测试](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/tests/reconnect.py)。

## Daemon 最小状态与行为

1. **会话。** 一局绑定一个 Worker、一个 Wine prefix、一个游戏实例和一个活动位置。同一时刻至多一个写持有者。外部逐步控制和原生脚本不能同时驱动同一局。
2. **动作。** `BoundaryRef = (session, generation, tick, phase, state_version)`。同 tick 的动作按回执更新状态版本。只有显式推进请求消耗模拟步数。提前判负或过轮时保留实际执行量。确认过轮后可观察或关闭，本版本不能继续下一轮或回退上一轮。
3. **重投。** 在同一有效代次内，对相同请求 ID 和相同规范请求体返回原回执，异体冲突。旧代次变更请求返回 `stale_generation`，同代次过期决定返回 `stale_observation`。历史回执可用 `request show ID` 查询。回执不能恢复已撤销的租约。
4. **分支。** v0.2.0 的 checkout 只接受有效的同局检查点，使用 `native_restore` 并禁止隐式降级。成功后建立子分支并换代。若实际结果未知，先停止后续写入并查证。
5. **材料。** 历史帧、在线检查点和持久材料各有独立寿命。AvZ 保存内存快照。Daemon 管理引用和释放。公开 Reader 读取封存历史。恢复到历史帧需要额外核验。

## 历史分支与在线位置

沿用[对象与分支引用](../../sources/online-control/avz/backend/01_对象与分支引用.md)的分工。Daemon 管理在线引用和实际执行位置，[recorder](../trajectory-recorder/README.md#帧引用与继承)保存可离线核验的历史。在线写入要带当前 `BoundaryRef`。历史中的 `FrameRef = (record_id, segment_id, boundary_index)` 可跨代次查阅，段内编号从 1 开始，不能用它取得写权限。

**设计约定**　按[推进段中间分叉示例](../../README.md#从推进段中间分叉)，A 从 tick 5876 推进 500 次到 6376。要在第 234 次更新后另走一路，按以下顺序处理。

1. **登记来源。** 为 B 分配独立身份，固定父分支 A 和父边界 `(R, S, 234)`（tick 6110）。B 的初始 tip 指向这个边界。A 保留其余 266 帧和自己的 tip。登记本身不捕获检查点、不改活动位置、不换代。
2. **切换执行。** 若要在 B 出手，先校验控制权和当前预期边界，按允许的路径[恢复或重算](../trajectory-loader/README.md#从目标帧建立执行起点)。核验成功才公布新的活动位置和 generation，拒绝旧代次的写入。新在线边界的状态版本可以重新计数，B 的父引用保持不变。
3. **推进 tip。** 以本支预期旧 tip 为条件，按回执把 tip 更新到最后确认的实际边界。同一次执行只更新一次。排队、超时、结果未知时保留原 tip，先查证回执。部分推进后已确认的终局可成为新 tip。执行确认、记录写入和封存分别报告。

**当前在线实现**　成功从有效检查点 checkout 时，Daemon 一并新建分支并换代。独立登记任意历史帧、从任意段内位置重建均属后续工作。波次变化只更新游戏状态，释放检查点只回收恢复材料。

在[判负恢复实测](../../evidence/loss-restore/README.md)中，原路线最后一次请求推进 70 次，实际更新 31 次后判负。`checkout.before` 指向刚离开的 tick 7267，原路线的 tip 留在那里。新分支的父边界来自 tick 4696 的检查点，generation 从 1 变为 2。导出历史时按检查点身份关联捕获与恢复回执，不能从 `checkout.before`、相同 tick 或相同状态摘要反推父边界。

## 部署边界

| 进程或服务 | 职责和寿命 |
| --- | --- |
| CLI 与 SDK | 发送语义请求，可以随时断开。CLI 的本地文件不能证明服务中没有活动会话 |
| 宿主 Daemon | 持有状态目录与 socket 的独占锁，用 Docker CLI 管理 Worker，维护 30 秒租约与 SQLite 请求日志。每个状态目录支持一局 |
| Docker Engine 与 Wine Worker | 按完整容器 ID、名称、会话标签、端点和挂载核对容器。容器内启动独立的 Xvfb、Wine、临时用户档和游戏进程。Worker 寿命独立于 CLI 和 Daemon |
| 游戏内 AvZ | 在稳定边界执行单步操作和恢复，维护本进程的检查点。实例消失后原检查点失效 |

当前 Daemon 同时管理进程和写权限。若将来需要调度程序退出期间继续操作，可以把仲裁与日志移入常驻单局服务，把发现入口独立出来。任何部署方式都必须维持单一写路径。见[发现与控制权](../../architecture-references.md#发现与控制权)。

## 停机、接回与关闭

- **服务中断。** Daemon 在向私有文件通道提交原生命令前先登记意图。Worker 完成已收取的有界操作并保留回执。下一次受管调用接回原服务或启动同一目录的服务。核对实例、挂载、原请求 ID、序号、分支、状态摘要与检查点，只补记已经证实的执行结果。无法确认时保留未知，禁止重发未知动作。
- **其他客户端已推进。** 旧观察即使遇到租约过期，也不能被自动更新后直接落子。先拒绝过期决定，再由调用者读取新观察和重新决策。重连本身不换代。
- **游戏实例消失。** 最后确认的历史仍可供核验。旧检查点无法恢复，不能用缓存证明实例存活。v0.2.0 异常退出时存在误报，见[已知缺口](../../acceptance.md#v020-已知缺口)。
- **主动关闭。** `pvz close` 回收专用实例和私有通信目录并保留历史。退出终端不会关闭该局。原实例的内存状态无法跨游戏或宿主重启直接沿用。

## 分发产物

```mermaid
flowchart LR
    C["pvz-api 的 Go 源码"] --> B["pvz-linux-amd64"]
    B --> CLI["pvz 命令行"]
    B --> D["pvz daemon"]
    A["AvZ 原生构建"] --> I["预构建 Worker 镜像"]
    W["Wine 启动脚本"] --> I
    F["fe-liangyi 开局材料"] --> S["独立场景包"]
    P["pvz-api 的 Python 源码"] --> SDK["可选 SDK 与离线 Reader"]
```

Go 客户端可以独立于 Python SDK 运行。Daemon 和 Worker 生命周期管理也移到 Go 后，预构建镜像让宿主无需安装 Python、Wine 或编译器。容器内部仍有 Python 等工具。[发行页](https://github.com/pvz-agent-lab/pvz-api/releases/tag/v0.2.0)提供镜像、备用构建材料和单独的场景包，用户自备受支持的原版游戏。当前安装脚本仍强制取得两仪包，通用安装的验收尚未通过。

## 版本与兼容性

| 接口 | v0.2.0 基线 | 更换实现时必须核对 |
| --- | --- | --- |
| 公共控制协议 | [pvz-control.v1](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/cmd/pvz/protocol.go)，私有 UDS，4 字节小端长度和 UTF-8 JSON，单帧上限 2 MiB | 两个客户端分别编码同一请求，核对实际结果、拒绝原因、幂等和代次 |
| CLI 与 Daemon | [同一个 Linux amd64 二进制](https://github.com/pvz-agent-lab/pvz-api/tree/v0.2.0/cmd/pvz)，分进程运行 | 先验证直连，再验证受管模式与跨进程恢复。旧服务活动局使用原版本结束，新版本用独立状态目录 |
| Worker 与原生桥 | [私有 files-v2](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/cmd/pvz/worker.go)，镜像 `pvz-worker-wine:0.2.0`，原生源码见同版本 `avz-source.tar.gz` | 按[发行清单](https://github.com/pvz-agent-lab/pvz-api/releases/download/v0.2.0/manifest.json)核对镜像和原生文件摘要。备用构建另记身份 |
| 场景 | [清单与直接读档](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/scenarios.md#输入)，PC 英文 1.0.0.1051。清单没有独立版本号 | 核对来源、内容摘要、卡组、模式、旗数和首帧。同种子布局与原生档不保证互换重放 |
| Python 扩展 | [同标签源码](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/pyproject.toml)的包版本为 0.1.1。按源码标签安装可选 SDK | `Client.compare` 与 `Client.run_policy` 是客户端组合。Go CLI 不提供这些命令。具体策略从基础客户端解耦仍待完成 |
| 公开轨迹 | [pvz-trajectory/0.1](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/trajectory.md)，含可缺省的起点信息 | 区分旧字段缺失和实际空值，新增终局需要支持该结果的 Reader。旧 `lvz.*` 格式独立维护，未承诺直接兼容 |

## 历史决议与范围

[命名决议](../../sources/workspace/NAMING-AND-DECISIONS.md)列出了规划中的脚本、异步任务、数据集和训练适配入口。当前命令以[发布版命令表](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/cmd/pvz/main.go#L16-L31)为准。早期[控制实验](../../evidence/control-20261217/README.md)和[重连实验](../../evidence/daemon-restart/README.md)保留各自版本的结果。
