"""Versioned, read-only XLSX import with source coordinates."""

import hashlib
import io
import zipfile
from pathlib import Path

from django.conf import settings
from django.db import transaction
from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell
from openpyxl.utils.cell import column_index_from_string

from .models import CauseReference, MasterQualityIssue, MasterVersion, StationReference, TrainReference


SHEETS = ("ศูนย์เหตุ", "ขบวนรถ", "จอรหัสสถานี")
TRAIN_BLOCKS = (("A", "B", "เหนือ"), ("D", "E", "อีสาน"), ("G", "H", "ตะวันออก"), ("J", "K", "ใต้"), ("M", "N", "แม่กลอง"))
STATION_BLOCKS = (("A", "B", "C", "เหนือ"), ("E", "F", "G", "อีสาน"), ("I", "J", "K", "ตะวันออก"), ("M", "N", "O", "ใต้"), ("Q", "R", "S", "มหาชัย/แม่กลอง"))


def _text(value):
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    value = str(value).strip()
    return value or None


def _safe_xlsx(data: bytes):
    if not data.startswith(b"PK\x03\x04") or len(data) > 20_000_000:
        raise ValueError("Only XLSX files up to 20 MB are accepted")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = archive.namelist()
            if len(names) > 2000 or sum(item.file_size for item in archive.infolist()) > 100_000_000:
                raise ValueError("XLSX archive exceeds safety limits")
            if any(name.startswith("/") or ".." in Path(name).parts or "vbaProject.bin" in name or name.startswith("xl/externalLinks/") for name in names):
                raise ValueError("XLSX has unsafe archive entries")
    except zipfile.BadZipFile as exc:
        raise ValueError("Invalid XLSX archive") from exc


def _merged_anchor(ws, coordinate):
    cell = ws[coordinate]
    if not isinstance(cell, MergedCell):
        return cell
    for region in ws.merged_cells.ranges:
        if coordinate in region:
            return ws.cell(region.min_row, region.min_col)
    return cell


