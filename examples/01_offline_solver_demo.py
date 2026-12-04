"""
01_offline_solver_demo.py — 零大模型 API Key 离线体验核心排产双引擎！

运行方式:
  uv run python examples/01_offline_solver_demo.py
"""

from __future__ import annotations

import sys

from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.schemas import FrozenTaskLock, SchedulingConstraints
from aps_agent_foundry.services.data_health import run_data_health_check
from aps_agent_foundry.services.kitting import run_kitting_analysis
from aps_agent_foundry.solver.ortools_aps import solve_schedule


def _configure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def _print_plan(title: str, plan) -> None:
    print(f"\n{'=' * 72}")
    print(f"📊 {title}")
    print(
        f"版本: {plan.plan_version} ({plan.lifecycle_state}) | 目标: {plan.objective_profile_id} | "
        f"状态: {plan.solver_status} | 总完工跨度: {plan.makespan_hours}h | "
        f"延期订单数: {plan.total_delayed_orders} | 数学独立复核: "
        f"{'PASSED ✅' if plan.validation.passed else 'FAILED ❌'}"
    )
    if not plan.validation.passed:
        for err in plan.validation.violations:
            print(f"  ⚠️ 校验告警: {err}")
    print("-" * 72)
    print(f"{'订单号':<12} {'客户':<16} {'物料齐套':<8} {'开工':<6} {'完工':<6} {'交期':<6} {'延误':<6}")
    for row in plan.order_summaries:
        tag = "🔥" if row.is_urgent else "  "
        print(
            f"{tag}{row.order_id:<10} {row.customer:<14} "
            f"{row.earliest_start_hour:>4}h    {row.scheduled_start_hour:>3}h  "
            f"{row.scheduled_finish_hour:>3}h  {row.due_hour:>3}h  {row.delay_hours:>3}h"
        )
    print("-" * 72)
    print("机台工序甘特明细:")
    for task in plan.gantt_tasks:
        print(
            f"  • [{task.machine_id:<9}] {task.order_id} 工序{task.step_seq}({task.process_name}) "
            f": 第 {task.start_hour:>2}h -> {task.end_hour:>2}h (耗时 {task.duration_hours}h)"
        )


def main() -> None:
    _configure_utf8_stdout()
    print("🏭 APS Agent Foundry — 零 API Key 离线排产全流程体验")

    # 1. 从脱敏工厂快照加载 ERP + MES 数据
    snapshot = SampleFactoryConnector().load_snapshot()
    print(f"\n[步骤 1] 加载快照 {snapshot.snapshot_id} ({snapshot.source_system})，共 {len(snapshot.orders)} 张订单。")

    # 2. 排产前主数据体检（自动揪出脏数据）
    health = run_data_health_check(snapshot)
    print(
        f"[步骤 2] 数据体检完成：可排订单 {len(health.schedulable_order_ids)} 张 "
        f"{health.schedulable_order_ids} | 隔离脏单 {health.blocked_order_ids}"
    )
    for issue in health.issues:
        print(f"  - [{issue.severity}] {issue.order_id} ({issue.code}): {issue.message}")

    # 3. 物料齐套核算
    kitting = run_kitting_analysis(snapshot, schedulable_order_ids=health.schedulable_order_ids)
    print("\n[步骤 3] 物料齐套分析：")
    for item in kitting.results:
        detail = "现货齐套" if item.is_kitted_now else "; ".join(item.shortage_details)
        print(f"  - {item.order_id} ({item.product_code}): 最早可开工第 {item.earliest_start_hour}h | {detail}")

    # 4. 基线排产方案
    baseline_plan = solve_schedule(
        snapshot,
        kitting,
        constraints=SchedulingConstraints(planner_note="早会默认基线排产"),
        schedulable_order_ids=health.schedulable_order_ids,
    )
    _print_plan("方案 A：常规基线排产（Google OR-Tools CP-SAT）", baseline_plan)

    # 5. 模拟突发场景：急单 MO20261202 提权 + M_CNC_1 第 4~8 小时检修 + 冻结已开工任务 R-FREEZE-001
    rush_kitting = run_kitting_analysis(
        snapshot,
        schedulable_order_ids=health.schedulable_order_ids,
        priority_order_ids=["MO20261202"],
    )
    rush_constraints = SchedulingConstraints(
        urgent_order_ids=["MO20261202"],
        maintenance_machine="M_CNC_1",
        maint_start_hour=4,
        maint_end_hour=8,
        allow_overtime=True,
        objective_profile_id="due_date_first",
        frozen_tasks=[
            FrozenTaskLock(
                order_id="MO20261204",
                step_seq=1,
                machine_id="M_CNC_1",
                locked_start_hour=0,
                locked_end_hour=2,
            )
        ],
        planner_note="MO20261202 急单保交期，M_CNC_1 第4~8小时检修，同时冻结已开工 MO20261204 工序1",
    )
    rush_plan = solve_schedule(
        snapshot,
        rush_kitting,
        constraints=rush_constraints,
        schedulable_order_ids=health.schedulable_order_ids,
        plan_version="v2_rush_frozen",
    )
    _print_plan("方案 B：急单提权 + M_CNC_1 [4h, 8h) 检修 + R-FREEZE-001 冻结锁重排", rush_plan)

    base_map = {
        s.order_id: (s.scheduled_start_hour, s.scheduled_finish_hour)
        for s in baseline_plan.order_summaries
    }
    moved = [
        s.order_id
        for s in rush_plan.order_summaries
        if base_map.get(s.order_id) != (s.scheduled_start_hour, s.scheduled_finish_hour)
    ]
    print(f"\n📌 计划扰动统计：相对方案 A，发生时间变动的订单数 = {len(moved)} {moved}")

    if not (baseline_plan.validation.passed and rush_plan.validation.passed):
        sys.exit(1)


if __name__ == "__main__":
    main()
