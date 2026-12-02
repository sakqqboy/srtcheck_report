"""Shared PID/TTS table presentation for today's imports and personal history."""

from urllib.parse import quote

from django.urls import reverse

from app.cause_patterns.baseline import assess_cause
from app.masterdata.train_lookup import active_master, assess_route, reference_index, train_numbers
from app.validation.services import parse_record_date
from app.validation.srt_terminology_agent import review_pid_translation

from .schema import PID_HEADERS, TTS_HEADERS, channel_config, snapshot_columns


def display_headers(channel):
    columns = "ACDEFGH" if channel == "PID" else "ALMNO"
    return [{**PID_HEADERS, **TTS_HEADERS}[column] for column in columns]


def present_source_rows(snapshots, channel):
    master = active_master() if channel == "PID" else None
    numbers = {number for snapshot in snapshots for number in train_numbers(snapshot.formatted_cells.get("D"))} if master else set()
    references = reference_index(master, numbers) if channel == "PID" else {}
    rows = []
    for snapshot in snapshots:
        cells = snapshot.formatted_cells
        config = channel_config(channel, snapshot_columns(snapshot))
        columns = "ACDEFGH" if channel == "PID" else "A" + config["presence"]
        pid_review = review_pid_translation(cells.get("E")) if channel == "PID" else {}
        pid_review.update({
            "source_cell": snapshot.source_cells.get("E", f"E{snapshot.row_number}"),
            "sheet_id": snapshot.sheet_id, "snapshot_id": str(snapshot.id), "read_at": snapshot.read_at,
            "show": bool(pid_review.get("issues") or pid_review.get("suggestion")),
        })
        first_column, last_column = ("A", "H") if channel == "PID" else (config["sequence"], config["delay"])
        rows.append({
            "row_number": snapshot.row_number, "snapshot_id": snapshot.id,
            "sheet_title": snapshot.batch.mapping.sheet_title_observed,
            "values": [cells.get(column) for column in columns],
            "display_cells": [{"column": column, "value": cells.get(column), "is_text": column == config["text"]} for column in columns],
            "translation_url": reverse("source_translation", args=[snapshot.id, channel]),
            "source_url": f"https://docs.google.com/spreadsheets/d/{quote(snapshot.batch.source.spreadsheet_id, safe='')}/edit#gid={snapshot.sheet_id}&range={first_column}{snapshot.row_number}:{last_column}{snapshot.row_number}",
            "route_check": assess_route(cells.get("D"), cells.get("H"), references=references, master_available=master is not None) if channel == "PID" else None,
            "pid_review": pid_review,
            "cause_check": assess_cause(cells.get("E"), cells.get("G"), parse_record_date(cells.get("B"))[0]) if channel == "PID" else None,
        })
    return rows
