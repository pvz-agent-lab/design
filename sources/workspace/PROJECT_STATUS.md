# pvz-agent-lab 项目状态

更新日期：2026-12-14

## 当前结论

项目的当前方向已经转向 Linux 原生控制层加 Wine 游戏运行层。trajectory-core 是早期离线读取和兼容项目，已经不应被当作当前在线系统的核心。工作区保留了真实 Linux 无头实验材料，但还没有整理成正式产品仓库。

## 仓库和材料盘点

| 目录 | 状态 | 说明 |
|---|---|---|
| `design-online-control` | 设计基线 | 在线控制、CLI、SDK、共享后端、分支与 checkout 的架构设计 |
| `trajectory-core` | 历史/兼容组件 | 离线读取、证据树、seal、路径约束、outcome 和 formal closure，当前在线架构不以它为核心 |
| `avz` | 上游 AvZ fork | 当前工作区保留 AvZ 2.9.2，游戏内 Runtime 和原生 C++ SDK 仍属于这一层 |
| `headless-exploration/issue-8-headless-pvz` | 重要实验基线 | 已验证 Linux + Wine + Xvfb + ALSA null + AvZ/recorder + OpenEnv 的真实短程闭环，以及 Linux 宿主 SDK/CLI 到 Wine 的 Unix socket / pipe 链路 |
| `agent-rollout` | 空仓库 | 尚未整理成正式共享后端、CLI 或 SDK |
| `pvz-env` | 空仓库 | 尚未整理成正式 worker 宿主、IPC 或 session |
| `design` | 历史设计仓 | 早于 `design-online-control`，不应继续作为新架构基线 |

## Linux 方案的实际边界

| 层 | 运行位置 | 作用 |
|---|---|---|
| 在线 CLI、Python SDK、外部 REPL | Linux 原生，可在游戏容器外 | 连接共享后端，发出 observe、commit、advance、checkout、任务和查询请求 |
| 共享控制后端 / owner | Linux 原生，可在宿主或容器 | 持有 session、请求幂等、控制权、分支、任务和资源生命周期 |
| Wine worker 宿主 | Linux 原生，通常在容器内 | 管理 WINEPREFIX、Xvfb、ALSA、进程、限额、清理和 IPC |
| 游戏内 Runtime、AvZ 原生 SDK、Windows DLL | Wine 里的 PvZ 进程 | 执行游戏线程动作、观察、推进和后续恢复原语 |

实验报告已经确认，真实 32 位 PvZ 可以在 Ubuntu 22.04 容器中的独立 Wine prefix、Xvfb 和容器专用 ALSA null PCM 中启动，并通过 Linux OpenEnv WebSocket 完成短程 reset、step 和 state 查询。这个结果支持 Linux 容器化方向，但还不能推出长时间训练、完整动作覆盖或 native restore 已完成。

## “几个 CLI”应如何理解

现有方案是多个入口共用一套后端，而不是多个各自维护状态的产品。

- 在线控制 CLI，面向人工和 agent，提供 session、observe、commit、advance、任务和脚本阶段命令
- Python SDK，供 runner、搜索、实验和采样程序持续连接
- 外部 Python REPL，调用 SDK 保存探索上下文
- OpenEnv WebSocket 服务和 EnvClient，作为 Linux RL 工具链适配入口
- 离线 dataset 命令入口，读取封存材料，不启动游戏

实验中的 `native_sdk_cli.py` 是部署探针，支持 `hello`、`observe`、`status`、`commit`、`advance`、`query_request`、`close`。它验证了传输和幂等边界，不能直接当作最终 CLI API。

## 已验证事实

在 `trajectory-core` 使用现有虚拟环境运行测试，结果为 **219 passed**。系统 Python 没有安装 pytest，直接运行 `python -m pytest` 会失败，这属于环境入口问题，不是项目测试失败。

Linux 实验已经验证以下链路。

```
Linux OpenEnv EnvClient
  -> WebSocket
  -> Linux PvZEnvironment
  -> Linux 原生 Client
  -> Wine stdio / Unix socket bridge
  -> Wine named pipe
  -> 游戏内 AvZ / recorder
  -> 真实 PvZ
```

另一个 transport study 验证了：

```
Linux 宿主 CLI / SDK
  -> Unix socket
  -> Linux 原生共享 owner
  -> Wine pipe bridge
  -> 游戏内 Runtime
```

CLI 退出不会自动关闭 session。重复 request ID 会返回缓存回执，带旧观察边界的新 request 会被拒绝。未知执行结果不会被盲目重试。

## 当前推进方向

下一步应在 `agent-rollout` 建立 Linux 原生共享后端和 CLI/SDK 最小实现，先接 fake worker，再接实验中已经跑通的 Wine worker。

第一切片应覆盖：

1. `SessionRegistry` 创建、查询和关闭 session
2. `ControlArbiter` 唯一写拥有者、请求序号和执行代次
3. `BranchRegistry` root、父边界、tip 和活动 checkout
4. `TaskRegistry` 的 queued、running、succeeded、failed、cancel_requested 和 unknown
5. CLI 与 SDK 共用的版本化 JSON 协议
6. Unix domain socket 传输
7. 幂等 request ID、过期 generation、重复请求、取消后未知结果和关闭清理测试
8. 一个 fake worker 和一个 Wine worker adapter 的清晰接口

