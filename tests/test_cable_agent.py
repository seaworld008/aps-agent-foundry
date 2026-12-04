"""The model can propose a scenario; only locally recognized IDs enter the solver."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from aps_agent_foundry.agents import cable_agent
from aps_agent_foundry.agents.cable_agent import ClockWindow, ExtractedRequest
from aps_agent_foundry.connectors.cable_files import load_cable_sample


@pytest.mark.asyncio
async def test_model_proposal_is_masked_and_clock_values_use_the_snapshot_origin(
    monkeypatch,
) -> None:
    sample = load_cable_sample()
    response = ExtractedRequest(
        urgent=["ORDER_002"],
        windows=[
            ClockWindow(machine="MACHINE_002", day="当日", start_clock="09:30", end_clock="11:00"),
        ],
        clarification="",
    )
    run = AsyncMock(return_value=SimpleNamespace(final_output=response))
    monkeypatch.setattr(cable_agent.Runner, "run", run)
    monkeypatch.setattr(cable_agent, "has_llm_credentials", lambda: True)
    scenario = await cable_agent.translate_request(
        sample, "优先 CBL-02，SHEATH-1 09:30 到 11:00 检修"
    )
    assert scenario.urgent_order_ids == ["CBL-02"]
    assert scenario.downtime[0].machine_id == "SHEATH-1"
    assert (scenario.downtime[0].start_min, scenario.downtime[0].end_min) == (90, 180)
    sent = run.await_args.args[1]
    assert "CBL-" not in sent and "SHEATH" not in sent
    assert run.await_args.kwargs["run_config"].tracing_disabled
    response.urgent = ["ORDER_003"]
    with pytest.raises(ValueError, match="原文"):
        await cable_agent.translate_request(sample, "请优先 CBL-02")


@pytest.mark.asyncio
async def test_model_summary_uses_verified_local_figures(monkeypatch) -> None:
    from aps_agent_foundry.services.cable_run import training_scenario
    from aps_agent_foundry.solver.ortools_aps import solve_cable_schedule

    snapshot = load_cable_sample()
    baseline = solve_cable_schedule(snapshot)
    alternative = solve_cable_schedule(snapshot, training_scenario())
    selection = cable_agent.EvidenceSelection(highlights=[1, 1, 999])
    run = AsyncMock(return_value=SimpleNamespace(final_output=selection))
    monkeypatch.setattr(cable_agent.Runner, "run", run)
    explanation = await cable_agent.explain_comparison(baseline, alternative)
    record = alternative.orders[1]
    assert record.order_id in explanation and str(record.finish_min) in explanation
    assert record.order_id not in run.await_args.args[1]
    approved_tool = cable_agent.draft_receipt_agent(alternative).tools[0]
    assert approved_tool.needs_approval is True
