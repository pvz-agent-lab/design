# 原始资料与取舍依据

[返回工作基线](../README.md) · [冲突处理](../review.md) · [逐文件来源与 SHA-256](manifest.json)

本目录是来源快照。公开版本以环境变量替换本机路径与主机名，并按公开文件字节记录校验值。原始快照单独保留。

## 怎么选的

2026-12-17 只读检查项目的工作树、分支、提交、相关会话与报告。时间按北京时间。未访问其他服务器或外部仓库核对 PR 合并状态。

- `design` 位于 `docs/trajectory-dataset-callers@f8a2837`。`design-online-control` 是同一个 Git 仓库的另一个工作树，位于 `docs/avz-online-control@95ee52a`。后者包含前者的历史。选择后者的 20 份 Git 原文，保留到 [online-control](online-control/README.md)。没有同时复制两套编号文档。
- 这 20 份的最近一次文件提交分别为 `3b2a55d` 或 `95ee52a`，均在 10 月 7 日。旧工作树目录的 12 月修改时间源于新增文件。`design/LLM-PVZ-FRAMEWORK.md` 在远端未跟踪，单独按提案收录。
- [工作区决议](workspace/NAMING-AND-DECISIONS.md)、[状态](workspace/PROJECT_STATUS.md)、[LLM 提案](workspace/design/LLM-PVZ-FRAMEWORK.md) 和 Linux 实验的三份原文按工作区版本归档，另取 AvZ 两个分支的五份技术资料。合计 31 份。Git 原文按 blob 字节核对，公开工作区快照的部署路径已经脱敏。
- 不引入 9 月验收草稿、旧设计的平行目录、空仓、NAS 归档、重复的 review 目录、工具二进制或会话原始日志。旧四仓 ADR 随补丁登记表保留，只供追溯。当前实现仓名和命令以决议及本次筛选为准。
- 当前版本沿用 95ee52a 的设计历史。`repos/` 按目标仓库或职责放置规划，不会创建一组空 Git 仓库。

## 会话时间线

| 日期 | 主题 | 对筛选的影响 |
| --- | --- | --- |
| 09-27 至 10-04 | 两种 fork | 09-29 明确快速恢复与重算都是项目目标，主要原语落在 AvZ |
| 10-04 至 10-07 | 在线控制工具 | 从程序综合职责推到 CLI、SDK、共享后端与离线数据集。10-07 要求变更史与正文分离，并细化分支机制 |
| 10-08 | Linux 探索 | 确认命令、SDK 可以放在 Wine 外。实测常驻 owner 位于容器内 |
| 10-08 至 10-09 | 历史实现清理 | 明确 trajectory-core 早于设计仓，按重写规划 |
| 12-14 01:50 起 | 命名决议 | 恢复上下文、Linux 方向、正式命名与单仓决议 |
| 12-14 02:11 起 | LLM 提案 | 需求为提出 LLM 打游戏、写决策树的框架。限定提案的适用面 |
| 12-17 本机 | 搜索验收 | 启发式、停止规则、预测输入和重复性检查。参数仍属提议 |
| 12-17 本次 | 架构复核 | 按 CLI 面向 LLM、SDK 面向程序的方向整理，接受分层搜索，要求标记过度防御 |

## 编号文件仍可用到哪一层

| 原文 | 采用范围 | 覆盖或后移 |
| --- | --- | --- |
| [总览](online-control/README.md)、[01](online-control/01_系统分层与模块边界.md)、[变更记录](online-control/CHANGELOG.md) | 调用关系、分支身份、状态与观察区别 | 名称及部署按 12 月决议 |
| [AvZ 索引](online-control/avz/README.md)、[原生层](online-control/avz/01_Runtime与原生脚本SDK.md) | 原生 SDK、稳定边界、随机状态、差分验证 | 精确支持范围待实测 |
| [CLI](online-control/avz/02_在线CLI.md)、[SDK](online-control/avz/03_在线SDK与REPL.md) | 两个入口与外部 REPL 分工 | Linux 原生客户端归 pvz-control |
| [后端](online-control/avz/04_共享控制后端.md)、[session](online-control/avz/05_session与执行契约.md) | 所有权与单动作契约 | session 收进 Daemon，v1 不开放外部混合写入 |
| [引用](online-control/avz/backend/01_对象与分支引用.md)、[恢复](online-control/avz/backend/02_Checkout与恢复编排.md)、[资源](online-control/avz/backend/03_任务记录与资源生命周期.md) | 边界、代次、显式回退、材料寿命与任务 | 内部职责无需一一独立部署 |
| [04](online-control/04_状态轨迹录制_trajectory-recorder.md)、[05](online-control/05_轨迹加载与执行支路_trajectory-loader.md)、[08](online-control/08_轨迹数据集管理_trajectory-dataset.md) | 事实、加载与离线加工各自负责 | 独立职责先于拆仓 |
| [06](online-control/06_视频与演示录制_video-recorder.md)、[07](online-control/07_模型交互与动作循环_agent-loop.md) | 可选媒体、可选策略宿主 | 07 路径含旧名，正文已经支持绕过 runner |
| [09](online-control/09_训练方案与配置_train.md)、[10](online-control/10_搜索与程序综合_search-synthesis.md) | 模型、程序及在线求解的区别 | 搜索算法细化见本机 [搜索页](../repos/search/README.md) |
| [交付顺序](online-control/交付顺序与约束.md) | 同 session 单活动分支，两个 fork 成本分别测量 | 旧的实现总顺序调整为 [当前优先计划](../priority.md) |

## 交叉核对

- Linux 的 [无头报告](workspace/headless-exploration/issue-8-headless-pvz/REPORT.md)、[传输研究](workspace/headless-exploration/issue-8-headless-pvz/transport-study/RESEARCH.md) 和 [第 5 份研究日志](workspace/headless-exploration/issue-8-headless-pvz/transport-study/issue-log-5.md) 限于原有实验配置。
- AvZ 的 [RNG 分支说明](avz/e266e18/LVZ-FORK-NOTES.md) 与 [治理材料索引](avz/26fce07/docs/lvz/README.md) 仅供版本、字段和补丁定位。没有把分支自检提升为在线能力证明。
- 本地历史统计与远端材料分开，见 [第 43 轮证据页](../repos/search/evidence.md)。
