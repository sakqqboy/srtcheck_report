"""Deterministic validation; issues are evidence, never source edits."""

import re
from datetime import date

from django.db import transaction
from django.utils import timezone

from app.employees.models import EmployeeAlias
from app.masterdata.models import MasterVersion, TrainReference
from app.masterdata.train_lookup import train_numbers

from .models import ValidationIssue, ValidationRun


DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
TRAIN_PATTERN = re.compile(r"(?:ขบวน(?:รถ)?|ข\.)\s*(\d+(?:\s*/\s*\d+)*)")
TIME_PATTERN = re.compile(r"(?<!\d)(\d{1,2})[:.](\d{2})(?!\d)")
RULE_VERSION = "local-proposed-2"


def normalize(value):
    return str(value or "").translate(DIGITS).strip()


def parse_record_date(value):
    text = normalize(value)
    if not text:
        return None, "missing_date"
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if match:
        year, month, day = map(int, match.groups())
    else:
        match = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", text)
        if not match:
            return None, "unsupported_or_ambiguous_date"
        day, month, year = map(int, match.groups())
    if 2400 <= year <= 2800:
        year -= 543
    try:
        return date(year, month, day), None
    except ValueError:
        return None, "invalid_calendar_date"


def extract_subject_trains(value):
    match = TRAIN_PATTERN.search(normalize(value))
    if not match:
        return []
    return [part.strip() for part in match.group(1).split("/")]


def parse_times(value):
    text = normalize(value)
    matches = list(TIME_PATTERN.finditer(text))
    parsed = []
    invalid = []
    for match in matches:
        hour, minute = map(int, match.groups())
        (parsed if hour < 24 and minute < 60 else invalid).append(match.group())
    if text and not matches:
        invalid.append(text)
    return parsed, invalid