## 暂不做的事情

- 不把 trajectory-core 改造成在线后端。它保留为离线兼容读取器，必要时由 recorder/loader 适配。
- 不把实验探针 `native_sdk_cli.py` 或 OpenEnv adapter 直接宣称为正式产品 API。
- 不在 Runtime 状态导出和恢复闭包明确前承诺 native restore。
- 不同时维护 `design` 与 `design-online-control` 两套新架构。
- 不把视频、训练和搜索提前塞进第一实现切片。


## 命名迁移记录

以下名称来自设计仓 CHANGELOG、设计 PR #7 和 issue #8 的研究结论。

| 旧名称 | 当前名称或职责 | 说明 |
|---|---|---|
| `trajectory-core` | `trajectory-recorder` / `trajectory-loader` 的兼容读取能力 | 不再作为在线控制核心。旧 `lvz.*` 格式通过显式适配保留 |
| `pvz-session` | 共享控制后端的内部 `session` 层，加 Linux `WorkerHost` 适配 | 仍可作为概念名，不能再当作独立总架构名 |
| `agent-loop` | 可选 `runner`，分支和 checkout 编排移入共享控制后端 | 模型、LLM 和动作循环不再拥有底层会话状态 |
| `rollout-utils` | `trajectory-dataset` | 已在设计 PR #5 中完成改名 |
| `evidence_tree`、旧 records、seal 读取 | `trajectory-recorder` 的公共记录与读取边界 | 旧实现和格式保持兼容 |
| `video-recorder` | `video` / `VideoCoordinator` | 仍是可选媒体组件，名称尚未完全冻结 |
| `native_sdk_cli.py` | 待正式命名的在线 CLI 探针 | issue #8 明确不能把探针命令名视为冻结 API |
| Linux 共享 `owner` | 待正式命名的共享控制后端 | `owner` 只用于实验描述，正式设计使用 shared control backend |
| `probe_runtime.py`、`pvz_openenv.py` | Wine worker adapter、OpenEnv adapter | 实验脚本名，不是最终产品包名 |
| `llm-vs-zombies` | 历史来源 / 旧运行材料 | 不应继续作为新在线工具名 |

### 建议的正式产品命名

当前材料最稳定的命名方式是按职责命名，而不是沿用旧仓库名。

- `avz-runtime` 或 AvZ fork，游戏内 Runtime、原生 C++ SDK、Windows DLL 和 bridge
- `pvz-control`，Linux 原生共享控制后端、公共协议和 session/branch/task 管理
- `pvz-cli`，短生命周期命令行客户端
- `pvz-sdk`，Python 等调用方使用的持续连接 SDK
- `pvz-worker-wine`，Linux 上管理 Wine、Xvfb、ALSA、进程和 IPC 的 worker adapter
- `trajectory-recorder`，事实记录、封存和公共记录 schema
- `trajectory-loader`，持久化材料解析、重放计划和目标核对
- `trajectory-dataset`，离线索引、切分、转换和导出
- `pvz-openenv`，OpenEnv 环境适配层

这些是从现有设计职责推导出的候选正式名。issue 已确认职责边界和 Linux 部署边界，但没有冻结这些仓库名或 Python distribution 名。

## Issue 3 讨论带来的命名结论

已回读 Codex 线程“讨论 design Issue 3”。Issue 3 的核心结论不是确定一组仓库名，而是先区分策略开发、策略运行和游戏执行。

- `synthesize` 表示程序产物的开发、评估与交付。它可以使用搜索、LLM、REPL 和在线执行。
- `train` 表示模型和训练产物的开发。训练后的模型进入策略运行路径。
- `agent-loop` 原本是模型/LLM 与游戏交互的高层运行过程。Issue 3 讨论认为它可以承载 LLM、Python REPL、工具调用和在线求解，但不应拥有底层游戏状态。
- `pvz-session` 原本承载游戏执行、观察、动作、推进和分支能力。后续 design #6 / PR #7 将它收缩为共享控制后端内部的 session 层。
- AvZ Runtime 负责游戏内执行和原生脚本。它不负责 LLM、REPL、搜索记忆或外部进程生命周期。

因此，Issue 3 中的 `agent-loop`、`pvz-session`、`synthesize` 是讨论阶段的职责名。后续设计没有把它们全部变成当前的独立产品名。

当前演化链是：

```text
Issue 3：synthesize / train / agent-loop / pvz-session / AvZ
    ↓
设计 #6、PR #7：AvZ Runtime + 在线控制工具 + 共享控制后端
    ↓
Issue 8：Linux 原生 CLI/SDK/REPL + Linux shared backend + Wine worker + 游戏内 AvZ Runtime
```

Issue 3 还明确了一条仍然有效的语义：LLM 可以作为 agent-loop 的决策后端，也可以作为 synthesize 的程序生成/修改后端。LLM 的部署位置不能单独决定模块归属。


当前冻结决议见 [NAMING-AND-DECISIONS.md](NAMING-AND-DECISIONS.md)。
