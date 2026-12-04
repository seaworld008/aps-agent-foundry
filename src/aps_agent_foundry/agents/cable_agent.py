"""Extract a reviewable cable scenario; the model never assigns machine times."""

from __future__ import annotations

import re
from datetime import datetime, time, timedelta
from typing import Literal

from agents import Agent, RunConfig, Runner
from pydantic import BaseModel

from aps_agent_foundry.agents.guardrails import check_input_safety
from aps_agent_foundry.config import build_model, has_llm_credentials
from aps_agent_foundry.schemas import CablePlan, CableScenario, CableSnapshot


class ClockWindow(BaseModel):
    machine: str
    day: Literal["当日", "次日"]
    start_clock: str
    end_clock: str


class ExtractedRequest(BaseModel):
    urgent: list[str]
    windows: list[ClockWindow]
    clarification: str


def _minutes(origin: datetime, day: str, clock: str) -> int:
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", clock):
        raise ValueError("请使用 24 小时制 HH:MM 填写起止时刻。")
    date = origin.date() + timedelta(days=int(day == "次日"))
    stamp = datetime.combine(date, time.fromisoformat(clock), tzinfo=origin.tzinfo)
    return int((stamp - origin).total_seconds() // 60)


async def translate_request(snapshot: CableSnapshot, text: str) -> CableScenario:
    """Send only the operator's masked instruction; return proposed parameters locally."""
    text = text.strip()
    if not text or len(text) > 2000 or check_input_safety(text).tripwire_triggered:
        raise ValueError("请输入具体的急单或机台检修要求（最多 2000 字）。")
    if not has_llm_credentials():
        raise ValueError("自然语言解析需要模型凭据，可直接使用本地表单。")
    orders = sorted(o.order_id for o in snapshot.orders)
    machines = sorted({r.machine_id for r in snapshot.routings})
    aliases = {key: f"ORDER_{i:03d}" for i, key in enumerate(orders, 1)}
    aliases.update({key: f"MACHINE_{i:03d}" for i, key in enumerate(machines, 1)})
    if set(orders) & set(machines):
        raise ValueError("机台与工单编号重复，请用表单分别选择。")
    reverse = {}

    def replace(match: re.Match[str]) -> str:
        key = match.group(0)
        alias = aliases[key]
        reverse[alias] = key
        return alias

    pattern = "|".join(re.escape(key) for key in sorted(aliases, key=len, reverse=True))
    # Keep unknown identifiers intact when a valid code is only their prefix.
    bounded = rf"(?<![A-Za-z0-9_-])(?:{pattern})(?![A-Za-z0-9_-])"
    masked = re.sub(bounded, replace, text) if pattern else text
    agent = Agent(
        name="线缆试排条件提取",
        instructions=(
            "从用户输入中提取明确要求优先的 ORDER_ 编号、明确检修的 MACHINE_ 编号和时钟时段。"
            "当日指快照日期，次日指下一天。时钟用 HH:MM。时间缺失、跨午夜、其他日期、"
            "代词歧义、未知编号或本工具不支持的要求，用 clarification 追问。"
            "仅提取条件，禁止推断生产安排。没有追问时 clarification 为空字符串。"
        ),
        model=build_model(),
        output_type=ExtractedRequest,
    )
    result = await Runner.run(
        agent, masked, max_turns=2, run_config=RunConfig(tracing_disabled=True)
    )
    return confirmed_parameters(snapshot, text, reverse, result.final_output)


def confirmed_parameters(
    snapshot: CableSnapshot, text: str, reverse: dict[str, str], request: ExtractedRequest
) -> CableScenario:
    """Resolve model-proposed aliases and clock literals before operator review."""
    if request.clarification:
        raise ValueError("请补充订单号、机台及明确的检修时段，或使用表单录入。")
    try:
        urgent = [reverse[a] for a in request.urgent if a.startswith("ORDER_")]
        if len(urgent) != len(request.urgent):
            raise KeyError
        downtime = []
        for item in request.windows:
            if not item.machine.startswith("MACHINE_"):
                raise KeyError
            if item.start_clock not in text or item.end_clock not in text:
                raise ValueError("请用 HH:MM 写明检修起止时刻，或在表单中确认。")
            start = _minutes(snapshot.origin, item.day, item.start_clock)
            end = _minutes(snapshot.origin, item.day, item.end_clock)
            if start < 0 or end <= start:
                raise ValueError("检修必须在排程零点之后，结束晚于开始。跨日窗口请用表单录入。")
            downtime.append(
                {"machine_id": reverse[item.machine], "start_min": start, "end_min": end}
            )
    except KeyError as exc:
        raise ValueError("提取的订单或机台未在原文中指明，请注明完整编号。") from exc
    if not urgent and not downtime:
        raise ValueError("未提取到可试算的条件，请核对单号、设备和时间。")
    return CableScenario.model_validate({"urgent_order_ids": urgent, "downtime": downtime})


def draft_receipt_agent(plan: CablePlan) -> Agent:
    """Bind a simulated approval tool to a specific immutable, validated draft."""
    from agents import function_tool

    if not plan.validation.passed or not plan.tasks:
        raise ValueError("请先生成含已复核工序的草案。")
    version = plan.plan_version
    snapshot_id = plan.snapshot_id
    submitted = False

    @function_tool(needs_approval=True)
    def acknowledge_draft(expected_version: str) -> str:
        """为当前草案签收模拟回执，必须提交显示的完整方案版本。"""
        nonlocal submitted
        if expected_version != version:
            raise ValueError("方案版本与本轮批准对象不一致。")
        status = "SKIPPED_DUPLICATE" if submitted else "SUCCESS"
        submitted = True
        return f"模拟回执 {snapshot_id} / {version} / {status}"

    return Agent(
        name="草案签收演示",
        model=build_model(),
        instructions="按用户明确指定的版本申请签收。工具仅生成本轮模拟回执。报告批准或拒绝结果。",
        tools=[acknowledge_draft],
    )


class EvidenceSelection(BaseModel):
    highlights: list[int]


async def explain_comparison(baseline: CablePlan, candidate: CablePlan) -> str:
    """Use an Agent to prioritize evidence categories; render every figure from local plans."""
    if baseline.snapshot_id != candidate.snapshot_id:
        raise ValueError("请选择同一快照的两版草案。")
    if not baseline.validation.passed or not candidate.validation.passed:
        return f"基线 {baseline.solver_status}，备选 {candidate.solver_status}。请先处理求解或复核诊断。"
    categories: list[str] = []
    facts: list[str] = []
    previous = {row.order_id: row for row in baseline.orders}
    for row in candidate.orders:
        prior = previous.get(row.order_id)
        if prior is None:
            categories.append("本轮新增可排单")
            facts.append(f"{row.order_id} 本轮可排，预计在第 {row.finish_min} 分钟完工。")
            continue
        delta = row.delay_min - prior.delay_min
        category = "延期增加" if delta > 0 else "延期减少" if delta < 0 else "延期相同"
        categories.append(
            ("优先单" if row.order_id in candidate.scenario.urgent_order_ids else "普通单")
            + category
        )
        facts.append(
            f"{row.order_id}：延期 {prior.delay_min} → {row.delay_min} 分钟，"
            f"完工 {prior.finish_min} → {row.finish_min} 分钟。"
        )
    for item in candidate.blocked:
        categories.append("工单阻塞")
        facts.append(
            f"{item.order_id}：{item.reason}。{item.material_code} 缺口 {item.shortage_qty:g}。"
            if item.material_code
            else f"{item.order_id}：{item.reason}。"
        )
    if not facts:
        return "本轮无可报告的订单。"
    agent = Agent(
        name="试排差异审阅",
        instructions="从分类列表中选最多三条优先向计划员汇报的事实编号（从零起算），"
        "重点关注急单、延期增加和缺料。只返回编号。",
        model=build_model(),
        output_type=EvidenceSelection,
    )
    try:
        result = await Runner.run(
            agent,
            str(list(enumerate(categories))),
            max_turns=2,
            run_config=RunConfig(tracing_disabled=True),
        )
        indexes = list(dict.fromkeys(result.final_output.highlights))
        chosen = [facts[i] for i in indexes if 0 <= i < len(facts)][:3]
    except Exception:
        # A model outage must not erase an already verified local result.
        chosen = []
    return "\n".join(chosen or facts)
