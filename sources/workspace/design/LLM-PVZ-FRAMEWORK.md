# LLM 玩 PvZ 与决策树生成框架

## 目标

构建一个让大语言模型能够观察 PvZ、提出动作、验证结果、积累轨迹，并把有效策略编译成可重复运行的 PvZ 决策树的框架。

首选部署方式是 Linux 宿主或容器运行控制系统，Wine 运行真实 PvZ，AvZ Runtime 在游戏进程内执行观察和动作。LLM、搜索、Python REPL、数据集和策略代码都位于 Linux 侧。

## 总体架构

```text
                 Linux
  ┌────────────────────────────────────────────┐
  │ strategy-synthesis                         │
  │  LLM / planner / tree compiler / verifier  │
  └──────────────────┬─────────────────────────┘
                     │ pvz-sdk
  ┌──────────────────▼─────────────────────────┐
  │ strategy-runner                            │
  │  observe → deliberate → validate → commit  │
  └──────────────────┬─────────────────────────┘
                     │ pvz-control.v1 over UDS
  ┌──────────────────▼─────────────────────────┐
  │ pvz-control                                │
  │  session / lease / generation / branch     │
  │  task / request log / trajectory recorder  │
  └──────────────────┬─────────────────────────┘
                     │ worker protocol
  ┌──────────────────▼─────────────────────────┐
  │ pvz-worker-wine                            │
  │  WINEPREFIX / Xvfb / ALSA / process / IPC │
  └──────────────────┬─────────────────────────┘
                     │ named pipe or Unix bridge
  ┌──────────────────▼─────────────────────────┐
  │ Wine: PvZ + AvZ Runtime                    │
  │  game-thread observe / action / recorder   │
  └────────────────────────────────────────────┘
```

## 运行循环

每一个决策周期都使用结构化状态和结构化动作。

```text
observe
  → state normalization
  → rule/tree lookup
  → LLM deliberation when no rule is confident
  → action validation
  → commit
  → advance until observation boundary
  → outcome classification
  → trajectory record
```

LLM 不直接操作窗口、鼠标或 Win32 API。它只能调用 `pvz-sdk` 暴露的工具，并且动作必须经过 schema 校验、资源校验、时间窗口校验和安全预算校验。

## 观察模型

Runtime 输出面向策略的 `Observation`，避免把内部指针、Windows HANDLE 或图像坐标作为公共 API。

```json
{
  "schema": "pvz.observation.v1",
  "session_id": "...",
  "generation": 12,
  "tick": 18420,
  "phase": "playing",
  "sun": 275,
  "selected_seed_slots": [0, 1, 5],
  "plants": [
    {"row": 2, "col": 4, "type": "peashooter", "hp": 280, "state": "alive"}
  ],
  "zombies": [
    {"row": 2, "x": 612, "type": "普通僵尸", "hp": 160, "state": "walking"}
  ],
  "threats": [{"row": 2, "eta_ticks": 90, "severity": 0.72}],
  "available_actions": ["plant", "shovel", "wait", "pause"],
  "terminal": false
}
```

建议同时保留两种观察。结构化状态用于决策和回放，低频截图或视频用于调试、视觉模型和人类审阅。

## 动作模型

第一版动作保持有限且可验证。

```json
{"type":"plant", "seed_slot":0, "row":2, "col":4}
{"type":"shovel", "row":2, "col":4}
{"type":"wait", "ticks":30}
```

每个动作带有 `expected_generation`、`observation_id` 和 `request_id`。过期观察、重复请求和代次不匹配都由 `pvz-control` 拒绝。动作执行结果分为成功、明确失败和未知，未知结果禁止自动重试。

## 决策树 DSL

决策树是受限、版本化、可静态检查的 YAML 或 JSON 文档。LLM 生成的是候选树，编译器负责检查并产出可运行策略。

