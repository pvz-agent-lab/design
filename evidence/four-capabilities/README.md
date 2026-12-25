# 通用动作、命中证据、段内恢复与安装

本页保留修复前的基线和反例。后续结果见[原因复核](follow-up.md)和[主线验收](../../acceptance.md#files-v5-主线实测)。请在下文指定的历史版本运行探针。

2026-12-24 · WSL2 / Linux amd64 · EN 1051 · 只使用 pvz-api 内置泳池布局与公开轨迹。范围为 design 92631bd、AvZ 94f82d9 及 #5、pvz-api 331bf0f 及 #9、pvz-events c5a8cd7 及 #1。实际跑的两套运行时为 v0.3.1（23cd865、files-v3）和未发布候选 819562d（files-v4，固定 AvZ 0f277f5）。未把主线源码或候选当作已发布版本。

## 哪些属于项目核心

按[架构决议](../../architecture-references.md)、[十项验收](../../acceptance.md)和[总览](../../README.md)判断。换阵型、目标或调用者后动作语义保持一致。游戏执行，Daemon 仲裁单局写入，CLI 和 SDK 共用协议，调用者决定策略。历史、推导和策略评价各自保留来源。无法核验时，观察保留未知，写入不能提前移动活动位置。

| 问题 | 本次判定 | 达到完整目标还需什么 |
|---|---|---|
| 指定普通植物铲除 | 两版未通过。属于 02、06 的通用动作 | 可指定目标，回执能核实实际移除对象。叠层不得误铲，拒绝不改变状态，同 tick 操作顺序离线可查 |
| 精确命中与伤害归属 | 两版没有所需原生事件。事件层符合 03 的证据边界 | 同一条攻击证据可核实攻击者、受击者、命中边界与实际伤害，并可追溯到原帧。当前仅具状态差分 |
| 任意段内帧在线恢复 | 两版均未提供。07 的有效检查点恢复、离线分支读取通过所测用例 | 按 FrameRef 解析可用材料，核验后才切换执行位置，换代并保留原父引用与后缀。材料不足或重放有偏差要明确失败 |
| 正式版默认镜像 | v0.3.1 本地发布资产首装、复装、无覆盖启动均通过。预览包默认启动失败 | 正式 0.4.0 尚未发布。需要 CLI 默认标签、安装器、实际载入的镜像和发布清单一致 |

## 实机核对

[probe.py](probe.py) 使用模式 13、24 旗、初始阳光 750、种子 42。两版结果一致。脚本断言当前已知边界，运行成功表示复现了这些结果。能力变化后应改为正向验收。

- AvZ 有 ShovelPlant 原语。在线桥只接受南瓜壳，CLI 和 SDK 只暴露 shovel-shell。向 2 行 1 列普通豌豆请求 commit.shovel 得到 unknown_method，使用铲壳接口得到 no_pumpkin。新种的豌豆也保留。给已有豌豆同 tick 种壳再铲壳，状态版本递增，豌豆仍有 300 HP。
- 从 tick 1 捕获，推进 500 次到 501。record.project 不改变游标。向 checkout 提交 frame_ref 返回 invalid_params，缺失或释放的句柄返回 checkpoint_missing。有效句柄恢复后旧代次写入被拒。显式再推进 234 次，tick 235 与原段第 234 帧的内部状态摘要一致，随后可种植。释放句柄关局再导出，原路线仍到 501，但子分支父边界是 tick 1，不能冒充从 235 建立分支。
- [design #10](https://github.com/pvz-agent-lab/design/issues/10) 和 [API #2](https://github.com/pvz-agent-lab/pvz-api/issues/2) 的离线示例从 5876 到 6376，第 234 帧为 6110。该例由合成轨迹测试核验，与上述实机时间分开。详见[恢复契约](../../repos/trajectory-loader/README.md)。
- 两版新导出的原生事件通道均为空。事件候选 4957178 在公开 hammer 样例中辨认出 5306 已举锤、5331 首见死亡状态、保壳净少 24 HP，另一支主动铲掉剩余 3460 HP 的壳。hammer_hit 和 damage_source 都为 not_collected。没有证据排除或确认锤击。[design #9](https://github.com/pvz-agent-lab/design/issues/9) 首版要求保留这一未知。模拟事件可读不能证明实机具备采集能力。

## 独立重开与同局恢复

预览版首次对照曾在 tick 437 分歧，另一次 500 帧对照中四局都未出现阳光，未见分歧。为覆盖首次掉落，将无动作窗口延长至 900 帧。[replay.py](replay.py) 在每版独立启动四局。同版各局首帧摘要相等。下表是本次首次观察到类型 4 掉落物的 tick，不能把数值当作固定期望。

| 版本 | A 连续 900 | B 连续 900 | C 分段 234 + 666 | D 捕获后连续 900 | D 回档后 234 + 666 |
|---|---|---|---|---|---|
| v0.3.1 | 450 | 486 | 471 | 490 | 900 帧与 D 原路线一致 |
| 819562d | 450 | 486 | 541 | 501 | 900 帧与 D 原路线一致 |

A 和 B 均没有捕获、恢复、分段或出手，两版均在第 449 次更新（tick 450）首次分歧，涉及掉落物、分配键和随机流游标。根因未定。D 的对照只证明所测窗口内同局恢复与分段重放吻合。不能承诺靠种子、布局与首帧摘要就可跨进程重建。恢复时必须核验前缀，出现首个差异应停止并报告。

## 安装范围

核对 [v0.3.1 发布资产](https://github.com/pvz-agent-lab/pvz-api/releases/tag/v0.3.1) 的安装器及 SHA256SUMS 的远端摘要，再对本地缓存逐件校验。独立 Docker Engine 起始镜像数为零，使用全新 HOME 和 PVZ_ASSETS，未设置 PVZ_IMAGE 或传入 --image。运行两次安装器，然后用默认安装目录的 pvz play 和泳池布局开局。实际容器镜像 ID 为 sha256:8349493b2f43a6953a3b6bd10ecfccee57a96cddbd620004fc741a30f93eb491，与安装器一致。该项验证本地资产路径，未测公网下载或外部场景。

预览安装器载入 pvz-worker-wine:preview-819562d-1223，CLI 默认 pvz-worker-wine:0.4.0-dev。干净引擎中缺少该默认标签，play 返回 worker_start_failed。显式指定预览镜像后可执行上述测试。该预览标签用于隔离，不能据此认定未来正式版本有相同故障。

## 复验

将 API 指向对应版本的干净源码目录，EVENTS 指向 4957178，HERE 指向本目录。设置 GAME_ZIP 为自备只读游戏包的绝对路径，PVZ_BIN 指向匹配的 Linux CLI。使用专用 Docker 环境，正式版取消 PVZ_IMAGE，预览版单独指定已核对的候选镜像。两个脚本通过 API 测试工具创建私有临时上下文，退出时关闭本次游戏。replay.py 打印对照读数，出现差异时结合字段和首次分歧位置判读。

```bash
cd "$API"
PYTHONPATH="$API/tests" python3 -B "$HERE/probe.py"
PYTHONPATH="$API/tests" python3 -B "$HERE/replay.py"
python3 -B -m unittest discover -s tests -p 'test_trajectory*.py'
PVZ_SAMPLE_DIR="$API/tests/fixtures/trajectory" PYTHONPATH="$API:$EVENTS" \
  python3 -B -m unittest discover -s "$EVENTS/tests"
```

两套 API 分别通过 20 项轨迹和 11 项事件测试，无跳过。测试总数仅表明覆盖了这些用例。
