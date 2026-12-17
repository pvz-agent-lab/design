# Ubuntu 全无头真实 PvZ 与 OpenEnv 探索报告

日期：2026-10-08，香港时间。探索 issue：https://github.com/pvz-agent-lab/design/issues/8

**结论：已跑通真实 PvZ 的 Linux 无头短程控制闭环及 OpenEnv WebSocket 接入；两个独立实例可以同时推进。但当前数据不足以将其认定为适合大规模并行训练的 Runtime。**

所有远端实验文件位于 `$EXPERIMENT_ROOT`。本机游戏资源先检查后按需传输，Windows 路径没有被当作远端路径。没有等待主架构或其他 PR，也没有修改它们。

## 结果分层

| 层次 | 已验证事实 | 边界 |
|---|---|---|
| 游戏能运行 | 真实 32 位 PvZ 引擎在独立 Wine prefix / Xvfb 中启动、加载资源、渲染和进入参考泳池战斗 | 依赖虚拟 X 显示与容器专用虚拟音频输出；并非没有任何图形/音频 API 的纯服务器二进制 |
| 可自动控制 | 现有 suspended launcher、bootstrap、AvZ/recorder 注入与 named pipe 可用；Linux Python 可观察、执行原生铲子动作、精确推进及获取原生帧 | 只验收本次动作与短程场景，不代表所有动作、关卡或恢复能力都可用 |
| 可接 Linux RL 工具链 | 实际 OpenEnv 0.7.0 服务与 EnvClient 经 WebSocket 完成两次 reset、20 次 step 和 state 查询 | 奖励是短程 smoke 检查；没有执行模型优化或正式训练 |
| 可并行运行 | 两个实例各有 prefix、Xvfb、用户档、模块、分支、日志；一个推进时另一个保持不变，随后同时推进 500 tick | 两实例探针通过；吞吐未呈线性增加，尚无大规模吞吐/长稳/确定性验收 |

## 宿主与隔离

初始盘点：Ubuntu 22.04.5、x86_64、32 CPU，125 GiB RAM，约 93 GiB available，SSD 约 305 GiB available。已有其他工作负载，宿主 Xvfb 与 Docker 29.8.0 可用，PATH 中没有 Wine。盘点证据在 `logs/host-inventory.txt`。

容器 `pvz-headless-issue8` 的上限：2 CPU、4 GiB RAM（无额外 swap）、256 PID、128 MiB shm。没有分配 GPU、声卡、宿主显示、宿主 Docker socket 或 privileged 权限；只挂载本探索目录。依赖安装全部发生在容器内，OpenEnv/Python/uv 位于探索目录。没有运行宿主 apt、改变系统配置或终止他人进程。

最终启用 `--init` 回收 Wine 孤儿进程，解决初版 PID 1 为 sleep 时 zombie 累积的问题。所有实验结束后停止本容器，保留依赖镜像与证据，便于继续复现。

宿主已有 Docker，因此本次是隔离部署可行性证明，不是“无 Docker 权限也可部署”的证明。标准 Docker daemon 权限与可执行 32 位 Wine 是实际前提。

## 实际依赖与来源

