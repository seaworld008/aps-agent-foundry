"""Run the planner's selected snapshot, or the full published cable experiment."""

import json
import os
import sys

from aps_agent_foundry.services.cable_run import (
    load_selected_snapshot,
    plan_summary,
    training_scenario,
)
from aps_agent_foundry.solver.ortools_aps import solve_cable_schedule


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    snapshot = load_selected_snapshot()
    cases = [("基线", None)]
    if not os.getenv("APS_CABLE_INPUT"):
        cases.append(("护套线检修与急单", training_scenario()))
    for label, scenario in cases:
        plan = solve_cable_schedule(snapshot, scenario)
        print(label, json.dumps(plan_summary(plan), ensure_ascii=False, indent=2))
        print(f"复核的盘工序数：{len(plan.tasks)}")
        if not plan.validation.passed or not plan.tasks:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
