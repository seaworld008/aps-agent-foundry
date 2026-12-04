"""Independent deterministic mathematical schedule validator."""

from __future__ import annotations

import math
from collections import defaultdict
from decimal import Decimal

from aps_agent_foundry.schemas import (
    CablePlan,
    CableScenario,
    CableSnapshot,
    CableTask,
    FactorySnapshot,
    KittingReport,
    SchedulePlan,
    ScheduleValidationResult,
    SchedulingConstraints,
)
from aps_agent_foundry.services.kitting import assess_cable_supply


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
    1. Solver status is OPTIMAL or FEASIBLE (preserves INFEASIBLE / UNKNOWN / MODEL_INVALID honestly)
    2. All schedulable orders are present with complete routing steps
    3. Material readiness (first step starts >= earliest_start_hour)
    4. Routing step precedence (step[i].start >= step[i-1].end)
    5. Frozen task immutability (`R-FREEZE-001`)
    6. Zero machine overlap
    7. Zero maintenance downtime encroachment
    """
    violations: list[str] = []

    if plan.solver_status == "INFEASIBLE":
        return ScheduleValidationResult(
            passed=False,
            violations=["求解状态为 INFEASIBLE：当前硬约束下不存在可行排产方案。"],
        )
    if plan.solver_status == "UNKNOWN":
        return ScheduleValidationResult(
            passed=False,
            violations=["求解状态为 UNKNOWN：限时内尚未确定解，不能视为已证明无解或可执行方案。"],
        )
    if plan.solver_status == "MODEL_INVALID":
        return ScheduleValidationResult(
            passed=False,
            violations=["求解状态为 MODEL_INVALID：求解模型参数非法或约束冲突。"],
        )

    expected_orders = (
        set(schedulable_order_ids)
        if schedulable_order_ids is not None
        else {r.order_id for r in kitting.results}
    )
    scheduled_orders = {s.order_id for s in plan.order_summaries}
    blocked = {r.order_id for r in kitting.results if r.supply_status == "BLOCKED"}
    blocked.update(expected_orders - {r.order_id for r in kitting.results})
    if blocked & (scheduled_orders | {t.order_id for t in plan.gantt_tasks}):
        violations.append("物料供应不足或缺少齐套记录的工单出现在排程中")
    if plan.snapshot_id != snapshot.snapshot_id or kitting.snapshot_id != snapshot.snapshot_id:
        violations.append("排程与物料齐套快照不一致")
    missing_orders = sorted(expected_orders - blocked - scheduled_orders)
    if missing_orders:
        violations.append(f"存在遗漏未排订单: {missing_orders}")

    tasks_by_order: dict[str, list] = {}
    tasks_by_machine: dict[str, list] = {}
    task_lookup: dict[tuple[str, int], object] = {}
    for task in plan.gantt_tasks:
        if task.duration_hours <= 0 or task.end_hour != task.start_hour + task.duration_hours:
            violations.append(
                f"任务时长不一致: {task.order_id} 工序 {task.step_seq} "
                f"({task.start_hour}->{task.end_hour}, dur={task.duration_hours})"
            )
        tasks_by_order.setdefault(task.order_id, []).append(task)
        tasks_by_machine.setdefault(task.machine_id, []).append(task)
        task_lookup[(task.order_id, task.step_seq)] = task

    if scheduled_orders - expected_orders:
        violations.append("订单汇总含未请求的工单")
    if (
        len(scheduled_orders) != len(plan.order_summaries)
        or set(tasks_by_order) != scheduled_orders
    ):
        violations.append("工序与订单汇总不一致")
    routing_by_step = {(r.product_code, r.step_seq): r for r in snapshot.routings}
    orders_by_id = {o.order_id: o for o in snapshot.orders}
    if len(task_lookup) != len(plan.gantt_tasks):
        violations.append("工序号重复")
    horizon = snapshot.horizon_hours + (12 if constraints.allow_overtime else 0)
    for task in plan.gantt_tasks:
        order = orders_by_id.get(task.order_id)
        route = None if order is None else routing_by_step.get((order.product_code, task.step_seq))
        if order is None or route is None:
            violations.append(f"{task.order_id} 引用了未知工单或工序")
        elif (
            route.machine_id != task.machine_id
            or route.process_name != task.process_name
            or task.duration_hours != max(1, math.ceil(order.qty / route.units_per_hour))
        ):
            violations.append(f"{task.order_id} 机台、工序名称或工时与工艺不符")
        if task.start_hour < 0 or task.end_hour > horizon:
            violations.append(f"{task.order_id} 工序超出排程窗口")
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
        if order_tasks and oid not in blocked and oid in expected_orders:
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

    # Audit consumptions against the original snapshot as well as the kitting report.
    available = {row.material_code: row for row in snapshot.inventory}
    used: dict[str, Decimal] = defaultdict(Decimal)
    launches = sorted(
        (min(t.start_hour for t in items), oid) for oid, items in tasks_by_order.items()
    )
    for start, oid in launches:
        order = orders_by_id.get(oid)
        if order is None:
            continue
        for item in snapshot.bom:
            if item.product_code != order.product_code:
                continue
            used[item.material_code] += order.qty * Decimal(str(item.qty_per_unit))
            inv = available.get(item.material_code)
            qty = Decimal(str(inv.on_hand)) if inv else Decimal(0)
            if inv and inv.arrival_hour <= start:
                qty += Decimal(str(inv.incoming_qty))
            if used[item.material_code] > qty:
                violations.append(f"{oid} 开工时 {item.material_code} 累计消耗超过实际到料")

    # Check R-FREEZE-001 frozen task immutability
    for lock in constraints.frozen_tasks:
        matched = task_lookup.get((lock.order_id, lock.step_seq))
        if matched is None:
            violations.append(
                f"违反重排冻结规则 R-FREEZE-001: 冻结任务 {lock.order_id} 工序 {lock.step_seq} 丢失"
            )
            continue
        if (
            matched.machine_id != lock.machine_id
            or matched.start_hour != lock.locked_start_hour
            or matched.end_hour != lock.locked_end_hour
        ):
            violations.append(
                f"违反重排冻结规则 R-FREEZE-001: {lock.order_id} 工序 {lock.step_seq} "
                f"应锁定于 {lock.machine_id}[{lock.locked_start_hour}-{lock.locked_end_hour}), "
                f"实际被移动为 {matched.machine_id}[{matched.start_hour}-{matched.end_hour})"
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


def validate_cable_plan(
    snapshot: CableSnapshot, scenario: CableScenario, plan: CablePlan
) -> ScheduleValidationResult:
    """Audit solved intervals against the input contract without consulting CP-SAT variables."""
    if plan.solver_status not in ("FEASIBLE", "OPTIMAL"):
        return ScheduleValidationResult(passed=False, violations=[plan.solver_status])
    issues: list[str] = []
    if plan.snapshot_id != snapshot.snapshot_id or plan.scenario != scenario:
        issues.append("方案与快照或情景不符")
    ready, blocked = assess_cable_supply(snapshot, scenario)
    if blocked != plan.blocked:
        issues.append("阻塞订单与物料核算不符")
    if not ready:
        issues.append("无可排订单")
    orders = {o.order_id: o for o in snapshot.orders}
    routes = {(r.product_code, r.step_seq, r.machine_id): r for r in snapshot.routings}
    steps: dict[str, set[int]] = defaultdict(set)
    for route in snapshot.routings:
        steps[route.product_code].add(route.step_seq)
    expected = {
        (oid, reel, step)
        for oid in ready
        for reel in range(1, orders[oid].quantity_m // orders[oid].reel_m + 1)
        for step in steps[orders[oid].product_code]
    }
    indexed = {(t.order_id, t.reel_no, t.step_seq): t for t in plan.tasks}
    if expected != set(indexed) or len(indexed) != len(plan.tasks):
        issues.append("工单、交付盘与工序明细存在漏排、重复或越界")
    by_machine: dict[str, list[CableTask]] = defaultdict(list)
    by_reel: dict[tuple[str, int], list[CableTask]] = defaultdict(list)
    finish: dict[str, int] = {}
    for task in plan.tasks:
        oid = task.order_id
        label = f"{oid} / 盘{task.reel_no} / 工序{task.step_seq}"
        order = orders.get(oid)
        if order is None or oid not in ready:
            issues.append(f"{label} 引用了未知或阻塞订单")
            continue
        route = routes.get((order.product_code, task.step_seq, task.machine_id))
        if (
            task.product_code != order.product_code
            or task.length_m != order.reel_m
            or route is None
        ):
            issues.append(f"{label} 产品、盘长或机台资格有误")
        elif (
            task.process_name != route.process_name
            or task.run_start_min != task.start_min + route.setup_min
            or task.end_min - task.run_start_min
            != math.ceil(Decimal(order.reel_m) / Decimal(str(route.speed_m_per_min)))
        ):
            issues.append(f"{label} 工序名称、准备或加工时间有误")
        if task.start_min < ready[oid]:
            issues.append(f"{label} 早于物料齐套时点")
        if not any(
            s.machine_id == task.machine_id
            and s.start_min <= task.start_min
            and task.end_min <= s.end_min
            for s in snapshot.shifts
        ):
            issues.append(f"{label} 不在允许的连续班次内")
        if any(
            s.machine_id == task.machine_id
            and task.start_min < s.end_min
            and task.end_min > s.start_min
            for s in scenario.downtime
        ):
            issues.append(f"{label} 占用检修窗口")
        by_machine[task.machine_id].append(task)
        by_reel[(oid, task.reel_no)].append(task)
        finish[oid] = max(finish.get(oid, 0), task.end_min)

    for machine, tasks in by_machine.items():
        tasks.sort(key=lambda t: t.start_min)
        if any(
            left.end_min > right.start_min for left, right in zip(tasks, tasks[1:], strict=False)
        ):
            issues.append(f"{machine} 准备或加工时间重叠")
    for reel_id, tasks in by_reel.items():
        tasks.sort(key=lambda t: t.step_seq)
        if any(
            left.end_min > right.start_min for left, right in zip(tasks, tasks[1:], strict=False)
        ):
            issues.append(f"{reel_id} 工序顺序有误")
    for lock in snapshot.frozen_tasks:
        task = indexed.get((lock.order_id, lock.reel_no, lock.step_seq))
        if task is None or (task.machine_id, task.start_min, task.end_min) != (
            lock.machine_id,
            lock.start_min,
            lock.end_min,
        ):
            issues.append(f"冻结工序移动：{lock.order_id} / {lock.reel_no} / {lock.step_seq}")
    # Check cumulative supply independently of priority allocation and its release times.
    # Materials are reserved for each complete order at the first reel's launch.
    launches = sorted(
        (min(t.start_min for t in tasks), reel_id[0]) for reel_id, tasks in by_reel.items()
    )
    checked_orders: set[str] = set()
    debits: dict[str, Decimal] = defaultdict(Decimal)
    inventory = {r.material_code: r for r in snapshot.inventory}
    for minute, oid in launches:
        if oid in checked_orders:
            continue
        checked_orders.add(oid)
        order = orders[oid]
        for item in snapshot.bom:
            if item.product_code != order.product_code:
                continue
            debits[item.material_code] += Decimal(str(item.qty_per_m)) * order.quantity_m
            row = inventory.get(item.material_code)
            available = Decimal(str(row.on_hand)) if row else Decimal(0)
            if row and row.arrival_min <= minute:
                available += Decimal(str(row.incoming_qty))
            if debits[item.material_code] > available:
                issues.append(f"{oid} 开盘时 {item.material_code} 累计领用超过可用量")
    summaries = {s.order_id: s for s in plan.orders}
    if set(summaries) != set(ready) or len(summaries) != len(plan.orders):
        issues.append("订单汇总与可排订单不符")
    for oid, last in finish.items():
        row = summaries.get(oid)
        due = orders[oid].due_min
        if row is None or (row.due_min, row.finish_min, row.delay_min) != (
            due,
            last,
            max(0, last - due),
        ):
            issues.append(f"{oid} 交期或延期汇总有误")
    return ScheduleValidationResult(passed=not issues, violations=issues)
