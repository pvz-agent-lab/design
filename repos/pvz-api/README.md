# PvZ API · 一局游戏的控制权

[项目总览与进程图](../../README.md#两个入口一个执行系统) · [安装与第一局](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/README.md) · [验收清单](../../acceptance.md) · [设计议题 #11](https://github.com/pvz-agent-lab/design/issues/11)

独立 Agent 在 Linux 或 WSL2 上调用 `pvz play --game GAME.zip --scenario FILE --seed random`。受管模式按工作目录保存上下文，CLI 退出后 Worker 停在最后确认的边界。程序也可自行启动 `pvz daemon`，显式传 socket、会话、写租约和预期位置。详见[场景与会话说明](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/scenarios.md)。

## 接口与实现

[仓库 `pvz-api`](https://github.com/pvz-agent-lab/pvz-api) 维护公开协议、会话控制器和两个客户端。原名 `pvz-control`。v0.3.1 保留了旧 Python 包名。0.4 开发版统一发行名为 `pvz-api`，推荐导入 `pvz_api`，保留旧脚本的 `pvz_control` 入口。公共协议 `pvz-control.v1` 和状态目录 `pvz-control-go` 保持不变。

| 位置 | 职责 |
| --- | --- |
| Go CLI 和 Python SDK | 独立实现公开协议。人或 LLM 可逐次调用 CLI，程序或 RL 环境可用 SDK 循环操作。特征、奖励和策略由调用者定义。 |
| Session Controller | 每局独立仲裁写入、代次、请求重试、分支与历史。当前 Go 程序以 `pvz daemon` 运行控制器。受管模式按工作目录找到本局，无需全局 PvZ 服务。 |
| [AvZ fork](../avz/README.md) | 沿用 AvZ 的游戏内 C++ 接口，补充随机状态、精确推进与检查点。原版游戏执行规则。 |
| [pvz-api 在线适配层](https://github.com/pvz-agent-lab/pvz-api/tree/main/native/online) | 在游戏内调用 AvZ，解析场景输入和私有请求，生成回执。维护 DLL 入口、构建与分发（`v0.3.1` 及以前位于 AvZ 归档，主线与 `v0.4.0-rc.1` 已迁入本仓）。 |
| Docker 与 Worker | Docker 管理容器，Worker 启动和看护游戏。控制器通过私有文件与游戏内桥接通信。 |

直接编写 AvZ C++ 脚本是另一种游戏内用法。外部客户端只依赖公开协议，无需读取 Worker 文件或链接 AvZ。

## 两个入口怎样配合

Go CLI 和 Python SDK 分别实现同一套请求与回执。两者用私有 Unix socket 连接 Go Daemon。普通 CLI 操作不会启动解释器。Daemon 维护活动位置、分支、写租约与请求日志。AvZ 在游戏线程核对预期边界并执行操作。客户端缓存只帮助找到原局、恢复名称、保存最近边界和追查未决请求。

```mermaid
sequenceDiagram
    participant C as Go CLI
    participant D as Session Controller
    participant W as Worker 内的在线 DLL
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
    D->>W: 私有挂载目录写入 request-N
    W->>W: 核对边界后调用 AvZ 有界推进
    W-->>D: reply-N 返回实际次数、结果和末帧
    D-->>S: 确认后返回新边界
    S->>D: lease.release
    C->>D: observe 同步边界，再显式申请租约
```

图中两个入口共用同一 socket 和会话 ID。只有客户端到控制器走公开协议。控制器使用 Docker 管理生命周期，日常操作直接通过每局私有目录与 DLL 交换文件，容器以 `--network none` 运行。受管 CLI 将租约保存在私有上下文，普通输出不包含令牌。交接后，原操作者若要重新写入，需同步局面、重新决策并显式领取租约。跨入口用例见[重连测试](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/reconnect.py)。

## Daemon 最小状态与行为

1. **会话。** 一局绑定一个 Worker、一个 Wine prefix、一个游戏实例和一个活动位置。同一时刻至多一个写持有者。外部逐步控制和原生脚本不能同时驱动同一局。
2. **动作。** `BoundaryRef = (session, generation, tick, phase, state_version)`。同 tick 的动作按回执更新状态版本。只有显式推进请求消耗模拟步数。提前判负或过轮时保留实际执行量。确认过轮后可观察或关闭，本版本不能继续下一轮或回退上一轮。
3. **重投。** 在同一有效代次内，对相同请求 ID 和相同规范请求体返回原回执，异体冲突。旧代次变更请求返回 `stale_generation`，同代次过期决定返回 `stale_observation`。历史回执可用 `request show ID` 查询。回执不能恢复已撤销的租约。
4. **分支。** v0.3.1 的 checkout 只接受有效的同局检查点，使用 `native_restore` 并禁止隐式降级。成功后建立子分支并换代。若实际结果未知，先停止后续写入并查证。
5. **材料。** 历史帧、在线检查点和持久材料各有独立寿命。AvZ 保存内存快照。Daemon 管理引用和释放。公开 Reader 读取封存历史。恢复到历史帧需要额外核验。

## 历史分支与在线位置

沿用[对象与分支引用](../../sources/online-control/avz/backend/01_对象与分支引用.md)的分工。Daemon 管理在线引用和实际执行位置，[recorder](../trajectory-recorder/README.md#帧引用与继承)保存可离线核验的历史。在线写入要带当前 `BoundaryRef`。历史中的 `FrameRef = (record_id, segment_id, boundary_index)` 可跨代次查阅，段内编号从 1 开始，不能用它取得写权限。

**设计约定**　按[推进段中间分叉示例](../../README.md#从推进段中间分叉)，A 从 tick 5876 推进 500 次到 6376。要在第 234 次更新后另走一路，按以下顺序处理。

1. **登记来源。** 为 B 分配独立身份，固定父分支 A 和父边界 `(R, S, 234)`（tick 6110）。B 的初始 tip 指向这个边界。A 保留其余 266 帧和自己的 tip。登记本身不捕获检查点、不改活动位置、不换代。
2. **切换执行。** 若要在 B 出手，先校验控制权和当前预期边界，按允许的路径[恢复或重算](../trajectory-loader/README.md#从目标帧建立执行起点)。核验成功才公布新的活动位置和 generation，拒绝旧代次的写入。新在线边界的状态版本可以重新计数，B 的父引用保持不变。
3. **推进 tip。** 以本支预期旧 tip 为条件，按回执把 tip 更新到最后确认的实际边界。同一次执行只更新一次。排队、超时、结果未知时保留原 tip，先查证回执。部分推进后已确认的终局可成为新 tip。执行确认、记录写入和封存分别报告。

**开发版提交与位置**　files-v5 在开局和成功动作后自动保存，返回 commit_id。推进只增加 advance_offset。一次执行成功但保存失败时保留实际边界，调用方修复存储后只重试保存。匹配的游戏、镜像、场景和种子可在同一私有上下文的新进程重载。公开轨迹保留来源证据，无法替代私有恢复材料。详见[接口与失败语义](https://github.com/pvz-agent-lab/pvz-api/blob/main/scenarios.md#持久提交与手动保存)。

**当前在线实现**　成功从有效检查点 checkout 时，Daemon 一并新建分支并换代。独立登记任意历史帧、从任意段内位置重建均属后续工作。波次变化只更新游戏状态，释放手动检查点只回收相应恢复材料。自动提交随历史保留。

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
- **游戏实例消失。** 最后确认的历史仍可供核验。旧检查点无法恢复，不能用缓存证明实例存活。v0.3.1 用 `worker_exited` 表示确认退出，用 `worker_unverified` 表示暂时无法核实。
- **主动关闭。** `pvz close` 回收专用实例和私有通信目录并保留历史。退出终端不会关闭该局。原实例的内存状态无法跨游戏或宿主重启直接沿用。

### 两个失败用例

| 触发条件 | 必须观察到的结果 |
| --- | --- |
| 请求 R 已登记，游戏已接收 `advance 100`，Daemon 在回执落库前退出，Worker 存活 | 游戏完成该有界操作，可能因判负提前结束。新 Daemon 接回同一实例，以 R 和原序号核对回执和边界，只记一次实际步数。用 `session show` 取待核 ID，再用 `request show ID` 查证。证据不足时阻止后续写入，不能换 ID 再推进。 |
| A 在边界 `1:100:4` 决定种植，B 获权并推进 17 tick 后释放。A 仍提交旧决定 | 同代次拒绝 `stale_observation`，即使租约空闲也不能自动获权落子。若 B 回档换代则拒绝 `stale_generation`。A 重新观察、决策和取得控制权后才能发新请求。 |

[请求日志](https://github.com/pvz-agent-lab/pvz-api/blob/main/cmd/pvz/journal.go)给出接回核对逻辑。[重连用例](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/reconnect.py)在已确认操作后停止服务，并验证 SDK 推进 17 tick 后旧 CLI 请求被拒。第一行更窄的中断窗口由[事务中断测试](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/history_crash.py)覆盖。

## 分发产物

**v0.3.1 为当前正式版（Latest），v0.4.0-rc.1 为 `files-v5` 预发布。** [v0.3.1 发行页](https://github.com/pvz-agent-lab/pvz-api/releases/tag/v0.3.1)与 [v0.4.0-rc.1 预发布页](https://github.com/pvz-agent-lab/pvz-api/releases/tag/v0.4.0-rc.1)均提供 `pvz-linux-amd64`、预构建镜像、备用镜像构建材料 `worker-kit.tar.gz` 和对应 GPL-3.0 源码归档 `avz-source.tar.gz`。安装器只装 CLI 与镜像。游戏由用户自备，场景可独立更换。

**迁移后的发布流程**（[AsmVsZombies #2](https://github.com/pvz-agent-lab/AsmVsZombies/issues/2) 与 [pvz-api #3](https://github.com/pvz-agent-lab/pvz-api/issues/3)）

```mermaid
flowchart LR
    A["AsmVsZombies 固定源码、注入器与自检"] --> N["pvz-api 原生构建"]
    P["pvz-api 在线入口、私有协议与场景适配"] --> N
    N --> K["在线 DLL、注入器、自检、许可与清单"]
    K -->|校验套件| I["预构建 Worker 镜像"]
    W["Wine、Xvfb、Python 和启动脚本"] --> I
    G["pvz-api Go 源码"] --> B["pvz 二进制 · CLI 和 Daemon"]
    F["fe-liangyi 或调用者"] --> S["独立场景"]
    I --> R["用户启动一局"]
    B --> R
    S --> R
    Z["用户自备游戏 ZIP"] --> R
    Y["pvz-api Python 源码"] --> SDK["可选 SDK 与离线 Reader"]
```

### 0.4 候选版的版本与分发

CLI 和 Python 包从同一版本文件构建，分别安装。开发版在 CLI 显示为 `0.4.0-dev`（Python 为 `0.4.0.dev0`）；预发布 `v0.4.0-rc.1` 在 CLI 显示为 `0.4.0-rc.1`（Python PEP 440 为 `0.4.0rc1`）。纯 Python 包（`pvz-api` 与独立维护的 `pvz-events`）默认直接通过对应源码标签或固定提交安装（`pvz-events` 当前未打 Git 标签，按主线/提交配合 `pvz-api` 标签安装），不强制在 Release 打包 wheel 附件。

- **`v0.4.0-rc.1` 预发布一致性核对已通过**：默认镜像 `pvz-worker-wine:0.4.0-rc.1`（`files-v5`，AvZ 锁定 `85fc7bc`），`SHA256SUMS`、离线安装与复装、`docker load`、`quickstart.py` 不设 `PVZ_IMAGE` 泳池核心冒烟，以及配套 `pvz-events` 13 项单测与离线 Reader 隔离全部通过（`pvz-events` 依赖按 `v0.4.0-rc.1` 源码标签安装 `pvz-api`）；相对 `124fff5` 主线无代码逻辑改动，复用主线全量回归证据。

正式发布与预发布前执行**发行物一致性核对**：

- **校验与安装**：核对 `SHA256SUMS`，通过 `install.sh` 验证离线安装与复装（无需清空本地已有镜像库）。
- **镜像与运行时一致**：不设置 `PVZ_IMAGE`，也不向 `play` 传 `--image`。核对 `pvz version` 返回的默认镜像标签、安装器预期值、发行清单镜像 ID 与实际容器镜像 ID 一致；核对 Worker 的 `lab.pvz.runtime` 和套件的 `bridge` 均为 `files-v5`（容器端点标签另有用途，不能代替上述检查），并通过开局回执确认持久保存能力。
- **核心冒烟与事件单测**：用安装后的默认二进制与镜像执行一次不设 `PVZ_IMAGE` 的核心冒烟（泳池开局 / 保存 / 回档 / 关闭），并配套安装 `pvz-events`（依赖对应源码标签的 `pvz-api`）运行单测。
- **回归证据复用**：当发布标签相对已回归主线无代码逻辑变化（仅版本号、发行清单或文档调整）时，复用主线全量回归证据，无需为正式标签重跑全部长耗时回归。
- **GPL-3.0 合规**：因 AvZ 采用 GPL-3.0，发行产物保留 `THIRD_PARTY_NOTICES.txt` 及对应源码归档或锁定提交说明。

### 安装依赖

- **CLI** 是独立 Go 程序，发请求无需 Python。使用同版 Go Daemon 和预构建镜像后，整个运行时在 Linux x86-64 或 WSL2 宿主只需要 Docker 以及[安装脚本所需工具](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/README.md#安装运行时)，无需宿主 Python、Wine、Go 或 MinGW。
- **容器内** [Worker 脚本](https://github.com/pvz-agent-lab/pvz-api/blob/main/pvz_control/workers/wine/worker.sh)仍用 Python 准备游戏副本和临时用户档。
- **可选 Python 工具**使用 Python 3.10+。在虚拟环境中检出对应发布标签（当前正式版为 `v0.3.1`），从其根目录执行 `python3 -m pip install .`（纯源码标签安装，不强制要求 wheel 附件）；试用预发布版 `v0.4.0-rc.1` 也可直接执行 `python -m pip install "pvz-api @ git+https://github.com/pvz-agent-lab/pvz-api.git@v0.4.0-rc.1"`。在线客户端连接 socket（`v0.3.1` 导入 `pvz_control.Client`，0.4+ 推荐导入 `pvz_api.Client`），[离线读取](https://github.com/pvz-agent-lab/pvz-api/blob/main/trajectory.md#从实录读取)导入 `Recording`，只需封存文件。具体策略由调用者另行安装或编写，按其仓库要求固定依赖，再用 SDK 编排。基础包不附带策略注册表或 `Client.run_policy`。

### 替换与回退

1. 以 v0.3.1 归档作迁移对照。AvZ 先提供可独立构建的通用代码、注入器、自检和编译约束。pvz-api 锁定完整提交、源码摘要及工具链，链接自己的在线入口。静态库可选。
2. 原生清单记录双方提交、工具链、EN 1051、i686、桥协议、GPL-3.0 许可（含 `THIRD_PARTY_NOTICES.txt` 与对应源码说明）、各文件摘要和离线自检结果。镜像组装只消费校验通过的套件，无需挂载 AvZ 源码。离线自检通过后仍需用自备副本复测同源 ABA/BAB。
3. 同一套二进制分别加载两个场景，核对模式、卡组、阳光、明牌和旗数，并拒绝非法输入。再开两个隔离实例，验证并行请求、单局回档及关闭互不影响。通过下表对照后再切换默认安装版本。保留旧版 CLI、镜像、清单与来源，回退时用成套旧版新开一局。

## 版本与兼容性

| 接口 | v0.3.1 公开基线 | 更换实现时必须核对 |
| --- | --- | --- |
| 公共控制协议 | [pvz-control.v1](https://github.com/pvz-agent-lab/pvz-api/blob/main/cmd/pvz/protocol.go)，私有 Unix socket，4 字节小端长度加 UTF-8 JSON，单帧上限 2 MiB | 两个客户端分别编码同一请求，核对结果、拒绝原因、幂等和代次 |
| CLI 与 Daemon | [同一个 Linux amd64 二进制](https://github.com/pvz-agent-lab/pvz-api/tree/main/cmd/pvz)，分进程运行 | 核对直连、受管模式与重连。旧活动局用原版本结束，新版本用独立状态目录 |
| Worker 与原生桥 | `v0.3.1` 镜像运行时为 `files-v3`，容器端点标签为 `files-v2`，镜像 `pvz-worker-wine:0.3.1`（AvZ 锁定提交见发行清单）；`v0.4.0-rc.1` / `main` 运行时为 `files-v5`，镜像 `pvz-worker-wine:0.4.0-rc.1`（AvZ 锁定 `85fc7bc`，容器端点标签仍为 `files-v2`） | 按[发行清单](https://github.com/pvz-agent-lab/pvz-api/releases/download/v0.3.1/manifest.json)核对镜像、源码归档和原生文件摘要。备用构建另记身份，端点同名不能证明不同镜像可互换 |
| 场景 | [清单或直接读档](https://github.com/pvz-agent-lab/pvz-api/blob/main/scenarios.md#输入)，PC 英文 1.0.0.1051。清单随发行版固定，没有独立版本号 | 核对来源、内容摘要和首帧。相同种子的布局型与存档型起点不保证重放一致 |
| Python 扩展 | `v0.3.1` 发行名和包版本为 `pvz-control 0.2.0`（0.4+ 统一为 `pvz-api`） | 按源码标签安装，验证 SDK 与 CLI 交接及离线导入，旧策略调用按[迁移说明](https://github.com/pvz-agent-lab/pvz-api/blob/main/scenarios.md)调整 |
| 公开轨迹 | [pvz-trajectory/0.1](https://github.com/pvz-agent-lab/pvz-api/blob/main/trajectory.md)，旧文件可缺少 `root.scenario` 与 `metadata.rejections`；`files-v5` 新增 `commit.shovel` 与跨进程重载的 `external_root`，需配套新 Reader 读取 | 以[旧样例](https://github.com/pvz-agent-lab/pvz-api/tree/main/tests/fixtures/trajectory)验证分支、帧引用和拒绝信息。缺字段表示未知。旧 `lvz.*` 格式继续用对应历史工具 |

## 历史决议与范围

[命名决议](../../sources/workspace/NAMING-AND-DECISIONS.md)列出了规划中的脚本、异步任务、数据集和训练适配入口。当前命令以[主线命令入口](https://github.com/pvz-agent-lab/pvz-api/blob/main/cmd/pvz/main.go)及各版本发布说明为准。早期[控制实验](../../evidence/control-20261217/README.md)和[重连实验](../../evidence/daemon-restart/README.md)保留各自版本的结果。
