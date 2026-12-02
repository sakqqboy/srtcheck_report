"""Freeze accepted data at a cutoff, then render immutable local reports."""

import hashlib
import json
import uuid
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Cm, Pt

from app.employees.models import Employee
from app.imports.models import RecordRevision
from app.reviews.models import Acceptance, IssueDecision
from app.validation.models import ValidationRun

from .models import ReportItem, ReportJob


TEMPLATE_VERSION = "local-proposed-1"
TABLE_HEADERS = ("จำนวนประกาศ", "ระบบประกาศ PID", "เวลาประกาศ", "สาย", "จำนวนเหตุ", "ระบบแจ้งเหตุ TTS", "เวลาแจ้งเหตุ")


def period_bounds(period_type, period_value):
    try:
        if period_type == "daily":
            start = date.fromisoformat(period_value)
            return start, start + timedelta(days=1)
        if period_type == "monthly":
            year, month = map(int, period_value.split("-"))
            start = date(year, month, 1)
            end = date(year + (month == 12), month % 12 + 1, 1)
            return start, end
        if period_type == "yearly":
            year = int(period_value)
            return date(year, 1, 1), date(year + 1, 1, 1)
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid report period") from exc
    raise ValueError("Invalid report period type")


def accepted_at_cutoff(employee, start, end, cutoff):
    return list(RecordRevision.objects.select_related("source_snapshot", "logical_record").filter(
        employee=employee, record_date__gte=start, record_date__lt=end,
        accepted_at__lte=cutoff, source_snapshot__batch__source__is_mock=False,
    ).filter(Q(superseded_at__isnull=True) | Q(superseded_at__gt=cutoff)).filter(
        Q(revoked_at__isnull=True) | Q(revoked_at__gt=cutoff)
    ).order_by("record_date", "source_snapshot__read_at", "source_snapshot__sheet_id", "source_snapshot__row_number", "channel", "id"))


def _record(revision):
    from app.imports.schema import channel_config, snapshot_columns
    snapshot = revision.source_snapshot
    cells = snapshot.formatted_cells
    config = channel_config(revision.channel, snapshot_columns(snapshot))
    text_col, time_col, sequence_col = config["text"], config["time"], config["sequence"]
    delay = cells.get(config["delay"]) if revision.channel == "TTS" else None
    delay_text = str(delay).strip() if delay is not None else ""
    return {
        "revision_id": str(revision.id), "logical_id": str(revision.logical_record_id),
        "channel": revision.channel, "date": revision.record_date.isoformat(),
        "snapshot_id": str(snapshot.id), "sheet_id": snapshot.sheet_id,
        "row_number": snapshot.row_number, "read_at": snapshot.read_at.isoformat(),
        "source_cell": snapshot.source_cells.get(text_col, f"{text_col}{snapshot.row_number}"),
        "text": revision.raw_text, "time": str(cells.get(time_col) or ""),
        "route": str(cells.get("H") or "") if revision.channel == "PID" else "",
        "source_sequence": str(cells.get(sequence_col) or ""),
        "delay_minutes": int(delay_text) if delay_text.isdecimal() else None,
        "delay_unknown_reason": None if delay_text.isdecimal() else "missing_or_ambiguous_delay" if revision.channel == "TTS" else None,
        "source_hash": revision.content_hash,
    }


def _coverage(employee, start, end, cutoff, selected):
    candidates = RecordRevision.objects.filter(employee=employee, record_date__gte=start, record_date__lt=end, source_snapshot__read_at__lte=cutoff, source_snapshot__batch__source__is_mock=False)
    latest_ids = set()
    for revision in candidates.order_by("logical_record_id", "-revision_no"):
        if revision.logical_record_id not in latest_ids:
            latest_ids.add(revision.logical_record_id)
    selected_ids = {item.logical_record_id for item in selected}
    return {
        "accepted_count": len(selected),
        "pending_count": len(latest_ids - selected_ids),
        "source_changed_count": candidates.filter(logical_record__source_changed=True).values("logical_record_id").distinct().count(),
        "revoked_count": candidates.filter(revoked_at__lte=cutoff).values("logical_record_id").distinct().count(),
        "imported_batches": candidates.values("source_snapshot__batch_id").distinct().count(),
        "full_period_coverage_verified": False,
        "coverage_reason": "Local imports do not prove that every date and tab in the period was scanned",
    }


