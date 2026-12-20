# 同父对照 · Agent 操作示例

[架构决议](../../architecture-references.md#同父对照由调用者组织) · [控制端](../pvz-control/README.md) · [事件解释](../pvz-events/README.md) · [数据集](../trajectory-dataset/README.md)

`tactics` 是示例索引。Agent 可以直接用 Go CLI 尝试多条路线，无需安装战术模块、策略宿主或搜索器。要回答“这只巨人举锤后该不该铲南瓜”，先由任务或阵型给出保护对象、可接受的代价、可用信息和试算范围。

## 谁回答哪一部分

| 问题 | 依据 |
| --- | --- |
| 举锤、落锤、命中和死亡分别意味着什么 | [pvz-knowledge](https://github.com/pvz-agent-lab/pvz-knowledge) 的通用机制和例外 |
| 哪个实例发生了什么变化 | AvZ 返回状态与原生回执，Reader 定位帧，[pvz-events](../pvz-events/README.md) 标明直接证据、推断和缺口 |
| 这株植物是否属于核心，壳还剩多少血时值得铲 | [fe-liangyi](https://github.com/pvz-agent-lab/fe-liangyi) 的具体阵型目标与策略，或本次任务另行约定 |
| 试哪两种操作，最后怎么走 | Agent 或用户指定的策略决定。需要持续托管时可使用 [strategy-runner](../strategy-runner/README.md) |

## 唯一基线 base

基准可以是有明确版本和初始记忆的策略，也可以是固定动作清单或明确的空清单。干预只改变声明的操作。不要自动补种、救场或改变预测窗口。

1. **记录父局面。** 用 `pvz observe` 核对目标实例、格子和当前边界，再用 `pvz checkpoint capture --name parent` 保存。若任务要求主局不受影响，先在可验证的独立副本中操作。同一游戏内的试算可能过轮而无法返回。
2. **跑 A。** 用 `pvz checkout parent` 建立试验分支。按基准逐项提交，通过 `pvz advance N` 推进到预定窗口，记录实际更新量、分支和回执。不要用同路新出现的巨人替代目标。
3. **跑 B。** 确认可回档后再次 checkout，核对父状态摘要和新代次，重建相同策略记忆。只在指定边界增加 `pvz shovel-shell ROW COL`。动作被拒就记录拒绝。结果未知时先查询原 ID，停止下一次写入。
4. **核对结果。** 两条路线分别记录可证实的举锤、掉血、主动铲除、消失和终局。没有直接命中证据时保留未知。由任务判断孰优。只对该起点、基准、干预和窗口下结论。
5. **确认最终位置。** 需要回到父局面且仍可恢复时，再次 checkout 并核对。报告实际活动分支与是否返回。过轮时停止，不能假定试算已撤销。确认不再需要恢复材料后释放检查点或关闭专用会话。

## 接口与历史范围

v0.2.0 的 [Python SDK](https://github.com/pvz-agent-lab/pvz-control/blob/v0.2.0/pvz_control/client.py) 还提供可选的 `Client.compare` 和 `Client.run_policy`。它们会发出多条真实请求。[早期 CLI 实验](../../evidence/control-20261217/README.md)中的复合命令仅适用于当时版本。当前命令见 [Go CLI](https://github.com/pvz-agent-lab/pvz-control/blob/v0.2.0/cmd/pvz/main.go#L16-L31)。[策略实操](../../evidence/llm-20261217/README.md)保留原有实验材料。

## 教师与学生

分别保存 `observation_now`、`teacher_futures`（base 与干预及证据）、`selected_action`、`rationale`。学生特征仅从当前可见观察按白名单生成，最终动作作为标签。内部 RNG、未来轨迹、推演结论和解释不进入受限学生输入。同父派生样本同组切分。
