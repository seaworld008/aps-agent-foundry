"""
Standard MCP Server (`mcp.server.mcpserver.MCPServer`, v2 successor to FastMCP).

Exposes 4 read-only, idempotent tools for ERP/MES data auditing, material kitting,
OR-Tools scheduling, and multi-scenario comparison (with stability metrics) over
`stdio` or `streamable-http`.
"""

from __future__ import annotations

import argparse
import json
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from aps_agent_foundry.config import safe_json_kwargs
from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.schemas import SchedulingConstraints
from aps_agent_foundry.services.data_health import run_data_health_check
from aps_agent_foundry.services.kitting import run_kitting_analysis
from aps_agent_foundry.solver.ortools_aps import solve_schedule

mcp_server = MCPServer(
    name="aps-erp-mes-mcp",
    instructions=(
        "Industrial scheduling (APS) MCP server backed by Kingdee-normalized snapshots "
        "and deterministic Google OR-Tools CP-SAT optimization."
    ),
)

_READ_ONLY_ANNOTATIONS = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)


@mcp_server.tool(
    name="aps_get_data_health_report",
    description="审核当前工厂快照的主数据质量（拦截缺失工艺路线、未登记机台和未维护BOM的异常订单）。",
    annotations=_READ_ONLY_ANNOTATIONS,
)
def aps_get_data_health_report() -> str:
    """Audit factory snapshot master data before scheduling."""
    snapshot = SampleFactoryConnector().load_snapshot()
    report = run_data_health_check(snapshot)
    return json.dumps(report.model_dump(), **safe_json_kwargs())


@mcp_server.tool(
    name="aps_check_material_kitting",
    description="核算所有可排生产订单的原材料即时库存与采购在途齐套状态，返回每单最早可开工小时。",
    annotations=_READ_ONLY_ANNOTATIONS,
)
def aps_check_material_kitting(priority_order_ids: list[str] | None = None) -> str:
    """Calculate priority-aware material readiness across schedulable orders."""
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)
    kitting = run_kitting_analysis(
        snapshot,
        schedulable_order_ids=health.schedulable_order_ids,
        priority_order_ids=priority_order_ids,
    )
    return json.dumps(kitting.model_dump(), **safe_json_kwargs())


@mcp_server.tool(
    name="aps_solve_production_schedule",
    description="调用 Google OR-Tools CP-SAT 求解器生成 100% 零冲突多工序排产计划与独立数学验证结果。",
    annotations=_READ_ONLY_ANNOTATIONS,
)
def aps_solve_production_schedule(
    urgent_order_ids: list[str] | None = None,
    maintenance_machine: str = "",
    maint_start_hour: int = 0,
    maint_end_hour: int = 0,
    allow_overtime: bool = False,
    objective_profile_id: Literal["due_date_first", "makespan_first", "stability_first"] = (
        "due_date_first"
    ),
) -> str:
    """Run deterministic OR-Tools scheduling and verify the resulting schedule."""
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)
    kitting = run_kitting_analysis(
        snapshot,
        schedulable_order_ids=health.schedulable_order_ids,
        priority_order_ids=urgent_order_ids,
    )
    constraints = SchedulingConstraints(
        urgent_order_ids=urgent_order_ids or [],
        maintenance_machine=maintenance_machine,
        maint_start_hour=maint_start_hour,
        maint_end_hour=maint_end_hour,
        allow_overtime=allow_overtime,
        objective_profile_id=objective_profile_id,
    )
    plan = solve_schedule(
        snapshot,
        kitting,
        constraints=constraints,
        schedulable_order_ids=health.schedulable_order_ids,
    )
    return json.dumps(plan.model_dump(), **safe_json_kwargs())


@mcp_server.tool(
    name="aps_compare_two_scenarios",
    description="对比基线排产方案与（急单提权+设备停机+加班）新方案的交期延误、完工跨度及计划扰动订单指标。",
    annotations=_READ_ONLY_ANNOTATIONS,
)
def aps_compare_two_scenarios(
    urgent_order_ids: list[str] | None = None,
    maintenance_machine: str = "",
    maint_start_hour: int = 0,
    maint_end_hour: int = 0,
    allow_overtime_in_alt: bool = True,
    objective_profile_id_alt: Literal["due_date_first", "makespan_first", "stability_first"] = (
        "due_date_first"
    ),
) -> str:
    """Compare baseline schedule vs rush/maintenance/overtime alternative with stability delta."""
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)

    base_kitting = run_kitting_analysis(snapshot, schedulable_order_ids=health.schedulable_order_ids)
    baseline = solve_schedule(
        snapshot,
        base_kitting,
        constraints=SchedulingConstraints(),
        schedulable_order_ids=health.schedulable_order_ids,
        plan_version="v1_baseline",
    )

    alt_kitting = run_kitting_analysis(
        snapshot,
        schedulable_order_ids=health.schedulable_order_ids,
        priority_order_ids=urgent_order_ids,
    )
    alt_constraints = SchedulingConstraints(
        urgent_order_ids=urgent_order_ids or [],
        maintenance_machine=maintenance_machine,
        maint_start_hour=maint_start_hour,
        maint_end_hour=maint_end_hour,
        allow_overtime=allow_overtime_in_alt,
        objective_profile_id=objective_profile_id_alt,
    )
    alternative = solve_schedule(
        snapshot,
        alt_kitting,
        constraints=alt_constraints,
        schedulable_order_ids=health.schedulable_order_ids,
        plan_version="v2_alternative",
    )

    base_map = {
        s.order_id: (s.scheduled_start_hour, s.scheduled_finish_hour)
        for s in baseline.order_summaries
    }
    moved_orders = [
        s.order_id
        for s in alternative.order_summaries
        if base_map.get(s.order_id) != (s.scheduled_start_hour, s.scheduled_finish_hour)
    ]

    comparison = {
        "baseline": {
            "plan_version": baseline.plan_version,
            "solver_status": baseline.solver_status,
            "makespan_hours": baseline.makespan_hours,
            "total_delayed_orders": baseline.total_delayed_orders,
            "total_delay_hours": baseline.total_delay_hours,
            "validation_passed": baseline.validation.passed,
        },
        "alternative": {
            "plan_version": alternative.plan_version,
            "objective_profile_id": alternative.objective_profile_id,
            "solver_status": alternative.solver_status,
            "makespan_hours": alternative.makespan_hours,
            "total_delayed_orders": alternative.total_delayed_orders,
            "total_delay_hours": alternative.total_delay_hours,
            "validation_passed": alternative.validation.passed,
            "moved_order_count": len(moved_orders),
            "moved_orders": moved_orders,
            "order_summaries": [s.model_dump() for s in alternative.order_summaries],
        },
    }
    return json.dumps(comparison, **safe_json_kwargs())


def main() -> None:
    """CLI entrypoint for launching the APS MCP server."""
    parser = argparse.ArgumentParser(description="Run APS ERP/MES MCP server.")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http", "sse"],
        default="stdio",
        help="MCP transport protocol (default: stdio)",
    )
    args = parser.parse_args()
    transport: Literal["stdio", "sse", "streamable-http"] = args.transport
    mcp_server.run(transport=transport)


if __name__ == "__main__":
    main()
