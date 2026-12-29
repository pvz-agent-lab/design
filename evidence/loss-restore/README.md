# 判负后的同进程恢复

[实现优先级](../../priority.md) · [原始分支语义](../../sources/online-control/01_系统分层与模块边界.md) · [验收脚本](https://github.com/pvz-agent-lab/pvz-api/blob/f602c7c67ee98525964ecf4d620f7c4152de6776/tests/loss_restore.py) · [结果摘要](result.json)

**判负终止一条执行路线。保留的父快照仍可复用。** 同一 session 在任一时刻只有一个活动位置。串行探索使用同一 worker 切换分支，多个物理实例用于并行探索或需要单独隔离的任务。

## 复测

使用 EN 1.0.0.1051 独立副本和种子 27182818，测试期间没有更换 worker、冷启动或回退到重算。

1. 在 tick 4696 捕获父局面，执行原失败路线，在 tick 7267 收到明确的 UI 4 终局。原死亡分支仍可查询，继续出牌和推进均被拒绝。
2. 用终局的当前边界执行 checkout。代次从 1 变为 2，回到 tick 4696，原代次的变更被拒绝。另一路直到 tick 9796 的 52 个操作段均与从头重算的原始轨迹哈希一致，进入第 5 波。
3. 在同一会话继续调用 compare。A 在第 1992 次更新时判负，B 完成 5000 次更新。最后再次回到原父位置，代次为 6。独立重复两次均通过。

## 实现范围

[AvZ](https://github.com/pvz-agent-lab/AsmVsZombies/blob/c49e5211b9a2c2be15dba529ea2536bf0b0f1297/src/avz_branch.cpp) 仅从游戏线程刚观测到、尚未继续推进或替换棋盘的受控终局恢复。引擎重建棋盘与辅助状态，[控制后端](https://github.com/pvz-agent-lab/pvz-api/blob/f602c7c67ee98525964ecf4d620f7c4152de6776/pvz_control/backend.py) 核对代次和父状态投影后才公布新边界。未知执行结果仍然禁止写入。宿主已退出、未捕获快照以及任意脚本外部状态不在本次支持范围内。
