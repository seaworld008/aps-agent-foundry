"""Deterministic function tools and HITL approval-gated idempotent ERP write-back tool."""

from __future__ import annotations

import json
from typing import Literal

from agents import function_tool

from aps_agent_foundry.config import safe_json_kwargs
from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.schemas import PublishReceipt, SchedulingConstraints
from aps_agent_foundry.services.data_health import run_data_health_check
from aps_agent_foundry.services.kitting import run_kitting_analysis
from aps_agent_foundry.solver.ortools_aps import solve_schedule

_PUBLISHED_RECEIPTS: dict[str, PublishReceipt] = {}


def clear_publish_receipts() -> None:
    """Clear in-memory idempotent write-back receipt registry (primarily for tests)."""
    _PUBLISHED_RECEIPTS.clear()


def execute_kingdee_writeback_dry_run(
    order_id: str,
    planned_start_hour: int,
    planned_finish_hour: int,
    machine_summary: str,
    snapshot_id: str = "SNAP_20261204_0900",
    plan_version: str = "v1",
    idempotency_key: str = "",
) -> PublishReceipt:
    """
    Execute an idempotent dry-run ERP write-back after human approval.

    Re-submitting the same `idempotency_key` returns `deduplicated=True` and
    `status="SKIPPED_DUPLICATE"` so network retries never create duplicate ERP mutations.
    """
    effective_key = idempotency_key.strip() or f"{snapshot_id}:{plan_version}:{order_id}"
    if effective_key in _PUBLISHED_RECEIPTS:
        prior = _PUBLISHED_RECEIPTS[effective_key]
        return PublishReceipt(
            idempotency_key=effective_key,
            snapshot_id=prior.snapshot_id,
            plan_version=prior.plan_version,
            order_id=prior.order_id,
            deduplicated=True,
            status="SKIPPED_DUPLICATE",
            note=(
                f"检测到重复提交幂等键 {effective_key}，已自动去重跳过二次写入，"
                f"原回执状态={prior.status}。"
            ),
        )

    receipt = PublishReceipt(
        idempotency_key=effective_key,
        snapshot_id=snapshot_id,
        plan_version=plan_version,
        order_id=order_id,
        deduplicated=False,
        status="SUCCESS",
        note=(
            f"已通过人工审批锁与幂等键校验，模拟安全回写金蝶订单 {order_id} "
            f"[{planned_start_hour}h->{planned_finish_hour}h, {machine_summary}]。"
        ),
    )
    _PUBLISHED_RECEIPTS[effective_key] = receipt
    return receipt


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
    objective_profile_id: Literal["due_date_first", "makespan_first", "stability_first"] = (
        "due_date_first"
    ),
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
        objective_profile_id=objective_profile_id,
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
    snapshot_id: str = "SNAP_20261204_0900",
    plan_version: str = "v1",
    idempotency_key: str = "",
) -> str:
    """
    将已确认的生产订单计划开工/完工时间回写更新到金蝶 ERP（强人工审批锁 needs_approval=True）。
    绑定 snapshot_id、plan_version 与业务幂等键 idempotency_key，防止重复写单。
    """
    receipt = execute_kingdee_writeback_dry_run(
        order_id=order_id,
        planned_start_hour=planned_start_hour,
        planned_finish_hour=planned_finish_hour,
        machine_summary=machine_summary,
        snapshot_id=snapshot_id,
        plan_version=plan_version,
        idempotency_key=idempotency_key,
    )
    return json.dumps(receipt.model_dump(), **safe_json_kwargs())