```yaml
schema: pvz.decision_tree.v1
name: lawn-basic
metadata:
  level: daytime-1-1
  author: llm
  parent: null
defaults:
  fallback: wait
  max_wait_ticks: 30
nodes:
  - id: emergency
    when:
      any:
        - threat.max_eta_ticks <= 80
        - resource.sun >= 150 and board.empty_slots >= 1
    then:
      choose:
        - weight: 1.0
          action: plant
          args: {seed_tag: defensive, row: "$threat.row", col: 0}
  - id: economy
    when: resource.sun >= 100 and board.frontline_pressure < 0.4
    then:
      action: plant
      args: {seed_tag: economy, row: 2, col: 1}
  - id: idle
    when: true
    then: {action: wait, ticks: 30}
```

DSL 必须支持条件、优先级、动作候选、变量引用、冷却时间、失败分支和终止条件。禁止任意 Python、任意 shell、窗口坐标点击和未声明的副作用。

## LLM 的两个工作模式

### 在线决策模式

LLM 每个观察边界只返回一个候选动作和简短理由。`strategy-runner` 负责把上下文压缩成最近状态、资源变化、失败记录和当前目标。高频控制使用已编译规则，LLM 只处理异常、规则缺口和低频规划。

### 策略合成模式

LLM 根据轨迹、失败分类和目标生成或修改决策树。流程如下。

```text
轨迹与指标
  → failure mining
  → LLM 提交 tree patch
  → schema / type / safety check
  → fake worker 单元测试
  → Wine worker 短程回放
  → 分支对比与评分
  → seal 成策略版本
```

LLM 输出应优先是 JSON Patch 或 DSL 文件，不直接输出不可审计的长篇脚本。

## 控制后端接口

`pvz-control.v1` 作为 CLI、SDK、runner 和 OpenEnv 的唯一协议。最小接口包括：

- `session.create`, `session.close`, `session.show`
- `observe`
- `commit`
- `advance`
- `branch.create`, `checkout`
- `checkpoint.capture`
- `task.show`, `task.cancel`
- `record.start`, `record.stop`, `record.seal`

后端维护 session、worker、generation、分支、控制租约和持久请求日志。一个 session 同时只有一个写控制者。分支用于比较不同决策树，避免让 LLM 反复污染同一个游戏实例。

## Wine worker 设计

每个 worker 使用独立的 `WINEPREFIX`，并隔离以下资源。

- PvZ 进程和 AvZ DLL
- Xvfb 显示器
- ALSA null 音频设备
- 游戏存档与临时目录
- Linux 到 Wine 的受限 IPC

worker 启动时执行健康检查，确认 PvZ 已加载、Runtime bridge 已连接、观察版本匹配。worker 退出时清理进程、显示器、音频和 prefix 锁。控制层只看到逻辑 session 和 worker 身份，不依赖 Windows PID。

## 评测与数据

每次运行记录以下内容。

- 规范化 observation 和 action
- request_id、generation、tick 和执行结果
- 资源曲线、漏怪数、生命损失、完成时间
- 决策树版本、LLM 模型版本和提示模板哈希
- 截图或视频 ArtifactRef

评测至少包含成功率、平均漏怪数、资源利用率、动作数量、规则命中率、LLM 调用次数和未知结果数。所有候选策略先在 fake worker 测试，再进入 Wine 短程评测。

## 推荐实现顺序

1. 在 `pvz-control` 实现版本化 JSON 协议、SessionRegistry、控制租约和 fake worker。
2. 实现 Python SDK 与 `pvz` CLI，共享同一套请求和响应 schema。
3. 实现 `Observation`、有限动作集合和 trajectory recorder。
4. 接入现有 Linux + Wine + Xvfb + ALSA + AvZ 实验链路，形成 `pvz-worker-wine`。
5. 实现决策树 DSL、静态检查器、解释器和分支评测。
6. 实现 `strategy-runner` 的规则优先、LLM 兜底循环。
7. 实现 `strategy-synthesis` 的轨迹分析、树补丁、回放和策略封存。
8. 最后再增加视觉输入、长程训练、native restore 和跨主机控制。

## 关键边界

- LLM 不拥有游戏状态，控制后端拥有 session 和 generation。
- 决策树不直接执行任意代码，所有动作经过能力声明和校验。
- Wine 只负责兼容运行 PvZ，策略、训练和数据处理保持 Linux 原生。
- fake worker 用于协议和策略测试，Wine worker 用于真实游戏验证。
- 先保证可回放、可比较、可审计，再扩大动作覆盖和训练规模。
