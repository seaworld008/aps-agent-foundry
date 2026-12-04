"""Abstract connector contract isolating downstream solver/agents from ERP specifics."""

from __future__ import annotations

from typing import Protocol

from aps_agent_foundry.schemas import FactorySnapshot


class ERPConnector(Protocol):
    """Protocol implemented by all ERP/MES/Excel data adapters."""

    def load_snapshot(self) -> FactorySnapshot:
        """Collect and normalize upstream manufacturing data into a FactorySnapshot."""
        ...