- Ubuntu 22.04 容器，Wine **6.0.3**（Ubuntu `6.0.3~repack-1`），32 位 prefix，Xvfb 24-bit screen，Wine ALSA 驱动与 ALSA null PCM。
- `LIBGL_ALWAYS_SOFTWARE=1`；原生帧回执实际为 `used_3d=false`，800×600 BGR24，来自原游戏帧缓存。没有使用 GPU。
- 本机精简 payload 压缩 **31,758,831 bytes**；逐文件哈希在 `evidence/payload-sha256.txt`。
- 真实引擎：`game/local-engine/PlantsVsZombies.exe`，SHA256 `f9669af338964787a3785a7895791297d599295b8bb669b0db49443f736a1322`，由本机锁定原游戏包装提取，不是重写的游戏模拟器。
- 参考存档 jingdian12：SHA256 `5d5165dc46cf30c69358bb55e85d8b94d7b114ce251cf410019f7f1c3d2a7b25`。
- 复用本机现有 `recorder.dll`、`lvz-launcher.exe`、`lvz-bootstrap.dll`；未修改主 Runtime 实现。二进制哈希是本次运行材料的权威身份，不能只凭源码 HEAD 重建出同一二进制。
- 本机源码基准 HEAD：`3112b3897c1be7f17f0f22e97bb27aa225d49e73`；AvZ 子模块：`c42676c269b5b482a1eb9203a5b979e9d8a2a5c7`。源码工作区已有其他未提交文档/代理配置，本探索未改动。
- 实验桥编译器：本机 LLVM-MinGW `20260908` / i686 target，与已有工具链一致。源码 `scripts/pipe_bridge.cpp`，预编译程序 `scripts/pipe_bridge.exe`。
- OpenEnv **0.7.0**、Python **3.12.15**；Python 完整解析版本在 `deps/openenv-freeze.txt`，系统包版本在 `deps/dpkg-versions.txt`。本地依赖镜像 ID 在 `deps/container-image-id.txt`。

## 阻碍、证据和解决

1. 初版容器加 `--cap-drop=ALL --security-opt=no-new-privileges` 后 `sleep` 执行返回 `operation not permitted`。标准容器权限下可运行。未确认具体安全选项或宿主 Snap/AppArmor 的根因，不作推断；保留 `logs/container-first-failure.log` 与配置快照。
2. 只安装 wine32/wine64 而未安装 wine 元包时，`wine` 命令不在 PATH。补齐元包后可用。修正后的 `install-deps.sh` 包含它。
3. 无声卡环境中游戏能加载标题，也能返回结构化状态，但加载存档后 `0xc000000d @ 0x61c64b`。SFX allocation-none 模式仍失败。
4. 诊断运行在 `_invalid_parameter_noinfo` 入口设置一次性断点，写出原始栈后恢复原字节并继续原错误路径，不绕过异常。直接返回地址 `0x45ac5d` 对应 `Music::GetBassMusicHandle` 查找不存在的音乐条目。`runs/native-diag-01/crash-stack.txt` 保留证据。诊断插桩不属于成功基线。
5. 使用容器专用 ALSA null PCM，原音频模式成功进入战斗并持续推进。它补齐虚拟音频输出依赖，现有 SFX 静音模式不会虚拟化音乐。成功基线不注入诊断 DLL，也不需要手动关闭任何 GUI 对话框。
6. 静音审计要求 launcher receipt 位于 `sandbox/native-receipt.json`；探索脚本最初放错位置，修正后继续验证。错误运行保留，不能将其归为 Wine 不兼容。
7. 两个 Wine prefix 可以同时分配同一个 Windows PID（本次均为 236）。首次并行探针因“PID 必须不同”的错误断言退出；修正为 `(prefix/实例标识, Windows PID)`，后续通过。原失败在 `evidence/parallel-probe-first-error.json`。

核心配置 `scripts/asound-null.conf`：

```conf
pcm.!default {
    type null
    hint { show on description "PvZ experiment null output" }
}
```

仅为游戏进程设置 `ALSA_CONFIG_PATH=/work/scripts/asound-null.conf`，没有写宿主 `~/.asoundrc` 或 `/etc/asound.conf`。

## 性能与执行证据

