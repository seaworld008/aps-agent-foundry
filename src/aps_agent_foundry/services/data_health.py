"""Pre-scheduling ERP/MES data health checker isolating dirty master data."""

from __future__ import annotations

from aps_agent_foundry.schemas import DataHealthIssue, DataHealthReport, FactorySnapshot


def run_data_health_check(snapshot: FactorySnapshot) -> DataHealthReport:
    """
    Audit a FactorySnapshot before running kitting or OR-Tools optimization.

    Orders missing routing steps are marked as ERROR and blocked so dirty ERP
    master data never crashes the constraint solver.
    """
    products_with_routing = {step.product_code for step in snapshot.routings}
    products_with_bom = {item.product_code for item in snapshot.bom}
    known_machines = set(snapshot.machines)

    issues: list[DataHealthIssue] = []
    schedulable_order_ids: list[str] = []
    blocked_order_ids: list[str] = []

    for order in snapshot.orders:
        order_blocked = False

        if order.product_code not in products_with_routing:
            order_blocked = True
            issues.append(
                DataHealthIssue(
                    order_id=order.order_id,
                    severity="ERROR",
                    code="MISSING_ROUTING",
                    message=(
                        f"物料 {order.product_code} ({order.product_name}) 缺少工序与机台产能定额，"
                        "已暂存隔离，请补充工艺路线后再排产。"
                    ),
                )
            )
        else:
            order_steps = [s for s in snapshot.routings if s.product_code == order.product_code]
            unknown_machines = {s.machine_id for s in order_steps} - known_machines
            if unknown_machines:
                order_blocked = True
                issues.append(
                    DataHealthIssue(
                        order_id=order.order_id,
                        severity="ERROR",
                        code="UNKNOWN_MACHINE",
                        message=f"工艺路线引用了未登记机台: {sorted(unknown_machines)}",
                    )
                )

        if order.product_code not in products_with_bom:
            issues.append(
                DataHealthIssue(
                    order_id=order.order_id,
                    severity="WARNING",
                    code="MISSING_BOM",
                    message=f"物料 {order.product_code} 未维护金蝶 BOM 清单，将跳过物料齐套扣减。",
                )
            )

        if order.due_hour == 0:
            issues.append(
                DataHealthIssue(
                    order_id=order.order_id,
                    severity="WARNING",
                    code="IMMEDIATE_DUE",
                    message=f"订单 {order.order_id} 交期小时数为 0，存在即刻逾期风险。",
                )
            )

        if order_blocked:
            blocked_order_ids.append(order.order_id)
        else:
            schedulable_order_ids.append(order.order_id)

    return DataHealthReport(
        snapshot_id=snapshot.snapshot_id,
        total_orders=len(snapshot.orders),
        schedulable_order_ids=schedulable_order_ids,
        blocked_order_ids=blocked_order_ids,
        issues=issues,
    )
