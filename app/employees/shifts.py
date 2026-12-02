"""Monthly duty rosters; planned shifts never filter source records."""
import calendar
import re
from datetime import date

from django.core import signing
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from app.imports.services import canonical_hash
from .models import MonthlyShiftSchedule, ShiftScheduleDraft, ShiftScheduleRevision

ROSTER = (
    {"key": "james", "name": "เจม", "full_name": "นายชัชนันท์ ไชยยะ", "aliases": ["เจม", "เจมส์"]},
    {"key": "tang", "name": "ตั้ง", "full_name": "นายยุทธนา ภูมิ่งเดือน", "aliases": ["ตั้ง"]},
    {"key": "pond", "name": "ปอน", "full_name": "นายธนภัทร ลาเลิศ", "aliases": ["ปอน", "ปอนด์"]},
    {"key": "bang", "name": "บัง", "full_name": "นายอนันต์ สาและ", "aliases": ["บัง", "บังนัน"]},
    {"key": "ken", "name": "เคณ", "full_name": "นายภูวณัฐ ชูสุวรรณ์", "aliases": ["เคณ"]},
)
WEEKDAYS = ("จ.", "อ.", "พ.", "พฤ.", "ศ.", "ส.", "อา.")
SIGNING_SALT = "monthly-shift-warning-v1"


class ScheduleConflict(ValueError):
    pass


class ScheduleValidation(ValueError):
    def __init__(self, cells, allow_blank=False):
        self.cells = cells
        super().__init__("ฉบับร่างรับเลข 0–4 เพียงหนึ่งตัว หรือเว้นว่างไว้ทำต่อได้" if allow_blank else "กรอกทุกช่องเป็นเลข 0–4 เพียงหนึ่งตัว (0 = วันหยุด)")


class CoverageWarning(ValueError):
    def __init__(self, missing, token):
        self.missing, self.token = missing, token
        super().__init__("พบวันที่มีผลัด 1–3 ไม่ครบ กรุณาตรวจตารางก่อนยืนยันบันทึก")


def can_manage(actor):
    return bool(actor and actor.active and actor.can_view_all_reports)


def parse_schedule_month(value):
    if not value:
        return timezone.localdate().replace(day=1)
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", value):
        raise ValueError("เลือกเดือนและปีให้ถูกต้อง")
    try:
        month = date.fromisoformat(value + "-01")
    except ValueError:
        raise ValueError("เลือกเดือนและปีให้ถูกต้อง") from None
    if not 1900 <= month.year <= 9998:
        raise ValueError("ปีต้องอยู่ระหว่าง ค.ศ. 1900–9998")
    return month


def calendar_days(month):
    return [{"number": n, "value": date(month.year, month.month, n).isoformat(),
             "weekday": WEEKDAYS[date(month.year, month.month, n).weekday()],
             "weekend": date(month.year, month.month, n).weekday() >= 5}
            for n in range(1, calendar.monthrange(month.year, month.month)[1] + 1)]


def latest_revision(month):
    return ShiftScheduleRevision.objects.filter(schedule__month=month).select_related("schedule", "saved_by").order_by("-version").first()


def validate_grid(month, grid, allow_blank=False):
    days = [d["value"] for d in calendar_days(month)]
    if not isinstance(grid, dict) or set(grid) != {p["key"] for p in ROSTER}:
        raise ValueError("รายชื่อในตารางไม่ตรงกับรายชื่อที่กำหนด")
    invalid = []
    for person in ROSTER:
        values = grid[person["key"]]
        if not isinstance(values, dict) or set(values) != set(days):
            raise ValueError("จำนวนวันในตารางไม่ตรงกับเดือนที่เลือก")
        allowed = ("", "0", "1", "2", "3", "4") if allow_blank else ("0", "1", "2", "3", "4")
        invalid.extend(f"shift_{person['key']}_{day}" for day in days if values[day] not in allowed)
    if invalid:
        raise ScheduleValidation(invalid, allow_blank)
    if allow_blank:
        return []
    missing = []
    for day in days:
        absent = [shift for shift in ("1", "2", "3") if shift not in {grid[p["key"]][day] for p in ROSTER}]
        if absent:
            missing.append({"date": day, "shifts": absent})
    return missing


def _confirmation_payload(month, version, digest, actor, draft_version):
    return {"month": month.isoformat(), "version": version, "hash": digest, "actor": str(actor.pk), "draft_version": draft_version}


def _version(value):
    try:
        result = int(value)
        if result < 0:
            raise ValueError
        return result
    except (TypeError, ValueError):
        raise ScheduleConflict("กรุณาเปิดตารางล่าสุดก่อนบันทึก") from None


def _retire_draft(draft):
    if draft and draft.active:
        draft.active = False
        draft.version += 1
        draft.save(update_fields=["active", "version"])


