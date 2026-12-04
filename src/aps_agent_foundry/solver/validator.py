"""Independent deterministic mathematical schedule validator."""

from __future__ import annotations

from aps_agent_foundry.schemas import (
    FactorySnapshot,
    KittingReport,
    SchedulePlan,
    ScheduleValidationResult,
    SchedulingConstraints,
)


def validate_schedule_plan(
    snapshot: FactorySnapshot,
    kitting: KittingReport,
    constraints: SchedulingConstraints,
    plan: SchedulePlan,
    schedulable_order_ids: list[str] | None = None,
) -> ScheduleValidationResult:
    """
    Independently verify that a SchedulePlan obeys all industrial hard constraints.

    Checks:
    1. Solver status is OPTIMAL or FEASIBLE
    2. All schedulable orders are present with complete routing steps
    3. Material readiness (first step starts >= earliest_start_hour)
    4. Routing step precedence (step[i].start >= step[i-1].end)
    5. Zero machine overlap
    6. Zero maintenance downtime encroachment
    """
    violations: list[str] = []

    if plan.solver_status == "INFEASIBLE":
        return ScheduleValidationResult(
            passed=False,
            violations=["求解状态为 INFEASIBLE：当前约束下不存在可行排产方案。"],
        )

    expected_orders = (
        set(schedulable_order_ids)
        if schedulable_order_ids is not None
        else {r.order_id for r in kitting.results}
    )
    scheduled_orders = {s.order_id for s in plan.order_summaries}
    missing_orders = sorted(expected_orders - scheduled_orders)
    if missing_orders:
        violations.append(f"存在遗漏未排订单: {missing_orders}")

    tasks_by_order: dict[str, list] = {}
    tasks_by_machine: dict[str, list] = {}
    for task in plan.gantt_tasks:
        if task.duration_hours <= 0 or task.end_hour != task.start_hour + task.duration_hours:
            violations.append(
                f"任务时长不一致: {task.order_id} 工序 {task.step_seq} "
                f"({task.start_hour}->{task.end_hour}, dur={task.duration_hours})"
            )
        tasks_by_order.setdefault(task.order_id, []).append(task)
        tasks_by_machine.setdefault(task.machine_id, []).append(task)

    routing_counts: dict[str, int] = {}
    for step in snapshot.routings:
        routing_counts[step.product_code] = routing_counts.get(step.product_code, 0) + 1
    order_product_map = {o.order_id: o.product_code for o in snapshot.orders}

    # Check material readiness, step completeness, and step precedence per order
    for oid in sorted(scheduled_orders):
        order_tasks = sorted(tasks_by_order.get(oid, []), key=lambda t: t.step_seq)
        expected_steps = routing_counts.get(order_product_map.get(oid, ""), 0)
        if len(order_tasks) != expected_steps:
            violations.append(
                f"订单 {oid} 工序数不完整: 预期 {expected_steps} 道，实际 {len(order_tasks)} 道"
            )
        if order_tasks:
            earliest_mat = kitting.get_earliest_start(oid)
            if order_tasks[0].start_hour < earliest_mat:
                violations.append(
                    f"订单 {oid} 违反物料齐套约束: 开工 {order_tasks[0].start_hour}h "
                    f"< 最早齐套 {earliest_mat}h"
                )
            for idx in range(1, len(order_tasks)):
                prev_t = order_tasks[idx - 1]
                curr_t = order_tasks[idx]
                if curr_t.start_hour < prev_t.end_hour:
                    violations.append(
                        f"订单 {oid} 工序倒挂: 工序 {curr_t.step_seq} 开始 {curr_t.start_hour}h "
                        f"< 前序 {prev_t.step_seq} 结束 {prev_t.end_hour}h"
                    )

    # Check zero machine overlap
    for machine_id, tasks in tasks_by_machine.items():
        ordered = sorted(tasks, key=lambda t: (t.start_hour, t.end_hour))
        for idx in range(1, len(ordered)):
            prev_t = ordered[idx - 1]
            curr_t = ordered[idx]
            if curr_t.start_hour < prev_t.end_hour:
                violations.append(
                    f"机台 {machine_id} 撞车冲突: {prev_t.order_id}({prev_t.start_hour}-{prev_t.end_hour}) "
                    f"与 {curr_t.order_id}({curr_t.start_hour}-{curr_t.end_hour}) 重叠"
                )

    # Check maintenance window avoidance
    maint_machine = constraints.maintenance_machine.strip()
    if maint_machine and constraints.maint_end_hour > constraints.maint_start_hour:
        m_start = constraints.maint_start_hour
        m_end = constraints.maint_end_hour
        for task in tasks_by_machine.get(maint_machine, []):
            if not (task.end_hour <= m_start or task.start_hour >= m_end):
                violations.append(
                    f"机台 {maint_machine} 违反检修停机窗口 [{m_start}, {m_end}): "
                    f"任务 {task.order_id}({task.start_hour}-{task.end_hour}) 侵占停机区间"
                )

    return ScheduleValidationResult(passed=(len(violations) == 0), violations=violations)
