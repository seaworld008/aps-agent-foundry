"""Selected pilot snapshot and evidence summaries shared by interactive clients."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from aps_agent_foundry.config import load_project_env
from aps_agent_foundry.connectors.cable_files import (
    MAX_UPLOAD_BYTES,
    load_cable_input,
    load_cable_sample,
)
from aps_agent_foundry.schemas import CablePlan, CableScenario, CableSnapshot


def load_selected_snapshot() -> CableSnapshot:
    """Load the operator-selected local workbook/ZIP once at the session boundary."""
    load_project_env()
    name = os.getenv("APS_CABLE_INPUT", "").strip()
    if not name:
        return load_cable_sample()
    path = Path(name).expanduser()
    if path.stat().st_size > MAX_UPLOAD_BYTES:
        raise ValueError("输入文件超出单次导入大小限制")
    return load_cable_input(path.read_bytes(), path.name)


def training_scenario() -> CableScenario:
    """The published teaching experiment, expressed as inputs only."""
    return CableScenario.model_validate(
        {
            "urgent_order_ids": ["CBL-02"],
            "downtime": [{"machine_id": "SHEATH-1", "start_min": 90, "end_min": 180}],
        }
    )


def plan_summary(plan: CablePlan) -> dict[str, Any]:
    """Summarize observed solver output; keep unavailable measurements null."""
    executable = plan.validation.passed and plan.solver_status in {"OPTIMAL", "FEASIBLE"}
    return {
        "snapshot_id": plan.snapshot_id,
        "plan_version": plan.plan_version,
        "solver_status": plan.solver_status,
        "validation": plan.validation.model_dump(),
        "message": plan.message,
        "blocked": [row.model_dump() for row in plan.blocked],
        "scheduled_orders": len(plan.orders) if executable else None,
        "late_orders": sum(row.delay_min > 0 for row in plan.orders) if executable else None,
        "total_delay_min": sum(row.delay_min for row in plan.orders) if executable else None,
        "last_finish_min": max((row.finish_min for row in plan.orders), default=None)
        if executable
        else None,
        "orders": [row.model_dump() for row in plan.orders] if executable else [],
    }
