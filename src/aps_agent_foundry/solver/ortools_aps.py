"""Google OR-Tools CP-SAT multi-stage job-shop scheduling solver."""

from __future__ import annotations

import math

from ortools.sat.python import cp_model

from aps_agent_foundry.schemas import (
    FactorySnapshot,
    KittingReport,
    OrderScheduleSummary,
    ScheduledTask,
    SchedulePlan,
    SchedulingConstraints,
)
from aps_agent_foundry.solver.validator import validate_schedule_plan

_CP_STATUS_MAP: dict[int, str] = {
    cp_model.OPTIMAL: "OPTIMAL",
    cp_model.FEASIBLE: "FEASIBLE",
    cp_model.INFEASIBLE: "INFEASIBLE",
    cp_model.UNKNOWN: "UNKNOWN",
    cp_model.MODEL_INVALID: "MODEL_INVALID",
}

_STATUS_DESCRIPTIONS: dict[str, str] = {
    "INFEASIBLE": (
        "当前硬约束无可行解（例如停机窗口过长或冻结任务与急单交期冲突），"
        "请缩短检修时长、开启加班窗口或经业务批准后解除冻结重试。"
    ),
    "UNKNOWN": (
        "求解器在限定时间内尚未完成判定（UNKNOWN），请勿误判为工厂无解，"
        "可尝试延长求解限时或适当缩小时间窗口。"
    ),
    "MODEL_INVALID": "排产求解模型构造存在非法参数或时间边界冲突（MODEL_INVALID）。",
}


