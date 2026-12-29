# 架构决议与参考实现

[项目总览](README.md) · [十项验收清单](acceptance.md) · [控制端部署与兼容性](repos/pvz-api/README.md)

**适用范围**　自 [PvZ API](https://github.com/pvz-agent-lab/pvz-api) v0.2.0 起，跨仓设计和代码评审沿用以下职责边界。当前基线状态单独列入[验收清单](acceptance.md#当前基线状态)。外部项目提供设计参考，运行时无需安装这些项目。

**判断一项能力是否属于控制协议**　换一套阵、换一个目标、换一种评分后，游戏还会以相同的含义执行这个操作吗？铲除指定植物满足条件。决定何时值得铲南瓜属于调用者或阵型策略。

## 主范本与接口分层

SC2 的游戏进程直接提供协议端点。原版 PvZ 没有这个端点，因此 [PvZ API](repos/pvz-api/README.md) 的实现横跨会话控制器和游戏内的 AvZ fork。两者之间的传输属于实现细节。

**替换测试**　如果游戏将来原生实现同一协议，CLI 和 SDK 应能继续操作同一类局面。增加一种客户端也应无需修改 AvZ。评审时检查客户端是否依赖游戏内存偏移、Worker 私有文件或某一阵型的规则。启动工具可以依赖 Docker，游戏动作的含义应独立于部署方式。

采用 Blizzard SC2API 和 DeepMind PySC2 展示的分层。首先固定原生操作和回执，再让不同的客户端、环境和 Agent 组合这些操作。

| 参考实现 | 对应的 PvZ 职责 | 评审时看什么 |
| --- | --- | --- |
| [SC2 协议](https://github.com/Blizzard/s2client-proto/blob/master/s2clientprotocol/sc2api.proto#L80-L104) 分开定义观察、动作、步进、内存书签和录像，动作另有[逐项结果](https://github.com/Blizzard/s2client-proto/blob/master/s2clientprotocol/sc2api.proto#L344-L365) | AvZ 实际执行。控制协议描述调用者能请求什么、实际发生了什么 | 种植不推进时间。拒绝出牌、判负、过轮、执行未知分别处理。申请推进 500 次要报告实际次数 |
| [PySC2 RemoteController](https://github.com/google-deepmind/pysc2/blob/master/pysc2/lib/remote_controller.py#L220-L314) 选择合法状态，发出对应命令 | Go CLI 和 Python SDK 面向同一控制协议，Daemon 维护当前会话、租约和请求日志 | 不同入口操作同一局。丢失本地游标时查后端。更换语言不能改变动作和回执语义 |
| [SC2Env.step](https://github.com/google-deepmind/pysc2/blob/master/pysc2/env/sc2_env.py#L467-L509) 组合动作、时间步和下一次观察 | 训练适配器或调用者可以组合多条命令 | 把等待、特征投影、奖励和训练截断留在有此需求的上层。Agent 仍可直接走 CLI |
| [run_loop](https://github.com/google-deepmind/pysc2/blob/master/pysc2/env/run_loop.py#L17-L45) 调用智能体与环境，[scripted_agent](https://github.com/google-deepmind/pysc2/blob/master/pysc2/agents/scripted_agent.py) 实现具体决策 | 外部 Agent、可选的 [strategy-runner](repos/strategy-runner/README.md)、阵型策略 | 可以卸掉全部具体策略，继续观察、操作、回档和读取历史 |

PySC2 同仓有示例策略。这里按依赖方向判断边界，通用协议、客户端原语和离线 Reader 应当能在移除示例策略后独立工作。写租约、代次、未知结果核对、不可变父引用由本项目另行规定。SC2 的内存书签不能证明 PvZ 支持任意帧或跨进程恢复。

## 发现与控制权

1. **发现。** 常见的 [ROS 2 DDS 部署](https://design.ros2.org/articles/ros_on_dds.html) 支持分布式发现。[ros2cli 的 daemon](https://github.com/ros2/ros2cli/blob/rolling/ros2cli/ros2cli/daemon/__init__.py#L85-L101) 提供节点、话题和服务等图查询。[客户端](https://github.com/ros2/ros2cli/blob/rolling/ros2cli/ros2cli/node/strategy.py) 也能建立直接节点。已有节点间的数据通常无需流过这个 CLI 后台进程。
2. **写权限。** [ros2_control 的 Controller Manager](https://control.ros.org/rolling/doc/getting_started/getting_started.html) 匹配资源接口，报告占用冲突。[CARLA 同步模拟](https://carla.readthedocs.io/en/latest/adv_synchrony_timestep/) 明确建议多客户端只让一个推进时钟。PvZ 的会话仲裁更接近这里。允许多个读者，每局只有一位有效写持有者，游戏线程核对预期边界。
3. **操作种类。** [Gazebo 的 ROS 2 模拟接口](https://gazebosim.org/docs/latest/ros2_sim_interfaces/) 同时有普通步进服务和可反馈、可取消的步进任务。现有有界推进沿用同步请求。将来确实需要中途取消长重算时，再增加任务接口，并返回最后确认的位置。取消请求本身不证明已撤销游戏动作。

**当前选择。** 保留每局单一写入路径。服务退出时，让已接收的有界操作完成并停住。重连后核对实例、原请求、边界和检查点，再允许写入。若未来需要调度程序退出期间仍能发新动作，将仲裁与请求日志放入常驻的单局服务，另设可选的发现入口。先用断线测试证明没有第二个写入者，再改变部署。参见 [design #11](https://github.com/pvz-agent-lab/design/issues/11)。

## 历史、起点和任务

| 参考 | 可以直接采用的约束 | 在本项目中的适用范围 |
| --- | --- | --- |
| [rosbag2](https://github.com/ros2/rosbag2) 将记录、播放、存储和语言接口按包组织，[transport](https://github.com/ros2/rosbag2/blob/rolling/rosbag2_transport/package.xml) 隔离中间件 | 公共记录格式和离线读取可以单独验证，采集适配器才接触 Worker 和私有日志 | 读一条历史、重新执行动作、恢复现场是三种不同的能力。播放记录不能证明已恢复原游戏 |
| [FCEUX TAS Editor](https://fceux.com/web/help/taseditor/Toolbox.html) 用输入历史、分支树和状态缓存支持来回试招 | 区分历史位置、活动位置与可失效的恢复材料。用户可以手动探索 | 采用 [design #10](https://github.com/pvz-agent-lab/design/issues/10) 的不可变历史。修改过去时另开分支，保留旧后缀。释放检查点后仍能读原路线 |
| [Stable-Retro 的游戏接入](https://stable-retro.farama.org/integration/) 把开局存档、游戏变量定义、任务奖励与终止条件分开 | 相同开局可以换目标、换评测。控制层不需要知道哪个格子算核心 | 注意命名差异。PvZ 已有的 `scenario.json` 描述起点和卡组。评分、预算、种子可见性和回退权限由任务另行指定 |

## 包和仓库的边界

独立仓库 [trajectory-core](https://github.com/pvz-agent-lab/trajectory-core) 维护旧的 `lvz.*` 证据格式。[命名决议第 15–22、39 行](sources/workspace/NAMING-AND-DECISIONS.md#L15-L39) 对新系统规定了三个职责，先按独立包接入，拆仓取决于发布周期、依赖和权限。[pvz-api #1](https://github.com/pvz-agent-lab/pvz-api/issues/1) 跟踪新版公共读写。

- [recorder 与 Reader](repos/trajectory-recorder/README.md) 保存事实并支持只读核验。[pvz_api.trajectory](https://github.com/pvz-agent-lab/pvz-api/tree/main/pvz_api/trajectory)（保留 `pvz_control.trajectory` 兼容入口）已提供读写、校验和原生日志导出。
- [loader](repos/trajectory-loader/README.md) 负责把持久材料转成重放计划并核对目标。已有 Reader 不代表任意帧能转成可写会话。
- [dataset](repos/trajectory-dataset/README.md) 负责样本索引、切分和导出。教师探索的分支应当保留来源，不能自动归入最终选择。

先用[离线依赖检查](acceptance.md#离线依赖检查)保证 Reader 不依赖控制客户端或策略。独立安装需求可以先通过单独发布包解决。只有发布周期、依赖和权限确实需要分开时再拆仓。

## 同父对照由调用者组织

`tactics` 保留为[操作示例](repos/tactics/README.md)的索引。当前不设独立的 tactics 服务、策略注册表或评分层。跨阵型知识归 [pvz-knowledge](https://github.com/pvz-agent-lab/pvz-knowledge/issues/1)，事件证据归 [pvz-events](repos/pvz-events/README.md)，阵型打法归 [fe-liangyi](https://github.com/pvz-agent-lab/fe-liangyi)，持续运行由调用程序或可选的 [strategy-runner](repos/strategy-runner/README.md) 负责。

多个任务确实重复同一套步骤时，再提取通用对照函数。输入为明确父检查点、两套操作和停止条件，输出为分支引用、回执、实际终点与恢复结果。该函数不识别巨人、辣椒、阵损或赢家。当前各版同进程试算一旦过轮，就无法在原实例回到上一轮的父局面。要求主局保持原状的任务，应在可验证的独立副本中试算，或明确拒绝这种保证。

## 评审时如何执行

借鉴[端口与适配器](https://alistair.cockburn.us/hexagonal-architecture)的隔离方法，用替换调用者、移除依赖、故障注入和实局回归检验架构。对每项变更选择[相关用例](acceptance.md)，记录能否复现、影响范围和仍未覆盖的条件。目录命名或拆仓本身不能证明解耦。
