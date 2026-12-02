"""Per-recorder monthly Word reports from the owner's all-row source snapshots."""
import hashlib
import re
import uuid
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from app.imports.services import canonical_hash
from app.employees.shifts import report_schedule
from .models import MonthlyWordReport
from .monthly import BANGKOK, latest_captures, month_label, records_for
from .monthly_word_detail import assign_records, detail_groups
from .monthly_word_text import TEXT_POLICY_VERSION

FULL_NAMES = {
    "เจมส์": "นายชัชนันท์ ไชยยะ",
    "ตั้ง": "นายยุทธนา ภูมิ่งเดือน",
    "ปอนด์": "นายธนภัทร ลาเลิศ",
    "บังนัน": "นายอนันต์ สาและ",
    "เคณ": "นายภูวณัฐ ชูสุวรรณ์",
}
SHIFTS = {"1": "23:00–08:00 น.", "2": "07:00–16:00 น.",
          "3": "15:00–24:00 น.", "4": "08:30–17:30 น."}
ROUTES = ["เหนือ", "ตะวันออกเฉียงเหนือ", "ใต้", "ตะวันออก", "วงเวียนใหญ่ - มหาชัย", "บ้านแหลม - แม่กลอง"]
ROUTE_ALIASES = {"อีสาน": ROUTES[1], "มหาชัย": ROUTES[4], "แม่กลอง": ROUTES[5]}
GROUPS = ["ออกต้นทางล่าช้า/เทียบช้า/รอรถหมุนเวียน", "รถจักร/รถพ่วงขัดข้องขณะทำขบวน",
          "ขบวนรถชนคน/สัตว์/ยานพาหนะ", "ภัยธรรมชาติ/อุบัติเหตุใหญ่",
          "รอทาง/ปิดทาง/ขบวนรถอื่นกีดขวาง", "เหตุด้านการโดยสาร/เดินรถ/สินค้าห่อวัตถุ"]
TEMPLATE_VERSION = "monthly-owner-template-7"
INVALID_DEVELOPMENT_LAYOUTS = {"monthly-owner-template-1", "monthly-owner-template-2", "monthly-owner-template-3"}
TEMPLATE_SHA256 = "4557378f10b8a59fc00d08bdf2eefa20097ca8ba4ad210e352072496b584c170"


def word_source(month, recorder="", now=None):
    now = now or timezone.now()
    capture = latest_captures(now).get(month)
    today = timezone.localdate(now, timezone=BANGKOK)
    all_records = records_for(capture, through=today)
    names = sorted({r["recorder"] for r in all_records})
    selected = recorder if recorder in names else ""
    rows_by_number = {r["row"]: r for r in capture.rows} if capture else {}
    records = []
    for record in all_records:
        if record["recorder"] != selected:
            continue
        record = dict(record)
        cells = rows_by_number[record["row"]]["cells"]
        record["raw_time"] = cells.get(capture.schema[record["channel"] + "_time"], "")
        record["key"] = f"{record['channel']}:{record['row']}"
        record["raw_group"] = cells.get(capture.schema["group"], "").strip()
        record["raw_route"] = cells.get(capture.schema["route"], "").strip()
        record["mapped_route"] = ROUTE_ALIASES.get(record["raw_route"], record["raw_route"])
        records.append(record)
    counts = Counter(r["channel"] for r in records)
    matrix = Counter((r["raw_group"], r["mapped_route"]) for r in records if r["channel"] == "PID")
    summary_rows = [{"code": str(i), "label": label, "values": [matrix[str(i), route] for route in ROUTES],
                     "total": sum(matrix[str(i), route] for route in ROUTES)} for i, label in enumerate(GROUPS, 1)]
    totals = [sum(matrix[str(i), route] for i in range(1, 7)) for route in ROUTES]
    grouped = defaultdict(Counter)
    for r in records:
        grouped[r["day"]][r["channel"]] += 1
    days = [{"value": day, "label": f"{date.fromisoformat(day).day} {month_label(month)}",
             "pid": c["PID"], "tts": c["TTS"]} for day, c in sorted(grouped.items())]
    excluded = Counter()
    if capture and selected:
        for row in capture.rows:
            if row["cells"].get(capture.schema["name"], "").strip() != selected:
                continue
            if row["date"] is None:
                excluded["unknown_date"] += 1
            elif date.fromisoformat(row["date"]).replace(day=1) != month:
                excluded["outside_month"] += 1
            elif date.fromisoformat(row["date"]) > today:
                excluded["future_date"] += 1
    return {"capture": capture, "month_value": month.strftime("%Y-%m"), "label": month_label(month),
            "month": month, "names": names, "recorder": selected, "full_name": FULL_NAMES.get(selected, ""),
            "records": records, "days": days, "pid": counts["PID"], "tts": counts["TTS"],
            "summary_rows": summary_rows, "route_headers": ROUTES, "totals": totals,
            "classified_pid": sum(totals), "unclassified_pid": counts["PID"] - sum(totals),
            "excluded": dict(excluded), "shifts": SHIFTS.items(), "current": month == today.replace(day=1),
            "shift_schedule": report_schedule(month, selected)}