def solve_schedule(
    snapshot: FactorySnapshot,
    kitting: KittingReport,
    constraints: SchedulingConstraints | None = None,
    schedulable_order_ids: list[str] | None = None,
    time_limit_seconds: float = 5.0,
    plan_version: str = "v1",
) -> SchedulePlan:
    """
    Solve deterministic conflict-free multi-stage factory schedules using OR-Tools CP-SAT.

    Enforces:
    1. Material readiness (`step[0].start >= earliest_start_hour`)
    2. Routing step precedence (`step[i].start >= step[i-1].end`)
    3. Frozen task locks (`R-FREEZE-001`: started/frozen tasks stay fixed)
    4. Machine maintenance downtime fixed blocks
    5. Zero machine overlap (`add_no_overlap`)
    """
    active_constraints = constraints or SchedulingConstraints()
    routing_by_product: dict[str, list] = {}
    for step in snapshot.routings:
        routing_by_product.setdefault(step.product_code, []).append(step)
    for steps in routing_by_product.values():
        steps.sort(key=lambda s: s.step_seq)

    allowed_ids = (
        set(schedulable_order_ids)
        if schedulable_order_ids is not None
        else {r.order_id for r in kitting.results}
    )
    target_orders = [
        o
        for o in snapshot.orders
        if o.order_id in allowed_ids and o.product_code in routing_by_product
    ]

    if not target_orders:
        plan = SchedulePlan(
            snapshot_id=snapshot.snapshot_id,
            plan_version=plan_version,
            objective_profile_id=active_constraints.objective_profile_id,
            lifecycle_state="DRAFT",
            solver_status="OPTIMAL",
            message="当前没有可排产的有效订单。",
        )
        plan.validation = validate_schedule_plan(
            snapshot, kitting, active_constraints, plan, schedulable_order_ids=[]
        )
        return plan

    horizon = snapshot.horizon_hours + (12 if active_constraints.allow_overtime else 0)
    model = cp_model.CpModel()

    machine_intervals: dict[str, list] = {}
    task_vars: dict[tuple[str, int], tuple[object, object, object, int]] = {}
    tardiness_terms = []
    urgent_set = set(active_constraints.urgent_order_ids)

    for order in target_orders:
        steps = routing_by_product[order.product_code]
        earliest_mat = kitting.get_earliest_start(order.order_id)
        prev_end = None

        for step in steps:
            duration = max(1, math.ceil(order.qty / step.units_per_hour))
            s_var = model.new_int_var(0, horizon, f"s_{order.order_id}_{step.step_seq}")
            e_var = model.new_int_var(0, horizon, f"e_{order.order_id}_{step.step_seq}")
            interval = model.new_interval_var(
                s_var, duration, e_var, f"iv_{order.order_id}_{step.step_seq}"
            )

            if step.step_seq == steps[0].step_seq and earliest_mat > 0:
                model.add(s_var >= earliest_mat)

            if prev_end is not None:
                model.add(s_var >= prev_end)
            prev_end = e_var

            machine_intervals.setdefault(step.machine_id, []).append(interval)
            task_vars[(order.order_id, step.step_seq)] = (step, s_var, e_var, duration)

        tardiness = model.new_int_var(0, horizon, f"tardiness_{order.order_id}")
        model.add_max_equality(tardiness, [0, prev_end - order.due_hour])
        is_urgent = order.order_id in urgent_set or order.priority >= 2
        weight = 100 if order.order_id in urgent_set else (30 if is_urgent else 10)
        tardiness_terms.append(tardiness * weight)

    # Enforce R-FREEZE-001 frozen task immutability constraints
    for lock in active_constraints.frozen_tasks:
        key = (lock.order_id, lock.step_seq)
        if key not in task_vars:
            invalid_plan = SchedulePlan(
                snapshot_id=snapshot.snapshot_id,
                plan_version=plan_version,
                objective_profile_id=active_constraints.objective_profile_id,
                lifecycle_state="DRAFT",
                solver_status="MODEL_INVALID",
                message=f"冻结锁 R-FREEZE-001 引用了不在可排范围内的任务: {key}",
            )
            invalid_plan.validation = validate_schedule_plan(
                snapshot,
                kitting,
                active_constraints,
                invalid_plan,
                schedulable_order_ids=[o.order_id for o in target_orders],
            )
            return invalid_plan
        step, s_var, e_var, duration = task_vars[key]
        if step.machine_id != lock.machine_id or (
            lock.locked_end_hour - lock.locked_start_hour != duration
        ):
            invalid_plan = SchedulePlan(
                snapshot_id=snapshot.snapshot_id,
                plan_version=plan_version,
                objective_profile_id=active_constraints.objective_profile_id,
                lifecycle_state="DRAFT",
                solver_status="MODEL_INVALID",
                message=(
                    f"冻结锁 {lock.order_id} 工序 {lock.step_seq} 与工艺机台或标准工时"
                    f"({step.machine_id}, {duration}h)不一致。"
                ),
            )
            invalid_plan.validation = validate_schedule_plan(
                snapshot,
                kitting,
                active_constraints,
                invalid_plan,
                schedulable_order_ids=[o.order_id for o in target_orders],
            )
            return invalid_plan
        model.add(s_var == lock.locked_start_hour)
        model.add(e_var == lock.locked_end_hour)

    maint_machine = active_constraints.maintenance_machine.strip()
    if maint_machine and active_constraints.maint_end_hour > active_constraints.maint_start_hour:
        m_start = active_constraints.maint_start_hour
        m_end = min(active_constraints.maint_end_hour, horizon)
        if m_end > m_start:
            maint_block = model.new_fixed_size_interval_var(
                m_start, m_end - m_start, f"maint_{maint_machine}"
            )
            machine_intervals.setdefault(maint_machine, []).append(maint_block)

    for intervals in machine_intervals.values():
        model.add_no_overlap(intervals)

    makespan = model.new_int_var(0, horizon, "makespan")
    all_ends = [entry[2] for entry in task_vars.values()]
    model.add_max_equality(makespan, all_ends)

    profile = active_constraints.objective_profile_id
    if profile == "makespan_first":
        model.minimize(makespan * 100 + sum(tardiness_terms))
    elif profile == "stability_first":
        start_sum = sum(entry[1] for entry in task_vars.values())
        model.minimize(sum(tardiness_terms) * 10 + makespan + start_sum)
    else:
        model.minimize(sum(tardiness_terms) + makespan)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_seconds
    raw_status = solver.solve(model)
    solver_label = _CP_STATUS_MAP.get(raw_status, "UNKNOWN")

    if raw_status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        non_solved_plan = SchedulePlan(
            snapshot_id=snapshot.snapshot_id,
            plan_version=plan_version,
            objective_profile_id=profile,
            lifecycle_state="DRAFT",
            solver_status=solver_label,  # type: ignore[arg-type]
            message=_STATUS_DESCRIPTIONS.get(solver_label, "求解未成功。"),
        )
        non_solved_plan.validation = validate_schedule_plan(
            snapshot,
            kitting,
            active_constraints,
            non_solved_plan,
            schedulable_order_ids=[o.order_id for o in target_orders],
        )
        return non_solved_plan

    gantt_tasks: list[ScheduledTask] = []
    order_summaries: list[OrderScheduleSummary] = []

    for order in target_orders:
        steps = routing_by_product[order.product_code]
        order_starts: list[int] = []
        order_ends: list[int] = []

        for step in steps:
            _, s_var, e_var, duration = task_vars[(order.order_id, step.step_seq)]
            s_val = int(solver.value(s_var))
            e_val = int(solver.value(e_var))
            order_starts.append(s_val)
            order_ends.append(e_val)
            gantt_tasks.append(
                ScheduledTask(
                    order_id=order.order_id,
                    step_seq=step.step_seq,
                    process_name=step.process_name,
                    machine_id=step.machine_id,
                    start_hour=s_val,
                    end_hour=e_val,
                    duration_hours=duration,
                )
            )

        finish_h = max(order_ends)
        delay_h = max(0, finish_h - order.due_hour)
        order_summaries.append(
            OrderScheduleSummary(
                order_id=order.order_id,
                customer=order.customer,
                product_code=order.product_code,
                due_hour=order.due_hour,
                earliest_start_hour=kitting.get_earliest_start(order.order_id),
                scheduled_start_hour=min(order_starts),
                scheduled_finish_hour=finish_h,
                delay_hours=delay_h,
                is_urgent=(order.order_id in urgent_set or order.priority >= 2),
            )
        )

    gantt_tasks.sort(key=lambda t: (t.start_hour, t.machine_id, t.order_id, t.step_seq))
    delayed_orders = sum(1 for s in order_summaries if s.delay_hours > 0)
    total_delay = sum(s.delay_hours for s in order_summaries)

    plan = SchedulePlan(
        snapshot_id=snapshot.snapshot_id,
        plan_version=plan_version,
        objective_profile_id=profile,
        lifecycle_state="DRAFT",
        solver_status=solver_label,  # type: ignore[arg-type]
        makespan_hours=int(solver.value(makespan)),
        total_delayed_orders=delayed_orders,
        total_delay_hours=total_delay,
        order_summaries=order_summaries,
        gantt_tasks=gantt_tasks,
        message=(
            f"OR-Tools 求解完成 ({solver_label}, 目标={profile})：共排产 {len(order_summaries)} 张订单，"
            f"总完工跨度 {int(solver.value(makespan))} 小时，延期订单 {delayed_orders} 张。"
        ),
    )
    plan.validation = validate_schedule_plan(
        snapshot,
        kitting,
        active_constraints,
        plan,
        schedulable_order_ids=[o.order_id for o in target_orders],
    )
    return plan
