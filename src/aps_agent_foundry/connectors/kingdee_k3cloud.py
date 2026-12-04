"""Read-only Kingdee K/3 Cloud WebAPI collector with automatic pagination."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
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
        if page_size < 1:
            raise ValueError("page_size must be positive")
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

            for offset, row in enumerate(rows, start=start_row + 1):
                if not isinstance(row, list) or len(row) != len(field_keys):
                    raise ValueError(f"{form_id} 第 {offset} 行：返回列数与 FieldKeys 不一致")
                all_records.append(dict(zip(field_keys, row, strict=True)))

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
                "FEntryId",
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

    def load_snapshot(
        self,
        extra_routings: list[RoutingStep] | None = None,
        *,
        planning_origin: datetime | None = None,
    ) -> FactorySnapshot:
        """
        Collect Kingdee MO/BOM/Inventory data and normalize into a `FactorySnapshot`.

        Because many factories maintain machine capacities outside Kingdee (`ENG_Route`),
        callers may pass supplemental `extra_routings` parsed from MES or workshop Excel.
        """
        mo_rows = self.fetch_mo_rows()
        bom_rows = self.fetch_bom_rows()
        inv_rows = self.fetch_inventory_rows()

        china_zone = timezone(timedelta(hours=8))
        origin = planning_origin if planning_origin is not None else datetime.now(china_zone)
        if origin.tzinfo is None:
            raise ValueError("planning_origin 必须包含时区")
        origin = origin.astimezone(china_zone).replace(minute=0, second=0, microsecond=0)
        orders: list[ProductionOrder] = []
        seen: set[str] = set()
        for index, row in enumerate(mo_rows, 1):
            label = f"PRD_MO 第 {index} 行 {row.get('FBillNo', '')}"
            required_ids = ("FBillNo", "FEntryId", "FMaterialId.FNumber")
            for field in required_ids:
                if row.get(field) is None or not str(row[field]).strip():
                    raise ValueError(f"{label}：缺少 {field}")
            try:
                planned = Decimal(str(row.get("FQty")))
                finished = Decimal(str(row.get("FStockInQuaAuxQty")))
                if (
                    not planned.is_finite()
                    or not finished.is_finite()
                    or min(planned, finished) < 0
                ):
                    raise ValueError("数量必须为有限非负值")
                remaining = planned - finished
            except (InvalidOperation, ValueError) as exc:
                raise ValueError(f"{label}：FQty / FStockInQuaAuxQty 数量无效") from exc
            if remaining <= 0:
                continue
            if remaining != remaining.to_integral_value():
                raise ValueError(f"{label}：请换算到整数排产单位后再导入")
            try:
                due = datetime.fromisoformat(str(row.get("FPlanFinishDate")))
            except ValueError as exc:
                raise ValueError(f"{label}：FPlanFinishDate 缺失或无效") from exc
            if due.tzinfo is None:
                due = due.replace(tzinfo=china_zone)
            key = f"{row['FBillNo']}#{row['FEntryId']}"
            if key in seen:
                raise ValueError(f"{label}：重复工单行 {key}")
            seen.add(key)
            orders.append(
                ProductionOrder(
                    order_id=key,
                    product_code=str(row["FMaterialId.FNumber"]),
                    product_name=str(row.get("FMaterialId.FName", "")),
                    qty=int(remaining),
                    due_hour=int((due - origin).total_seconds() // 3600),
                    status="started" if str(row.get("FStatus")) == "4" else "released",
                )
            )

        bom = []
        for index, row in enumerate(bom_rows, 1):
            product = row.get("FMaterialId.FNumber")
            material = row.get("FTreeEntity_FChildItemId.FNumber")
            try:
                numerator = Decimal(str(row.get("FNumerator")))
                denominator = Decimal(str(row.get("FDominator")))
                if not product or not material:
                    raise ValueError("缺少母件或子件物料编码")
                if (
                    not numerator.is_finite()
                    or not denominator.is_finite()
                    or min(numerator, denominator) <= 0
                ):
                    raise ValueError("BOM 单耗分子、分母必须为正数")
                bom.append(
                    BomItem(
                        product_code=str(product),
                        material_code=str(material),
                        qty_per_unit=float(numerator / denominator),
                    )
                )
            except (InvalidOperation, ValueError, OverflowError) as exc:
                raise ValueError(
                    f"ENG_BOM 第 {index} 行：请核对物料编码、FNumerator 和 FDominator"
                ) from exc

        stock_totals: dict[str, float] = {}
        for index, row in enumerate(inv_rows, 1):
            mat = row.get("FMaterialId.FNumber")
            try:
                qty = Decimal(str(row.get("FAvailableQty")))
                if not mat or not qty.is_finite() or qty < 0:
                    raise ValueError("缺少物料或可用库存无效")
                stock_totals[str(mat)] = stock_totals.get(str(mat), 0.0) + float(qty)
            except (InvalidOperation, ValueError, OverflowError) as exc:
                raise ValueError(
                    f"STK_Inventory 第 {index} 行：请核对物料编码和 FAvailableQty"
                ) from exc

        inventory = [
            InventoryItem(material_code=mat, on_hand=qty) for mat, qty in stock_totals.items()
        ]
        routings = extra_routings or []
        machines = sorted({step.machine_id for step in routings})

        snapshot = FactorySnapshot(
            snapshot_id="pending",
            source_system="kingdee_k3cloud",
            machines=machines,
            orders=orders,
            bom=bom,
            inventory=inventory,
            routings=routings,
        )
        payload = snapshot.model_dump(mode="json", exclude={"snapshot_id"})
        payload["planning_origin"] = origin.isoformat()
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        identifier = f"K3-{origin:%Y%m%dT%H%M%z}-{digest[:16]}"
        return snapshot.model_copy(update={"snapshot_id": identifier})
