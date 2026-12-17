## 研究日志 5：AvZ 在线 SDK/CLI 可在 Wine 外，真实宿主控制实验通过

响应后续问题，审阅了 [design PR #7](https://github.com/pvz-agent-lab/design/pull/7)，head `95ee52ae346bc3b77eec289ef226df56eafb899e`。PR 是设计文档，尚未实现在线工具，传输和部署仍待定；它已经区分游戏内原生 C++ SDK 与进程外在线 SDK/CLI，方案与 Linux 原生部署兼容。

### Wine 内外边界

| Linux 原生、Wine 外 | Wine 中 |
| --- | --- |
| 在线 SDK/CLI/REPL、共享控制后端、OpenEnv、模型、训练/评估、任务集与 recorder/loader 编排 | 游戏 EXE、Windows DLL 运行库 |
| Linux worker 宿主适配器：prefix/Xvfb/音频/目录/进程/限额/清理 | 游戏进程内 AvZ Runtime、原生 C++ 脚本 SDK/DLL、hook、原生观察/动作、游戏线程推进与恢复原语 |
| Xvfb、ALSA null、可选交叉编译器、视频编码 | 游戏外 Win32 注入器/bootstrap/可选 named-pipe 小桥 |

原生 C++ 脚本可以考虑在 Linux 交叉编译为 Windows i686 DLL，最终仍在 Wine 游戏进程中执行。本次没有验证完整 AvZ 脚本 Linux 交叉构建、在线装卸载或恢复闭包。

### 新增独立实验

目录：`$EXPERIMENT_ROOT/transport-study`。

链路：**Ubuntu 宿主原生 Python SDK/CLI → 私有 Unix socket → 容器内 Linux 原生长驻 owner → 持久 Wine pipe_bridge.exe → named pipe → 游戏内已有 AvZ/recorder/controller → 真实 PvZ**。

Wine 边界不等于容器边界：此前容器内 Python/OpenEnv 已是 Linux ELF 程序；本次进一步验证 SDK/CLI 可在游戏容器外。整个共享后端移到宿主尚未实测。

实验 session：`boundary-host-1791443254`。结果全部通过：

- 宿主 SDK/CLI 与容器后端均为 `/usr/bin/python3`、`posix`、ELF 头 `7f454c46`。
- CLI 退出后等待 0.5 秒，SDK 获取相同 session 和完全相同观察；owner 与游戏保持存活。
- SDK 提交一个真实 `shovel_hold_cancel` 动作成功，`executed_ticks=0`、GameClock 不变、revision 增加，符合单动作 commit / 显式 advance 的设计方向。
- CLI 使用相同 request_id/请求体得到相同已缓存回执，后续观察版本无额外变化，未重复执行动作。
- 新 request_id 携带旧边界被 Runtime 以 `stale_observation` 拒绝，CLI 退出码 2。
- CLI 单独 advance 10 tick，原生 GameClock 也增加 10；SDK 获取同一新版本。
- 显式 close 正常，`recording_closed=true`、`faulted=false`；游戏、Wine helper、Xvfb 清理后容器已停止。

继续沿用 2 CPU/4 GiB/pids 256 的本探索容器，后端 UID/GID 1000；socket 0600、父目录 0700，无宿主公开端口，无 GPU、物理显示器或人工 GUI 操作。未更改系统配置或干扰其他工作。

### 迁移工作与限制

已有 Client 的协议/Transport 抽象可复用，但默认 `connect()` 固定构造调用 kernel32 的 `WindowsNamedPipeStream`；launcher、cold_workers、branch_workers 和窗口观测还有 Win32/Job Object/user32 假设。因此需要 transport 工厂 + Windows/Wine 宿主适配层，不能直接把原 worker 原封不动搬到 Linux。

探针复用已有 Runtime，不是 PR #7 的完整在线 SDK 产品。仅一个 session、串行请求通道与最多 64 条内存回执缓存；没有持久日志、租约、重启恢复或完整 checkout。重复请求结果只覆盖服务存活期间。本次新增 10 tick，不代表长期稳定性或吞吐提升；`strict_determinism`、`exact_step_live_validated`、`checkpoints` 等 false 能力标志保持原状。

建议 PR 补充 Linux/Wine 部署矩阵、worker 宿主资源归属及 session 身份隔离域。Windows PID 不能独立标识 worker，前次不同 prefix 实例曾出现相同 WinPID。语义协议传对象引用/版本/事实，不传可解引用的游戏指针或 Win32 HANDLE。

### 复现与证据

```bash
ssh "$EXPERIMENT_HOST"
cd $EXPERIMENT_ROOT
bash transport-study/run-study.sh
```

依赖本探索已建 image、原资源和 `scripts/probe_runtime.py`。复跑会覆盖 `transport-study/evidence` 和日志，应先归档；新 Runtime 使用新的运行目录。

完整说明：`transport-study/RESEARCH.md`；证据：`evidence/host-native-sdk-cli.json`、`service-ready.json`、`service-closed.json`、`container-config.json`、`container-after-close.txt`、`logs/backend-requests.jsonl`。PR 快照为 `pr7-reviewed.json/diff`。完整 native audit/trace 留在 `runs/boundary-host-1791443254`。独立证据包和 SHA256 随后附于本日志。