def freeze_manifest(employee, period_type, period_value, cutoff, include_details=True, *, date_from=None, date_to=None):
    if timezone.is_naive(cutoff):
        raise ValueError("Cutoff must include timezone")
    if date_from is not None or date_to is not None:
        start = date.fromisoformat(str(date_from)) if not isinstance(date_from, date) else date_from
        inclusive_end = date.fromisoformat(str(date_to)) if not isinstance(date_to, date) else date_to
        if inclusive_end < start:
            raise ValueError("End date must be on or after start date")
        end = inclusive_end + timedelta(days=1)
    else:
        start, end = period_bounds(period_type, period_value)
    selected = accepted_at_cutoff(employee, start, end, cutoff)
    entries = [_record(revision) for revision in selected]
    counts = Counter(entry["channel"] for entry in entries)
    assumed_count = Acceptance.objects.filter(revision_id__in=[revision.id for revision in selected], method="owner_assumed").count()
    issue_count = 0
    exception_ids = set()
    for revision in selected:
        run = ValidationRun.objects.filter(revision=revision, id=revision.acceptance.validation_run_id).first()
        if run:
            issue_count += run.issues.count()
            if IssueDecision.objects.filter(issue__run=run, action="accepted_exception").exists():
                exception_ids.add(revision.id)
    delay = {}
    for channel in ("PID", "TTS"):
        own = [entry for entry in entries if entry["channel"] == channel]
        values = [entry["delay_minutes"] for entry in own if entry["delay_minutes"] is not None]
        delay[channel] = {"n_valid": len(values), "n_unknown": len(own) - len(values), "min": min(values) if values else None, "max": max(values) if values else None, "mean": sum(values) / len(values) if values else None}
    buckets = defaultdict(lambda: {"PID": 0, "TTS": 0})
    for entry in entries:
        key = entry["date"] if period_type != "yearly" else entry["date"][:7]
        buckets[key][entry["channel"]] += 1
    coverage = _coverage(employee, start, end, cutoff, selected)
    coverage["unknown_delay_count"] = sum(item["n_unknown"] for item in delay.values())
    return {
        "employee_id": str(employee.id), "employee_name": employee.display_name,
        "period_type": period_type, "period_start": start.isoformat(), "period_end_exclusive": end.isoformat(),
        "cutoff": cutoff.isoformat(), "template_version": TEMPLATE_VERSION,
        "partial": True, "include_details": include_details,
        "unit": "one accepted logical record per source row and channel (proposed)",
        "counts": {"PID": counts["PID"], "TTS": counts["TTS"], "exceptions": len(exception_ids), "issues": issue_count, "owner_assumed": assumed_count},
        "delay": delay, "buckets": dict(sorted(buckets.items())), "coverage": coverage,
        "items": entries,
    }


def _set_font(document):
    for style_name in ("Normal", "Title", "Heading 1", "Heading 2"):
        style = document.styles[style_name]
        style.font.name = "TH Sarabun New"
        style.font.size = Pt(16 if style_name == "Normal" else 18)


def _thai_date(value):
    parsed = date.fromisoformat(value)
    return f"{parsed.day:02d}/{parsed.month:02d}/{parsed.year + 543}"


