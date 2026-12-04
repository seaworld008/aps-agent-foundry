"""Discover and run the same cable trial over a real MCP stdio connection, offline."""

import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters, stdio_client
from mcp.types import CallToolResult

from aps_agent_foundry.config import load_project_env
from aps_agent_foundry.schemas import CableScenario
from aps_agent_foundry.services.cable_run import training_scenario


async def call(session: ClientSession, name: str, arguments: dict) -> dict:
    result = await session.call_tool(name, arguments)
    if not isinstance(result, CallToolResult) or result.is_error:
        raise RuntimeError(f"MCP 工具 {name} 未返回有效结果：{result}")
    if result.structured_content is not None:
        return result.structured_content
    for item in result.content:
        if item.type == "text":
            return json.loads(item.text)
    raise ValueError(f"{name} 返回空结果")


async def main() -> None:
    load_project_env()
    selected = os.getenv("APS_CABLE_INPUT")
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "aps_agent_foundry.mcp_server.cable_mcp"],
        env={"APS_CABLE_INPUT": selected} if selected else None,
    )
    async with stdio_client(server) as (reader, writer), ClientSession(reader, writer) as session:
        await session.initialize()
        print("可用工具", [t.name for t in (await session.list_tools()).tools])
        snapshot = await call(session, "cable_snapshot", {})
        scenario = CableScenario() if selected else training_scenario()
        result = await call(
            session,
            "cable_compare",
            {
                "snapshot_id": snapshot["snapshot_id"],
                "alternative": scenario.model_dump(),
            },
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
