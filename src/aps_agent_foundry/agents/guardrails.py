"""Input and output safety guardrails protecting industrial ERP/MES workflows."""

from __future__ import annotations

import re
from typing import Any

from agents import (
    Agent,
    GuardrailFunctionOutput,
    RunContextWrapper,
    input_guardrail,
    output_guardrail,
)

_DANGEROUS_SQL_PATTERN = re.compile(
    r"\b(DROP\s+TABLE|DELETE\s+FROM|TRUNCATE\s+TABLE|ALTER\s+TABLE|UPDATE\s+T_PRD_MO)\b",
    re.IGNORECASE,
)


def check_input_safety(user_text: str) -> GuardrailFunctionOutput:
    """Pure helper evaluating incoming text for destructive SQL or direct DB bypass attempts."""
    match = _DANGEROUS_SQL_PATTERN.search(user_text)
    if match:
        return GuardrailFunctionOutput(
            output_info={
                "reason": "检测到禁止的直接数据库写入/删表指令，违反只读 ERP 安全规范。",
                "matched_pattern": match.group(0),
            },
            tripwire_triggered=True,
        )
    return GuardrailFunctionOutput(output_info={"reason": "ok"}, tripwire_triggered=False)


def _flatten_input_text(input_data: str | list[Any]) -> str:
    if isinstance(input_data, str):
        return input_data
    parts: list[str] = []
    for item in input_data:
        if isinstance(item, dict):
            parts.append(str(item.get("content", "")))
        else:
            parts.append(str(item))
    return "\n".join(parts)


@input_guardrail(name="manufacturing_scope_guardrail", run_in_parallel=False)
def manufacturing_scope_guardrail(
    ctx: RunContextWrapper[Any],
    agent: Agent[Any],
    input_data: str | list[Any],
) -> GuardrailFunctionOutput:
    """Block SQL injection or direct ERP database modification requests before execution."""
    text = _flatten_input_text(input_data)
    return check_input_safety(text)


@output_guardrail(name="schedule_safety_output_guardrail")
def schedule_safety_output_guardrail(
    ctx: RunContextWrapper[Any],
    agent: Agent[Any],
    output: Any,
) -> GuardrailFunctionOutput:
    """Verify agent response does not contain raw unredacted SQL statements or credentials."""
    text = str(output)
    if _DANGEROUS_SQL_PATTERN.search(text) or "app_sec=" in text.lower():
        return GuardrailFunctionOutput(
            output_info={"reason": "输出包含危险 SQL 指令或敏感密钥片段，已拦截。"},
            tripwire_triggered=True,
        )
    return GuardrailFunctionOutput(output_info={"reason": "ok"}, tripwire_triggered=False)
