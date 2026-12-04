"""Tests for Google OR-Tools CP-SAT scheduling solver and mathematical validator."""

from __future__ import annotations

from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.schemas import FrozenTaskLock, SchedulingConstraints
from aps_agent_foundry.services.data_health import run_data_health_check
from aps_agent_foundry.services.kitting import run_kitting_analysis
from aps_agent_foundry.solver.ortools_aps import solve_schedule
from aps_agent_foundry.solver.validator import validate_schedule_plan


def test_baseline_schedule_is_optimal_and_valid() -> None:
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)
    kitting = run_kitting_analysis(snapshot, schedulable_order_ids=health.schedulable_order_ids)

    plan = solve_schedule(
        snapshot,
        kitting,
        constraints=SchedulingConstraints(),
        schedulable_order_ids=health.schedulable_order_ids,
    )
    assert plan.solver_status == "OPTIMAL"
    assert plan.validation.passed is True
    assert len(plan.order_summaries) == 4


def test_urgent_order_and_maintenance_window_constraints() -> None:
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)
    kitting = run_kitting_analysis(
        snapshot,
        schedulable_order_ids=health.schedulable_order_ids,
        priority_order_ids=["MO20261202"],
    )
    constraints = SchedulingConstraints(
        urgent_order_ids=["MO20261202"],
        maintenance_machine="M_CNC_1",
        maint_start_hour=4,
        maint_end_hour=8,
    )
    plan = solve_schedule(
        snapshot,
        kitting,
        constraints=constraints,
        schedulable_order_ids=health.schedulable_order_ids,
    )

    assert plan.solver_status == "OPTIMAL"
    assert plan.validation.passed is True

    # No M_CNC_1 task may overlap [4, 8)
    for task in plan.gantt_tasks:
        if task.machine_id == "M_CNC_1":
            assert task.end_hour <= 4 or task.start_hour >= 8


def test_infeasible_excessive_maintenance_is_reported_cleanly() -> None:
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)
    kitting = run_kitting_analysis(snapshot, schedulable_order_ids=health.schedulable_order_ids)

    plan = solve_schedule(
        snapshot,
        kitting,
        constraints=SchedulingConstraints(
            maintenance_machine="M_CNC_1",
            maint_start_hour=0,
            maint_end_hour=65,
        ),
        schedulable_order_ids=health.schedulable_order_ids,
    )

    assert plan.solver_status == "INFEASIBLE"
    assert plan.validation.passed is False


def test_validator_catches_injected_machine_overlap() -> None:
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)
    kitting = run_kitting_analysis(snapshot, schedulable_order_ids=health.schedulable_order_ids)
    constraints = SchedulingConstraints()

    plan = solve_schedule(
        snapshot,
        kitting,
        constraints=constraints,
        schedulable_order_ids=health.schedulable_order_ids,
    )
    assert plan.validation.passed is True

    # Corrupt two tasks on M_CNC_1 to force overlap and verify validator catches it
    cnc_tasks = [t for t in plan.gantt_tasks if t.machine_id == "M_CNC_1"]
    assert len(cnc_tasks) >= 2
    cnc_tasks[1].start_hour = cnc_tasks[0].start_hour
    cnc_tasks[1].end_hour = cnc_tasks[1].start_hour + cnc_tasks[1].duration_hours

    recheck = validate_schedule_plan(
        snapshot,
        kitting,
        constraints,
        plan,
        schedulable_order_ids=health.schedulable_order_ids,
    )
    assert recheck.passed is False
    assert any("撞车冲突" in msg for msg in recheck.violations)


def test_frozen_task_lock_and_validator_violation_detection() -> None:
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)
    kitting = run_kitting_analysis(snapshot, schedulable_order_ids=health.schedulable_order_ids)
    lock = FrozenTaskLock(
        order_id="MO20261204",
        step_seq=1,
        machine_id="M_CNC_1",
        locked_start_hour=0,
        locked_end_hour=2,
    )
    constraints = SchedulingConstraints(
        urgent_order_ids=["MO20261202"],
        frozen_tasks=[lock],
        objective_profile_id="stability_first",
    )

    plan = solve_schedule(
        snapshot,
        kitting,
        constraints=constraints,
        schedulable_order_ids=health.schedulable_order_ids,
    )
    assert plan.solver_status == "OPTIMAL"
    assert plan.validation.passed is True

    frozen_task = next(
        t for t in plan.gantt_tasks if t.order_id == "MO20261204" and t.step_seq == 1
    )
    assert (frozen_task.start_hour, frozen_task.end_hour) == (0, 2)

    # Simulate tampering with the frozen task and ensure independent validator catches R-FREEZE-001
    frozen_task.start_hour = 2
    frozen_task.end_hour = 4
    recheck = validate_schedule_plan(
        snapshot,
        kitting,
        constraints,
        plan,
        schedulable_order_ids=health.schedulable_order_ids,
    )
    assert recheck.passed is False
    assert any("R-FREEZE-001" in msg for msg in recheck.violations)


def test_validator_distinguishes_unknown_and_model_invalid_statuses() -> None:
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)
    kitting = run_kitting_analysis(snapshot, schedulable_order_ids=health.schedulable_order_ids)
    constraints = SchedulingConstraints()
    plan = solve_schedule(
        snapshot,
        kitting,
        constraints=constraints,
        schedulable_order_ids=health.schedulable_order_ids,
    )

    unknown_plan = plan.model_copy(update={"solver_status": "UNKNOWN"})
    unknown_check = validate_schedule_plan(
        snapshot, kitting, constraints, unknown_plan, schedulable_order_ids=health.schedulable_order_ids
    )
    assert unknown_check.passed is False
    assert any("UNKNOWN" in msg for msg in unknown_check.violations)

    invalid_plan = plan.model_copy(update={"solver_status": "MODEL_INVALID"})
    invalid_check = validate_schedule_plan(
        snapshot, kitting, constraints, invalid_plan, schedulable_order_ids=health.schedulable_order_ids
    )
    assert invalid_check.passed is False
    assert any("MODEL_INVALID" in msg for msg in invalid_check.violations)