def render_docx(manifest, report_id, generated_at):
    document = Document()
    document.core_properties.title = f"รายงาน{manifest['period_type']}ของ {manifest['employee_name']}"
    document.core_properties.subject = f"Report {report_id}"
    document.core_properties.keywords = f"{manifest['template_version']} {manifest['period_start']}"
    document.core_properties.author = "srtcheck_report"
    section = document.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width, section.page_height = Cm(29.7), Cm(21)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Cm(1)
    _set_font(document)
    title = document.add_paragraph(style="Title")
    title.add_run(f"รายงาน{ {'daily': 'รายวัน', 'monthly': 'รายเดือน', 'yearly': 'รายปี'}[manifest['period_type']]}ของผู้บันทึก {manifest['employee_name']}")
    local_generated = timezone.localtime(generated_at)
    document.add_paragraph(f"ข้อมูลที่ยืนยันแล้วบางส่วน ณ {local_generated.day:02d}/{local_generated.month:02d}/{local_generated.year + 543} {local_generated:%H:%M} | ช่วง {_thai_date(manifest['period_start'])} ถึง {_thai_date(manifest['period_end_exclusive'])} (ไม่รวมวันสิ้นสุด)")
    document.add_paragraph(f"PID {manifest['counts']['PID']} รายการ | TTS {manifest['counts']['TTS']} รายการ | ข้อยกเว้น {manifest['counts']['exceptions']} รายการ")
    document.add_paragraph(f"ถือว่ายอมรับตามคำสั่งเจ้าของระบบ {manifest['counts'].get('owner_assumed', 0)} รายการ; ไม่ใช่ผลตรวจหรือการยืนยันจากมนุษย์")
    document.add_paragraph("หน่วยนับที่เสนอ: หนึ่งรายการต่อแถวต้นทางต่อช่องทาง โดยไม่มีการรวม PID และ TTS เป็นเหตุเดียวกัน")
    if manifest["period_type"] == "daily":
        document.add_paragraph("ไม่ได้แยกผลัด")
    else:
        document.add_heading("สรุปตามช่วงเวลา", level=1)
        summary = document.add_table(rows=1, cols=3)
        summary.style = "Table Grid"
        for cell, label in zip(summary.rows[0].cells, ("วัน" if manifest["period_type"] == "monthly" else "เดือน", "PID", "TTS")):
            cell.text = label
        for bucket, values in manifest["buckets"].items():
            for cell, value in zip(summary.add_row().cells, (bucket, str(values["PID"]), str(values["TTS"]))):
                cell.text = value
    if manifest["include_details"]:
        document.add_heading("รายละเอียดรายการที่ยืนยัน", level=1)
        table = document.add_table(rows=1, cols=7)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        for column, width in zip(table.columns, (1.6, 8, 2.1, 2, 1.6, 8, 2.1)):
            column.width = Cm(width)
        for cell, heading in zip(table.rows[0].cells, TABLE_HEADERS):
            cell.text = heading
        from docx.oxml import OxmlElement
        table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        pairs = defaultdict(dict)
        for entry in manifest["items"]:
            pairs[(entry["date"], entry["snapshot_id"])][entry["channel"]] = entry
        pid_no = tts_no = 0
        for pair in pairs.values():
            pid, tts = pair.get("PID"), pair.get("TTS")
            pid_no += bool(pid)
            tts_no += bool(tts)
            values = (str(pid_no) if pid else "", pid["text"] if pid else "", pid["time"] if pid else "", pid["route"] if pid else "", str(tts_no) if tts else "", tts["text"] if tts else "", tts["time"] if tts else "")
            for cell, value in zip(table.add_row().cells, values):
                cell.text = value or ""
    document.add_paragraph(f"รหัสรายงาน {report_id} | รุ่นต้นแบบ {manifest['template_version']} | cutoff {manifest['cutoff']}")
    document.add_paragraph(f"ขอบเขต: นำเข้า {manifest['coverage']['imported_batches']} ชุด; รอ {manifest['coverage']['pending_count']} รายการ; ต้นทางเปลี่ยน {manifest['coverage']['source_changed_count']} รายการ; เพิกถอน {manifest['coverage']['revoked_count']} รายการ; ไม่ทราบค่าล่าช้า {manifest['coverage']['unknown_delay_count']} รายการ")
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def create_report(employee_id, period_type, period_value, cutoff, *, allow_partial=False, include_details=True, replaces_report_id=None, date_from=None, date_to=None):
    if not allow_partial:
        raise ValueError("Explicit partial report acknowledgement is required because full coverage is unverified")
    employee = Employee.objects.get(id=employee_id, active=True)
    manifest = freeze_manifest(employee, period_type, period_value, cutoff, include_details, date_from=date_from, date_to=date_to)
    start, end = date.fromisoformat(manifest["period_start"]), date.fromisoformat(manifest["period_end_exclusive"])
    replaces = ReportJob.objects.get(id=replaces_report_id) if replaces_report_id else None
    if replaces and (replaces.employee_id != employee.id or replaces.period_type != period_type or replaces.period_start != start or replaces.period_end_exclusive != end):
        raise ValueError("Replacement report scope differs")
    params_hash = hashlib.sha256(json.dumps({"manifest": manifest, "nonce": str(uuid.uuid4())}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    with transaction.atomic():
        job = ReportJob.objects.create(employee=employee, period_type=period_type, period_start=start, period_end_exclusive=end, cutoff=cutoff, params_hash=params_hash, template_version=TEMPLATE_VERSION, status="queued", coverage=manifest["coverage"], manifest=manifest, replaces_report=replaces)
        ReportItem.objects.bulk_create([ReportItem(job=job, accepted_revision_id=entry["revision_id"], channel=entry["channel"], order_no=index) for index, entry in enumerate(manifest["items"], 1)])
    return process_report_job(job.id)


def process_report_job(job_id):
    with transaction.atomic():
        job = ReportJob.objects.select_for_update().get(id=job_id)
        if job.status == "completed":
            return job
        if job.status != "queued":
            raise ValueError("Report job is not queued")
        job.status = "running"
        job.save(update_fields=["status"])
    try:
        generated_at = timezone.now()
        payload = render_docx(job.manifest, job.id, generated_at)
        digest = hashlib.sha256(payload).hexdigest()
        root = (settings.BASE_DIR / "private" / "reports").resolve()
        root.mkdir(parents=True, exist_ok=True)
        path = root / f"{job.id}.docx"
        with path.open("xb") as target:
            target.write(payload)
        job.file_key = path.name
        job.checksum = digest
        job.generated_at = generated_at
        job.status = "completed"
        job.save(update_fields=["file_key", "checksum", "generated_at", "status"])
        return job
    except Exception as exc:
        ReportJob.objects.filter(id=job_id).update(status="failed", error=str(exc))
        raise


def private_report_path(job):
    if job.status != "completed" or not job.file_key or Path(job.file_key).name != job.file_key:
        raise ValueError("Report is not available")
    return settings.BASE_DIR / "private" / "reports" / job.file_key
