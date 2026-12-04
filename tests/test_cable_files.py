"""File-level planning contract for the local pilot's editable input formats."""

from __future__ import annotations

import io
from datetime import datetime
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook

from aps_agent_foundry.connectors.cable_files import (
    MAX_UPLOAD_BYTES,
    load_cable_input,
    load_cable_sample,
    template_bytes,
)


def edit_workbook(sheet: str, address: str, value: object) -> bytes:
    book = load_workbook(io.BytesIO(template_bytes("xlsx")))
    book[sheet][address] = value
    out = io.BytesIO()
    book.save(out)
    book.close()
    return out.getvalue()


@pytest.mark.parametrize("extension", ["xlsx", "zip"])
def test_template_reimports_same_snapshot(extension: str) -> None:
    loaded = load_cable_input(template_bytes(extension), f"导入.{extension}")
    assert loaded == load_cable_sample()
    assert loaded.frozen_tasks[0].end_min == 45
    assert next(m for m in loaded.inventory if m.material_code == "CORE-B").arrival_min == 45


def test_custom_excel_due_and_hash() -> None:
    data = edit_workbook("订单", "E2", datetime(2026, 6, 1, 7, 30))
    updated = load_cable_input(data, "edit.xlsx")
    assert updated.orders[0].due_min == -30
    assert updated.snapshot_id != load_cable_sample().snapshot_id
    assert updated.snapshot_id == load_cable_input(data, "renamed.xlsx").snapshot_id


@pytest.mark.parametrize(
    ("sheet", "cell", "value", "message"),
    [
        ("订单", "C3", 0, r"订单 第 3 行 CBL-02 订单米数"),
        ("订单", "A3", "CBL-01", r"订单 第 3 行 CBL-01.*主键重复"),
        ("订单", "E2", "2026-06-01", r"订单 第 2 行 CBL-01.*承诺交期"),
        ("库存", "D3", "", r"库存 第 3 行 CORE-B.*确认到料时间"),
        ("库存", "E3", "kg", r"库存 第 3 行 CORE-B.*单位"),
        ("冻结", "F2", "2026-06-01 07:59", r"冻结 第 2 行 CBL-01"),
    ],
)
def test_invalid_cell_reports_its_source(
    sheet: str, cell: str, value: object, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        load_cable_input(edit_workbook(sheet, cell, value), "现场.xlsx")


def test_upload_diagnostics() -> None:
    with pytest.raises(ValueError, match="4 MiB"):
        load_cable_input(b"A" * (MAX_UPLOAD_BYTES + 1), "bad.zip")
    with pytest.raises(ValueError, match="格式"):
        load_cable_input(b"not an archive", "bad.xlsx")
    data = io.BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr("orders.csv", "")
    with pytest.raises(ValueError, match="缺少 时间基准.csv"):
        load_cable_input(data.getvalue(), "incomplete.zip")
