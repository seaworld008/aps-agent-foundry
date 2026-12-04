"""Offline sample factory connector reading sanitized JSON fixtures."""

from __future__ import annotations

import json
from pathlib import Path

from aps_agent_foundry.config import get_default_data_dir
from aps_agent_foundry.schemas import (
    BomItem,
    FactorySnapshot,
    InventoryItem,
    ProductionOrder,
    RoutingStep,
)


class SampleFactoryConnector:
    """Loads sanitized ERP + MES sample data from disk with zero external dependencies."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir is not None else get_default_data_dir()

    def load_snapshot(self) -> FactorySnapshot:
        orders_payload = json.loads(
            (self.data_dir / "orders.json").read_text(encoding="utf-8")
        )
        bom_inv_payload = json.loads(
            (self.data_dir / "bom_and_inventory.json").read_text(encoding="utf-8")
        )
        routing_payload = json.loads(
            (self.data_dir / "machines_and_routing.json").read_text(encoding="utf-8")
        )

        return FactorySnapshot(
            snapshot_id=orders_payload["snapshot_id"],
            source_system=orders_payload["source_system"],
            horizon_hours=routing_payload["horizon_hours"],
            machines=routing_payload["machines"],
            orders=[ProductionOrder(**row) for row in orders_payload["orders"]],
            bom=[BomItem(**row) for row in bom_inv_payload["bom"]],
            inventory=[InventoryItem(**row) for row in bom_inv_payload["inventory"]],
            routings=[RoutingStep(**row) for row in routing_payload["routings"]],
        )
