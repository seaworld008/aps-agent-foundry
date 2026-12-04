"""
04_mcp_client_demo.py — 演示 OpenAI Agents SDK 通过标准 MCPServerStdio 接入车间排产 MCP 服务。

运行方式:
  uv run python examples/04_mcp_client_demo.py
"""

from __future__ import annotations

import asyncio
import sys

from agents import Agent, Runner
from agents.mcp import MCPServerStdio

from aps_agent_foundry.config import build_model, has_llm_credentials


def _configure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


async def main() -> None:
    _configure_utf8_stdout()

    if not has_llm_credentials():
        print("⚠️ 未检测到 OPENAI_API_KEY 或 LLM_API_KEY。请先配置 .env 后运行 MCP 客户端示例。")
        return

    async with MCPServerStdio(
        name="APS_ERP_MES_MCP_Server",
        params={
            "command": sys.executable,
            "args": ["-m", "aps_agent_foundry.mcp_server.erp_mes_mcp"],
        },
        client_session_timeout_seconds=20,
    ) as mcp_server:
        agent = Agent(
            name="MCP车间排产诊断助理",
            model=build_model(),
            instructions=(
                "你通过连接的 MCP 工具读取工厂排产信息。遇到多方案比较需求时，"
                "直接调用 aps_compare_two_scenarios 对比常规方案与急单停机方案。"
            ),
            mcp_servers=[mcp_server],
        )

        result = await Runner.run(
            agent,
            "请先用 MCP 工具检查主数据异常，再帮我对比“默认基线”和“急单 MO20261202 提权 + M_CNC_1 4~8小时检修”两套方案差异！",
            max_turns=8,
        )
        print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
