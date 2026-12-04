"""
02_mini_aps_agent.py — OpenAI Agents SDK 多智能体排产 + 多轮记忆对话实战。

前置准备:
  1. copy .env.example .env
  2. 填写 OPENAI_API_KEY 或国内兼容模型 (LLM_BASE_URL + LLM_API_KEY + LLM_MODEL)
运行方式:
  uv run python examples/02_mini_aps_agent.py
"""

from __future__ import annotations

import asyncio
import sys

from agents import Runner, SQLiteSession

from aps_agent_foundry.agents.orchestrator import create_aps_agent_team
from aps_agent_foundry.config import has_llm_credentials


def _configure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


async def main() -> None:
    _configure_utf8_stdout()

    if not has_llm_credentials():
        print("⚠️ 未检测到 OPENAI_API_KEY 或 LLM_API_KEY。")
        print("请先复制 .env.example 为 .env 并填入密钥；若暂不想配密钥，请先运行:")
        print("  uv run python examples/01_offline_solver_demo.py")
        return

    team = create_aps_agent_team()
    session = SQLiteSession("aps_demo_planner_01")

    print("=" * 72)
    print("🏭 轮次 1：早会常规自动体检、齐套核查与排产")
    print("=" * 72)
    r1 = await Runner.run(
        team.orchestrator,
        "早上好！请帮我检查金蝶订单的主数据健康度、物料齐套状况，并用求解器排出一版默认计划。",
        session=session,
        max_turns=10,
    )
    print(r1.final_output)

    print("\n" + "=" * 72)
    print("🚨 轮次 2：突发机台检修 + 急单插队重排（测试多轮记忆）")
    print("=" * 72)
    r2 = await Runner.run(
        team.orchestrator,
        "突发情况！M_CNC_1 机床第4到第8小时要停机检修，同时优先保王总急单 MO20261202 交期，请重排并说明变化！",
        session=session,
        max_turns=10,
    )
    print(r2.final_output)


if __name__ == "__main__":
    asyncio.run(main())
