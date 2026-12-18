# pvz-agent-lab 项目框架

实现仓库位于 [AvZ 战斗检查点分支](https://github.com/pvz-agent-lab/avz/tree/feat/live-checkpoints) 和 [pvz-control](https://github.com/pvz-agent-lab/pvz-control)。[Daemon 重启后接回在线游戏](evidence/daemon-restart/README.md) 和 [判负后同进程恢复](evidence/loss-restore/README.md) 已分别完成独立副本验收。

2026-12-18 · 工作基线　｜　[近期计划](priority.md)　[冲突筛选](review.md)　[原始资料](sources/README.md)

**先让 LLM 对真实游戏做可重复的战术对照，积累经验与教师数据。** 首先实现 AvZ 可重复推进和同父分支，再接 CLI、SDK、真实记录与战术推演。确定性搜索随后使用这些真实回执做回归。

## 两个入口，一个执行系统

- **LLM 是第一使用者，优先用 CLI**。每次调用 `pvz` 得到结构化结果。退出 CLI 后，会话由常驻服务继续管理。首版不要求人工 GUI。
- **代码优先用 Python SDK**。搜索器、外部 REPL、评估和采样程序保持连接。程序不会为每个动作启动一次命令行进程。
- **Daemon 是 pvz-control 的常驻后端**。CLI 和 SDK 使用同一协议、同一份会话与分支状态。原生 C++ 脚本仍可使用 AvZ SDK。

```mermaid
flowchart TD
  subgraph L["Linux 原生"]
    H["LLM"] --> CLI["pvz CLI"]
    H --> Tactical["战术查询 · base 与显式干预"]
    Tactical --> SDK
    Search["在线搜索 · 两仪"] --> SDK["Python SDK"]
    Client["外部程序 / REPL / 可选 runner"] --> SDK
    Env["OpenEnv 适配器"] --> SDK
    CLI -->|在线请求| D["pvz-control Daemon<br/>会话 · 分支 · 请求 · 任务"]
    SDK --> D
    D -->|创建与发现| Docker["Docker Engine"]
    Docker -->|托管容器| W["pvz-worker-wine<br/>进程 · prefix · IPC"]
    D <-->|私有文件通道| W
    D -->|加载持久起点| Load["trajectory-loader"]
    Load -->|重放计划与核对| D
    D -->|执行事实| Rec["trajectory-recorder"]
    D -.-> Video["可选录制与视频"]
    CLI -->|离线命令| Data["trajectory-dataset"]
    Rec -->|封存轨迹| Data
    Data --> Train["strategy-train"]
    Data --> Synth["strategy-synthesis"]
    Train -->|policy / value| Search
    Synth -->|候选程序| Client
  end
  subgraph G["Wine 中的游戏进程"]
    A["AvZ Runtime + C++ SDK"] --> P["真实 PvZ"]
  end
  W <-->|bridge| A
```

一次搜索从 SDK 请求同一个父边界，在副本中试两套战术。后端负责抵达边界，AvZ 按顺序执行动作并返回实际结果。搜索器比较结果并保留失败经验。若任务要求主局连续向前，只向主局提交已核验的动作前缀，发生偏差就在新的实际边界重新规划。

## 按仓库与职责阅读

| 设计页 | 产物和边界 | 首个里程碑 |
| --- | --- | --- |
| [avz](repos/avz/README.md) | 已有 fork。游戏线程、原生 SDK、随机状态、时钟、浮点环境和分支原语 | 同父两路互不污染 |
| [pvz-control](repos/pvz-control/README.md) | 计划单仓。协议、CLI、Python SDK、Daemon、Wine worker、OpenEnv | 一个会话能跨入口交接，旧代次不能写 |
| [战术推演](repos/tactics/README.md) | SDK 上层的 Agent 工作流与 Python 查询，按 base 对比显式干预 | 真实分支可解释巨人举锤、死亡及阵损 |
| [在线搜索](repos/search/README.md) | 任务求解。持有树、候选、预算、停止原因和续算材料 | 使用真实回执重排返回顺序，结论不变 |
| [trajectory-recorder](repos/trajectory-recorder/README.md) | 记录执行事实与父子关系 | 可定位首个分歧边界 |
| [trajectory-loader](repos/trajectory-loader/README.md) | 从持久材料建立起点并核对重放 | 对照原生恢复和从起点重算 |
| [trajectory-dataset](repos/trajectory-dataset/README.md) | 离线索引、分组切分、样本转换 | 同根探索分支不跨训练集与测试集 |
| [strategy-runner](repos/strategy-runner/README.md) | 可选的策略运行与外部状态重建 | 有状态策略回到同一决策上下文 |
| [strategy-synthesis](repos/strategy-synthesis/README.md) | 开发、比较并交付可复用的程序 | 同一任务集比较两个冻结版本 |
| [strategy-train](repos/strategy-train/README.md) | 训练、评估并交付模型 | 用历史数据检验价值估计 |
| [video](repos/video/README.md) | 可选媒体与帧映射 | 回看指定分支和边界 |

主线沿用远端已有的 `avz` 和 `design` 仓库，以及 12 月决议规划的 `pvz-control` 单仓。其他页按职责分组，`search` 与 `video` 是索引名。无需为每一行创建仓库、服务或进程。

## 四件容易混淆的事

| 问题 | 取决于什么 | 负责方 |
| --- | --- | --- |
| 能否回到游戏中的某一步 | 可恢复材料，或可重建的起点加有序输入 | AvZ、Daemon，按需使用 loader |
| 回退后策略是否还会做相同的事 | 规则版本、队列、计数器和其他影响下一步的程序状态 | 策略宿主或 runner |
| 搜索中断后能否继续原计算 | 搜索前沿、探索经验、随机流、归并位置和剩余预算 | 搜索器 |
| 历史执行能否复核 | 原始边界、实际动作、回执和状态对照 | recorder 与 loader |

游戏 checkout 可保留探索记忆。保存游戏无需等待搜索批次。模型权重与优化器另由训练工具管理。

## 当前证据与决策等级

**可执行策略与实操**　[LLM 的窗口对照与复算](evidence/llm-20261217/README.md) 给出状态驱动的基准、两个分支的独立记忆和两条实际路线。近期验收以此页为准，之前报告保留当时的能力范围。

**本机在线控制**　[首次 CLI/SDK 验收](evidence/control-20261217/README.md) 已贯通隔离副本与常驻后端。LLM 可以用 `pvz compare` 直接比较显式轨道与干预。

**本机首项实现**　[AvZ 独立副本验收](evidence/avz-20261217/README.md) 已通过两组固定场景。可以用离线查询比较第 2 路同一只白眼在 base 与小喷干预下的后续状态。下方旧报告描述的是此前的实验链路。

**已核对的证据**包括 [Linux 短程控制](sources/workspace/headless-exploration/issue-8-headless-pvz/REPORT.md)、[CLI 与 SDK 共享会话探针](sources/workspace/headless-exploration/issue-8-headless-pvz/transport-study/issue-log-5.md) 和 [本地两仪历史记录](repos/search/evidence.md)。各自的版本、终点与验收范围独立。

**沿用的设计**以 [12 月决议](sources/workspace/NAMING-AND-DECISIONS.md) 和本次明确的入口分工为准。10 月文档补全动作、分支和记录语义。Linux 实验中严格确定性、精确步进和 checkpoint 能力标志仍为 false。

**本次建议**为分层搜索的具体执行规则、模块目录、里程碑及裁剪顺序。分层方向已确认，具体数值和实现仍可调整。[从这里开始推进](priority.md)。
