"""Read-only cause counts from the newest capture of each source tab."""

from collections import Counter

from app.imports.selection import THAI_MONTHS
from app.validation.services import parse_record_date

from .models import CauseCollectionRun
from .services import extract_reason


def _newest_runs_per_tab():
    selected = {}
    runs = CauseCollectionRun.objects.select_related("master").order_by("-completed_at", "-id")
    for run in runs:
        selected.setdefault((run.spreadsheet_id, run.sheet_id), run)
    return list(selected.values())


def _number(value, fallback):
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def build_statistics(*, period=None, year=None, month=None):
    runs = _newest_runs_per_tab()
    items = []
    years = set()
    unknown_dates = 0
    for run in runs:
        labels = {item.code: item.label for item in run.master.codes.all()}
        for observation in run.observations.all().iterator(chunk_size=500):
            cells = observation.formatted_cells
            record_date, _ = parse_record_date(cells.get("B"))
            if record_date:
                years.add(record_date.year)
            else:
                unknown_dates += 1
            _, reason_key = extract_reason(cells.get("E"))
            items.append((record_date, observation.code, labels.get(observation.code), reason_key))

    latest_date = max((item[0] for item in items if item[0]), default=None)
    if period not in {"all", "year", "month"}:
        period = "month" if latest_date else "all"
    selected_year = _number(year, latest_date.year if latest_date else None)
    if selected_year is not None and 2400 <= selected_year <= 2800:
        selected_year -= 543
    if selected_year not in years:
        selected_year = latest_date.year if latest_date else None
    selected_month = _number(month, latest_date.month if latest_date else None)
    if selected_month not in range(1, 13):
        selected_month = latest_date.month if latest_date else None

    if period == "all":
        selected = items
        period_label = "ทุกช่วงเวลาที่สั่งเก็บ"
    elif period == "year":
        selected = [item for item in items if item[0] and item[0].year == selected_year]
        period_label = f"ปี {selected_year + 543}" if selected_year else "ไม่พบปีที่อ่านได้"
    else:
        selected = [item for item in items if item[0] and item[0].year == selected_year and item[0].month == selected_month]
        period_label = f"{THAI_MONTHS[selected_month - 1]} {selected_year + 543}" if selected_year and selected_month else "ไม่พบเดือนที่อ่านได้"

    groups = {}
    if runs:
        for code, label in ((item.code, item.label) for item in runs[0].master.codes.all()):
            groups[(code, label)] = {"code": code, "label": label, "total": 0, "reasons": Counter(), "without_reason": 0}
    unknown_codes = 0
    reason_rows = 0
    for _, code, label, reason_key in selected:
        if code is None or label is None:
            unknown_codes += 1
            continue
        group = groups.setdefault((code, label), {"code": code, "label": label, "total": 0, "reasons": Counter(), "without_reason": 0})
        group["total"] += 1
        if reason_key:
            group["reasons"][reason_key] += 1
            reason_rows += 1
        else:
            group["without_reason"] += 1
    rendered_groups = []
    for group in sorted(groups.values(), key=lambda item: (item["code"], item["label"])):
        known = sum(group["reasons"].values())
        reasons = [{"text": text, "count": count, "percent": round(count * 100 / known, 1)}
                   for text, count in sorted(group["reasons"].items(), key=lambda pair: (-pair[1], pair[0]))]
        rendered_groups.append({**group, "known": known, "top_reasons": reasons[:5], "more_reasons": reasons[5:]})
    return {
        "groups": rendered_groups, "period": period, "selected_year": selected_year, "selected_month": selected_month,
        "period_label": period_label, "selected_rows": len(selected), "reason_rows": reason_rows,
        "unknown_codes": unknown_codes, "unknown_dates": unknown_dates,
        "source_count": len(runs), "year_options": [{"value": value, "label": value + 543} for value in sorted(years, reverse=True)],
        "month_options": [{"value": value, "label": THAI_MONTHS[value - 1]} for value in range(1, 13)],
    }
