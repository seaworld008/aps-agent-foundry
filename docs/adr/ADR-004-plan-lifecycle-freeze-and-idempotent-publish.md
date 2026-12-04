# ADR-004: 方案生命周期、冻结任务不可变性、CP-SAT 状态诚实性与幂等发布保护

- **状态**: Accepted（已采纳）
- **日期**: 2026-12-04
- **决策者**: SeaWorld / APS Agent Foundry Architecture

## 背景（Context）
在制造企业真实排产落地过程中，单纯“把排产算出来”远远不够，还会遇到四类高频生产事故：
1. **重排扰动现场**：突发急单或停机重排时，把已经开工或未来 2 小时即将上机的备料工单突然换机台或推迟，引发车间混乱。
2. **目标权重被模型任意篡改**：如果允许大模型随口构造任意业务优先级权重，会导致同一车间每次重排原则飘忽不定。
3. **求解状态语义误导**：把超时未求完的 `UNKNOWN` 谎报成“工厂无解（`INFEASIBLE`）”，或者把只求出可行解的 `FEASIBLE` 宣传为“全局最优（`OPTIMAL`）”。
4. **重复提交或并发覆盖写回**：网络超时重试导致金蝶重复更新，或在多名计划员协作时用过期快照版本覆盖最新生产状态。

## 最终决策（Decision）
将上述四项企业级保障固化为 `aps-agent-foundry` 的强制工程契约：
1. **固定目标配置（Approved Objective Profiles）**：`SchedulingConstraints.objective_profile_id` 仅允许选择经过业务确认的枚举配置（`due_date_first`、`makespan_first`、`stability_first`），禁止大模型临时编造任意惩罚函数权重。
2. **冻结任务不可变性（`R-FREEZE-001`）**：通过 `FrozenTaskLock` 模型把已开工或冻结窗口内的工序硬锁定在指定机台与时间区间；`solver/ortools_aps.py` 强制加等式约束，`solver/validator.py` 独立复核任何冻结违规。
3. **诚实保留 5 态 CP-SAT 求解语义**：`SchedulePlan.solver_status` 严格区分 `OPTIMAL`、`FEASIBLE`、`INFEASIBLE`、`UNKNOWN` 和 `MODEL_INVALID`（对照 Google OR-Tools 官方 CP-SAT 文档），绝不把超时 `UNKNOWN` 混淆为无解。
4. **计划生命周期与幂等写回**：`SchedulePlan` 显式携带 `plan_version` 与 `lifecycle_state`（`DRAFT` / `APPROVED` / `PUBLISHED` / `STALE` / `PARTIAL_FAILURE`）；受控写回工具强制绑定 `snapshot_id`、`plan_version` 与业务 `idempotency_key`（见 `PublishReceipt`），重复提交自动幂等去重而不二次修改金蝶。

## 后果（Consequences）
- **正面影响**：使参考代码不仅能跑 Demo，还具备工厂级重排稳定性、审计可追溯性与安全发布闭环。
- **约束代价**：新增任何排程场景或连接器写回逻辑时，均须同步验证冻结锁、5 状态映射与幂等回执契约（已纳入 `evals/` 与 `tests/`）。
