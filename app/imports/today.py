"""Today's imported source rows and local acknowledgement workflow."""
import hashlib
import json
import re

from django.db import transaction

from app.masterdata.models import CauseReference, MasterVersion
from app.masterdata.train_lookup import active_master, assess_route, reference_index, train_numbers

from .models import ImportBatch, SavedSheetRow
from .latest import latest_row_snapshots
from .source_config import current_source
from .selection import matches_operator_day
from .selection import bangkok_today
from app.validation.services import parse_record_date

CAUSE_FALLBACK = {
    "1": "ออกต้นทางล่าช้า / เทียบช้า / รอรถหมุนเวียน / สับเปลี่ยน",
    "2": "รถจักรหรือรถพ่วงขัดข้องขณะทำขบวน",
    "3": "ขบวนรถชนคน สัตว์ หรือยานพาหนะ",
    "4": "ภัยธรรมชาติหรืออุบัติเหตุใหญ่",
    "5": "รอทาง / รอหลีก / ขบวนรถอื่นกีดขวาง",
    "6": "เหตุด้านการโดยสาร เดินรถ หรือสินค้าห่อวัตถุ",
}


SOURCE_SPREADSHEET_ID = "1gOQbczq_HBKzppOdNRxcgegCKAcBA3NPG-kWoKcZB24"
SOURCE_SHEET_ID = 674540540


def _hash(cells):
    return hashlib.sha256(json.dumps({k: cells.get(k) for k in "ABCDEFGH"}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _parse_date(value):
    return parse_record_date(value)[0]


def _master():
    return MasterVersion.objects.filter(status="active").first() or MasterVersion.objects.order_by("-imported_at").first()


def cause_groups():
    result = dict(CAUSE_FALLBACK)
    master = _master()
    if master:
        for item in CauseReference.objects.filter(version=master, kind="detail").only("group_code"):
            match = re.search(r"\((\d)\)\s*(.*)", re.sub(r"\s+", " ", item.group_code or ""))
            if match and match.group(1) in result:
                result[match.group(1)] = match.group(2)
    return result


def today_rows(employee, target_date=None):
    target_date = target_date or bangkok_today()
    source = current_source()
    if source is None:
        return {}, []
    batch = ImportBatch.objects.select_related("mapping", "source").filter(
        source__spreadsheet_id=source.spreadsheet_id, source__is_mock=False,
        sheet_id=source.sheet_id, status="staged",
    ).order_by("-completed_at", "-started_at").first()
    if batch is None:
        return {}, []
    payload = {
        "spreadsheet_id": batch.source.spreadsheet_id,
        "sheet_id": batch.sheet_id,
        "sheet_title": batch.mapping.sheet_title_observed,
        "read_at": batch.completed_at,
        "source_url_template": f"https://docs.google.com/spreadsheets/d/{batch.source.spreadsheet_id}/edit#gid={batch.sheet_id}&range=A{{row}}:H{{row}}",
    }
    rows = []
    saved = {(item.row_number): item for item in SavedSheetRow.objects.filter(spreadsheet_id=payload["spreadsheet_id"], sheet_id=payload["sheet_id"], employee=employee, status="saved")}
    for item in sorted(latest_row_snapshots(payload["spreadsheet_id"], payload["sheet_id"]).values(), key=lambda row: row.row_number):
        cells = {key: item.formatted_cells.get(key, "") for key in "ABCDEFGH"}
        if not matches_operator_day(cells, employee, target_date):
            continue
        source_hash = _hash(cells)
        saved_item = saved.get(item.row_number)
        rows.append({"row_number": item.row_number, "cells": cells, "source_hash": source_hash, "saved": bool(saved_item and saved_item.source_hash == source_hash), "changed": bool(saved_item and saved_item.source_hash != source_hash), "source_url": f"https://docs.google.com/spreadsheets/d/{batch.source.spreadsheet_id}/edit#gid={batch.sheet_id}&range=A{item.row_number}:H{item.row_number}", "cause_description": cause_groups().get(str(cells.get("G")), "ไม่ทราบกลุ่มสาเหตุ")})
    master = active_master()
    numbers = {number for row in rows for number in train_numbers(row["cells"].get("D"))}
    references = reference_index(master, numbers)
    for row in rows:
        row["route_check"] = assess_route(row["cells"].get("D"), row["cells"].get("H"), references=references, master_available=master is not None)
    rows.sort(key=lambda row: (row["saved"], -(int(row["cells"]["C"]) if str(row["cells"].get("C") or "").isdigit() else -1)))
    return payload, rows


class StaleTodayRow(Exception):
    pass


@transaction.atomic
def save_today_row(employee, row_number, expected_hash=None, confirm=False):
    payload, rows = today_rows(employee)
    row = next((item for item in rows if item["row_number"] == int(row_number)), None)
    if not row:
        raise ValueError("ไม่พบแถวนี้ในข้อมูลที่นำเข้าของวันนี้")
    current = SavedSheetRow.objects.select_for_update().filter(spreadsheet_id=payload["spreadsheet_id"], sheet_id=payload["sheet_id"], row_number=row["row_number"], employee=employee, status="saved").order_by("-revision_no").first()
    if expected_hash and expected_hash != row["source_hash"]:
        raise StaleTodayRow("ข้อมูลที่นำเข้าเปลี่ยนจากหน้าที่เปิดอยู่ กรุณาอ่านใหม่ก่อนบันทึก")
    if current and current.source_hash != row["source_hash"] and not confirm:
        raise StaleTodayRow("แถวนี้ถูกแก้ไขใน Google Sheets หลังการบันทึกล่าสุด ต้องยืนยันก่อนบันทึก revision ใหม่")
    if current and current.source_hash == row["source_hash"]:
        return current
    if current:
        current.status = "superseded"
        current.save(update_fields=["status"])
        revision = current.revision_no + 1
    else:
        revision = 1
    return SavedSheetRow.objects.create(spreadsheet_id=payload["spreadsheet_id"], sheet_id=payload["sheet_id"], row_number=row["row_number"], employee=employee, record_date=_parse_date(row["cells"].get("B")), source_hash=row["source_hash"], raw_cells=row["cells"], revision_no=revision)
