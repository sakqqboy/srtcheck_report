"""Exact source-name and Bangkok calendar-day selection for import results."""

from zoneinfo import ZoneInfo

from django.utils import timezone

from app.validation.services import parse_record_date


def bangkok_today():
    return timezone.localdate(timezone=ZoneInfo("Asia/Bangkok"))


THAI_MONTHS = ("มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน", "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม")


def thai_date(value):
    return f"{value.day} {THAI_MONTHS[value.month - 1]} {value.year + 543}"


def matches_operator_day(cells, employee, target_date):
    # No aliases, trimming or fuzzy matching for the source name.
    record_date, reason = parse_record_date(cells.get("B"))
    return cells.get("A") == employee.display_name and reason is None and record_date == target_date