| 实验 | 结果 |
|---|---|
| 无注入 raw-01 | 运行 20 s 后仍存活，标题页加载完成，虚拟显示中有 800×600 游戏窗口与截图 |
| 单实例 native-nullalsa-01 | 共 **912 tick**；其中推进测量 911 tick / **62.04 s** = **14.69 tick/s**；动作、GameClock、帧缓存及 close 均有回执 |
| 单实例启动 | prefix setup **10.91 s**；launch/inject/hello **1.08 s**；从 launch 到 ready **12.46 s** |
| OpenEnv seed 42 | cold reset **22.06 s**；10 step × 10 tick = 100 tick，step 总计 **5.81 s**；done=true、reward=1、state.step_count=10 |
| OpenEnv seed 43 | cold reset **23.41 s**；同样 100 tick，step 总计 **5.75 s**；done=true、reward=1 |
| 双实例冷启动 | 两个均 ready：**30.81 s**；一个推进 10 tick 时另一个完整观察保持不变 |
| 双实例同时推进 | 各 500 tick，公共墙钟 **58.71 s**，合计 **17.03 tick/s**；每实例约 **8.52 / 8.58 tick/s**；最终 tick=510/500 |
| 双实例 RSS | 两个游戏各约 **233 MiB**，Xvfb 各约 **65 MiB**；另有 Wine 服务/桥/控制器开销；RSS 不是去重后的物理内存 |
| cgroup | CPU `200000/100000`，推进期间 quota 饱和；memory peak 约 **3.60 GiB**，包含文件页缓存；Docker stats 工作集抽样约 **664 MiB**，两者口径不同 |

成功场景合计核对 **2,122 tick**，分属不同运行；没有单一持续数小时、完整关卡或多轮生存的验收。首步真实动作是拿起铲子并右键放回，再推进；没有假造游戏状态或用模拟后端替代引擎。

暂停时等待 1 s 后观察版本不变。每次测量均校验 requested/executed tick 与原生 GameClock 增量；未仅以进程存活判定推进成功。`capture_frame` 在 tick 912 返回缓存原生帧，回执 `forced_render=false`、`known_rng_unchanged=true`，随后的 stop_recording 成功。闭环证据分别在 `action.json`、`advances.json`、`frame.json`、`observations/`、客户端 decisions 和 native audit。

`evidence/native-tick-912.png` 是解码原生帧得到的截图。画面中的已完成 flags 来自导入存档，不能解释为本实验打完了这些 flags。

## OpenEnv 与分层

路径：Linux OpenEnv EnvClient → WebSocket `/ws` → `PvZEnvironment` → Linux 原 Client → Wine stdio 桥 → Wine named pipe → AvZ/recorder → 真实 PvZ。

服务使用实际 OpenEnv 0.7.0 `Environment`、`create_app`、`EnvClient`，仅监听容器内 `127.0.0.1:8765`，不发布宿主端口。`reset()` 冷启动独立实例并初始化存档；`step()` 执行动作和有界 tick 推进；`state` 返回 episode、step_count、tick 和运行标识。基础设施异常使当前 rollout 无效，未知结果不会自动以新 request ID 重试。成功证据在 `evidence/openenv-websocket-smoke.json`。

| 组件 | 本次原型责任 |
|---|---|
| Runtime | 游戏/运行库、Wine prefix、Xvfb、音频输出、AvZ 注入、结构化状态/动作/推进、原生事实日志 |
| Taskset | `taskset/tasks.jsonl`：任务 ID、版本、场景哈希、seed、horizon、奖励规则说明；不含游戏二进制 |
| Evaluation | adapter 的固定 smoke rubric：到达 horizon 且仍在战斗、推进已验证则终局 reward=1；不将基础设施错误当成策略失败 |
| Training | 外部模型与 optimizer 消费 observation/action/reward/done；本次未启动模型训练 |

taskset 版本 0.1.0，提供 100/1000 tick 两个 smoke 任务，实际 OpenEnv 验证的是 100 tick 任务。支持 `PVZ_TASKSET_DIR` 指向本地或未来 Hub snapshot，加载前检查场景内容哈希。若未来发布 dataset，应固定不可变 revision，并明确自定义加载命令；本格式不是 Harbor 任务目录，不能直接套用文章中的 `openenv harbor rollout`。

Hugging Face Hub 的 `rl-environment` 标签负责 taskset 发现与版本管理；框架负责执行。框架标签不能证明兼容性。候选 dataset card 与 loader 说明保存在 `taskset/README.md`；此次未发布 Hub 仓库、上传游戏资源或启动云任务。

## 复现

已有探索环境可直接复用。以下命令在 SSH 后执行：

