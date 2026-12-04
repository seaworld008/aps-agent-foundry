"""Multi-agent Manager Pattern team factory for industrial scheduling."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from agents import Agent

from aps_agent_foundry.agents.guardrails import (
    manufacturing_scope_guardrail,
    schedule_safety_output_guardrail,
)
from aps_agent_foundry.agents.tools import (
    analyze_material_kitting,
    inspect_erp_data_health,
    solve_and_audit_schedule,
    write_schedule_back_to_kingdee,
)
from aps_agent_foundry.config import build_model
from aps_agent_foundry.schemas import SchedulingConstraints


@dataclass
class APSTeam:
    """Container holding the orchestrated multi-agent scheduling team."""

    constraint_translator: Agent[Any]
    data_health_agent: Agent[Any]
    kitting_agent: Agent[Any]
    solver_agent: Agent[Any]
    orchestrator: Agent[Any]


def create_aps_agent_team(model: Any = None) -> APSTeam:
    """
    Construct the 1-Supervisor + 3-Specialist Manager Pattern scheduling team.

    Defaults to `build_model()` (OpenAI or compatible LLM from `.env`), or accepts an
    explicit model identifier/object for tests or custom routing.
    """
    active_model = model if model is not None else build_model()

    constraint_translator = Agent(
        name="排产规则结构化翻译官",
        model=active_model,
        instructions=(
            "将计划员或生产主管发来的自然语言插单、停机检修、加班要求，"
            "精确提取为 SchedulingConstraints 结构化参数，不要杜撰不存在的订单号。"
        ),
        output_type=SchedulingConstraints,
    )

    data_health_agent = Agent(
        name="ERP数据采集与体检专员",
        model=active_model,
        instructions=(
            "你负责执行排产前主数据体检。调用 inspect_erp_data_health 工具，"
            "清晰列出可排产订单列表和被隔离的脏数据订单及缺项原因。"
        ),
        tools=[inspect_erp_data_health],
    )

    kitting_agent = Agent(
        name="物料齐套分析专员",
        model=active_model,
        instructions=(
            "你负责物料齐套与在途到货核算。调用 analyze_material_kitting 工具，"
            "准确指出哪些订单现货齐套、哪些缺料及第几小时采购到料。"
        ),
        tools=[analyze_material_kitting],
    )

    solver_agent = Agent(
        name="OR-Tools排产推演专员",
        model=active_model,
        instructions=(
            "你是运筹排产执行专家。严禁自己心算时间！必须调用 solve_and_audit_schedule 工具，"
            "把急单列表、设备检修窗口和加班开关传给 OR-Tools 求解器并检查 validation.passed 是否为 true。"
        ),
        tools=[solve_and_audit_schedule],
    )

    orchestrator = Agent(
        name="金蝶智能排产总控科长",
        model=active_model,
        instructions=(
            "你是工厂的生产计划总控科长（APS Copilot）。请严格遵守以下工程规范：\n"
            "1. 接到排产需求时，先委派 delegate_data_health 做数据体检（排查缺失工艺的脏数据）；\n"
            "2. 再委派 delegate_material_kitting 核查物料齐套和在途到货小时；\n"
            "3. 严禁自己心算排产时间！必须委派 delegate_ortools_solver 调用求解器计算零冲突方案；\n"
            "4. 向人类计划员汇报时，用简洁 Markdown 表格给出订单排程、交期延误和行动建议；\n"
            "5. 只有当用户明确要求更新回写金蝶订单时，才调用 write_schedule_back_to_kingdee（会自动触发人工审批锁）。"
        ),
        tools=[
            data_health_agent.as_tool(
                tool_name="delegate_data_health",
                tool_description="对当前ERP快照做排产前数据体检，找出缺失工艺/BOM的异常订单。",
            ),
            kitting_agent.as_tool(
                tool_name="delegate_material_kitting",
                tool_description="核查有效订单的物料库存齐套状态及采购到料最早开工时间。",
            ),
            solver_agent.as_tool(
                tool_name="delegate_ortools_solver",
                tool_description="调用 OR-Tools CP-SAT 求解器计算零冲突排产表并做独立数学验证。",
            ),
            write_schedule_back_to_kingdee,
        ],
        input_guardrails=[manufacturing_scope_guardrail],
        output_guardrails=[schedule_safety_output_guardrail],
    )

    return APSTeam(
        constraint_translator=constraint_translator,
        data_health_agent=data_health_agent,
        kitting_agent=kitting_agent,
        solver_agent=solver_agent,
        orchestrator=orchestrator,
    )
