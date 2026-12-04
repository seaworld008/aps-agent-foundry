"""
03_hitl_approval_flow.py — 演示回写金蝶 ERP 前的强人工审批（needs_approval=True）与断点恢复。

运行方式:
  uv run python examples/03_hitl_approval_flow.py
"""

from __future__ import annotations

import asyncio
import sys

from agents import Runner, RunState

from aps_agent_foundry.agents.orchestrator import create_aps_agent_team
from aps_agent_foundry.config import has_llm_credentials


def _configure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


async def main() -> None:
    _configure_utf8_stdout()

    if not has_llm_credentials():
        print("⚠️ 未检测到 OPENAI_API_KEY 或 LLM_API_KEY。请先配置 .env 后运行此审批流示例。")
        return

    team = create_aps_agent_team()
    prompt = (
        "我们已经确认采用最新排程：请把订单 MO20261202 的计划开工设为第 4 小时，"
        "计划完工设为第 10 小时（M_CNC_1 + M_ASSY_1），回写更新到金蝶 ERP。"
    )

    result = await Runner.run(team.orchestrator, prompt, max_turns=8)

    if result.interruptions:
        state: RunState = result.to_state()
        for item in result.interruptions:
            print("\n🔒 【人工审批拦截门禁触发】AI 申请执行 ERP 敏感写操作：")
            print(f"   • 工具名称: {item.tool_name}")
            print(f"   • 调用参数: {item.arguments}")
            choice = input("👉 是否批准执行金蝶回写？输入 y 批准，其他键拒绝: ")
            if choice.strip().lower() == "y":
                state.approve(item)
                print("✅ 人类计划员已批准，正在恢复执行...")
            else:
                state.reject(item)
                print("🛑 人类计划员已拒绝该写回动作，正在通知智能体...")

        resumed = await Runner.run(team.orchestrator, state, max_turns=8)
        print("\n最终回复:\n", resumed.final_output)
    else:
        print("\n输出（未触发写回工具调用）:\n", result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