```bash
cd $EXPERIMENT_ROOT
docker start pvz-headless-issue8

# NAME 必须是新目录名，不能复用已有录制输出。
docker exec -e PVZ_NULL_ALSA=1 pvz-headless-issue8 \
  python3 /work/scripts/probe_runtime.py native-repro-01 original \
  > logs/native-repro-01.log 2>&1

docker exec pvz-headless-issue8 bash /work/scripts/run-openenv.sh \
  > logs/openenv-repro.log 2>&1

docker exec -e PVZ_NULL_ALSA=1 pvz-headless-issue8 \
  python3 /work/scripts/parallel_probe.py > logs/parallel-repro.log 2>&1

# 无游戏运行时执行；保留运行目录和依赖镜像。
docker stop pvz-headless-issue8
```

`probe_runtime.py` 只接受新 NAME；`parallel_probe.py` 和 OpenEnv reset 自动产生独立名称。重复 OpenEnv/parallel smoke 会更新 evidence 中的汇总文件，正式留证时先复制旧汇总或使用独立探索目录。

空环境按 `scripts/setup-container.sh`、`install-deps.sh`、`install-openenv.sh` 准备，脚本拒绝覆盖已有容器。游戏/payload 与 Win32 桥须提前按本次材料哈希放入；`install-openenv.sh` 需要网络。现有本地依赖镜像与 freeze 是本次精确材料，重新 apt/pip 解析可能得到不同依赖，不应将新解析结果视为完全同一实验。

桥的本机编译命令：

```powershell
& "$env:LLVM_MINGW/bin/i686-w64-mingw32-clang++.exe" `
  -O2 -static scripts/pipe_bridge.cpp -o scripts/pipe_bridge.exe
```

## 限制与下一步

- 当前是短程 Linux 可行性实验，未完成完整关卡、多轮继续、长期压力、相同 seed 跨 Wine/Windows 重放一致性或跨机器确定性验收。
- 原 Runtime `strict_determinism`、`exact_step_live_validated`、`checkpoints` 仍为 false；没有因为本次成功而改写这些能力。`card_resubmit_mid_run` 也仍为 false。
- 双实例合计吞吐相对单实例只增加约 16%，且同受 2 CPU quota 限制；不能据此外推 32 CPU 或数百实例。需要分别剖析完整审计、绘图、IPC 和 I/O；本次没有将瓶颈归因到某一组件。
- 每次冷 reset 约 22–23 s，当前 prefix/依赖和日志保留也有磁盘开销。训练前应研究 prefix 模板、任务初始化池、轻量记录配置、严格实例配额及回收；本次未实现 checkpoint/fork 加速。
- 实验 stdio 桥服务于可信本地、小请求、顺序调用；不是生产级网络协议或多租户服务。生产 transport 仍需完整的取消/超时结果查询、流量与生命周期约束。实例身份必须包含 Wine prefix/后端实例 ID，不能仅用 Windows PID。
- adapter 暴露的 plant/shovel schema 尚未在本次实测；实测动作仅 noop 和 shovel_hold_cancel。真实游戏终局、动作拒绝与跨关卡 reset 的奖励/结束语义需单独验收，当前正式适用范围是有界非终局 smoke。
- WineHQ 较新版本索引已保存供替代研究，但未安装/运行新 Wine；成功证据均属于 Wine 6.0.3，不混入未经执行的版本结论。

## 参考

- Hugging Face，Welcome RL Environments to the hub：https://huggingface.co/blog/rl-environments
- OpenEnv 官方仓库与接口：https://github.com/meta-pytorch/OpenEnv （实际代码已以安装包 0.7.0 核对）
- FineEnvs：https://huggingface.co/FineEnvs
- FineEnvs Environments 101：https://github.com/adithya-s-k/FineEnvs/tree/main/00-environments-101
- FineEnvs 游戏转 RL 环境教程：https://huggingface.co/spaces/FineEnvs/geoguesser-article

研究日志与原始失败均保留在 issue 评论和远端目录；证据归档不包含游戏资源、Wine prefix 或全量大审计文件，后者留在远端。
