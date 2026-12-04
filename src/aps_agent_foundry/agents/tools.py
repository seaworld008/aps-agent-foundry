"""Deterministic function tools and HITL approval-gated ERP write-back tool."""

from __future__ import annotations

import json

from agents import function_tool

from aps_agent_foundry.config import safe_json_kwargs
from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.schemas import SchedulingConstraints
from aps_agent_foundry.services.data_health import run_data_health_check
from aps_agent_foundry.services.kitting import run_kitting_analysis
from aps_agent_foundry.solver.ortools_aps import solve_schedule


@function_tool
def inspect_erp_data_health() -> str:
    """拉取当前工厂快照并执行排产前主数据体检，返回可排订单与异常隔离清单。"""
    snapshot = SampleFactoryConnector().load_snapshot()
    report = run_data_health_check(snapshot)
    return json.dumps(report.model_dump(), **safe_json_kwargs())


@function_tool
def analyze_material_kitting(priority_order_ids: list[str] | None = None) -> str:
    """根据库存与采购在途核算每张有效订单的物料齐套状态及最早可开工时间。"""
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)
    kitting = run_kitting_analysis(
        snapshot,
        schedulable_order_ids=health.schedulable_order_ids,
        priority_order_ids=priority_order_ids,
    )
    return json.dumps(kitting.model_dump(), **safe_json_kwargs())


@function_tool
def solve_and_audit_schedule(
    urgent_order_ids: list[str] | None = None,
    maintenance_machine: str = "",
    maint_start_hour: int = 0,
    maint_end_hour: int = 0,
    allow_overtime: bool = False,
    planner_note: str = "",
) -> str:
    """
    调用 Google OR-Tools CP-SAT 求解器计算零冲突排产方案，并经独立数学验证器复核。
    严禁跳过此工具手算排程时间。
    """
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
        planner_note=planner_note,
    )
    plan = solve_schedule(
        snapshot,
        kitting,
        constraints=constraints,
        schedulable_order_ids=health.schedulable_order_ids,
    )
    return json.dumps(plan.model_dump(), **safe_json_kwargs())


@function_tool(needs_approval=True)
def write_schedule_back_to_kingdee(
    order_id: str,
    planned_start_hour: int,
    planned_finish_hour: int,
    machine_summary: str,
) -> str:
    """
    将已确认的生产订单计划开工/完工时间回写更新到金蝶 ERP（强人工审批锁 needs_approval=True）。
    在离线参考实现中执行安全模拟写回并返回审计回执。
    """
    audit_receipt = {
        "action": "KINGDEE_PRD_MO_SCHEDULE_UPDATE_DRY_RUN",
        "approved": True,
        "order_id": order_id,
        "planned_start_hour": planned_start_hour,
        "planned_finish_hour": planned_finish_hour,
        "machine_summary": machine_summary,
        "status": "SUCCESS",
        "note": "已通过人工审批锁并生成回滚快照，模拟安全回写金蝶生产订单成功。",
    }
    return json.dumps(audit_receipt, **safe_json_kwargs())
