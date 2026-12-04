"""Convert an instruction into editable parameters and execute a confirmed local trial."""

import asyncio
import json
import sys

from aps_agent_foundry.agents.cable_agent import explain_comparison, translate_request
from aps_agent_foundry.config import has_llm_credentials
from aps_agent_foundry.services.cable_run import load_selected_snapshot, plan_summary
from aps_agent_foundry.solver.ortools_aps import solve_cable_schedule


async def main() -> None:
    snapshot = load_selected_snapshot()
    baseline = solve_cable_schedule(snapshot)
    print("当前快照", snapshot.snapshot_id, plan_summary(baseline))
    if not has_llm_credentials():
        print("自然语言解析需要模型凭据。可运行 uv run aps-workbench 使用离线表单。")
        return
    print(
        "模型接收替换已知单号和机台后的指令。确认后仅发送变动类别用于选择解释重点，数值取自本地草案。"
    )
    request = input("试排要求（例如 SHEATH-1 09:30 到 11:00 检修，优先 CBL-02）：")
    scenario = await translate_request(snapshot, request)
    print(scenario.model_dump_json(indent=2))
    if input("确认按以上条件试算？输入 y：").strip().lower() == "y":
        result = solve_cable_schedule(snapshot, scenario)
        print(json.dumps(plan_summary(result), ensure_ascii=False, indent=2))
        print(await explain_comparison(baseline, result))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
