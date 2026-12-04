"""Tests for Google OR-Tools CP-SAT scheduling solver and mathematical validator."""

from __future__ import annotations

from aps_agent_foundry.connectors.cable_files import load_cable_sample
from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.schemas import CableScenario, FrozenTaskLock, SchedulingConstraints
from aps_agent_foundry.services.data_health import run_data_health_check
from aps_agent_foundry.services.kitting import run_kitting_analysis
from aps_agent_foundry.solver.ortools_aps import solve_cable_schedule, solve_schedule
from aps_agent_foundry.solver.validator import validate_cable_plan, validate_schedule_plan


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
        snapshot,
        kitting,
        constraints,
        unknown_plan,
        schedulable_order_ids=health.schedulable_order_ids,
    )
    assert unknown_check.passed is False
    assert any("UNKNOWN" in msg for msg in unknown_check.violations)

    invalid_plan = plan.model_copy(update={"solver_status": "MODEL_INVALID"})
    invalid_check = validate_schedule_plan(
        snapshot,
        kitting,
        constraints,
        invalid_plan,
        schedulable_order_ids=health.schedulable_order_ids,
    )
    assert invalid_check.passed is False
    assert any("MODEL_INVALID" in msg for msg in invalid_check.violations)


def test_no_confirmed_material_cannot_be_unblocked_by_overtime() -> None:
    snapshot = SampleFactoryConnector().load_snapshot()
    snapshot.orders = [o for o in snapshot.orders if o.order_id == "MO20261202"]
    chip = next(item for item in snapshot.inventory if item.material_code == "M-CHIP")
    chip.on_hand = chip.incoming_qty = 0
    kitting = run_kitting_analysis(snapshot)
    constraints = SchedulingConstraints(allow_overtime=True)
    plan = solve_schedule(snapshot, kitting, constraints)
    assert not plan.gantt_tasks
    assert plan.blocked_order_ids == ["MO20261202"]
    assert kitting.results[0].supply_status == "BLOCKED"


def test_cable_auditor_checks_reel_identity_setup_and_summary() -> None:
    snapshot = load_cable_sample()
    scenario = CableScenario()
    plan = solve_cable_schedule(snapshot, scenario)
    assert plan.validation.passed
    for field, wrong_value in (
        ("machine_id", "WRONG-LINE"),
        ("reel_no", 999),
        ("run_start_min", plan.tasks[0].end_min),
    ):
        tampered = plan.model_copy(deep=True)
        setattr(tampered.tasks[0], field, wrong_value)
        assert not validate_cable_plan(snapshot, scenario, tampered).passed
    plan.orders[0].finish_min += 1
    assert not validate_cable_plan(snapshot, scenario, plan).passed


def test_legacy_auditor_detects_stale_kitting() -> None:
    snapshot = SampleFactoryConnector().load_snapshot()
    snapshot.orders = [o for o in snapshot.orders if o.order_id == "MO20261202"]
    kitting = run_kitting_analysis(snapshot)
    constraints = SchedulingConstraints()
    plan = solve_schedule(snapshot, kitting, constraints)
    assert plan.validation.passed
    chip = next(row for row in snapshot.inventory if row.material_code == "M-CHIP")
    chip.on_hand = chip.incoming_qty = 0
    assert not validate_schedule_plan(snapshot, kitting, constraints, plan).passed


def test_cable_budget_stops_reel_expansion_and_frozen_shortage_requires_review() -> None:
    snapshot = load_cable_sample()
    order = next(o for o in snapshot.orders if o.order_id == snapshot.frozen_tasks[0].order_id)
    order.quantity_m = 1_000_000
    order.reel_m = 1
    for item in snapshot.inventory:
        item.on_hand = 100_000_000
    plan = solve_cable_schedule(snapshot)
    assert plan.solver_status == "UNKNOWN" and "上限" in plan.message
    assert not plan.tasks and not plan.validation.passed
    for item in snapshot.inventory:
        item.on_hand = item.incoming_qty = 0
    plan = solve_cable_schedule(snapshot)
    assert plan.solver_status == "MODEL_INVALID" and "冻结" in plan.message
    assert order.order_id in {b.order_id for b in plan.blocked}
    assert not plan.tasks
