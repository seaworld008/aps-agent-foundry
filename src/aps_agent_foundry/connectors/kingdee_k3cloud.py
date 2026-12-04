"""Read-only Kingdee K/3 Cloud WebAPI collector with automatic pagination."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

import requests

from aps_agent_foundry.schemas import (
    BomItem,
    FactorySnapshot,
    InventoryItem,
    ProductionOrder,
    RoutingStep,
)


@dataclass(frozen=True)
class KingdeeConfig:
    """Connection parameters for Kingdee K/3 Cloud WebAPI read-only integration."""

    server_url: str
    acct_id: str
    username: str
    app_id: str
    app_sec: str

    @classmethod
    def from_env(cls) -> KingdeeConfig:
        """Build KingdeeConfig from environment variables with helpful error reporting."""
        required = {
            "KINGDEE_SERVER_URL": os.environ.get("KINGDEE_SERVER_URL", "").strip(),
            "KINGDEE_ACCT_ID": os.environ.get("KINGDEE_ACCT_ID", "").strip(),
            "KINGDEE_USERNAME": os.environ.get("KINGDEE_USERNAME", "").strip(),
            "KINGDEE_APP_ID": os.environ.get("KINGDEE_APP_ID", "").strip(),
            "KINGDEE_APP_SEC": os.environ.get("KINGDEE_APP_SEC", "").strip(),
        }
        missing = [k for k, v in required.items() if not v]
        if missing:
            raise ValueError(f"Missing Kingdee environment variables: {', '.join(missing)}")
        return cls(
            server_url=required["KINGDEE_SERVER_URL"],
            acct_id=required["KINGDEE_ACCT_ID"],
            username=required["KINGDEE_USERNAME"],
            app_id=required["KINGDEE_APP_ID"],
            app_sec=required["KINGDEE_APP_SEC"],
        )


class KingdeeK3CloudCollector:
    """
    Read-only Kingdee K/3 Cloud WebAPI collector.

    Supports injected `requests.Session` so unit tests can mock authentication and
    multi-page `ExecuteBillQuery` responses cleanly without network access.
    """

    AUTH_ENDPOINT = (
        "Kingdee.BOS.WebApi.ServicesStub.AuthService.ValidateUserByAppSecret.common.kdsvc"
    )
    QUERY_ENDPOINT = (
        "Kingdee.BOS.WebApi.ServicesStub.DynamicFormService.ExecuteBillQuery.common.kdsvc"
    )

    def __init__(
        self,
        config: KingdeeConfig,
        session: requests.Session | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.config = config
        self.base_url = config.server_url.rstrip("/") + "/"
        self.session = session or requests.Session()
        self.timeout_seconds = timeout_seconds
        self._authenticated = False

    def authenticate(self) -> None:
        """Authenticate against Kingdee K/3 Cloud using third-party AppSecret."""
        url = self.base_url + self.AUTH_ENDPOINT
        payload = {
            "parameters": [
                self.config.acct_id,
                self.config.username,
                self.config.app_id,
                self.config.app_sec,
                2052,
            ]
        }
        resp = self.session.post(url, json=payload, timeout=self.timeout_seconds)
        resp.raise_for_status()
        result = resp.json()
        if result.get("LoginResultType") != 1:
            raise RuntimeError(f"Kingdee authentication failed: {result}")
        self._authenticated = True

    def fetch_all_rows(
        self,
        form_id: str,
        field_keys: list[str],
        filter_string: str = "",
        page_size: int = 1000,
    ) -> list[dict[str, Any]]:
        """Execute paginated `ExecuteBillQuery` requests and normalize rows to dicts."""
        if not self._authenticated:
            self.authenticate()

        url = self.base_url + self.QUERY_ENDPOINT
        all_records: list[dict[str, Any]] = []
        start_row = 0

        while True:
            query_contract = {
                "FormId": form_id,
                "FieldKeys": ",".join(field_keys),
                "FilterString": filter_string,
                "StartRow": start_row,
                "Limit": page_size,
            }
            resp = self.session.post(
                url,
                json={"parameters": [json.dumps(query_contract)]},
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            rows = resp.json()

            if not rows:
                break
            if isinstance(rows[0], dict) and "Result" in rows[0]:
                raise RuntimeError(f"Kingdee ExecuteBillQuery error on {form_id}: {rows}")

            for row in rows:
                all_records.append(dict(zip(field_keys, row, strict=False)))

            if len(rows) < page_size:
                break
            start_row += page_size

        return all_records

    def fetch_mo_rows(self) -> list[dict[str, Any]]:
        """Query released/started manufacturing orders (`PRD_MO`)."""
        return self.fetch_all_rows(
            form_id="PRD_MO",
            field_keys=[
                "FBillNo",
                "FMaterialId.FNumber",
                "FMaterialId.FName",
                "FQty",
                "FStockInQuaAuxQty",
                "FPlanFinishDate",
                "FStatus",
            ],
            filter_string="FDocumentStatus = 'C' AND FStatus IN ('3','4')",
        )

    def fetch_bom_rows(self) -> list[dict[str, Any]]:
        """Query approved active BOM child requirements (`ENG_BOM`)."""
        return self.fetch_all_rows(
            form_id="ENG_BOM",
            field_keys=[
                "FMaterialId.FNumber",
                "FTreeEntity_FChildItemId.FNumber",
                "FNumerator",
                "FDominator",
            ],
            filter_string="FDocumentStatus = 'C' AND FForbidStatus = 'A'",
        )

    def fetch_inventory_rows(self) -> list[dict[str, Any]]:
        """Query positive warehouse stock (`STK_Inventory`)."""
        return self.fetch_all_rows(
            form_id="STK_Inventory",
            field_keys=["FMaterialId.FNumber", "FAvailableQty"],
            filter_string="FBaseQty > 0",
        )

    def load_snapshot(self, extra_routings: list[RoutingStep] | None = None) -> FactorySnapshot:
        """
        Collect Kingdee MO/BOM/Inventory data and normalize into a `FactorySnapshot`.

        Because many factories maintain machine capacities outside Kingdee (`ENG_Route`),
        callers may pass supplemental `extra_routings` parsed from MES or workshop Excel.
        """
        mo_rows = self.fetch_mo_rows()
        bom_rows = self.fetch_bom_rows()
        inv_rows = self.fetch_inventory_rows()

        orders: list[ProductionOrder] = []
        for idx, row in enumerate(mo_rows):
            remain = max(1, int(float(row.get("FQty", 0)) - float(row.get("FStockInQuaAuxQty", 0))))
            orders.append(
                ProductionOrder(
                    order_id=str(row["FBillNo"]),
                    product_code=str(row["FMaterialId.FNumber"]),
                    product_name=str(row.get("FMaterialId.FName", "")),
                    qty=remain,
                    due_hour=24 + idx * 8,
                    status="started" if str(row.get("FStatus")) == "4" else "released",
                )
            )

        bom = [
            BomItem(
                product_code=str(r["FMaterialId.FNumber"]),
                material_code=str(r["FTreeEntity_FChildItemId.FNumber"]),
                qty_per_unit=max(
                    0.0001, float(r.get("FNumerator", 1)) / max(1.0, float(r.get("FDominator", 1)))
                ),
            )
            for r in bom_rows
        ]

        stock_totals: dict[str, float] = {}
        for r in inv_rows:
            mat = str(r["FMaterialId.FNumber"])
            stock_totals[mat] = stock_totals.get(mat, 0.0) + float(r.get("FAvailableQty", 0))

        inventory = [
            InventoryItem(material_code=mat, on_hand=qty) for mat, qty in stock_totals.items()
        ]
        routings = extra_routings or []
        machines = sorted({step.machine_id for step in routings})

        return FactorySnapshot(
            snapshot_id="KINGDEE_LIVE_SNAPSHOT",
            source_system="kingdee_k3cloud",
            machines=machines,
            orders=orders,
            bom=bom,
            inventory=inventory,
            routings=routings,
        )
