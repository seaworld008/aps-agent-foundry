"""Approve or reject an SDK tool call bound to one validated cable draft."""

import asyncio
import sys

from agents import RunConfig, Runner

from aps_agent_foundry.agents.cable_agent import draft_receipt_agent
from aps_agent_foundry.config import has_llm_credentials
from aps_agent_foundry.services.cable_run import load_selected_snapshot
from aps_agent_foundry.solver.ortools_aps import solve_cable_schedule


async def main() -> None:
    if not has_llm_credentials():
        print("本例需要模型凭据，离线试排请运行 uv run aps-workbench。")
        return
    plan = solve_cable_schedule(load_selected_snapshot())
    agent = draft_receipt_agent(plan)
    print(f"本地草案 {plan.snapshot_id} / {plan.plan_version}，已复核 {len(plan.tasks)} 道盘工序。")
    cfg = RunConfig(tracing_disabled=True)
    result = await Runner.run(
        agent, f"请签收草案版本 {plan.plan_version}", max_turns=4, run_config=cfg
    )
    if result.interruptions:
        state = result.to_state()
        for item in result.interruptions:
            print(item.tool_name, item.arguments)
            if input("批准本次模拟签收？输入 y：").strip().lower() == "y":
                state.approve(item)
            else:
                state.reject(item)
        result = await Runner.run(agent, state, max_turns=4, run_config=cfg)
    print(result.final_output)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
