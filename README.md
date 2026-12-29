# pvz-agent-lab 项目架构

[PvZ API](https://github.com/pvz-agent-lab/pvz-api) 为原版游戏增加进程外编程接口，让人和独立 Agent 观察、出手、试招和回档，再从同一份历史核对结果。**游戏负责执行，控制端负责仲裁，调用者决定打法。** 换阵型、换评分或换 Agent 时，游戏控制协议应当保持原有含义。

[安装并开局](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/README.md) · [架构决议与参考实现](architecture-references.md) · [能力边界评审](review.md#能力边界评审) · [十项验收清单](acceptance.md) · [实施顺序](priority.md) · [协作规范](https://github.com/pvz-agent-lab/convention) · [用 Multica 跟踪任务](https://github.com/pvz-agent-lab/convention/blob/main/multica.md)

**预发布与主线开发版**　[PvZ API v0.4.0-rc.1（Prerelease）](https://github.com/pvz-agent-lab/pvz-api/releases/tag/v0.4.0-rc.1) 已发布，对应 [pvz-api `main`](https://github.com/pvz-agent-lab/pvz-api/tree/main) 的 `files-v5` 运行时（支持普通铲除、拾取、只读种植查询、持久提交与兼容新进程重载）。当前正式版（Latest）安装命令仍指向 `v0.3.1`。能力与验证范围见[当前基线状态](acceptance.md#当前基线状态)。

## 两个入口，一个执行系统

`PvZ API`（正式版 `v0.3.1`、预发布 `v0.4.0-rc.1` 与主线开发版）在 Linux x86-64 / WSL2 上用同一份 Go 可执行文件提供 CLI 和 Daemon。Agent 直接调用 CLI，程序可以用 Python SDK。两者独立连接同一局的会话控制器（Daemon），宿主只用 CLI 时无需 Python。安装命令和可用参数分别以 [v0.3.1 正式版说明](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/scenarios.md)和 [v0.4.0-rc.1 / 主线说明](https://github.com/pvz-agent-lab/pvz-api/blob/main/scenarios.md)为准。

```mermaid
flowchart TD
  H["人或 LLM Agent"] --> CLI["Go CLI"]
  App["程序或 RL 环境"] --> SDK["Python SDK"]
  CLI -->|pvz-control.v1| D["Session Controller · Go Daemon"]
  SDK -->|pvz-control.v1| D
  D -->|创建和核对容器| Docker["Docker Engine"]
  Docker --> W
  subgraph A["Worker A · 独立容器"]
    W["worker.sh"] --> X["Xvfb 和独立 Wine 前缀"]
    W -->|Wine 启动| G["PvZ 进程 · 在线 DLL 调用 AvZ"]
    W --> I["短时运行的原生注入器"]
    I -->|加载 DLL| G
  end
  D <-->|私有目录 A| G
  D -->|请求日志和逐帧记录| Raw["私有会话材料"]
  Raw -->|显式离线导出| T["封存轨迹"]
  T --> R["离线 Reader"]
  R --> E["pvz-events"]
  R --> F["阵型复盘"]
  E --> F
```

**多局并行。** 图中是一局。另一局用单独的上下文、Unix socket、Daemon、通信目录和 Worker。两局可共享同一镜像和只读游戏包，各自持有游戏线程、随机流和检查点。多个客户端连到同一端点时仍只有一局。无需全局调度服务。

**源码归属。** [AsmVsZombies](https://github.com/pvz-agent-lab/AsmVsZombies) 是上游同名的 AvZ 薄 fork，维护单进程高精度控制。按 [#11](https://github.com/pvz-agent-lab/design/issues/11) 的分工，pvz-api 接管在线 DLL 入口、通信、场景适配及发布。`v0.4.0-rc.1` 与主线已将在线桥迁入 [pvz-api/native/online](https://github.com/pvz-agent-lab/pvz-api/tree/main/native/online)；`v0.3.1` 仍把在线桥源码放在 AvZ 归档里。见[请求时序](repos/pvz-api/README.md#两个入口怎样配合)、[分发与迁移](repos/pvz-api/README.md#分发产物)和[兼容矩阵](repos/pvz-api/README.md#版本与兼容性)。

- **谁能写。** 每局只有一个活动位置和一份有效写租约。CLI 退出后游戏保留在确认边界。Daemon 重启先核对原实例和未决请求。任何入口都不能绕过仲裁直接修改棋盘。[控制协议与部署](repos/pvz-api/README.md)
- **谁来试招。** 调用者指定基准操作和干预，使用检查点、单次动作、显式推进和回退做[同父对照](repos/tactics/README.md)。Go CLI 不替调用者生成候选或评分。已结算的进程不能直接回档。`v0.4.0-rc.1` 及主线开发版可在兼容的新实例中重载结算前的私有检查点。
- **谁来下结论。** 记录保留实例、时间和实际结果。事件规则解释观测，阵型或任务给出评价。冰菇消失与掉血分别记录，换一套评分不改原始轨迹。[证据分层](repos/pvz-events/README.md)

## 从一个问题找到负责方

| 要回答的问题 | 负责方 |
| --- | --- |
| 举锤是什么，哪些机制会影响结论 | [pvz-knowledge](https://github.com/pvz-agent-lab/pvz-knowledge) 维护跨阵型知识、适用版本和依据 |
| 这一帧是哪只巨人，南瓜还有多少 HP | [AvZ](repos/avz/README.md) 读取游戏状态，[pvz-api](repos/pvz-api/README.md) 返回带边界的观察 |
| 能否确认举锤、命中和伤害来源 | [pvz-events](repos/pvz-events/README.md) 用版本化规则解释公开轨迹，缺证据时标为未知 |
| 哪些格子算核心，是否值得铲壳 | [fe-liangyi](https://github.com/pvz-agent-lab/fe-liangyi) 给出阵型目标、起点、打法和复盘口径。Agent 或选定策略作决定 |
| 谁保管策略记忆和下次决策时刻 | 调用程序或可选的 [strategy-runner](repos/strategy-runner/README.md) |

## 轨迹的三种用途

设计页按职责命名，目录名不代表独立仓库或已发布软件包。[命名决议](sources/workspace/NAMING-AND-DECISIONS.md#L24-L39) 将记录、恢复和数据集分别定义。新版公共读写实现在 [pvz_api.trajectory](https://github.com/pvz-agent-lab/pvz-api/tree/main/pvz_api/trajectory)（保留 [pvz_control.trajectory](https://github.com/pvz-agent-lab/pvz-api/tree/main/pvz_control/trajectory) 兼容入口），旧 [trajectory-core](https://github.com/pvz-agent-lab/trajectory-core) 面向历史格式。

| 职责 | 交付物 | 边界 |
| --- | --- | --- |
| [trajectory-recorder 与 Reader](repos/trajectory-recorder/README.md) | 封存记录、可核验的帧和分支引用 | 离线读历史无需启动游戏。依赖隔离复测见[验收清单](acceptance.md#离线依赖检查) |
| [trajectory-loader](repos/trajectory-loader/README.md) | 从持久材料制定重放计划并核对目标 | 能读某帧不保证能在那里继续执行。任意帧重建仍待验证 |
| [trajectory-dataset](repos/trajectory-dataset/README.md) | 索引、样本、同源分组和数据集切分 | 按任务隔离教师未来与学生输入，属于后续交付 |

## 从推进段中间分叉

[两仪调整路线的 q07](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/playback.json) 从 tick 5876 连续推进 500 次，到达 6376。假设复盘时想在第 234 次更新后试另一个动作。用 `R` 表示这份记录、`S` 表示这个推进段，则父边界为 `(R, S, 234)`，对应 tick 6110。图中 B 是分叉示例，实录只提供了这一段的原路线。

```mermaid
flowchart LR
  P["共同历史<br/>到 tick 5876"] -->|"S 的第 1–234 次更新"| F["父边界 (R, S, 234)<br/>tick 6110"]
  F -->|"保留第 235–500 次更新"| A["原路线 A<br/>tick 6376"]
  A --> A2["A 后续可继续推进"]
  F -->|"试另一个动作"| B["子分支 B<br/>独立后缀"]
```

**历史与分支约定**（[design #10](https://github.com/pvz-agent-lab/design/issues/10)）

| 对象 | 在这个例子里意味着什么 |
| --- | --- |
| [历史事实与 FrameRef](repos/trajectory-recorder/README.md#帧引用与继承) | 确认的动作、实际推进、帧和回执只追加。`FrameRef = (record_id, segment_id, boundary_index)`，段内从 1 开始编号。A 仍能读到全部 500 帧。 |
| [分支身份与来源](repos/pvz-api/README.md#历史分支与在线位置) | B 的身份和父边界一经建立就固定。B 继承到第 234 帧为止，A 之后的 266 帧及新增历史只在 A 的路线中。 |
| 分支 tip 与活动位置 | tip 指向本支最后确认的边界。一个会话只有一个实际执行位置。登记 B 不会让游戏回到 6110。 |
| [恢复材料](repos/trajectory-loader/README.md#从目标帧建立执行起点) | 检查点可按需捕获、释放。记录仍可读。要在 6110 真正出手，还需恢复或重算到该边界并核验。 |

[已验证的在线恢复](evidence/loss-restore/README.md) 用的是 tick 4696 的有效检查点。从任意段内帧恢复执行仍待验证。[第一阶段回归](https://github.com/pvz-agent-lab/pvz-api/issues/2) 先离线验证共享前缀、原后缀和父引用稳定性。

## 恢复时分别检查什么

| 问题 | 所需材料 |
| --- | --- |
| 游戏能否继续 | 有效检查点，或可重建的起点加有序输入和恢复核验 |
| 策略能否继续 | 规则版本、内部状态、队列和下一决策点 |
| 搜索能否续算 | 外部求解器的搜索树、随机流、归并位置和剩余预算 |
| 过去的结果能否复核 | 封存的帧、实际动作、回执和证据覆盖范围 |

## 设计与证据

[在线搜索](repos/search/README.md)、[策略综合](repos/strategy-synthesis/README.md)、[模型训练](repos/strategy-train/README.md)和[录像](repos/video/README.md)各有独立用途。完成一次 CLI 对局无需启动这些组件。

- 历史基线、已知问题与验收步骤见[验收清单](acceptance.md)。参考实现与本项目的取舍见[架构决议](architecture-references.md)。
- [原生分支](evidence/avz-20261217/README.md)、[早期双入口](evidence/control-20261217/README.md)、[策略实验](evidence/llm-20261217/README.md)、[Daemon 接回](evidence/daemon-restart/README.md)及[判负恢复](evidence/loss-restore/README.md)记录当时的构建与实验范围。旧命令以对应实验版本为限。
- 旧设计分歧见[历史决议筛选](review.md)，原文见[资料索引](sources/README.md)。