def validate_revision(revision, master_version=None):
    from app.imports.schema import channel_config, snapshot_columns
    if revision.status in {"accepted", "superseded", "revoked"}:
        raise ValueError("Finalized revisions cannot be revalidated; refresh the source to create a new revision")
    master = master_version if master_version is not None else MasterVersion.objects.filter(status="active").first()
    snapshot = revision.source_snapshot
    raw = snapshot.raw_cells
    formatted = snapshot.formatted_cells
    channel = revision.channel
    config = channel_config(channel, snapshot_columns(snapshot))
    text_col, sequence_col, time_col = config["text"], config["sequence"], config["time"]
    evidence = {"snapshot_id": str(snapshot.id), "sheet_id": snapshot.sheet_id, "row_number": snapshot.row_number, "read_at": snapshot.read_at.isoformat(), "source_hash": revision.content_hash}
    specs = []

    def issue(code, severity, columns, observed, message, suggestion="", expected=None, certainty="deterministic"):
        specs.append(ValidationIssue(
            rule_code=code, severity=severity, certainty=certainty,
            source_cells=[snapshot.source_cells.get(col, f"{col}{snapshot.row_number}") for col in columns],
            observed=observed, expected=expected, message_th=message,
            suggestion=suggestion, evidence=evidence,
        ))

    name = normalize(formatted.get("A"))
    alias = EmployeeAlias.objects.select_related("employee").filter(raw_name_normalized=name.casefold()).first() if name else None
    parsed_date, date_reason = parse_record_date(formatted.get("B") or raw.get("B"))
    reasons = []
    if not alias or not alias.employee.active:
        reasons.append("employee_mapping_pending")
        issue("VAL-EMP-01", "blocker", ["A"], {"name": formatted.get("A")}, "ยังไม่พบชื่อพนักงานที่รับรองแล้ว", "ให้ผู้ดูแลรับรองชื่อโดยไม่รวมชื่อคล้ายกันอัตโนมัติ")
    if date_reason:
        reasons.append(date_reason)
        issue("VAL-DATE-01", "blocker", ["B"], {"date": raw.get("B"), "formatted": formatted.get("B")}, "วันที่บันทึกยังตีความไม่ได้", "ตรวจวันที่ใน Google Sheets")
    if master is None:
        reasons.append("master_unavailable")
        issue("VAL-SRC-01", "blocker", [], {}, "ยังไม่มี master version ที่เปิดใช้", "นำเข้าและเปิดใช้ข้อมูลอ้างอิงก่อนตรวจ")
    if not revision.raw_text or not revision.raw_text.strip():
        reasons.append("missing_channel_text")
        issue("VAL-REQ-02", "error", [text_col], {"text": raw.get(text_col)}, "มีข้อมูลช่องทางนี้แต่ไม่มีข้อความประกาศ", "แก้ที่ Google Sheets หรือจัดการ exclusion พร้อมเหตุผล")

    sequence = normalize(formatted.get(sequence_col))
    if sequence and (not sequence.isdigit() or int(sequence) <= 0):
        issue("VAL-SEQ-01", "warning", [sequence_col], {"sequence": sequence}, "ลำดับรายการไม่ใช่จำนวนบวก", "ตรวจลำดับใน Google Sheets")

    published_times, invalid_times = parse_times(formatted.get(time_col))
    if invalid_times:
        issue("VAL-TIME-01", "error", [time_col], {"invalid": invalid_times}, "รูปแบบเวลาไม่ถูกต้อง", "ตรวจเวลาที่ต้นทาง")

    subject_trains = extract_subject_trains(revision.raw_text)
    column_trains = train_numbers(formatted.get("D")) if channel == "PID" else []
    if channel == "PID":
        if subject_trains and column_trains and set(subject_trains) != set(column_trains):
            issue("VAL-TRAIN-02", "error", ["D", "E"], {"column_train": column_trains, "subject_train": subject_trains}, "เลขขบวนในคอลัมน์ D ไม่ตรงกับขบวนหลักในประกาศ", "ตรวจเหตุการณ์จริงแล้วแก้ช่องที่ผิดใน Google Sheets", {"relation": "subject trains should agree"})
        cause = normalize(formatted.get("G"))
        if cause not in {"1", "2", "3", "4", "5", "6"}:
            issue("VAL-CAUSE-01", "error", ["G"], {"cause_group": cause or None}, "กลุ่มเหตุ PID ไม่ใช่รหัส 1–6", "ตรวจกลุ่มเหตุใน Google Sheets")
    else:
        delay_col = config["delay"]
        delay = normalize(formatted.get(delay_col))
        if "เพิ่ม" in delay:
            reasons.append("ambiguous_delay")
            issue("VAL-DELAY-01", "warning", [delay_col], {"raw": raw.get(delay_col)}, "ค่านาทีที่มีคำว่าเพิ่มยังตีความไม่ได้", "ให้ผู้ดูแลรับรองนิยามก่อนใช้คำนวณ", certainty="unverifiable")
        elif delay and (not delay.isdigit() or int(delay) < 0):
            reasons.append("invalid_delay")
            issue("VAL-DELAY-01", "error", [delay_col], {"raw": raw.get(delay_col)}, "ค่านาทีล่าช้าไม่ใช่จำนวนที่รองรับ", "ตรวจค่าต้นทาง")

    reference_trains = column_trains if channel == "PID" else subject_trains
    if master and reference_trains:
        for train_no in reference_trains:
            references = list(TrainReference.objects.filter(version=master, train_no=train_no))
            if not references:
                issue("VAL-TRAIN-01", "warning", ["D"] if channel == "PID" else [text_col], {"train_no": train_no}, "ไม่พบขบวนใน master ที่เปิดใช้", "ตรวจขบวนพิเศษหรือคุณภาพ master", certainty="unverifiable")
            elif channel == "PID":
                known_routes = {ref.route for ref in references if ref.route}
                source_route = normalize(formatted.get("H"))
                if source_route and len(known_routes) == 1 and all(ref.route for ref in references) and source_route not in known_routes:
                    issue("VAL-ROUTE-01", "error", ["D", "H"], {"route": source_route, "train_no": train_no}, "สายไม่ตรงกับ master ที่ไม่กำกวม", "ตรวจสายและเลขขบวนที่ต้นทาง", {"routes": sorted(known_routes)})
                if len(known_routes) > 1:
                    issue("VAL-TRAIN-03", "warning", ["D"] if channel == "PID" else [text_col], {"train_no": train_no}, "master มีข้อมูลสายของขบวนนี้ขัดกัน", "ตรวจข้อมูลอ้างอิงก่อนตัดสิน")

    if normalize(formatted.get("K")) == "ลบแล้ว":
        issue("VAL-STATUS-01", "info", ["K"], {"status": formatted.get("K")}, "สถานะต้นทางไม่ใช่การเพิกถอนในระบบ")

    with transaction.atomic():
        run = ValidationRun.objects.create(
            revision=revision, input_hash=revision.content_hash, master_version=master,
            rule_version=RULE_VERSION, parser_version="local-1", completed_at=timezone.now(), status="completed",
        )
        for spec in specs:
            spec.run = run
        ValidationIssue.objects.bulk_create(specs)
        revision.employee = alias.employee if alias and alias.employee.active else None
        revision.record_date = parsed_date
        revision.unknown_reason = ", ".join(reasons) if reasons else None
        revision.normalized = {"subject_trains": subject_trains, "published_times": published_times, "metric_unit": "per_record_proposed"}
        revision.parse_status = "complete" if not reasons else "incomplete"
        if revision.status not in {"accepted", "superseded", "revoked"}:
            revision.status = "needs_review" if any(item.severity in {"blocker", "error", "warning"} for item in specs) else "ready_to_accept"
        revision.save(update_fields=["employee", "record_date", "unknown_reason", "normalized", "parse_status", "status"])
    return run


def validate_batch(batch):
    revisions = batch.rows.values_list("id", flat=True)
    from app.imports.models import RecordRevision

    count = 0
    for revision in RecordRevision.objects.select_related("source_snapshot").filter(source_snapshot_id__in=revisions):
        if revision.status not in {"accepted", "superseded", "revoked"}:
            validate_revision(revision)
            count += 1
    return count
