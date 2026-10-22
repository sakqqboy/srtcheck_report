from datetime import date

import pytest

from app.employees.services import local_users
from app.imports.adapters import GvizSheetsReader, SheetsUnavailable, TabData
from app.imports.services import stage_tab
from app.imports.source_config import set_source_url


def test_web_reader_keeps_exact_row_numbers_when_range_omits_rows(monkeypatch):
    reader = GvizSheetsReader.__new__(GvizSheetsReader)
    row_13 = {"c": [{"v": "name-13"}]}
    row_14 = {"c": [{"v": "name-14"}]}
    responses = {
        (10, 14): [row_13, row_14],
        (10, 11): [],
        (13, 14): [row_13, row_14],
    }
    monkeypatch.setattr(reader, "_request_range", lambda start, end: responses[(start, end)])
    rows = reader._exact_range(10, 14)
    assert sorted(rows) == [13, 14]
    assert rows[13]["cells"]["A"] == "name-13"


def test_web_reader_converts_google_date_to_raw_serial():
    assert GvizSheetsReader._decode_cell({"v": "Date(2026,9,20)", "f": "20/10/2026"}) == (46315, "20/10/2026")
    assert GvizSheetsReader._decode_cell({"v": 14.0, "f": "14"}) == (14, "14")


@pytest.mark.django_db
def test_web_reader_returns_only_changed_rows_for_selected_operator_today(monkeypatch):
    source = set_source_url("https://docs.google.com/spreadsheets/d/synthetic-web-read/edit?gid=900001", 0)
    headers = {"A": "ชื่อ", "B": "วัน/เดือน/ปี", "C": "จำนวนประกาศ", "D": "เลขขบวน", "E": "PID", "F": "เวลาแจ้งประกาศ", "G": "G", "H": "สาย"}

    def row(number, name, recorded, text, route="ใต้"):
        return {"row_number": number, "cells": {"A": name, "B": recorded, "C": str(number), "D": "37", "E": text, "F": "08:00", "G": "1", "H": route}}

    baseline = [
        row(10, "เคณ", "20/10/2026", "original"),
        row(11, "ปอนด์", "20/10/2026", "other operator"),
        row(12, "เคณ", "19/10/2026", "other day"),
    ]

    class BaselineReader:
        def read_tab(self, sheet_id):
            return TabData(source.spreadsheet_id, sheet_id, "October", headers, baseline, columns="ABCDEFGH")

    batch, _ = stage_tab(BaselineReader(), source.sheet_id)
    actor = next(user for user in local_users() if user.display_name == "เคณ")
    reader = GvizSheetsReader(source.spreadsheet_id, previous_batch=batch, target_date=date(2026, 10, 20), selected_actor=actor)
    current = [
        row(10, "เคณ", "20/10/2026", "original", route="เหนือ"),
        row(11, "ปอนด์", "20/10/2026", "changed other operator"),
        row(12, "เคณ", "19/10/2026", "changed other day"),
        row(13, "เคณ", "20/10/2026", "new"),
        row(14, "ปอนด์", "20/10/2026", "new other operator"),
    ]
    for item in current:
        item["formatted_cells"] = item["cells"].copy()
    monkeypatch.setattr(reader, "_exact_range", lambda start, end: {
        item["row_number"]: item for item in current if start <= item["row_number"] <= end
    })

    changed = reader._scan_from_existing()
    assert [item["row_number"] for item in changed] == [10, 13]
    assert changed[0]["cells"]["H"] == "เหนือ"
    assert reader.refreshed_row_numbers == {10, 13}

    current[0]["formatted_cells"]["B"] = "19/10/2026"
    with pytest.raises(SheetsUnavailable, match="ชื่อผู้บันทึกหรือวันที่"):
        reader._scan_from_existing()
