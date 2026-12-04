"""Priority-aware material kitting and incoming PO availability calculator."""

from __future__ import annotations

from aps_agent_foundry.schemas import FactorySnapshot, KittingReport, OrderKittingResult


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

    target_orders = [
        o for o in snapshot.orders if allowed_ids is None or o.order_id in allowed_ids
    ]

    def order_sort_key(order) -> tuple[int, int, int, int]:
        if order.order_id in priority_set:
            return (0, priority_set.index(order.order_id), -order.priority, order.due_hour)
        return (1, 999, -order.priority, order.due_hour)

    sorted_orders = sorted(target_orders, key=order_sort_key)

    on_hand = {inv.material_code: inv.on_hand for inv in snapshot.inventory}
    incoming = {inv.material_code: inv.incoming_qty for inv in snapshot.inventory}
    arrival = {inv.material_code: inv.arrival_hour for inv in snapshot.inventory}

    bom_by_product: dict[str, list] = {}
    for item in snapshot.bom:
        bom_by_product.setdefault(item.product_code, []).append(item)

    results: list[OrderKittingResult] = []
    for order in sorted_orders:
        bom_items = bom_by_product.get(order.product_code, [])
        earliest_start = 0
        shortage_details: list[str] = []

        for bom in bom_items:
            required = bom.qty_per_unit * order.qty
            mat = bom.material_code
            avail_now = on_hand.get(mat, 0.0)

            if avail_now >= required:
                on_hand[mat] = avail_now - required
                continue

            shortage = required - avail_now
            on_hand[mat] = 0.0
            avail_incoming = incoming.get(mat, 0.0)

            if avail_incoming >= shortage:
                incoming[mat] = avail_incoming - shortage
                mat_ready = arrival.get(mat, 0)
                earliest_start = max(earliest_start, mat_ready)
                shortage_details.append(
                    f"物料 {mat} ({bom.material_name or mat}) 缺 {shortage:.0f}，"
                    f"将在第 {mat_ready} 小时采购到料后齐套"
                )
            else:
                incoming[mat] = 0.0
                earliest_start = max(earliest_start, snapshot.horizon_hours)
                shortage_details.append(
                    f"物料 {mat} 严重短缺 {shortage:.0f}，在途采购仍不足，请采购紧急补单"
                )

        results.append(
            OrderKittingResult(
                order_id=order.order_id,
                product_code=order.product_code,
                is_kitted_now=(earliest_start == 0 and not shortage_details),
                earliest_start_hour=earliest_start,
                shortage_details=shortage_details,
            )
        )

    return KittingReport(snapshot_id=snapshot.snapshot_id, results=results)
