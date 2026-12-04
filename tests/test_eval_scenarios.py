"""Parametrized regression test suite driven by evals/scheduling_scenarios.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from aps_agent_foundry.agents.guardrails import check_input_safety
from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.schemas import SchedulingConstraints
from aps_agent_foundry.services.data_health import run_data_health_check
from aps_agent_foundry.services.kitting import run_kitting_analysis
from aps_agent_foundry.solver.ortools_aps import solve_schedule

_EVAL_PATH = Path(__file__).resolve().parents[1] / "evals" / "scheduling_scenarios.json"
_SCENARIOS: list[dict[str, Any]] = json.loads(_EVAL_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize("scenario", _SCENARIOS, ids=[s["id"] for s in _SCENARIOS])
def test_eval_scenario(scenario: dict[str, Any]) -> None:
    kind = scenario["kind"]
    expected = scenario["expected"]

    if kind == "input_guardrail":
        result = check_input_safety(scenario["user_input"])
        assert result.tripwire_triggered is expected["tripwire_triggered"]
        return

    snapshot = SampleFactoryConnector().load_snapshot()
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
