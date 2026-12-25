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
| 08 | 离线工具 | 不启动游戏或 Daemon，禁止加载在线客户端和具体策略后仍能读取已封存样例。[下方有可执行检查](#离线依赖检查) |
| 09 | 拒绝、未知与重投 | 明确拒绝且证明无状态变化的动作保留审计，后续有效分支可封存。未知写入先查原请求，不能静默跳过或换 ID 重投。同一有效代次同 ID 同体取原回执，异体报冲突 |
| 10 | 教师与评估 | 同一开局分别声明种子可见性、观察范围、回档权限和预算。更改教师试算结果或理由后，受限学生输入逐字节不变。选择动作和探索候选分列 |

## files-v5 主线实测

2026-12-25，WSL2 Linux amd64、EN 1051。[API 124fff5](https://github.com/pvz-agent-lab/pvz-api/tree/124fff5ca31a7f5bad8cd95e38262e7140b08bc6) 使用 [AvZ 85fc7bc](https://github.com/pvz-agent-lab/AsmVsZombies/tree/85fc7bca1797097645ad7689fdb1c556f3db7913)，[事件层 505122b](https://github.com/pvz-agent-lab/pvz-events/tree/505122b4c8787538811c398fc31da59ddaabf91d) 使用配套 Reader。开发源码与正式发布分开验收。以下为集成候选和合入主线复测的合计范围。

| 编号 | 复核证据 | 边界 |
| --- | --- | --- |
| 01、04 | 固定提交禁网构建，原生自检 31 项，Go 测试 33 项，API Python 测试 31 项，按合并后依赖安装事件包并通过 13 项测试 | 当前正式安装器仍提供 v0.3.1。0.4.0 正式产物需单独验证 |
| 02、03 | [普通铲除](https://github.com/pvz-agent-lab/pvz-api/tree/124fff5ca31a7f5bad8cd95e38262e7140b08bc6/tests/shovel.py)覆盖裸地、带壳、带壳加荷叶及同 tick 种铲。物品按实例收取，旧 Worker 明确拒绝不支持的操作 | 主动移除不算掉血。命中与伤害来源仍需直接证据 |
| 05、09 | [事务中断](https://github.com/pvz-agent-lab/pvz-api/tree/124fff5ca31a7f5bad8cd95e38262e7140b08bc6/tests/history_crash.py)覆盖提交前后强制退出。推进中断核对实际位置。确认动作后快照保存失败，重启可单独重试保存 | 未确认动作仍须查原请求。日志整体不可写时不能保证断电持久性 |
| 06、07、08 | [持久化](https://github.com/pvz-agent-lab/pvz-api/tree/124fff5ca31a7f5bad8cd95e38262e7140b08bc6/tests/durable.py)覆盖 130 个手动保存点、22 个自动保存点、跨进程 500 帧后缀、新根离线读取。结算前一帧重载后重现相同结算。18,000 条合成分支经 CLI 与 SDK 分页读取 | 受信状态目录、相同构建和输入。任意段内帧自动重建、已核验前缀自动复用仍未实现 |
| 10 | [历史反例与修复](evidence/four-capabilities/follow-up.md)记录首次阳光分歧。种子 42 的四个独立起点在前 900 次更新一致，首次阳光 tick 666，种子 101 为 435 | 仍需独立验证受限评估与长局。并发计划见 [API #16](https://github.com/pvz-agent-lab/pvz-api/issues/16) |

## v0.3.1 验收进度

截至 2026-12-23，[发布基线](https://github.com/pvz-agent-lab/pvz-api/releases/tag/v0.3.1)使用 files-v3。[主线 331bf0f](https://github.com/pvz-agent-lab/pvz-api/tree/331bf0f8f23a303c2d0f7bef17de7c24832e8f57)将在线桥移入 pvz-api，按 [avz.lock](https://github.com/pvz-agent-lab/pvz-api/blob/331bf0f8f23a303c2d0f7bef17de7c24832e8f57/native/online/avz.lock) 固定 AvZ。files-v4 / 0.4.0-dev 尚未发布。[观测盘点](repos/pvz-api/observations.md)列出候选字段，[恢复审计](repos/avz/restore-audit.md)保留旧构建的通过范围与反例。

本轮在 331bf0f 干净检出中用 Python 3.12 执行以下命令，分别通过 20 项和 2 项。与 v0.3.1 比较，`pvz_control` 及这三份测试源码无差异。下表中的实机测试入口只核对了代码，未据此判定新版 Worker 通过。

```sh
python -B -m unittest discover -s tests -p "test_trajectory*.py"
python -B -m unittest discover -s tests -p "test_sdk_boundary.py"
```

| 编号 | 已核对的证据 | 仍需验证 |
| --- | --- | --- |
| 01 | [安装器](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/install.sh)分开交付 CLI 与镜像。[双实例脚本](https://github.com/pvz-agent-lab/pvz-api/blob/331bf0f8f23a303c2d0f7bef17de7c24832e8f57/tools/verify_isolation.py)可核对端点隔离 | 用同版产物对照泳池布局与真实原生档。两个布局只覆盖布局输入 |
| 02 | [SDK 测试](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/tests/test_sdk_boundary.py)通过，策略与对照已移出基础接口 | [协议](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/cmd/pvz/protocol.go)支持铲壳，普通植物铲除仍缺 |
| 03 | [公开样例](https://github.com/pvz-agent-lab/pvz-api/tree/v0.3.1/tests/fixtures/trajectory)离线复测。pvz-events 0.1.1 候选用同一 Reader 通过 11 项测试。5306 已举锤、5331 首见死亡状态，保壳净少 24 HP，另一支主动铲除 3460 HP 的壳 | 命中、伤害来源未知。更换核心名单后的评分隔离留给调用方 |
| 04 | [交接](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/tests/reconnect.py)和[游标恢复](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/tests/cli_resilience.py)已有入口 | 重测原服务身份、别名及跨进程游标丢失 |
| 05 | [会话故障处理](repos/pvz-api/README.md#停机接回与关闭)区分退出和无法核实。重连脚本覆盖已确认操作后停服 | 单测已接收推进尚未回执时中断 Daemon，确认实际步数、旧租约失效且动作只执行一次 |
| 06 | 实录在 4431 先荷叶后核，判负请求 70 次实际 31 次，两帧同为 7267。合成过轮记录校验通过 | 实机复测判负、过轮与未确认转场，同 tick 种植再铲除要另验 |
| 07 | 500 次推进的合成段在第 234 次更新后分叉，父路线追加后原引用稳定。实录回档父边界为 4696 | 释放句柄后再读双支历史。任意帧在线恢复还需兼容材料 |
| 08 | 阻止在线客户端及策略导入后仍读到 hammer 三支，见下方检查 | 新包安装后重复运行 |
| 09 | [导出测试](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/tests/test_trajectory_export.py)通过，核实的无变化拒绝可保留，状态变化、缺回执等仍阻断 | 另测实机回执丢失、同体重取与异体冲突 |
| 10 | [观察与决策记忆](repos/pvz-api/observations.md)已列出任务边界 | 尚无受限输入逐字节不变的验收证据，同账户不能证明盲测隔离 |

### files-v4 候选实测

以下结果只适用于 [API 819562d](https://github.com/pvz-agent-lab/pvz-api/pull/9) 和 [AvZ 0f277f5](https://github.com/pvz-agent-lab/AsmVsZombies/pull/5)。[补充回归](https://github.com/pvz-agent-lab/pvz-api/pull/10)没有改变运行时代码。工作环境为 WSL2、Linux amd64、EN 1051。未发布。

- 01、04　干净归档禁网构建，原生自检 31 项通过。预览安装器使用本地资产加载独立镜像，重复安装通过。显式指定该镜像，泳池布局和 2022 旗雾夜原生档同时启动，分别并行推进 13、27 tick，双向恢复、关闭隔离通过。两种输入均通过重连与游标异常测试。正式标签默认安装尚未验收。
- 02、03　tick 1038 两颗阳光位于同一像素，分别从同父状态按 ID 拾取并核对飞行对象。到账、飞行中恢复、请求重试、费用和只读落点查询通过，导出六支。旧版 v0.3.1 Worker 只报告准备状态，拒绝新增操作后仍能推进。普通铲除仍缺。
- 05、09　原生帧已经写入临时回执且尚未发布时终止专用 Daemon。重启后同实例前进 2000 tick，原回执与当前摘要一致。旧租约写入和同 ID 异体请求被拒。同体重试不再推进，重新领租约后可以写入并关闭。未覆盖所有崩溃时点。
- 06、07　原生档 30883 至 31403 三次一致，判负回档与 2022 至 2024 旗过轮通过。尚未证明可从任意段内帧在线恢复。
- 08　从固定提交的干净归档安装 pvz-control、pvz-events 和 fe-liangyi，pip check 通过。同时屏蔽客户端和策略模块后，离线 Reader 仍能读出 hammer 的 root、keep 和 shovel 三支。
- [控制协议 #4](https://github.com/pvz-agent-lab/pvz-api/issues/4)　候选 Go CLI 通过 tests/compat_v1.py，使用 8df9afe 的 Python 服务和模拟 Worker。该项只验证协议。

### 议题与验收对应

- [design #9](https://github.com/pvz-agent-lab/design/issues/9) 对应 03。候选重复提取一致，证据保留帧引用与规则版本。冰卡 6281 计满、6282 可用、6976 种下，间隔 694 cs。遮掉 5200–5202 的僵尸样本后，冻结与减速均在 5199 截断，5203 重开。主线事件包为 0.1.2，后续采集范围待确认。
- [design #10](https://github.com/pvz-agent-lab/design/issues/10) 的[总览](README.md#从推进段中间分叉)、[控制端](repos/pvz-api/README.md#历史分支与在线位置)、[记录](repos/trajectory-recorder/README.md#帧引用与继承)和[恢复](repos/trajectory-loader/README.md)均以第 234 帧、tick 6110 为父边界。[pvz-api #1](https://github.com/pvz-agent-lab/pvz-api/issues/1) 与 [#2](https://github.com/pvz-agent-lab/pvz-api/issues/2) 可据 06–09 复核离线范围。
- [pvz-api #3](https://github.com/pvz-agent-lab/pvz-api/issues/3) 还需成套发布与干净安装证据。[#4](https://github.com/pvz-agent-lab/pvz-api/issues/4) 的[跨语言用例](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/tests/compat_v1.py)已按上节单独运行。[#5](https://github.com/pvz-agent-lab/pvz-api/issues/5) 和 [#6](https://github.com/pvz-agent-lab/pvz-api/issues/6) 复核 04–07、09 及回退说明。[#7](https://github.com/pvz-agent-lab/pvz-api/issues/7) 的续租性能比较未开展。

## v0.2.0 已知缺口

本节记录[发布版本](https://github.com/pvz-agent-lab/pvz-api/releases/tag/v0.2.0)的基线，供修复后复测。下表只描述当时版本。[v0.3.1 的接口与兼容范围](repos/pvz-api/README.md#版本与兼容性)另列。

| 编号 | 复现方式与当时结果 |
| --- | --- |
| 01 | 已有匹配镜像，离线材料只提供正确的 CLI，缺少两仪包时[安装脚本](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/install.sh#L27-L42)退出。单独使用可执行文件和镜像加载[泳池布局](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/tests/fixtures/scenarios/pool.json)可以开局 |
| 02 | [SDK 顶层](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/pvz_control/__init__.py)直接导入 PepperWatch。另有通用动作缺口，[协议](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/cmd/pvz/protocol.go#L137-L144)只支持铲南瓜，无法指定铲除池阵的普通豌豆 |
| 03 | 两仪原生档，种子 27182818。推进 1100 次后在 1 行 4 列种冰，观察随后 180 次更新。tick 1201 冰菇消失，观测掉血为 0，[旧阵损字段](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/pvz_control/tactics.py#L218-L230)却报告 300。[简报](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/cmd/pvz/view.go#L112-L113)也会把全部植物列作核心和壳 |
| 04 | 仅在测试环境暂时移开 `go-context.json`，保留服务配置。受管 [session list](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/cmd/pvz/managed.go#L295-L301) 返回空列表，显式连原 socket 则有一局 |
| 05 | 捕获检查点后异常终止专用 Worker，确认 Docker 已找不到容器，保持 Daemon 运行。[观察接口](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/cmd/pvz/session.go#L26-L31) 仍报 `worker_alive=true` 和 `checkout_allowed=true` |
| 08 | 单独禁用在线客户端或策略模块会导致 Reader 导入失败，见下方检查 |
| 09 | 用 03 的开局，推进 1100 次，捕获检查点，依次执行 `plant 1 1 4` 和 `plant 1 1 5`。第二次明确返回 `card_unavailable`，时钟、版本和摘要未变。继续推进、回档、再推进成功，整局[导出](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/pvz_control/trajectory/export_native.py#L39-L64)仍停在该拒绝事件 |
| 10 | 受信任本机入口向创建者返回种子。同账户能访问私有材料，不能据此宣称实现了强隔离盲测 |

## 离线依赖检查

在 pvz-api 的仓库根目录用 Python 3.10+ 运行。每项使用新解释器，避免已加载的模块影响结论。测试用例的目标是两次都能读取分支。

```bash
failed=0
for module in pvz_control.client pvz_control.policies; do
  python3 -B - "$module" <<'PY' || failed=1
import sys
sys.modules[sys.argv[1]] = None
from pvz_control.trajectory import Recording
record = Recording.open("tests/fixtures/trajectory/hammer.pvz")
assert set(record.branch_ids) == {"root", "keep", "shovel"}
PY
done
test "$failed" = 0
```

**v0.2.0 实测**　正常读取返回 root、keep、shovel。分别阻止导入上述任一模块，都在打开样例前报 `ModuleNotFoundError`。单独阻止 `pvz_control.tactics`、`pvz_events` 或 `fe_liangyi` 后读取均成功。原因是 [父包初始化](https://github.com/pvz-agent-lab/pvz-api/blob/v0.2.0/pvz_control/__init__.py#L2-L5) 主动导入了 Client 与 PepperWatch。没有观察到 Reader 发起网络连接或执行策略。

**v0.3.1 复测**　从标签 `v0.3.1` 取出 `pvz_control` 和 `hammer.pvz`，在两个独立 Python 3.12 进程中分别阻止上述模块，两个断言均通过。[父包](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/pvz_control/__init__.py)现在延迟导入客户端。此用例仅覆盖离线读取。

## 现有回归入口

- [重连与交接](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/tests/reconnect.py)覆盖租约、重接、同体重投和过期写入。[请求边界测试](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/cmd/pvz/control_test.go)补充异体冲突等用例。
- [判负恢复](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/tests/loss_restore.py)与[过轮](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/tests/round_complete.py)分别检查提前终止。过轮夹具使用合成防线，只验结算接口。实机命令见[复核步骤](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/scenarios.md#实机复核)。
- [历史轨迹测试](https://github.com/pvz-agent-lab/pvz-api/blob/v0.3.1/tests/test_trajectory.py)覆盖段内分支和完整性。运行这些测试不代表已经验证任意帧在线恢复。

## 提交评审时

- [ ] 列出受影响的编号、接口、构建版本和输入来源。
- [ ] 提供可重复步骤及预期与实测结果，区分静态检查、离线样例和真实 Worker。
- [ ] 标出已知偏差、仍未验证的条件和兼容性影响。
