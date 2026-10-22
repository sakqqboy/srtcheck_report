from datetime import date

import pytest

from app.employees.models import Employee
from app.imports.adapters import TabData
from app.imports.models import RecordRevision, SavedSheetRow, SourceRowSnapshot
from app.imports.services import stage_tab
from app.imports.today import SOURCE_SHEET_ID, SOURCE_SPREADSHEET_ID, StaleTodayRow, save_today_row, today_rows


HEADERS = {"A": "ชื่อ", "B": "วัน/เดือน/ปี", "C": "จำนวนประกาศ", "D": "เลขขบวน", "E": "PID", "F": "เวลาแจ้งประกาศ", "G": "G", "H": "สาย"}


def stage_live(rows):
    tab = TabData(SOURCE_SPREADSHEET_ID, SOURCE_SHEET_ID, "ต.ค. 69", HEADERS, [
        {"row_number": number, "cells": cells, "formatted_cells": cells} for number, cells in rows
    ], columns="ABCDEFGH")

    class Reader:
        def read_tab(self, sheet_id):
            assert sheet_id == SOURCE_SHEET_ID
            return tab

    return stage_tab(Reader(), SOURCE_SHEET_ID)[0]


@pytest.mark.django_db
def test_today_reads_imported_database_rows_and_filters_exact_name_and_day(tmp_path, settings):
    settings.BASE_DIR = tmp_path
    employee = Employee.objects.create(display_name="ตั้ง")
    stage_live([
        (10, {"A": "ตั้ง", "B": "18/10/2026", "C": "2", "D": "38", "E": "ไทย\n\nTrain No. 38", "G": "5", "H": "ใต้"}),
        (11, {"A": "ตั้ง", "B": "18/10/2026", "C": "9", "D": "31", "E": "ไทย\n\nTrain No. 31", "G": "6", "H": "ใต้"}),
        (12, {"A": "ตั้ง-คล้าย", "B": "18/10/2026", "C": "99", "E": "other"}),
        (13, {"A": "ตั้ง", "B": "19/10/2026", "C": "1", "E": "tomorrow"}),
    ])
    assert SourceRowSnapshot.objects.count() == 4
    payload, rows = today_rows(employee, date(2026, 10, 18))
    assert payload["sheet_id"] == SOURCE_SHEET_ID
    assert [item["row_number"] for item in rows] == [11, 10]
    assert rows[0]["cells"]["E"] == "ไทย\n\nTrain No. 31"
    assert not (tmp_path / "private" / "inspection" / "live_sheet_today.json").exists()


@pytest.mark.django_db
def test_acknowledgement_requires_confirmation_after_new_database_import(monkeypatch):
    monkeypatch.setattr("app.imports.today.bangkok_today", lambda: date(2026, 10, 18))
    employee = Employee.objects.create(display_name="ตั้ง")
    cells = {"A": "ตั้ง", "B": "18/10/2026", "C": "1", "D": "38", "E": "ไทย\n\nTrain No. 38", "G": "5", "H": "ใต้"}
    stage_live([(10, cells)])
    save_today_row(employee, 10)
    stage_live([(10, {**cells, "E": "แก้ไข\n\nTrain No. 38"})])
    with pytest.raises(StaleTodayRow):
        save_today_row(employee, 10)
    save_today_row(employee, 10, confirm=True)
    assert SavedSheetRow.objects.filter(employee=employee, row_number=10, status="saved").count() == 1
    assert SavedSheetRow.objects.filter(employee=employee, row_number=10, status="superseded").count() == 1


@pytest.mark.django_db
def test_complete_bounded_read_keeps_rows_one_through_ten_without_header_revisions():
    prelude = [(number, {"A": "หัวเรื่อง" if number == 1 else ""}) for number in range(1, 9)]
    prelude.append((9, HEADERS))
    prelude.append((10, {"A": "ตั้ง", "B": "20/10/2026", "C": "1", "E": "ประกาศ"}))
    tab = TabData(SOURCE_SPREADSHEET_ID, SOURCE_SHEET_ID, "ต.ค. 69", HEADERS, [
        {"row_number": number, "cells": cells, "formatted_cells": cells} for number, cells in prelude
    ], columns="ABCDEFGH", full_scan=False)

    class Reader:
        def read_tab(self, sheet_id):
            return tab

    batch, created = stage_tab(Reader(), SOURCE_SHEET_ID)
    assert created and list(batch.rows.order_by("row_number").values_list("row_number", flat=True)) == list(range(1, 11))
    assert list(RecordRevision.objects.values_list("source_snapshot__row_number", flat=True)) == [10]
    assert batch.coverage["full_scan"] is False
    assert batch.coverage["read_through_row"] == 10