def preview_master(data: bytes) -> tuple[MasterVersion, bool]:
    _safe_xlsx(data)
    file_hash = hashlib.sha256(data).hexdigest()
    existing = MasterVersion.objects.filter(file_hash=file_hash).first()
    if existing:
        return existing, False
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=False, data_only=False, keep_links=False)
    except Exception as exc:
        raise ValueError("Cannot parse XLSX") from exc
    if any(name not in workbook.sheetnames for name in SHEETS):
        raise ValueError("Master workbook must contain all three expected sheets")
    if any(workbook[name].max_row > limit for name, limit in (("ศูนย์เหตุ", 2000), ("ขบวนรถ", 50000), ("จอรหัสสถานี", 5000))):
        raise ValueError("Master workbook exceeds supported row limits")

    trains, stations, causes, issues = [], [], [], []

    def read(ws, coordinate, anchor=False):
        cell = _merged_anchor(ws, coordinate) if anchor else ws[coordinate]
        if cell.data_type == "f":
            issues.append(("FORMULA", "warning", ws.title, [coordinate], "Formula is not evaluated"))
            return None
        return _text(cell.value)

    train_ws = workbook["ขบวนรถ"]
    seen_train = {}
    for number_col, type_col, route in TRAIN_BLOCKS:
        for row in range(3, train_ws.max_row + 1):
            number = read(train_ws, f"{number_col}{row}")
            if number is None:
                continue
            train_type = read(train_ws, f"{type_col}{row}")
            cells = [f"{number_col}{row}", f"{type_col}{row}"]
            trains.append(TrainReference(train_no=number, route=route, train_type=train_type, source_sheet=train_ws.title, source_block=f"{number_col}:{type_col}", source_cells=cells))
            seen_train.setdefault(number, []).append((route, train_type, cells))
    for row in range(3, train_ws.max_row + 1):
        number = read(train_ws, f"P{row}")
        if number is None:
            continue
        route = read(train_ws, f"Q{row}")
        train_type = read(train_ws, f"R{row}")
        cells = [f"P{row}", f"Q{row}", f"R{row}"]
        trains.append(TrainReference(train_no=number, route=route, train_type=train_type, source_sheet=train_ws.title, source_block="P:R", source_cells=cells))
        seen_train.setdefault(number, []).append((route, train_type, cells))
        if route is None or train_type is None:
            issues.append(("TRAIN_INCOMPLETE", "warning", train_ws.title, cells, "Route or type is unknown; no forward fill"))
    for number, candidates in seen_train.items():
        known = {(route, train_type) for route, train_type, _ in candidates if route and train_type}
        if len(known) > 1:
            issues.append(("TRAIN_CONFLICT", "error", train_ws.title, [cell for _, _, cells in candidates for cell in cells], f"Conflicting references for train {number}"))

    station_ws = workbook["จอรหัสสถานี"]
    for abbreviation_col, name_col, code_col, route in STATION_BLOCKS:
        seen_anchors = set()
        for row in range(3, station_ws.max_row + 1):
            name_cell = _merged_anchor(station_ws, f"{name_col}{row}")
            if name_cell.column != column_index_from_string(name_col):
                issues.append(("STATION_MERGE_AMBIGUOUS", "warning", station_ws.title, [f"{name_col}{row}"], "Merged station name has an anchor in another column"))
                continue
            if name_cell.coordinate in seen_anchors:
                continue
            seen_anchors.add(name_cell.coordinate)
            name = read(station_ws, f"{name_col}{row}", anchor=True)
            if name is None:
                continue
            cells = [f"{abbreviation_col}{row}", f"{name_col}{row}", f"{code_col}{row}"]
            stations.append(StationReference(abbreviation=read(station_ws, cells[0], anchor=True), name_th=name, station_code=read(station_ws, cells[2], anchor=True), route=route, source_sheet=station_ws.title, source_cells=cells))

    cause_ws = workbook["ศูนย์เหตุ"]
    for row in range(7, 18):
        text_th = read(cause_ws, f"A{row}")
        if text_th:
            causes.append(CauseReference(kind="main", text_th=text_th, text_en=read(cause_ws, f"B{row}"), source_sheet=cause_ws.title, source_cells=[f"A{row}", f"B{row}"]))
    for row in range(8, cause_ws.max_row + 1):
        text_th = read(cause_ws, f"E{row}")
        if text_th:
            causes.append(CauseReference(kind="detail", group_code=read(cause_ws, f"D{row}", anchor=True), text_th=text_th, text_en=read(cause_ws, f"F{row}"), source_sheet=cause_ws.title, source_cells=[f"D{row}", f"E{row}", f"F{row}"]))

    object_dir = settings.BASE_DIR / "private" / "master"
    object_dir.mkdir(parents=True, exist_ok=True)
    object_path = object_dir / f"{file_hash}.xlsx"
    if not object_path.exists():
        object_path.write_bytes(data)
    with transaction.atomic():
        version, created = MasterVersion.objects.get_or_create(file_hash=file_hash, defaults={
            "object_key": f"master/{file_hash}.xlsx", "parser_version": "2.0",
            "quality_summary": {"trains": len(trains), "stations": len(stations), "causes": len(causes), "issues": len(issues)},
        })
        if not created:
            return version, False
        for collection in (trains, stations, causes):
            for item in collection:
                item.version = version
            collection[0].__class__.objects.bulk_create(collection, batch_size=1000) if collection else None
        MasterQualityIssue.objects.bulk_create([
            MasterQualityIssue(version=version, code=code, severity=severity, source_sheet=sheet, source_cells=cells, detail=detail)
            for code, severity, sheet, cells, detail in issues
        ])
    return version, True


def activate_master(version_id, expected_active_id, acknowledge_conflicts=False):
    with transaction.atomic():
        versions = list(MasterVersion.objects.select_for_update().order_by("id"))
        current = next((item for item in versions if item.status == "active"), None)
        if (current.id if current else None) != expected_active_id:
            raise ValueError("Active master changed; refresh preview")
        target = next((item for item in versions if item.id == version_id), None)
        if target is None:
            raise ValueError("Master version not found")
        if target.issues.filter(severity="error").exists() and not acknowledge_conflicts:
            raise ValueError("Master conflicts require explicit review")
        if current and current.id != target.id:
            current.status = "retired"
            current.save(update_fields=["status"])
        target.status = "active"
        target.save(update_fields=["status"])
        return target
