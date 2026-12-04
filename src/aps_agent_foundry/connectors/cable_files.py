"""Local, equivalent XLSX and CSV-ZIP snapshots for the cable pilot."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections.abc import Iterable, Iterator
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import ParseError
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import ValidationError

from aps_agent_foundry.config import get_default_data_dir
from aps_agent_foundry.schemas import (
    CableBomItem,
    CableFreeze,
    CableInventory,
    CableOrder,
    CableRecord,
    CableRouting,
    CableSnapshot,
    MachineWindow,
)

MAX_UPLOAD_BYTES = 4 * 1024 * 1024
MAX_EXPANDED_BYTES = 16 * 1024 * 1024
MAX_ROWS = 10000
LOCAL_ZONE = timezone(timedelta(hours=8))
# Import and both templates use the same field dictionary.
COLUMNS = {
    "时间基准": {"排程零点": "origin"},
    "订单": {
        "订单行": "order_id",
        "规格": "product_code",
        "订单米数": "quantity_m",
        "单盘米数": "reel_m",
        "承诺交期": "due_min",
        "优先级": "priority",
    },
    "物料清单": {
        "规格": "product_code",
        "物料": "material_code",
        "每米单耗": "qty_per_m",
        "单位": "unit",
    },
    "库存": {
        "物料": "material_code",
        "现货": "on_hand",
        "确认在途": "incoming_qty",
        "确认到料时间": "arrival_min",
        "单位": "unit",
    },
    "工艺": {
        "规格": "product_code",
        "工序序号": "step_seq",
        "工序名称": "process_name",
        "机台": "machine_id",
        "米每分钟": "speed_m_per_min",
        "准备换型分钟": "setup_min",
    },
    "班次": {"机台": "machine_id", "开始时间": "start_min", "结束时间": "end_min"},
    "冻结": {
        "订单行": "order_id",
        "盘号": "reel_no",
        "工序序号": "step_seq",
        "机台": "machine_id",
        "开始时间": "start_min",
        "结束时间": "end_min",
    },
}
# A row can be identified independently of its position in the workbook.
TABLES: dict[str, tuple[str, type[CableRecord], tuple[str, ...]]] = {
    "订单": ("orders", CableOrder, ("order_id",)),
    "物料清单": ("bom", CableBomItem, ("product_code", "material_code")),
    "库存": ("inventory", CableInventory, ("material_code",)),
    "工艺": ("routings", CableRouting, ("product_code", "step_seq", "machine_id")),
    "班次": ("shifts", MachineWindow, ("machine_id", "start_min", "end_min")),
    "冻结": ("frozen_tasks", CableFreeze, ("order_id", "reel_no", "step_seq")),
}


def _records(sheet: str, rows: Iterable[Iterable[Any]]) -> Iterator[tuple[int, dict[str, Any]]]:
    iterator = iter(rows)
    header = [str(v or "").strip() for v in next(iterator, ())]
    if len(header) != len(set(header)) or set(header) != set(COLUMNS[sheet]):
        raise ValueError(f"{sheet} 第 1 行：表头应包含 {', '.join(COLUMNS[sheet])}")
    for index, row in enumerate(iterator, 2):
        if index > MAX_ROWS + 1:
            raise ValueError(f"{sheet} 超出 {MAX_ROWS} 行导入上限")
        values = list(row)
        if not any(v is not None and str(v).strip() for v in values):
            continue
        if len(values) > len(header) and any(v not in ("", None) for v in values[len(header) :]):
            raise ValueError(f"{sheet} 第 {index} 行：存在无表头的值")
        values.extend([None] * (len(header) - len(values)))
        yield (
            index,
            {COLUMNS[sheet][name]: value for name, value in zip(header, values, strict=False)},
        )


def _time(value: Any, field: str) -> datetime:
    if isinstance(value, date) and not isinstance(value, datetime):
        raise ValueError(f"{field} 需要填写具体时分")
    if not isinstance(value, datetime):
        value = str(value or "").strip()
        if len(value) <= 10:
            raise ValueError(f"{field} 需要日期及时间，例如 2026-06-01 08:00")
        try:
            value = datetime.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"{field} 不是有效日期时间") from exc
    localized = value if value.tzinfo else value.replace(tzinfo=LOCAL_ZONE)
    if localized.second or localized.microsecond:
        raise ValueError(f"{field} 必须精确到整分钟")
    return localized.astimezone(LOCAL_ZONE)


def _parse(tables: dict[str, Iterable[Iterable[Any]]]) -> CableSnapshot:
    missing = set(COLUMNS) - tables.keys()
    if missing:
        raise ValueError(f"缺少必需表：{', '.join(sorted(missing))}")
    meta = list(_records("时间基准", tables["时间基准"]))
    if len(meta) != 1:
        raise ValueError("时间基准：请填写一行排程零点")
    origin = _time(meta[0][1]["origin"], f"时间基准 第 {meta[0][0]} 行 排程零点")
    payload: dict[str, Any] = {"origin": origin}
    material_units: dict[str, str] = {}
    for sheet, (attribute, model, key_fields) in TABLES.items():
        keys: set[tuple[Any, ...]] = set()
        parsed = []
        for index, values in _records(sheet, tables[sheet]):
            label = f"{sheet} 第 {index} 行 {values.get('order_id') or values.get('product_code') or values.get('material_code') or ''}"
            try:
                for title, field in COLUMNS[sheet].items():
                    if isinstance(values[field], bool):
                        raise ValueError(f"{title} 需要具体的文本或数值")
                    if isinstance(values[field], str) and values[field].startswith("="):
                        raise ValueError(f"{title} 包含公式，请粘贴计算后的值")
                    if field not in ("start_min", "end_min", "due_min", "arrival_min"):
                        continue
                    if field == "arrival_min" and values[field] in (None, ""):
                        if float(values["incoming_qty"] or 0) != 0:
                            raise ValueError("确认在途数量大于 0 时须填写确认到料时间")
                        values[field] = 0
                    else:
                        elapsed = _time(values[field], title) - origin
                        values[field] = int(elapsed.total_seconds() // 60)
                record = model.model_validate(values)
                if isinstance(record, (CableBomItem, CableInventory)):
                    unit = material_units.setdefault(record.material_code, record.unit)
                    if unit != record.unit:
                        raise ValueError(f"物料 {record.material_code} 单位与 {unit} 不一致")
                key = tuple(getattr(record, field) for field in key_fields)
                if key in keys:
                    raise ValueError(f"主键重复 {key}")
                keys.add(key)
            except ValidationError as exc:
                issue = exc.errors()[0]
                reverse = {v: k for k, v in COLUMNS[sheet].items()}
                field = str(issue["loc"][0]) if issue["loc"] else ""
                raise ValueError(f"{label} {reverse.get(field, field)}：{issue['msg']}") from exc
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{label}：{exc}") from exc
            parsed.append(record)
        payload[attribute] = parsed

    snapshot = CableSnapshot(snapshot_id="pending", **payload)
    canonical = snapshot.model_dump(mode="json", exclude={"snapshot_id"})
    digest = hashlib.sha256(
        json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()
    return snapshot.model_copy(update={"snapshot_id": f"CABLE-{digest[:16]}"})


def _check_archive(archive: ZipFile) -> None:
    entries = archive.infolist()
    if len(entries) > 150 or sum(info.file_size for info in entries) > MAX_EXPANDED_BYTES:
        raise ValueError("文件解压后过大或条目过多")
    if any(info.flag_bits & 1 for info in entries):
        raise ValueError("请上传未加密的文件")
    if len({info.filename for info in entries}) != len(entries):
        raise ValueError("压缩包内文件名重复")


def load_cable_input(data: bytes, filename: str) -> CableSnapshot:
    """Read local tables atomically without writing any uploaded content to disk."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("文件超过 4 MiB")
    suffix = Path(filename).suffix.lower()
    if suffix not in {".xlsx", ".zip"}:
        raise ValueError("请选择 Excel (.xlsx) 或包含全套 CSV 的 ZIP 文件")
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            _check_archive(archive)
            if suffix == ".zip":
                tables = {}
                for sheet in COLUMNS:
                    member = f"{sheet}.csv"
                    if member not in archive.namelist():
                        raise ValueError(f"压缩包根目录缺少 {member}")
                    text = archive.read(member).decode("utf-8-sig")
                    tables[sheet] = csv.reader(io.StringIO(text, newline=""), strict=True)
                return _parse(tables)
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
        try:
            worksheets = {}
            for sheet in COLUMNS:
                if sheet in book.sheetnames:
                    ws = book[sheet]
                    # Ignore stale range metadata saved by older spreadsheet applications.
                    ws.reset_dimensions()
                    worksheets[sheet] = ws.values
            return _parse(worksheets)
        finally:
            book.close()
    except UnicodeDecodeError as exc:
        raise ValueError("CSV 文件需要使用 UTF-8 编码") from exc
    except (BadZipFile, KeyError, OSError, ParseError, csv.Error) as exc:
        raise ValueError("文件损坏或格式与扩展名不符") from exc


