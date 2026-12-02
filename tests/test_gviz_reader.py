import csv
import io
from datetime import date
from urllib.parse import quote

import pytest
from django.urls import reverse

from app.employees.services import local_users
from app.imports.adapters import GvizSheetsReader, SheetsUnavailable, TabData
from app.imports.schema import GOOGLE_IMPORT_COLUMNS, GOOGLE_READ_COLUMNS
from app.imports.models import ImportBatch, SourceRowSnapshot
from app.imports.services import required_headers, stage_tab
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
    monkeypatch.setattr(reader, "_operator_row_numbers", lambda: {10, 13})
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


@pytest.mark.django_db
@pytest.mark.parametrize("empty_first", [False, True])
def test_first_monthly_refresh_then_switch_operator_and_repeat(client, monkeypatch, empty_first):
    source = set_source_url("https://docs.google.com/spreadsheets/d/new-month/edit?gid=123", 0)
    today = date(2026, 11, 9)
    monkeypatch.setattr("app.imports.views.bangkok_today", lambda: today)
    source_rows = {
        9: required_headers(GOOGLE_IMPORT_COLUMNS),
        12: {"A": "ปอนด์", "B": "9/11/2026", "C": "1", "E": "earlier in sheet"},
        15: {"A": "เจมส์", "B": "8/11/2026", "C": "1", "E": "yesterday"},
        75: {"A": "เจมส์", "B": "9/11/2026", "C": "1", "E": "today"},
    }
    def export(url, params, timeout):
        assert url.endswith("/new-month/export") and params == {"format": "csv", "gid": 123, "range": "A9:B"}
        output = io.StringIO()
        writer = csv.writer(output)
        for number in range(9, max(source_rows) + 1):
            writer.writerow([source_rows.get(number, {}).get(col, "") for col in "AB"])

        class Response:
            content = output.getvalue().encode()
            headers = {"Content-Type": "text/csv", "Content-Disposition": "attachment; filename*=UTF-8''" + quote("book - พ.ย. 69.csv")}
            def raise_for_status(self):
                pass
        return Response()

    def read_range(self, start, end):
        return [{"c": [{"v": source_rows[n].get(col)} for col in GOOGLE_READ_COLUMNS]} for n in range(start, end + 1) if n in source_rows]

    monkeypatch.setattr("app.imports.adapters.requests.get", export)
    monkeypatch.setattr(GvizSheetsReader, "_request_range", read_range)
    users = {user.display_name: user for user in local_users()}
    def select(name):
        client.post(reverse("select_user"), {"employee_id": str(users[name].pk)})
    def refresh():
        r = client.post(reverse("import_google"), {"expected_version": source.lock_version, "page_batch": ""}, HTTP_ACCEPT="application/json")
        assert r.status_code == 200, r.json()
        return r.json()

    if empty_first:
        select("ตั้ง")
        assert refresh()["updated"] and not SourceRowSnapshot.objects.exists()
    select("เจมส์")
    assert refresh()["accepted"] == 1
    assert not ImportBatch.objects.filter(coverage__full_scan=True).exists()
    preview = client.get(reverse("sources_page")).context["preview"]
    assert preview["sheet_title"] == "พ.ย. 69"
    assert [row["row_number"] for row in preview["rows"]] == [75]
    repeat = refresh()
    assert not repeat["updated"] and repeat["reload"] and repeat["accepted"] == 0
    select("ปอนด์")
    assert refresh()["accepted"] == 1
    assert set(SourceRowSnapshot.objects.values_list("row_number", flat=True)) == {12, 75}
    assert not refresh()["updated"] and ImportBatch.objects.count() == (3 if empty_first else 2)
