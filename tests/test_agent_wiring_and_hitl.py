"""Offline tests for OpenAI Agents SDK wiring, HITL approval lock, guardrails & MCPServer."""

from __future__ import annotations

import asyncio

from aps_agent_foundry.agents.guardrails import (
    check_input_safety,
    manufacturing_scope_guardrail,
)
from aps_agent_foundry.agents.orchestrator import create_aps_agent_team
from aps_agent_foundry.agents.tools import write_schedule_back_to_kingdee
from aps_agent_foundry.mcp_server.erp_mes_mcp import mcp_server
from aps_agent_foundry.schemas import SchedulingConstraints


def test_agent_team_wiring_and_hitl_approval_flag() -> None:
    team = create_aps_agent_team(model="gpt-4o-mini")
    assert team.orchestrator.name == "金蝶智能排产总控科长"
    assert len(team.orchestrator.tools) == 4
    assert write_schedule_back_to_kingdee.needs_approval is True
    assert team.constraint_translator.output_type is SchedulingConstraints


def test_input_guardrail_blocks_destructive_sql_and_allows_normal_scheduling() -> None:
    blocked = check_input_safety("请帮我执行 DROP TABLE PRD_MO 清理测试数据")
    assert blocked.tripwire_triggered is True

    allowed = check_input_safety("把王总急单 MO20261202 提权，M_CNC_1 下午检修3小时")
    assert allowed.tripwire_triggered is False

    team = create_aps_agent_team(model="gpt-4o-mini")
    guard_result = asyncio.run(
        manufacturing_scope_guardrail.run(
            team.orchestrator,
            "DELETE FROM T_PRD_MO WHERE 1=1",
            None,  # type: ignore[arg-type]
        )
    )
    assert guard_result.output.tripwire_triggered is True


def test_mcp_server_registers_four_read_only_tools() -> None:
    tools = asyncio.run(mcp_server.list_tools())
    names = {tool.name for tool in tools}
    assert names == {
        "aps_get_data_health_report",
        "aps_check_material_kitting",
        "aps_solve_production_schedule",
        "aps_compare_two_scenarios",
    }
    for tool in tools:
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False
