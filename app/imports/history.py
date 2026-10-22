"""Read-only history of the selected source name across imported Google tabs."""

from collections import defaultdict
from datetime import date
from urllib.parse import quote

from app.validation.services import parse_record_date

from .models import ImportBatch
from .latest import latest_row_snapshots
from .selection import THAI_MONTHS


def gregorian_date(value):
    return f"{value.day} {THAI_MONTHS[value.month - 1]} {value.year}"


def announcement_number(value):
    text = str(value or "").strip()
    return int(text) if text.isdecimal() else None


def operator_history(employee):
    """Use the latest staged snapshot per spreadsheet/tab, keeping older months."""
    batches = ImportBatch.objects.select_related("source", "mapping").filter(
        source__is_mock=False, status="staged",
    ).order_by("source_id", "sheet_id", "-completed_at", "-started_at", "-id")
    seen_tabs = set()
    groups = defaultdict(list)
    for batch in batches:
        tab_key = (batch.source_id, batch.sheet_id)
        if tab_key in seen_tabs:
            continue
        seen_tabs.add(tab_key)
        for snapshot in sorted(latest_row_snapshots(batch.source.spreadsheet_id, batch.sheet_id).values(), key=lambda row: row.row_number):
            cells = snapshot.formatted_cells
            if cells.get("A") != employee.display_name:
                continue
            if not any(str(cells.get(column) or "").strip() for column in ("C", "D", "E")):
                continue
            record_date, date_reason = parse_record_date(cells.get("B"))
            groups[record_date].append({
                "row_number": snapshot.row_number,
                "spreadsheet_id": batch.source.spreadsheet_id,
                "sheet_id": batch.sheet_id,
                "sheet_title": batch.mapping.sheet_title_observed,
                "cells": cells,
                "announcement_number": announcement_number(cells.get("C")),
                "date_reason": date_reason,
                "source_url": (
                    f"https://docs.google.com/spreadsheets/d/"
                    f"{quote(batch.source.spreadsheet_id, safe='')}/edit"
                    f"#gid={batch.sheet_id}&range=A{snapshot.row_number}:H{snapshot.row_number}"
                ),
            })

    ordered = []
    for record_date in sorted(groups, key=lambda value: (value is None, value or date.max)):
        rows = sorted(groups[record_date], key=lambda row: (
            row["announcement_number"] is None,
            row["announcement_number"] if row["announcement_number"] is not None else 0,
            row["sheet_title"], row["row_number"],
        ))
        ordered.append({
            "date": record_date,
            "label": gregorian_date(record_date) if record_date else "ไม่ทราบวันที่",
            "rows": rows,
        })
    return ordered
