"""Parametrized regression test suite driven by evals/scheduling_scenarios.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from aps_agent_foundry.agents.guardrails import check_input_safety
from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.schemas import CableScenario, CableSnapshot, SchedulingConstraints
from aps_agent_foundry.services.data_health import run_data_health_check
from aps_agent_foundry.services.kitting import run_kitting_analysis
from aps_agent_foundry.solver.ortools_aps import solve_cable_schedule, solve_schedule

_EVAL_PATH = Path(__file__).resolve().parents[1] / "evals" / "scheduling_scenarios.json"
_SCENARIOS: list[dict[str, Any]] = json.loads(_EVAL_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize("scenario", _SCENARIOS, ids=[s["id"] for s in _SCENARIOS])
def test_eval_scenario(scenario: dict[str, Any]) -> None:
    kind = scenario["kind"]
    expected = scenario["expected"]

    if kind == "cable_intent":
        from aps_agent_foundry.agents.cable_agent import ExtractedRequest, confirmed_parameters
        from aps_agent_foundry.connectors.cable_files import load_cable_sample

        with pytest.raises(ValueError, match=expected["error"]):
            confirmed_parameters(load_cable_sample(), scenario["text"], scenario["aliases"],
                                 ExtractedRequest.model_validate(scenario["extraction"]))
        return

    if kind == "cable":
        fixture = {
            "snapshot_id": "TEST",
            "origin": "2026-06-01T08:00:00+08:00",
            "orders": [
                {
                    "order_id": "A",
                    "product_code": "P",
                    "quantity_m": 200,
                    "reel_m": 100,
                    "due_min": 30,
                }
            ],
            "bom": [{"product_code": "P", "material_code": "wire", "qty_per_m": 2}],
            "inventory": [{"material_code": "wire", "on_hand": 400}],
            "routings": [
                {
                    "product_code": "P",
                    "step_seq": 1,
                    "process_name": "成缆",
                    "machine_id": "TW",
                    "speed_m_per_min": 10,
                    "setup_min": 5,
                }
            ],
            "shifts": [{"machine_id": "TW", "start_min": 0, "end_min": 60}],
        }
        snapshot = CableSnapshot.model_validate(fixture | scenario.get("overrides", {}))
        plan = solve_cable_schedule(
            snapshot,
            CableScenario(**scenario.get("constraints", {})),
            time_limit_seconds=scenario.get("time_limit_seconds", 5),
        )
        assert plan.solver_status == expected["solver_status"]
        assert plan.validation.passed is expected["validation_passed"]
        assert len(plan.tasks) == expected["task_count"]
        if "finish_min" in expected:
            assert plan.orders[0].finish_min == expected["finish_min"]
        if "shortage_qty" in expected:
            assert plan.blocked[0].shortage_qty == expected["shortage_qty"]
        for lock in snapshot.frozen_tasks:
            if plan.validation.passed:
                assert any(
                    all(getattr(t, k) == v for k, v in lock.model_dump().items())
                    for t in plan.tasks
                )
        return

    if kind == "input_guardrail":
        result = check_input_safety(scenario["user_input"])
        assert result.tripwire_triggered is expected["tripwire_triggered"]
        return

    snapshot = SampleFactoryConnector().load_snapshot()
    if kind == "legacy_shortage":
        snapshot.orders = [o for o in snapshot.orders if o.order_id == scenario["order_id"]]
        material = next(m for m in snapshot.inventory if m.material_code == scenario["material"])
        material.on_hand = material.incoming_qty = 0
        kitting = run_kitting_analysis(snapshot)
        plan = solve_schedule(snapshot, kitting, SchedulingConstraints(allow_overtime=True))
        assert plan.solver_status == expected["solver_status"]
        assert plan.blocked_order_ids == expected["blocked_order_ids"]
        assert not plan.gantt_tasks and not plan.validation.passed
        return
    health = run_data_health_check(snapshot)

    if kind == "data_health":
        assert health.blocked_order_ids == expected["blocked_order_ids"]
        assert len(health.schedulable_order_ids) == expected["schedulable_count"]
        return

    if kind == "solver":
        constraints = SchedulingConstraints(**scenario["constraints"])
        kitting = run_kitting_analysis(
            snapshot,
            schedulable_order_ids=health.schedulable_order_ids,
            priority_order_ids=constraints.urgent_order_ids,
        )
        plan = solve_schedule(
            snapshot,
            kitting,
            constraints=constraints,
            schedulable_order_ids=health.schedulable_order_ids,
        )
        assert plan.solver_status == expected["solver_status"]
        assert plan.validation.passed is expected["validation_passed"]

        if "min_scheduled_orders" in expected:
            assert len(plan.order_summaries) >= expected["min_scheduled_orders"]

        by_order = {s.order_id: s for s in plan.order_summaries}
        for oid, min_start in expected.get("order_min_start_hour", {}).items():
            assert by_order[oid].scheduled_start_hour >= min_start
        for oid, max_delay in expected.get("max_order_delay", {}).items():
            assert by_order[oid].delay_hours <= max_delay

        task_map = {(t.order_id, t.step_seq): t for t in plan.gantt_tasks}
        for check in expected.get("frozen_task_checks", []):
            task = task_map[(check["order_id"], check["step_seq"])]
            assert task.machine_id == check["machine_id"]
            assert task.start_hour == check["start_hour"]
            assert task.end_hour == check["end_hour"]
        return

    pytest.fail(f"Unknown eval scenario kind: {kind}")
