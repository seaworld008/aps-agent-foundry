"""Unit tests for Kingdee K/3 Cloud paginated collector using a mocked Session."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pytest

from aps_agent_foundry.connectors.kingdee_k3cloud import KingdeeConfig, KingdeeK3CloudCollector
from aps_agent_foundry.schemas import RoutingStep


@dataclass
class _MockResponse:
    payload: Any

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self.payload


class _MockSession:
    def __init__(self, handler) -> None:
        self.handler = handler
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def post(self, url: str, json: dict[str, Any], timeout: float) -> _MockResponse:
        self.calls.append((url, json))
        return self.handler(url, json)


def _sample_config() -> KingdeeConfig:
    return KingdeeConfig(
        server_url="http://mock-k3cloud.local/k3cloud/",
        acct_id="acct_01",
        username="aps_reader",
        app_id="app_01",
        app_sec="secret_01",
    )


def test_kingdee_auth_failure_raises_runtime_error() -> None:
    session = _MockSession(lambda _url, _json: _MockResponse({"LoginResultType": 0}))
    collector = KingdeeK3CloudCollector(_sample_config(), session=session)  # type: ignore[arg-type]

    with pytest.raises(RuntimeError, match="authentication failed"):
        collector.authenticate()


def test_kingdee_pagination_stitches_multiple_pages_into_snapshot() -> None:
    def handler(url: str, body: dict[str, Any]) -> _MockResponse:
        if "ValidateUserByAppSecret" in url:
            return _MockResponse({"LoginResultType": 1})

        import json as std_json

        query = std_json.loads(body["parameters"][0])
        form_id = query["FormId"]
        start_row = query["StartRow"]

        if form_id == "PRD_MO":
            if start_row == 0:
                if query["FieldKeys"] == "FBillNo,FQty":
                    return _MockResponse([["MO-1", 500], ["MO-2", 200]])
                return _MockResponse(
                    [
                        ["MO-1", "P-101", "风扇", 500, 100, "2026-12-06", "3", 101],
                        ["MO-2", "P-101", "风扇", 200, 0, "2026-12-07", "4", 201],
                    ]
                )
            return _MockResponse([])
        if form_id == "ENG_BOM":
            return _MockResponse([["P-101", "M-COPPER", 2, 1]])
        if form_id == "STK_Inventory":
            return _MockResponse([["M-COPPER", 1500]])
        return _MockResponse([])

    session = _MockSession(handler)
    collector = KingdeeK3CloudCollector(_sample_config(), session=session)  # type: ignore[arg-type]

    # Verify explicit 2-page fetch with page_size=2 triggers a second page query cleanly
    rows = collector.fetch_all_rows("PRD_MO", ["FBillNo", "FQty"], page_size=2)
    assert len(rows) == 2

    routings = [
        RoutingStep(
            product_code="P-101",
            step_seq=1,
            process_name="CNC",
            machine_id="M_CNC_1",
            units_per_hour=100.0,
        )
    ]
    origin = datetime.fromisoformat("2026-12-06T08:00:00+08:00")
    snapshot = collector.load_snapshot(extra_routings=routings, planning_origin=origin)
    assert snapshot.orders[0].order_id == "MO-1#101"
    assert snapshot.orders[0].due_hour == -8
    assert snapshot.orders[1].due_hour == 16
    assert snapshot.source_system == "kingdee_k3cloud"
    assert len(snapshot.orders) == 2
    assert snapshot.orders[0].qty == 400
    assert snapshot.orders[1].status == "started"
    assert snapshot.bom[0].qty_per_unit == 2.0
    assert snapshot.inventory[0].on_hand == 1500.0
    assert snapshot.machines == ["M_CNC_1"]


def test_kingdee_completed_and_missing_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    collector = KingdeeK3CloudCollector(_sample_config())
    row = {
        "FBillNo": "MO-3",
        "FEntryId": 7,
        "FMaterialId.FNumber": "P-01",
        "FQty": "5",
        "FStockInQuaAuxQty": "5",
        "FStatus": "4",
    }
    monkeypatch.setattr(collector, "fetch_mo_rows", lambda: [row])
    monkeypatch.setattr(collector, "fetch_bom_rows", list)
    monkeypatch.setattr(collector, "fetch_inventory_rows", list)
    assert collector.load_snapshot().orders == []
    row["FStockInQuaAuxQty"] = "3"
    with pytest.raises(ValueError, match="PRD_MO 第 1 行 MO-3.*FPlanFinishDate"):
        collector.load_snapshot()


def test_kingdee_invalid_bom_requires_source_correction(monkeypatch: pytest.MonkeyPatch) -> None:
    collector = KingdeeK3CloudCollector(_sample_config())
    monkeypatch.setattr(collector, "fetch_mo_rows", list)
    monkeypatch.setattr(collector, "fetch_inventory_rows", list)
    monkeypatch.setattr(
        collector,
        "fetch_bom_rows",
        lambda: [
            {
                "FMaterialId.FNumber": "P",
                "FTreeEntity_FChildItemId.FNumber": "M",
                "FNumerator": 5,
                "FDominator": 0,
            }
        ],
    )
    with pytest.raises(ValueError, match="ENG_BOM 第 1 行"):
        collector.load_snapshot()
