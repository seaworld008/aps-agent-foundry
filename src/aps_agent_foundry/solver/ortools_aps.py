"""Google OR-Tools CP-SAT multi-stage job-shop scheduling solver."""

from __future__ import annotations

import hashlib
import math
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import cast

from ortools.sat.python import cp_model

from aps_agent_foundry.schemas import (
    CableOrderResult,
    CablePlan,
    CableRouting,
    CableScenario,
    CableSnapshot,
    CableTask,
    FactorySnapshot,
    KittingReport,
    OrderScheduleSummary,
    ScheduledTask,
    SchedulePlan,
    ScheduleValidationResult,
    SchedulingConstraints,
    SolverStatus,
)
from aps_agent_foundry.services.kitting import assess_cable_supply
from aps_agent_foundry.solver.validator import validate_cable_plan, validate_schedule_plan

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
    kitting_by_order = {row.order_id: row for row in kitting.results}
    blocked_ids = sorted(
        oid
        for oid in allowed_ids
        if oid not in kitting_by_order or kitting_by_order[oid].supply_status == "BLOCKED"
    )
    allowed_ids.difference_update(blocked_ids)
    target_orders = [
        o
        for o in snapshot.orders
        if o.order_id in allowed_ids and o.product_code in routing_by_product
    ]

    if not target_orders:
        plan = SchedulePlan(
            snapshot_id=snapshot.snapshot_id,
            blocked_order_ids=blocked_ids,
            plan_version=plan_version,
            objective_profile_id=active_constraints.objective_profile_id,
            lifecycle_state="DRAFT",
            solver_status="INFEASIBLE" if blocked_ids else "OPTIMAL",
            message="全部目标订单被阻塞。" if blocked_ids else "当前没有可排产的有效订单。",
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

        tardiness = model.new_int_var(
            0, max(0, horizon - order.due_hour), f"tardiness_{order.order_id}"
        )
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
                blocked_order_ids=blocked_ids,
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
                blocked_order_ids=blocked_ids,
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
            blocked_order_ids=blocked_ids,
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
        blocked_order_ids=blocked_ids,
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


@dataclass
class _ReelOperation:
    start: cp_model.IntVar
    end: cp_model.IntVar
    choices: list[tuple[CableRouting, cp_model.IntVar]]


def _reel_operation(
    model: cp_model.CpModel,
    routes: list[CableRouting],
    length: int,
    horizon: int,
    shifts: dict[str, list[tuple[int, int]]],
    machines: dict[str, list[cp_model.IntervalVar]],
    label: str,
) -> _ReelOperation:
    """A reel occupies one qualified machine continuously through setup and processing."""
    start = model.new_int_var(0, horizon, f"{label}_start")
    end = model.new_int_var(0, horizon, f"{label}_end")
    choices = []
    for route in routes:
        duration = route.setup_min + math.ceil(
            Decimal(length) / Decimal(str(route.speed_m_per_min))
        )
        # One choice per qualified machine; every operation must fit inside one stated shift.
        launch_ranges = [
            (a, b - duration) for a, b in shifts.get(route.machine_id, []) if b - a >= duration
        ]
        if not launch_ranges:
            continue
        use = model.new_bool_var(f"{label}_{route.machine_id}")
        model.add_linear_expression_in_domain(
            start, cp_model.Domain.from_intervals(launch_ranges)
        ).only_enforce_if(use)
        interval = model.new_optional_interval_var(start, duration, end, use, label)
        machines[route.machine_id].append(interval)
        choices.append((route, use))
    model.add_exactly_one([use for _, use in choices])
    return _ReelOperation(start, end, choices)


def solve_cable_schedule(
    snapshot: CableSnapshot,
    scenario: CableScenario | None = None,
    time_limit_seconds: float = 5.0,
    *,
    max_operation_choices: int = 10_000,
) -> CablePlan:
    """Solve fixed-length, non-preemptive reels in integer minutes; blocked orders remain visible."""
    requested = scenario or CableScenario()
    ready, blocked = assess_cable_supply(snapshot, requested)
    binding = snapshot.model_dump_json() + requested.model_dump_json()
    plan = CablePlan(
        snapshot_id=snapshot.snapshot_id,
        plan_version=hashlib.sha256(binding.encode()).hexdigest()[:16],
        scenario=requested,
        solver_status="MODEL_INVALID",
        blocked=blocked,
        message="",
        validation=ScheduleValidationResult(passed=False),
    )
    signals = set(requested.urgent_order_ids) - {o.order_id for o in snapshot.orders}
    machines = {shift.machine_id for shift in snapshot.shifts}
    unknown_machines = {row.machine_id for row in requested.downtime} - machines
    if signals or unknown_machines:
        plan.message = f"未知工单或停机设备：{sorted(signals | unknown_machines)}"
        return plan
    frozen_blocked = {lock.order_id for lock in snapshot.frozen_tasks} - set(ready)
    if frozen_blocked:
        plan.message = f"冻结任务与可排工单冲突，请核实已领料或在制记录：{sorted(frozen_blocked)}"
        return plan
    if not ready:
        plan.solver_status = "INFEASIBLE"
        plan.message = "全部订单被阻塞，详见缺料与待补资料清单。"
        return plan

    model = cp_model.CpModel()
    horizon = max(s.end_min for s in snapshot.shifts)
    calendars = defaultdict(list)
    intervals = defaultdict(list)
    for shift in snapshot.shifts:
        calendars[shift.machine_id].append((shift.start_min, shift.end_min))
    # Normalize overlapping downtime windows so overlapping reports never consume capacity twice.
    downtime = defaultdict(list)
    for window in requested.downtime:
        downtime[window.machine_id].append((window.start_min, window.end_min))
    for machine, windows in downtime.items():
        merged: list[tuple[int, int]] = []
        for left, right in sorted(windows):
            if merged and merged[-1][1] >= left:
                left, prior_right = merged.pop()
                right = max(right, prior_right)
            merged.append((left, right))
        for left, right in merged:
            intervals[machine].append(model.new_fixed_size_interval_var(left, right - left, "检修"))

    routes = defaultdict(lambda: defaultdict(list))
    for route in snapshot.routings:
        routes[route.product_code][route.step_seq].append(route)
    # Budget model construction before expanding each reel into its eligible operations.
    choices_per_reel = {
        product: sum(map(len, stages.values())) for product, stages in routes.items()
    }
    estimated = sum(
        (o.quantity_m // o.reel_m) * choices_per_reel[o.product_code]
        for o in snapshot.orders
        if o.order_id in ready
    )
    if estimated > max_operation_choices:
        plan.solver_status = "UNKNOWN"
        plan.message = (
            f"预计展开 {estimated} 个盘工序机台选项，超过本地试点上限 "
            f"{max_operation_choices}。请核对米数、盘长与本轮范围。"
        )
        return plan
    operations: dict[tuple[str, int, int], _ReelOperation] = {}
    finishes: dict[str, cp_model.IntVar] = {}
    penalties = []
    by_id = {o.order_id: o for o in snapshot.orders}
    for order_id, release in ready.items():
        order = by_id[order_id]
        reel_ends = []
        for reel in range(1, 1 + order.quantity_m // order.reel_m):
            previous_end = release
            for seq, alternatives in sorted(routes[order.product_code].items()):
                op = _reel_operation(
                    model,
                    alternatives,
                    order.reel_m,
                    horizon,
                    calendars,
                    intervals,
                    f"{order_id}_{reel}_{seq}",
                )
                model.add(op.start >= previous_end)
                operations[order_id, reel, seq] = op
                previous_end = op.end
            reel_ends.append(previous_end)
        finish = model.new_int_var(0, horizon, f"{order_id}_finish")
        model.add_max_equality(finish, reel_ends)
        delay = model.new_int_var(0, max(0, horizon - order.due_min), f"{order_id}_delay")
        model.add_max_equality(delay, [0, finish - order.due_min])
        weight = 100 if order_id in requested.urgent_order_ids else min(order.priority, 10) * 10
        penalties.append(weight * delay)
        finishes[order_id] = finish

    for lock in snapshot.frozen_tasks:
        op = operations.get((lock.order_id, lock.reel_no, lock.step_seq))
        if op is None:
            plan.message = (
                f"冻结记录引用不可排工序：{lock.order_id} / {lock.reel_no} / {lock.step_seq}"
            )
            return plan
        model.add(op.start == lock.start_min)
        model.add(op.end == lock.end_min)
        model.add_bool_or([use for route, use in op.choices if route.machine_id == lock.machine_id])
    for ivs in intervals.values():
        model.add_no_overlap(ivs)
    makespan = model.new_int_var(0, horizon, "makespan")
    model.add_max_equality(makespan, list(finishes.values()))
    model.minimize(sum(penalties) + makespan)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_seconds
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    plan.solver_status = cast(SolverStatus, _CP_STATUS_MAP.get(status, "UNKNOWN"))
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        plan.message = {
            "INFEASIBLE": "没有满足当前班次、停机、工时及冻结条件的可行解。",
            "UNKNOWN": "限时内尚未得出结论，请保留上一版草案。",
        }.get(plan.solver_status, "输入模型超出求解器支持范围。")
        return plan

    for (order_id, reel, seq), op in operations.items():
        route = next(route for route, use in op.choices if solver.boolean_value(use))
        start = solver.value(op.start)
        order = by_id[order_id]
        plan.tasks.append(
            CableTask(
                order_id=order_id,
                reel_no=reel,
                product_code=order.product_code,
                length_m=order.reel_m,
                step_seq=seq,
                process_name=route.process_name,
                machine_id=route.machine_id,
                start_min=start,
                run_start_min=start + route.setup_min,
                end_min=solver.value(op.end),
            )
        )
    plan.tasks.sort(key=lambda t: (t.start_min, t.machine_id, t.order_id, t.reel_no))
    for order_id, finish in finishes.items():
        due = by_id[order_id].due_min
        actual = solver.value(finish)
        plan.orders.append(
            CableOrderResult(
                order_id=order_id, due_min=due, finish_min=actual, delay_min=max(0, actual - due)
            )
        )
    solution = "".join(t.model_dump_json() for t in plan.tasks)
    plan.plan_version = hashlib.sha256((binding + solution).encode()).hexdigest()[:16]
    plan.validation = validate_cable_plan(snapshot, requested, plan)
    plan.message = (
        f"已计算 {len(plan.orders)} 张工单，阻塞 {len({b.order_id for b in blocked})} 张。"
    )
    return plan
