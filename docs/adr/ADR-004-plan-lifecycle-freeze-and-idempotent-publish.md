# ADR-004 · 冻结任务、求解状态与版本化发布

[决策索引](README.md) / ADR-004

**已采纳** · 2026-12-04 · SeaWorld / APS Agent Foundry Architecture

小时级模型使用下述目标配置和状态字段。分钟级线缆试点的交付盘、班次和草案版本见 [ADR-005](ADR-005-cable-reels-and-local-trials.md)。

## 背景与取舍

重排可能影响已开工任务。现场需要知道哪些条件可以改变、求解器得出了什么结论，以及某个版本是否已经下发。

## 决策

1. `objective_profile_id` 在 `due_date_first`、`makespan_first` 和 `stability_first` 中选择预设目标。
2. `FrozenTaskLock` 显式锁定指定工序的机台和起止时点，求解器施加约束，校验器另行核对（`R-FREEZE-001`）。
3. `SchedulePlan` 区分 `OPTIMAL`、`FEASIBLE`、`INFEASIBLE`、`UNKNOWN` 与 `MODEL_INVALID`。
4. 方案携带快照与版本，生命周期字段允许 `DRAFT`、`APPROVED`、`PUBLISHED`、`STALE` 和 `PARTIAL_FAILURE`。发布工具使用业务幂等键生成回执。

## 影响与实现边界

求解器当前产出草案。模拟发布在同一进程内对重复键返回 `SKIPPED_DUPLICATE`。生产实现需持久化状态变更、核对源单版本、按业务回执处理部分失败。冻结范围需由调用方从现场状态中确定。

[数据契约](../../src/aps_agent_foundry/schemas.py) · [冻结回归场景](../../evals/scheduling_scenarios.json) · [幂等回执实现](../../src/aps_agent_foundry/agents/tools.py)

## 用三个故障检查边界

| 情景 | 参考实现的证据 | 实际部署还要回答 |
| --- | --- | --- |
| 冻结锁给出的工时与工艺不符 | 求解入口返回 `MODEL_INVALID`，保留诊断 | 谁修正工艺定额或锁定记录，何时生成新快照 |
| 求解限时内尚无结论 | 验证器将 `UNKNOWN` 与 `INFEASIBLE` 分别报告 | 继续延长求解、缩小范围，还是转人工评估 |
| 同一发布请求再次到达 | 同进程内相同键返回 `SKIPPED_DUPLICATE` | 重启、跨节点或相同键携带不同内容时怎样检测与对账 |

将快照标识、计划版本和预期单据行一起带入验证记录，可将“计算基于哪次数据”和“批准了哪版计划”分别追溯。[评测指南](../04-ecosystem/evals-guardrails-observability.md)
