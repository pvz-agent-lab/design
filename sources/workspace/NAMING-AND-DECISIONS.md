# 当前命名与架构决议

更新日期：2026-12-14

本文把 design Issue 3、design PR #7 和 issue #8 Linux 实验中的未决项收敛为当前实现基线。它冻结公共职责和调用方式，保留 Runtime 内部实现与部署规模的自由度。

## 一、正式名称

| 名称 | 定位 | 当前决定 |
|---|---|---|
| AvZ Runtime | 游戏内执行层 | 保留 `avz` 仓库和 AvZ 品牌。负责 Runtime、原生 C++ SDK、Windows DLL、游戏内 bridge |
| `pvz-control` | 在线控制系统 | 采用这个名称作为新实现的主项目名，包含共享控制后端、公共协议、Python SDK、CLI 和 worker 接口 |
| `pvz-worker-wine` | Wine worker 适配器 | 作为 `pvz-control` 的首个 worker 包和部署镜像名称。暂时同仓维护，接口稳定后再考虑拆仓 |
| `pvz-openenv` | OpenEnv 适配器 | 作为 `pvz-control` 的适配包和服务入口，不能拥有第二套 session 状态 |
| `trajectory-recorder` | 事实记录与封存 | 公共记录 schema、producer、seal 和只读验证的职责名 |
| `trajectory-loader` | 轨迹加载 | 持久化材料解析、校验、重放计划和目标核对 |
| `trajectory-dataset` | 离线数据 | 索引、筛选、分组切分、样本转换和导出 |
| `strategy-runner` | 可选策略运行层 | 原 `agent-loop` 的新职责名。负责模型、LLM、外部程序和 REPL 的决策运行，不拥有游戏状态 |
| `strategy-synthesis` | 策略开发层 | 原 `synthesize` 的新职责名。负责候选程序开发、评估和交付 |
| `strategy-train` | 模型开发层 | 原 `train` 的新职责名。负责训练和模型产物 |

`agent-loop`、`pvz-session`、`rollout-utils`、`trajectory-core`、`native_sdk_cli.py` 和 `owner` 均标记为历史名或实验名。它们不能出现在新的公共 API 名称中。

## 二、仓库策略

第一阶段采用一个 `pvz-control` 单仓，目录职责如下。

```text
pvz-control/
  protocol/       版本化公共协议与 JSON schema
  backend/        SessionRegistry、Arbiter、Branch、Checkout、Task
  sdk/            Python SDK
  cli/            `pvz` 命令
  workers/wine/   pvz-worker-wine
  adapters/openenv/  pvz-openenv
  tests/
```

`trajectory-recorder`、`trajectory-loader` 和 `trajectory-dataset` 先作为独立职责包接入，不把旧 `trajectory-core` 改名后直接塞进在线控制后端。后续只有在发布周期、依赖和权限确实分开时才拆仓。

## 三、CLI 决定

只发布一个主命令 `pvz`。多个入口共用后端，不发布多个各自维护 session 的 CLI。

第一版命令分组固定为：

```text
pvz session create|list|show|close
pvz observe
pvz commit
pvz advance
pvz branch create|list|show
pvz checkout
pvz checkpoint capture|list|release
pvz script check|build|load|run|stop
pvz task show|wait|cancel
pvz record start|stop|seal
pvz dataset inspect|index|split|export
```

命令输出默认是单个版本化 JSON 结果，诊断写入 stderr。`pvz` 进程退出不关闭 session。长任务返回 `task_id`。OpenEnv 服务使用独立启动入口 `python -m pvz_openenv`，但通过 `pvz-sdk` 访问同一控制后端。

## 四、协议与传输

- 协议名固定为 `pvz-control.v1`。
- SDK 和 CLI 使用完全相同的请求与响应 schema。
- Linux 首选 Unix domain socket。采用实验已经验证的 4 字节小端长度前缀加 UTF-8 JSON 帧。
- 默认不开放公共 TCP 端口。跨主机控制暂不属于 v1。
- session、worker、prefix、branch、generation、request_id 和 task_id 都是语义对象引用。协议禁止传游戏地址、Win32 HANDLE 或可解引用指针。
- 同一 `request_id` 加同一规范化请求体必须返回同一回执。相同 ID 配不同请求体必须返回冲突错误。

## 五、后端和 worker 部署

v1 默认采用 Linux 宿主或 Linux control container 加独立 Wine worker container。control backend 通过受限 UDS 或容器内私有网络访问 worker。worker 负责 WINEPREFIX、Xvfb、ALSA、游戏进程、Win32 helper、目录和清理。

AvZ Runtime、Windows DLL、named pipe 和游戏对象始终位于 Wine 游戏进程一侧。Python SDK、CLI、OpenEnv、runner、训练和搜索始终位于 Linux 一侧。

同一个 control backend 可管理多个 worker。每个 worker 只拥有一个活动游戏实例，session 身份必须包含 worker 隔离域和 prefix 身份，不能依赖 Windows PID。

## 六、SDK、REPL 和控制权

- v1 SDK 固定为 Python SDK，提供同步 API。异步 API 在同一协议上追加，不建立第二套语义。
- REPL 使用外部 Python 解释器导入 SDK。v1 不提供托管 REPL 服务。
- 一个 session 同一时刻只有一个写控制租约。租约默认 30 秒，需要心跳续租，过期后禁止变更请求。连接断开不会自动证明动作未执行，调用方必须查询 request 状态。
- 原生脚本控制和外部逐步控制 v1 互斥。外部干预模式暂不进入公共 API。
- checkout、脚本换代和恢复会产生新的 generation。旧 generation 的变更请求统一返回 `stale_generation`。

## 七、任务、请求和未知结果

后端使用持久请求日志保存 request、实际开始/结束状态、结果或未知状态。v1 使用 SQLite 实现本地持久化，默认保留 7 天，已被 ArtifactRef 引用的记录不因窗口清理而删除其证据。

任务状态固定为：

```text
queued
running
succeeded
failed
cancel_requested
cancelled
unknown
```

超时、断线和取消只表示客户端请求状态发生变化，不表示游戏动作一定停止。进程重启后无法重新确认的变更进入 `unknown`，禁止自动重试。

## 八、明确不冻结的内容

以下内容仍然保留为能力声明，不能在 v1 中伪装成已实现。

- native restore 的具体 payload 和跨容器迁移
- 任意 C++ 脚本的在线热装载
- 完整关卡、多动作覆盖和长时间训练稳定性
- strict determinism、exact step 和 checkpoint capability 的 true 声明
- 跨主机 TCP、安全认证和多租户权限
- hosted REPL
- Windows 原生 worker

这些决定已经足够开始实现 `pvz-control` 的 fake worker、Unix socket server、Python SDK 和 `pvz` CLI。实现过程中若需要改变公共名称或协议，必须更新本文和版本号。