def make_manifest(source, full_name, assignments, overrides=None):
    if not source["capture"] or not source["recorder"] or not source["records"]:
        raise ValueError("เลือกผู้บันทึกที่มีข้อมูลในเดือนนี้")
    full_name = FULL_NAMES.get(source["recorder"]) or full_name.strip()
    if not full_name or len(full_name) > 255 or re.search(r"[\x00-\x1f]", full_name):
        raise ValueError("กรุณาระบุชื่อจริงสำหรับรายงาน")
    overrides = overrides or {}
    assigned_records = assign_records(source, assignments, overrides)
    cap = source["capture"]
    manifest = {"version": TEMPLATE_VERSION, "template_sha256": TEMPLATE_SHA256,
            "capture": str(cap.id), "source_hash": cap.source_hash, "read_at": cap.read_at.isoformat(),
            "source": {"spreadsheet_id": cap.spreadsheet_id, "sheet_id": cap.sheet_id, "title": cap.title},
            "month": source["month_value"], "label": source["label"], "recorder": source["recorder"],
            "full_name": full_name, "assignments": assignments, "overrides": overrides, "shift_times": SHIFTS,
            "date_policy": "source_calendar_date", "records": assigned_records,
            "duplicate_policy": "keep_all_source_rows_no_time_filter",
            "summary_rows": source["summary_rows"], "totals": source["totals"],
            "pid": source["pid"], "tts": source["tts"], "classified_pid": source["classified_pid"],
            "unclassified_pid": source["unclassified_pid"], "excluded": source["excluded"],
            "unassigned_days": len({r["day"] for r in assigned_records if r["shift"] is None}),
            "unassigned_records": sum(r["shift"] is None for r in assigned_records), "current": source["current"]}
    if source.get("shift_schedule"):
        manifest["shift_schedule"] = source["shift_schedule"]
    manifest["text_policy_version"] = TEXT_POLICY_VERSION
    manifest["detail_groups"] = detail_groups(assigned_records, source["label"], SHIFTS)
    return manifest


def report_path(report):
    base = Path(getattr(settings, "MONTHLY_WORD_STORAGE", Path(settings.BASE_DIR) / "private" / "monthly-word"))
    path = (base / report.file_key).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError("Invalid report path")
    return path


def create_word_report(source, full_name, assignments, expected_capture, overrides=None, expected_schedule=None):
    from .monthly_word_render import render_word
    cap = source["capture"]
    if cap is None or str(cap.id) != expected_capture:
        raise ValueError("ชุดข้อมูลเปลี่ยนแล้ว กรุณาเปิดตัวอย่างล่าสุดก่อนสร้างรายงาน")
    schedule_id = (source.get("shift_schedule") or {}).get("revision_id", "")
    current_schedule_id = (report_schedule(source["month"], source["recorder"]) or {}).get("revision_id", "")
    if current_schedule_id != schedule_id or (expected_schedule is not None and expected_schedule != schedule_id):
        raise ValueError("ตารางผลัดเปลี่ยนแล้ว กรุณาเปิดตัวอย่างล่าสุดก่อนสร้างรายงาน")
    manifest = make_manifest(source, full_name, assignments, overrides)
    digest = canonical_hash(manifest)
    with transaction.atomic():
        # Serialize duplicate clicks for the same immutable capture.
        type(cap).objects.select_for_update().get(pk=cap.pk)
        old = MonthlyWordReport.objects.filter(manifest_hash=digest).first()
        if old:
            return old
        report = MonthlyWordReport(id=uuid.uuid4(), capture=cap, recorder=source["recorder"],
                    full_name=manifest["full_name"], generated_at=timezone.now(), template_version=TEMPLATE_VERSION,
                    manifest=manifest, manifest_hash=digest)
        report.file_key = f"{report.id}.docx"
        content = render_word(manifest, report.id, report.generated_at)
        path = report_path(report)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(content)
        report.checksum = hashlib.sha256(content).hexdigest()
        report.save(force_insert=True)
    return report
