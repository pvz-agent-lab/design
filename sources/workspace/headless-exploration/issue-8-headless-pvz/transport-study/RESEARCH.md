# AvZ 在线 SDK/CLI 的 Wine 内外部署边界

日期：2026-10-08。关联：[探索 issue #8](https://github.com/pvz-agent-lab/design/issues/8)、[design PR #7](https://github.com/pvz-agent-lab/design/pull/7)。

## 结论与证据范围

在线 SDK、CLI、REPL、共享控制后端可以原生运行在 Linux，Wine 只承载 Windows 游戏与其原生执行部分。已用真实 PvZ 完成「宿主原生 SDK/CLI → Linux 原生共享 owner → Wine IPC helper → 游戏内 AvZ/recorder」实验，调用端甚至可以在游戏容器之外。

游戏内的原生 C++ SDK 是另一层：它调用固定地址、使用 Win32/游戏对象并参与游戏线程调度，仍须编译成兼容游戏的 Windows DLL，在 Wine 中的游戏进程内执行。不能把该 DLL 当 Linux 动态库载入外部 Python，也不能把游戏指针或 Win32 HANDLE 当在线 SDK 对象传出去。

本次没有实现或发布 PR #7 的完整在线产品。实验复用 `llm-vs-zombies` 已有 recorder/controller 二进制与 Client，新增部署探针及 Linux IPC 接入。上次真实游戏、注入、OpenEnv 和双实例短程结果见 [主报告](../REPORT.md)。本次额外推进 10 tick，不能扩大为完整 AvZ 脚本兼容性、严格确定性或长时间训练稳定性结论。

## 已核对的 design PR

审阅 PR #7 head：`95ee52ae346bc3b77eec289ef226df56eafb899e`，base：`docs/trajectory-dataset-callers`（PR #5）。已保存 `pr7-reviewed.json` 与 `pr7-reviewed.diff`，避免后续 PR 更新导致证据指向不明。

- `avz/01_Runtime与原生脚本SDK.md:7,25–27`：AvZ fork 进入游戏进程；原生脚本在游戏内执行；在线 bridge 使用版本化语义请求，进程外生命周期和 CLI/SDK 适配归共享后端。
- `avz/02_在线CLI.md:20,24–28`：CLI 退出不关闭 session；检查/构建/装载/运行分阶段；即时动作不要求生成并编译临时 C++。
- `avz/03_在线SDK与REPL.md:3`：在线 SDK 与 CLI 共用后端，热路径不要求每动作启动 CLI。
- `avz/04_共享控制后端.md:39,55,61`：同一 session 串行变更、验证预期边界；长期 session 由后端拥有；传输和部署仍待实现设计确定。
- `avz/05_session与执行契约.md:7,30,90`：session 拥有真实游戏与 IPC；advance 由 Runtime 完成真实更新；commit 单动作、验证边界且不隐含推进。

因此该部署方案符合 PR 的职责划分。PR 没有要求在线 SDK/CLI 使用 Windows Python，也没有已经落地的在线包可以直接安装。现有 AvZ 仓库的 Win32 原生接口和 PR 中拟议的在线 SDK 不能混称为同一个可移植 SDK。

## 放哪里

| 部件 | 推荐位置 | 原因及条件 |
| --- | --- | --- |
| 在线 CLI、Python SDK、外部 REPL | Linux 原生；可在 worker 容器外 | 只依赖序列化控制协议。CLI 是短生命周期客户端，session 不随 CLI 退出而释放。 |
| 共享控制后端 | Linux 原生；可与 worker 同容器，也可独立服务 | 拥有 session 注册、控制权、请求日志、分支引用、构建任务、recorder/loader 编排。部署位置与资源语义分别设计。 |
| OpenEnv、训练/搜索/评估、任务集、reward、模型 | Linux 原生、Wine 外 | 调用在线 SDK；不直接依赖 Win32 或游戏进程地址。游戏资源、Runtime 与任务集分别管理。 |
| Wine worker 宿主适配器 | Linux 原生 | 管理独立 WINEPREFIX、Xvfb、ALSA 配置、工作目录、子进程、启动/清理、资源限额和 IPC。需与 Windows worker 实现分开。 |
| Xvfb、ALSA null 输出 | Linux 原生、Wine 外；可在 worker 容器内 | 真实依赖仍存在；无头不等于无显示/音频运行库。禁止复用他人 DISPLAY 或更改系统音频配置。 |
| PvZ EXE、Windows DLL 运行库 | Wine 中 | 执行 Windows 游戏。每 worker 隔离 prefix、存档及目录。 |
| AvZ Runtime、原生 C++ 脚本 SDK/脚本 DLL、动作与观察采集、游戏 hook | Wine 中的游戏进程内 | 使用游戏对象、原生函数、主线程调度、FP/RNG/clock 控制。checkpoint 恢复原语与恢复闭包也属这一层。 |
| 注入器、bootstrap、Win32 named-pipe 小桥 | Wine 中，注入器/小桥可在游戏进程外 | 这些现有 PE 程序调用 Win32 API；Python 外置后仍保留少量 Windows 执行代码。 |
| C++ 脚本编译器 | 可在 Linux 原生交叉编译，也可复用 Windows 构建节点 | 输出必须满足目标游戏的 Windows i686 ABI、头文件与工具链要求。本次未验证 Linux 下完整 AvZ 脚本交叉构建。 |
| 原生帧获取 / 视频编码 | 获取在游戏内；编码与媒体任务在 Linux | 外部编码器消费像素或帧文件，不调用游戏渲染函数；获取的副作用仍由 Runtime 定义。 |
| checkpoint 引用与历史记录 | 后端可在 Linux 管理 | checkpoint 的真实恢复材料与支持范围由 Runtime 声明；不能据此宣称跨进程迁移或 Windows PSS 在 Wine 下可用。 |

Wine 边界与 Docker 边界不同。此前 OpenEnv/Python 虽在容器内，已经是 Linux ELF 程序，没有运行在 Wine 中。本次进一步将 SDK/CLI 放在 Ubuntu 宿主，使用 bind mount 下的 Unix socket 跨容器边界；后端仍是容器内的 Linux ELF 程序。后端移到宿主后也可使用同样协议访问 worker，但本次没有实际移动整个后端。

```mermaid
flowchart LR
  subgraph HOST[Ubuntu 宿主：Linux 原生]
    CLI[在线 CLI 探针]
    SDK[Python SDK 探针]
  end
  subgraph WORKER[受限 worker 容器]
    B[Linux 原生共享 owner]
    X[Xvfb / ALSA null]
    subgraph WINE[Wine Windows 执行环境]
      P[pipe_bridge.exe]
      I[launcher / bootstrap]
      G[PvZ + AvZ/recorder DLL]
    end
  end
  CLI -->|Unix socket| B
  SDK -->|同一个 Unix socket| B
  B -->|持久 stdio 子进程| P
  P -->|Win32 named pipe| G
  B --> I
  I --> G
  G --> X
```

## 当前代码需要如何拆分

已有 `src/llm_vs_zombies/client.py` 的 `Transport` 与多数 Client 协议逻辑可复用；但默认 `connect()` 固定构造 `WindowsNamedPipeStream`，后者调用 `ctypes.WinDLL('kernel32')`。Linux 不能直接使用该默认连接函数。应提供明确的传输工厂或 Linux transport，而不是让整个 Python 栈运行在 Wine 中。

`launcher.py` 存在 Windows 平台/路径及原生启动器假设；`cold_workers.py`、`branch_workers.py` 包含 Win32 Job Object，窗口观测也调用 user32。它们需要 Windows/Wine 两种宿主适配实现。只改 Client 的 named pipe 传输不足以移植完整 worker、窗口检查和快照功能。

本次最小方案保留现有游戏内 named pipe：一个持续运行的 `pipe_bridge.exe` 将 4 字节小端长度帧转换成 stdio JSON 行，Linux owner 持有这一通道；外部 SDK/CLI 通过私有 UDS 访问 owner。小桥每 session 启动一次，不为每个动作重新启动 Wine。UDS 目录 0700、socket 0600，无宿主公开 TCP 端口。

后续也可以为游戏内 bridge 增加 Windows Winsock TCP 传输，但需另行实现和验证 framing、连接身份、超时与副作用未知语义。不能依赖 Wine 内部 named-pipe Unix socket 的实现细节，把它当作公开 POSIX 接口。第一阶段使用已验证小桥更容易保留现有 Runtime。

## 本次真实运行结果

实验 session：`boundary-host-1791443254`。完整运行目录：`$EXPERIMENT_ROOT/runs/boundary-host-1791443254`。

| 验收项 | 结果 |
| --- | --- |
| 宿主 SDK/CLI 为 Linux 原生 | `/usr/bin/python3`，`os.name=posix`，可执行头 `7f454c46`（ELF） |
| 后端为 Linux 原生 | 容器内 `/usr/bin/python3`，同样 ELF；后端 PID 8，游戏 WinPID 232 |
| CLI 退出不销毁 session | hello/observe 两个 CLI 退出后等待 0.5 秒，SDK 获取同一 session、完全相同观察 |
| 单动作 commit | SDK 提交 `shovel_hold_cancel`，原生动作成功，`executed_ticks=0`，GameClock 不变、revision 增加 |
| CLI/SDK 共用结果所有者 | CLI 使用相同 request_id 与完整请求体获得完全相同回执；后续观察版本没有额外变化 |
| 旧边界写入 | 新 request_id、旧 expected boundary 被 Runtime 以 `stale_observation` 拒绝；CLI 退出码 2 |
| 显式 advance | CLI 推进 10 tick，原生 GameClock 增量也是 10；SDK 随后看到相同新版本 |
| 显式 close 与清理 | `stop_recording` 正常返回，`recording_closed=true`、`faulted=false`；清理后仅 docker-init、原有 sleep 与检查 ps；容器最终 exited |

所有调用不经人工 GUI。继续使用原探索容器 2 CPU、4 GiB、pids 256 和软件渲染、null ALSA；后端以 UID/GID 1000 运行。无系统配置更改、无 GPU、未触碰他人进程。

权威证据：

- `evidence/host-native-sdk-cli.json`：宿主 ELF 身份、共享 session、动作回执、CLI 请求/结果与各项断言。
- `evidence/service-ready.json`、`service-closed.json`：后端启动状态与清理结果。
- `logs/backend-requests.jsonl`：请求/结果记录。重复请求从缓存返回，不另写一次 Runtime 请求；可结合观察 revision 验证无再次执行。
- `evidence/container-config.json`、`container-after-close.txt`：资源配置和游戏进程回收情况。
- 完整 native audit、decisions、trace 保存在上述 `runs/` 目录；游戏资源和 Wine prefix 不加入研究证据包。

## 复现

依赖原探索目录内已准备好的游戏资源、image、`scripts/probe_runtime.py` 及对应 Client。脚本会启动/停止本探索自己的已建容器，因此只在该容器没有其他工作时运行；不创建或停止其他容器。

```bash
ssh "$EXPERIMENT_HOST"
cd $EXPERIMENT_ROOT
bash transport-study/run-study.sh
```

脚本先以原生 Python 在容器内启动长驻 owner，再以宿主 `/usr/bin/python3 transport-study/host_probe.py` 启动 SDK/CLI 请求，最后显式 close 并停止容器。owner 每次创建新的 `boundary-host-<unix时间>` 运行目录；本研究的 `transport-study/evidence` 和日志文件会覆盖，因此复跑前先归档已有证据。

探针公开接口仅为本实验：`hello/observe/status/commit/advance/query_request/close`。`native_sdk_cli.py --help` 可查看参数；不要把这些名字视为 PR #7 已冻结 API。socket 存活期间可由其他宿主进程访问，但应让调用者明确取得当前观察边界再提交变更。

## 限制与建议补入设计的内容

1. 探针只有一个 session 和串行请求通道、64 条内存结果缓存；没有持久请求日志、租约、权限系统或重启后的未知结果协调。重复请求实验只证明服务存活时的本地缓存行为。
2. 只验证了一种真实动作与 10 tick，没有重做吞吐对比，不能声称将 CLI 移出 Wine 会提高游戏更新性能。前次约 14.7 tick/s 单实例、约 17.0 tick/s 双实例聚合结果仍是对应旧实验条件下的数字。
3. `strict_determinism`、`exact_step_live_validated`、`checkpoints` 等原能力标志仍为 false；本实验没有将它们改为 true。AvZ 任意 C++ 脚本、在线装载/卸载和快照迁移还需专门验证。
4. PR #7 可补「Linux/Wine 部署矩阵」与 `WorkerHost` 平台适配职责，明确 Win32 helper 不属于在线 SDK 的依赖，但仍属于 Wine worker 的依赖。
5. session 身份需要包含 worker/prefix 隔离域，不能只用 Windows PID；前次并行实验两个不同 prefix 出现相同 WinPID。协议传语义数据、对象引用与版本，禁止传可解引用地址/句柄。
6. 单动作 commit、显式 advance、真实回执、旧代次拒绝与未知结果查询应保持跨传输一致；不能将旧 Client 的「动作列表 + 隐式推进」直接固化为新 API。

推荐落地顺序：先抽离 transport 与 Windows/Wine 宿主适配，再实现持久 Linux 共享后端及 SDK/CLI 公共契约；OpenEnv 接该 SDK；最后分别验证脚本交叉构建、在线脚本生命周期与恢复闭包。无需为此把 Python、模型栈或训练框架迁入 Wine。