def save_draft(month, grid, actor, expected_version, expected_draft_version=0):
    if not can_manage(actor):
        raise PermissionDenied("เฉพาะผู้ตรวจที่บันทึกฉบับร่างได้")
    if month.day != 1:
        raise ValueError("วันที่เดือนต้องเป็นวันแรกของเดือน")
    validate_grid(month, grid, allow_blank=True)
    version, draft_version = _version(expected_version), _version(expected_draft_version)
    digest = canonical_hash({"month": month.isoformat(), "roster": ROSTER, "assignments": grid})
    with transaction.atomic():
        schedule, _ = MonthlyShiftSchedule.objects.get_or_create(month=month)
        schedule = MonthlyShiftSchedule.objects.select_for_update().get(pk=schedule.pk)
        if schedule.version != version:
            raise ScheduleConflict("ตารางใช้งานเดือนนี้เปลี่ยนแล้ว กรุณาเปิดฉบับล่าสุดก่อนบันทึกร่าง ข้อมูลที่กรอกยังอยู่ด้านล่าง")
        draft = ShiftScheduleDraft.objects.filter(schedule=schedule).first()
        if draft and draft.active and draft.content_hash == digest and draft.base_version == version:
            return draft, False
        if (draft.version if draft else 0) != draft_version:
            raise ScheduleConflict("ฉบับร่างถูกแก้ไขจากอีกหน้าต่างแล้ว กรุณาเปิดฉบับล่าสุดก่อนบันทึก ข้อมูลที่กรอกยังอยู่ด้านล่าง")
        if draft is None:
            draft = ShiftScheduleDraft(schedule=schedule, version=0)
        draft.version += 1
        draft.base_version, draft.assignments, draft.content_hash = version, grid, digest
        draft.saved_by, draft.saved_at, draft.active = actor, timezone.now(), True
        draft.save()
        return draft, True


def save_schedule(month, grid, actor, expected_version, confirmation="", expected_draft_version=0):
    if not can_manage(actor):
        raise PermissionDenied("เฉพาะผู้ตรวจที่จัดตารางผลัดได้")
    if month.day != 1:
        raise ValueError("วันที่เดือนต้องเป็นวันแรกของเดือน")
    missing = validate_grid(month, grid)
    version, draft_version = _version(expected_version), _version(expected_draft_version)
    digest = canonical_hash({"month": month.isoformat(), "roster": ROSTER, "assignments": grid})
    with transaction.atomic():
        # The unique month also serializes simultaneous first saves.
        schedule, _ = MonthlyShiftSchedule.objects.get_or_create(month=month)
        schedule = MonthlyShiftSchedule.objects.select_for_update().get(pk=schedule.pk)
        current = schedule.revisions.filter(version=schedule.version).first()
        draft = ShiftScheduleDraft.objects.filter(schedule=schedule).first()
        if current and current.content_hash == digest:
            if draft and draft.content_hash == digest and draft.version == draft_version:
                _retire_draft(draft)
            return current, False
        if schedule.version != version:
            raise ScheduleConflict("ตารางเดือนนี้มีการแก้ไขแล้ว กรุณาเปิดฉบับล่าสุดก่อนบันทึก ข้อมูลที่กรอกยังอยู่ด้านล่าง")
        if (draft.version if draft else 0) != draft_version:
            raise ScheduleConflict("ฉบับร่างเปลี่ยนแล้ว กรุณาเปิดข้อมูลล่าสุดก่อนบันทึกตาราง ข้อมูลที่กรอกยังอยู่ด้านล่าง")
        if missing:
            payload = _confirmation_payload(month, version, digest, actor, draft_version)
            try:
                acknowledged = signing.loads(confirmation, salt=SIGNING_SALT, max_age=3600) == payload
            except signing.BadSignature:
                acknowledged = False
            if not acknowledged:
                raise CoverageWarning(missing, signing.dumps(payload, salt=SIGNING_SALT))
        schedule.version += 1
        schedule.save(update_fields=["version"])
        revision = ShiftScheduleRevision.objects.create(schedule=schedule, version=schedule.version,
            roster=list(ROSTER), assignments=grid, missing_shifts=missing, content_hash=digest,
            saved_by=actor, saved_at=timezone.now())
        _retire_draft(draft)
        return revision, True


def report_schedule(month, recorder):
    person = next((p for p in ROSTER if recorder in p["aliases"]), None)
    revision = latest_revision(month) if person else None
    if not revision:
        return None
    return {"revision_id": str(revision.pk), "version": revision.version, "month": month.isoformat(),
            "person_key": person["key"], "planned": revision.assignments[person["key"]],
            "saved_at": revision.saved_at.isoformat()}
