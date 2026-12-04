"""Priority-aware material kitting and incoming PO availability calculator."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from aps_agent_foundry.schemas import (
    CableBlock,
    CableScenario,
    CableSnapshot,
    FactorySnapshot,
    KittingReport,
    OrderKittingResult,
)


def run_kitting_analysis(
    snapshot: FactorySnapshot,
    schedulable_order_ids: list[str] | None = None,
    priority_order_ids: list[str] | None = None,
) -> KittingReport:
    """
    Allocate warehouse stock and incoming PO quantities across orders.

    Returns per-order `earliest_start_hour` so the OR-Tools solver never schedules
    production before required materials arrive.
    """
    priority_set = priority_order_ids or []
    allowed_ids = set(schedulable_order_ids) if schedulable_order_ids is not None else None

    target_orders = [o for o in snapshot.orders if allowed_ids is None or o.order_id in allowed_ids]

    def order_sort_key(order) -> tuple[int, int, int, int]:
        if order.order_id in priority_set:
            return (0, priority_set.index(order.order_id), -order.priority, order.due_hour)
        return (1, 999, -order.priority, order.due_hour)

    sorted_orders = sorted(target_orders, key=order_sort_key)

    on_hand = {inv.material_code: Decimal(str(inv.on_hand)) for inv in snapshot.inventory}
    incoming = {inv.material_code: Decimal(str(inv.incoming_qty)) for inv in snapshot.inventory}
    arrival = {inv.material_code: inv.arrival_hour for inv in snapshot.inventory}

    bom_by_product: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    material_names = {}
    for item in snapshot.bom:
        bom_by_product[item.product_code][item.material_code] += Decimal(str(item.qty_per_unit))
        material_names[item.material_code] = item.material_name or item.material_code

    results: list[OrderKittingResult] = []
    for order in sorted_orders:
        bom_items = bom_by_product.get(order.product_code, {})
        earliest_start = 0
        shortage_details: list[str] = []

        blocked = False
        reserved: list[tuple[str, Decimal, Decimal]] = []
        for mat, rate in bom_items.items():
            required = rate * order.qty
            avail_now = on_hand.get(mat, Decimal(0))

            if avail_now >= required:
                reserved.append((mat, required, Decimal(0)))
                continue

            shortage = required - avail_now
            avail_incoming = incoming.get(mat, Decimal(0))

            if avail_incoming >= shortage:
                reserved.append((mat, avail_now, shortage))
                mat_ready = arrival.get(mat, 0)
                earliest_start = max(earliest_start, mat_ready)
                shortage_details.append(
                    f"物料 {mat} ({material_names[mat]}) 缺 {shortage:.0f}，"
                    f"将在第 {mat_ready} 小时采购到料后齐套"
                )
            else:
                blocked = True
                shortage_details.append(
                    f"物料 {mat} 扣除在途后仍缺 {shortage - avail_incoming:g}，在途采购仍不足，请采购紧急补单"
                )

        if not blocked:
            for mat, stock, supply in reserved:
                on_hand[mat] = on_hand.get(mat, 0) - stock
                incoming[mat] = incoming.get(mat, 0) - supply

        results.append(
            OrderKittingResult(
                order_id=order.order_id,
                product_code=order.product_code,
                is_kitted_now=(earliest_start == 0 and not shortage_details),
                earliest_start_hour=None if blocked else earliest_start,
                supply_status="BLOCKED"
                if blocked
                else ("INCOMING" if shortage_details else "ON_HAND"),
                shortage_details=shortage_details,
            )
        )

    return KittingReport(snapshot_id=snapshot.snapshot_id, results=results)


def assess_cable_supply(
    snapshot: CableSnapshot, scenario: CableScenario
) -> tuple[dict[str, int], list[CableBlock]]:
    """Reserve complete orders atomically. Frozen work has first claim on supply."""
    bom = defaultdict(dict)
    for line in snapshot.bom:
        bom[line.product_code][line.material_code] = Decimal(str(line.qty_per_m))
    products = {route.product_code for route in snapshot.routings}
    stock = {row.material_code: Decimal(str(row.on_hand)) for row in snapshot.inventory}
    incoming = {row.material_code: Decimal(str(row.incoming_qty)) for row in snapshot.inventory}
    arrivals = {row.material_code: row.arrival_min for row in snapshot.inventory}
    frozen = {lock.order_id for lock in snapshot.frozen_tasks}
    urgent = {oid: rank for rank, oid in enumerate(scenario.urgent_order_ids)}
    orders = sorted(
        snapshot.orders,
        key=lambda o: (
            o.order_id not in frozen,
            urgent.get(o.order_id, len(urgent)),
            -o.priority,
            o.due_min,
            o.order_id,
        ),
    )
    ready: dict[str, int] = {}
    blocked: list[CableBlock] = []
    for order in orders:
        reason = ""
        if order.quantity_m % order.reel_m:
            reason = "订货长度不能整分为约定盘长，请确认尾盘规则"
        elif order.product_code not in products:
            reason = "缺少工艺路线"
        elif order.product_code not in bom:
            reason = "缺少物料清单"
        if reason:
            blocked.append(CableBlock(order_id=order.order_id, reason=reason))
            continue
        needs = {m: rate * order.quantity_m for m, rate in bom[order.product_code].items()}
        missing = []
        for material, qty in needs.items():
            shortage = qty - stock.get(material, 0) - incoming.get(material, 0)
            if shortage > 0:
                missing.append(
                    CableBlock(
                        order_id=order.order_id,
                        reason="现货与确认到料合计不足",
                        material_code=material,
                        shortage_qty=float(shortage),
                    )
                )
        if missing:
            blocked.extend(missing)
            continue
        ready_at = 0
        for material, qty in needs.items():
            from_stock = min(qty, stock[material])
            stock[material] -= from_stock
            if from_stock < qty:
                incoming[material] -= qty - from_stock
                ready_at = max(ready_at, arrivals[material])
        ready[order.order_id] = ready_at
    return ready, blocked
