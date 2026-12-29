# pvz-events · 从轨迹解释游戏事件

[项目框架](../../README.md) · [事件 RFC #9](https://github.com/pvz-agent-lab/design/issues/9) · [轨迹与证据](../../components/trajectory-recorder.md) · [两仪复盘](https://github.com/pvz-agent-lab/fe-liangyi/blob/main/review.md)

**观察到白眼举锤，之后南瓜少了 24 HP，能确认它砸中了吗？** 两份状态可以支持“举锤”和“净掉血”。确认攻击者、命中和伤害来源还缺直接证据。两仪是否值得铲壳，由阵型仓结合当时的目标和同父对照判断。

[pvz-events](https://github.com/pvz-agent-lab/pvz-events) 是独立仓库，维护 `pvz_events` 包、规则文档和回归测试。规则版本 `pvz-events/0.1.2`（包版本 `0.1.2`）与[轨迹格式](https://github.com/pvz-agent-lab/pvz-api/blob/main/trajectory.md)分别演进。解释器只读公开轨迹（`pvz_api.trajectory`，要求 `pvz-api>=0.4.0rc1,<0.5`，兼容层保留 `pvz_control.trajectory`），无需了解会话目录或启动游戏。

| 仓库 | 直接依赖 | 边界 |
| --- | --- | --- |
| `pvz-api` | 无下游包依赖 | 维护轨迹格式、Reader、Writer 和两份实录。 |
| `pvz-events` | `pvz-api` | 解释机制和证据，不读取阵型策略。 |
| `fe-liangyi` | `pvz-api`、`pvz-events` | 从 Reader 定位父帧并核查对象，按事件计算波长、等待时间和阵损。 |

`pvz-api` 与 `pvz-events` 各自维护 Python 包和测试（`pvz-api` 按源码标签安装，`pvz-events` 按主线或固定提交安装并依赖配套 `pvz-api`）；`fe-liangyi` 提供阵型场景、安装脚本与复盘文档。实际记录留在 `pvz-api` 的公开样例目录，事件测试可以通过 `PVZ_SAMPLE_DIR` 指向同一份数据。

## 查询一个窗口

按照 [pvz-events 的安装说明](https://github.com/pvz-agent-lab/pvz-events#安装)安装两个包后，在包含[同父对照样例](https://github.com/pvz-agent-lab/pvz-api/tree/main/tests/fixtures/trajectory)的 pvz-api 仓库根目录运行。

```python
from pvz_api.trajectory import Recording
from pvz_events import analyze

record = Recording.open("tests/fixtures/trajectory/hammer.pvz")
branch = record.branch("keep")
report = analyze(branch, target=3749380103, start=branch.parent)
print(report.status("hammer_hit"))  # not_collected
for event in report.events:
    if event.kind == "hammer_observed":
        print(event.tick, event.evidence)
```

`analyze(branch, target=None, start=None)` 读取已封存、通过校验的分支。省略 `start` 时包含共享前缀。指定起点时包含起点状态，只把之后实际成功的动作计入窗口。起点已在举锤就报告“起点已观察到”，无法从这一帧推出起手时刻。`target` 选择僵尸实例，同路同类的另一只不能代替它。

| 事件字段 | 复核方式 |
| --- | --- |
| `kind`、`data` | 事件种类与细节。按对象类型和实例 ID 对照，变身时保留前后身份及其关联证据。 |
| `branch_id`、`tick`、`precision` | 指出分析支路、游戏时钟和时间精度。按 Reader 的边界顺序处理，同 tick 多动作分别保留。 |
| `source`、`evidence` | 区分原生事件、实际动作、状态观察、规则推断和覆盖缺口。证据是有序的 [FrameRef](../../components/trajectory-recorder.md#帧引用与继承) 序列，序列化为数组。用 `record.frame(ref)` 查原始状态和动作，用 `record.header["sampling"]` 查采样阶段。 |
| `rule_version` | 固定输入、范围和规则版本应得到相同序列。保留旧结果及其证据，新规则另行提取。 |

## 空结果能说明什么

`report.status(kind)` 针对所查事件和窗口回答。即使找到一次事件，也应保留窗口内其他位置的观测缺口。

| 状态 | 含义 |
| --- | --- |
| `confirmed` | 有证据支持该规则定义的事件。举锤成立只确认观察到了举锤状态。 |
| `excluded` | 所需通道和采样精度足以排除该事件，整个查询范围都已覆盖。 |
| `not_collected` | 所需证据不可用，如本次实录的命中通道。未指定目标时不提取单只僵尸的观察结果。未见变身或生效特征也不能排除实际发生。 |
| `gap` | 已声明采集，部分边界缺少所需样本，不能据此排除事件。 |

Reader 提供采样阶段、时间单位、`branch.coverage()` 声明的状态字段与原生事件通道。逐帧核对实际字段和 `missing_events`。封存损坏或缺段由 Reader 报错，不能当成有效记录中的采样缺口。

冻结和减速分别输出 `freeze_interval`、`slow_interval`。计数器为正的连续样本构成闭区间，首末观测边界都在区间内。事件的 `tick` 取末次观测时钟，`data.start_tick` 和 `data.end_tick` 给出两端。缺少僵尸样本时结束当前区间，恢复观测后另起区间。

## 两仪实录的验收读数

两份样例来自不同会话。表内引用写作 `(记录, 段, 段内序号)`。下游按事件计算时间差、阵损和节奏偏差，通用规则不预设目标波长。

| 样例 | 要从证据中区分什么 |
| --- | --- |
| `recovery.pvz` · b1 | 相邻 `wave_start` 给出 W2 从 3192 到 4731，长 1539 cs。段 `s42` 的第 99、100 帧分别为 4530、4531，`refresh_jump` 记录倒计时从 1440 跳到 200。 |
| 模仿冰 | 4696 种下，5016 变身（`transform`）。仅在冰消失且同一更新中存活僵尸的冻结计数上升时推断生效（`ice_effect`）。对照 `(recover02, s64, 19)` 和第 20 帧，推断为 5116。仅见植物消失时保留未知。 |
| 原版冰 | 6281 冷却计数满（`card_full`），6282 可用（`card_usable`），6976 实际种下（`plant`）。就绪后等待 694 cs。是否刻意拖波需另查决策依据。 |
| `hammer.pvz` · keep 与 shovel | 共同父边界 `(hammer, s173, 1)` 在 5306，白眼 3749380103 已举锤。两支均在 5331 观察到死亡状态。保壳支路净少 24 HP（`hp_change`），主动铲除的壳还剩 3460 HP（`shovel`）。两支的 `hammer_hit` 和 `damage_source` 均为 `not_collected`。`pvz-events/0.1.2` 亦将经确认的普通植物铲除（`commit.shovel`）归类为 `shovel`，铲前 HP 不计作伤害（与 `summarize_window` 合计覆盖 13 项回归测试）。 |

**缺口用例**　在 `recovery.pvz` 的 `b1` 路线查询僵尸 `3758686208`，仅在测试视图中移除 `5200–5202` 的僵尸样本、保留原文件。报告 `5200`、`5201`、`5202` 三处缺口，`freeze_interval` 拆分为 `[5116, 5199]` 与 `[5203, 5543]`，`slow_interval` 拆分为 `[5116, 5199]` 与 `[5203, 9074]`。

## 后续补采

优先让 AvZ 同时记录攻击者、受击者、命中边界和实际伤害量，再关联举锤、落锤与发射过程。补采由调用方另行请求 [loader](../../components/trajectory-loader.md) 与 Daemon 恢复或重算。核对动作顺序、边界状态与约定回执后，将新证据连同重放来源另存。若有分歧，报告首个差异，受影响的原路线结论保留未知。在线订阅可在后续复用规则，普通离线查询不会触发补采。