def _sample_tables() -> dict[str, list[list[str]]]:
    directory = get_default_data_dir() / "cable"
    tables = {}
    for sheet in COLUMNS:
        with (directory / f"{sheet}.csv").open(encoding="utf-8", newline="") as stream:
            tables[sheet] = list(csv.reader(stream))
    return tables


def load_cable_sample() -> CableSnapshot:
    return _parse(_sample_tables())


def template_bytes(format: str) -> bytes:
    """Build both editable formats from the same anonymised source rows."""
    tables = _sample_tables()
    buffer = io.BytesIO()
    if format == "zip":
        with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
            for sheet, rows in tables.items():
                text = io.StringIO(newline="")
                csv.writer(text).writerows(rows)
                archive.writestr(f"{sheet}.csv", text.getvalue().encode("utf-8-sig"))
    elif format == "xlsx":
        book = Workbook()
        book.remove(book.active)
        for sheet, rows in tables.items():
            ws = book.create_sheet(sheet)
            ws.append(rows[0])
            for row in rows[1:]:
                excel_row: list[Any] = []
                for title, value in zip(rows[0], row, strict=True):
                    field = COLUMNS[sheet][title]
                    if field in ("due_min", "arrival_min", "start_min", "end_min") and value:
                        excel_row.append(_time(value, title).replace(tzinfo=None))
                    elif field in ("speed_m_per_min", "qty_per_m", "on_hand", "incoming_qty"):
                        excel_row.append(float(value))
                    elif field in (
                        "quantity_m",
                        "reel_m",
                        "step_seq",
                        "reel_no",
                        "priority",
                        "setup_min",
                    ):
                        excel_row.append(int(value))
                    else:
                        excel_row.append(value or None)
                ws.append(excel_row)
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col, cell in enumerate(ws[1], 1):
                cell.fill = PatternFill("solid", fgColor="164B55")
                cell.font = Font(color="FFFFFF", bold=True)
                cell.alignment = Alignment(horizontal="center")
                width = max(len(str(row[col - 1])) for row in rows)
                ws.column_dimensions[get_column_letter(col)].width = max(16, width + 3)
        book.save(buffer)
        book.close()
    else:
        raise ValueError("模板格式应为 xlsx 或 zip")
    return buffer.getvalue()
