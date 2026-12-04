"""Read-only stdio MCP service bound to the operator-selected cable snapshot."""

from __future__ import annotations

import argparse

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from aps_agent_foundry.schemas import CableScenario, CableSnapshot
from aps_agent_foundry.services.cable_run import load_selected_snapshot, plan_summary
from aps_agent_foundry.solver.ortools_aps import solve_cable_schedule


def create_cable_server(snapshot: CableSnapshot) -> MCPServer:
    server = MCPServer(name="cable-pilot")
    hints = ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
    )

    @server.tool(annotations=hints)
    def cable_snapshot() -> dict:
        """读取本进程已选快照的排程零点、可选工单号和机台编号。"""
        return {
            "snapshot_id": snapshot.snapshot_id,
            "origin": snapshot.origin.isoformat(),
            "order_ids": [o.order_id for o in snapshot.orders],
            "machine_ids": sorted({r.machine_id for r in snapshot.routings}),
        }

    @server.tool(annotations=hints)
    def cable_trial(snapshot_id: str, scenario: CableScenario) -> dict:
        """对已选快照做只读试算；输入为急单与检修窗口，时间单位为相对分钟。"""
        if snapshot_id != snapshot.snapshot_id:
            raise ValueError("快照已变更，请重新查询并核对参数。")
        return solve_cable_schedule(snapshot, scenario).model_dump(mode="json")

    @server.tool(annotations=hints)
    def cable_compare(snapshot_id: str, alternative: CableScenario) -> dict:
        """基于相同快照返回基线、备选的复核状态、延期和阻塞清单。"""
        if snapshot_id != snapshot.snapshot_id:
            raise ValueError("快照已变更，请重新查询并核对参数。")
        return {
            "baseline": plan_summary(solve_cable_schedule(snapshot)),
            "alternative": plan_summary(solve_cable_schedule(snapshot, alternative)),
        }

    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the selected cable pilot snapshot over MCP")
    parser.add_argument("--transport", choices=["stdio", "streamable-http", "sse"], default="stdio")
    args = parser.parse_args()
    create_cable_server(load_selected_snapshot()).run(transport=args.transport)


if __name__ == "__main__":
    main()
