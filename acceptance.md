# 架构验收清单

[项目总览](README.md) · [决议与范本](architecture-references.md) · [版本与接口](repos/pvz-api/README.md#版本与兼容性)

评审时按改动选用下表编号。每项附上构建版本、输入、复现步骤、预期和实测结果。没有覆盖的条件明确写出。涉及故障注入时用独立的临时目录和专用 Worker。公开证据排除租约、私有路径、原始存档和内部随机状态。

## 十项约束

| 编号 | 改动触及 | 可复现的通过条件 |
| --- | --- | --- |
| 01 | 安装、场景与构建 | 不安装两仪包也能安装通用运行时。相同二进制和镜像分别加载 24 旗泳池布局与另行取得的 2022 旗雾夜原生档，核对模式、旗数、卡组和起点来源。错误输入明确拒绝 |
| 02 | 动作与策略 | 移除示例策略、runner 和搜索器后，仍能通过公开原语出手、观察和回档。只执行指定动作，无自动补种、隐式候选排序或兜底打法 |
| 03 | 事实、事件与评价 | 对同一段轨迹更改核心定义，原始记录不变。冰菇消失与观测掉血分开。缺少命中证据时不指定伤害来源 |
| 04 | CLI 与 SDK | 两个入口显式交接同一局，核对实例、分支、边界和状态摘要。丢失本地游标后，从可识别的原服务查回会话或明确报告未知 |
| 05 | 写权限与存活 | 同局第二个写者被拒。其他客户端已推进时拒绝旧观察，回档换代后拒绝旧代次。Daemon 重启先核对原实例，Worker 消失后禁止声称在线或可回档 |
| 06 | 时间与终局 | 同一 tick 种植、铲除各有有序回执，观察和捕获不推进时间。记录请求与实际推进量。判负与过轮单列，单凭进入第 20 波不能判胜 |
| 07 | 历史和恢复材料 | 回档建立新分支，父引用指向捕获点。释放检查点后两条历史仍可读，原后缀不变。离线可读与在线可恢复分别报告 |
| 08 | 离线工具 | 不启动游戏或 Daemon，禁止加载在线客户端后仍能读取已封存样例。[下方有可执行检查](#离线依赖检查) |
| 09 | 拒绝、未知与重投 | 明确拒绝且证明无状态变化的动作保留审计，后续有效分支可封存。未知写入先查原请求，不能静默跳过或换 ID 重投。同一有效代次同 ID 同体取原回执，异体报冲突 |
| 10（后续阶段） | 教师与评估（非当前发版门禁） | 同一开局分别声明种子可见性、观察范围、回档权限和预算。更改教师试算结果或理由后，受限学生输入逐字节不变。选择动作和探索候选分列 |

> 第 01–09 项为核心运行时与离线轨迹验收约束；第 10 项属于后续评测与训练阶段约束，不作为当前核心运行时发版门禁。

## 当前基线状态

本表只维护**当前最新主线基线**（WSL2 Linux amd64、EN 1051，对应 [pvz-api `main`](https://github.com/pvz-agent-lab/pvz-api)、[AsmVsZombies `master`](https://github.com/pvz-agent-lab/AsmVsZombies) 与 [pvz-events `main`](https://github.com/pvz-agent-lab/pvz-events) 的 `files-v5` 集成复测）。历史版本基线（`v0.2.0`、`v0.3.1`、`files-v4` 候选记录）归档于 [pvz-api Releases](https://github.com/pvz-agent-lab/pvz-api/releases) 与对应 PR，不再在本文档逐版叠加。正式发行物按[发版一致性核对](repos/pvz-api/README.md#04-候选版的版本与分发)验证，代码无逻辑变化时复用下表主线回归证据。

| 编号 | 当前基线实测证据 | 已知边界 |
| --- | --- | --- |
| 01、04 | 禁网构建通过，原生自检 31 项、Go 测试 33 项、API Python 测试 31 项及 `pvz-events` 13 项测试全部通过；双入口交接与游标恢复回归就绪；`v0.4.0-rc.1` 预发布已完成[发行物一致性核对](repos/pvz-api/README.md#04-候选版的版本与分发)（`SHA256SUMS`、离线安装复装、`quickstart.py` 不设 `PVZ_IMAGE` 泳池冒烟及配套 `pvz-events` 单测（依赖 `pvz-api` `v0.4.0-rc.1` 源码标签安装）） | 正式版 `v0.4.0` 发布时按同一一致性核对流程复用主线回归证据 |
| 02、03 | [普通铲除](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/shovel.py)覆盖裸地、带壳、带壳加荷叶及同 tick 种铲；物品按实例收取，旧 Worker 明确拒绝不支持的操作；[SDK 边界测试](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/test_sdk_boundary.py)通过 | 主动移除不算掉血；命中与伤害来源仍需直接证据 |
| 05、09 | [事务中断](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/history_crash.py)覆盖提交前后强制退出、推进中断核对实际位置；确认动作后快照保存失败，重启可单独重试保存 | 未确认动作仍须查原请求；日志整体不可写时不保证断电持久性 |
| 06、07、08 | [持久化](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/durable.py)覆盖 130 个手动保存点、22 个自动保存点、跨进程 500 帧后缀与新根离线读取；结算前一帧重载重现相同结算；18,000 条合成分支经 CLI 与 SDK 分页读取；离线依赖隔离检查通过 | 需受信状态目录、相同构建与输入；任意段内帧自动重建、已核验前缀自动复用仍未实现 |
| 10（后续阶段） | 主线实机回归（[layout_seed.py](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/layout_seed.py)）已验证独立开局阳光一致性（种子 42 前 900 次更新一致、首次阳光 tick 666，种子 101 为 435） | 属于后续评测与训练阶段约束（受限学生输入逐字节不变等尚未落地），非当前核心运行时发版门禁；并发计划见 [API #16](https://github.com/pvz-agent-lab/pvz-api/issues/16) |

## 离线依赖检查

在 `pvz-api` 仓库根目录用 Python 3.10+ 运行。使用干净解释器屏蔽在线客户端模块，验证离线 Reader 仍可读取封存样例（`pvz_api` / `pvz_control` 延迟导入客户端，基础包边界另由 [tests/test_sdk_boundary.py](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/test_sdk_boundary.py) 覆盖）。

```bash
python3 -B - <<'PY'
import sys
sys.modules["pvz_api.client"] = None
sys.modules["pvz_control.client"] = None
from pvz_api.trajectory import Recording
record = Recording.open("tests/fixtures/trajectory/hammer.pvz")
assert set(record.branch_ids) == {"root", "keep", "shovel"}
PY
```

## 现有回归入口

- [重连与交接](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/reconnect.py)覆盖租约、重接、同体重投和过期写入。[请求边界测试](https://github.com/pvz-agent-lab/pvz-api/blob/main/cmd/pvz/control_test.go)补充异体冲突等用例。
- [判负恢复](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/loss_restore.py)与[过轮](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/round_complete.py)分别检查提前终止。过轮夹具使用合成防线，只验结算接口。实机命令见[复核步骤](https://github.com/pvz-agent-lab/pvz-api/blob/main/scenarios.md#实机复核)。
- [历史轨迹测试](https://github.com/pvz-agent-lab/pvz-api/blob/main/tests/test_trajectory.py)覆盖段内分支和完整性。运行这些测试不代表已经验证任意帧在线恢复。
- [观测盘点](repos/pvz-api/observations.md)列出字段覆盖范围，[恢复审计](repos/avz/restore-audit.md)保留早期恢复实验与反例。

## 提交评审时

- [ ] 列出受影响的编号、接口、构建版本和输入来源。
- [ ] 提供可重复步骤及预期与实测结果，区分静态检查、离线样例和真实 Worker。
- [ ] 标出已知偏差、仍未验证的条件和兼容性影响。
