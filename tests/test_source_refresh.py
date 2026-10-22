from datetime import date

import pytest
from django.urls import reverse

from app.employees.services import local_users
from app.imports.adapters import SheetsUnavailable, TabData
from app.imports.models import ImportBatch, LogicalRecord, RecordRevision
from app.imports.latest import latest_row_snapshots
from app.imports.selection import matches_operator_day
from app.imports.services import stage_tab
from app.imports.source_config import set_source_url
from app.reviews.acceptance import assume_batch_accepted
from app.reviews.models import Acceptance


HEADERS = {
    "A": "ชื่อ", "B": "วัน/เดือน/ปี", "C": "จำนวนประกาศ", "D": "เลขขบวน",
    "E": "PID", "F": "เวลาแจ้งประกาศ", "G": "G", "H": "สาย",
}


def source_row(number, sequence, text, *, name="เคณ", recorded="20/10/2026"):
    return {"row_number": number, "cells": {
        "A": name, "B": recorded, "C": str(sequence), "D": "37",
        "E": text, "F": "08:00", "G": "1", "H": "ใต้",
    }}


@pytest.mark.django_db
def test_refresh_adds_new_rows_and_updates_changed_rows(client, monkeypatch):
    monkeypatch.setattr("app.imports.views.bangkok_today", lambda: date(2026, 10, 20))
    monkeypatch.setenv("GOOGLE_SPREADSHEET_ALLOWLIST", "synthetic-refresh")
    source = set_source_url("https://docs.google.com/spreadsheets/d/synthetic-refresh/edit?gid=900001", 0)
    rows = [
        source_row(10, 1, "original announcement"),
        source_row(11, 2, "Pond announcement", name="ปอนด์"),
        source_row(12, 3, "yesterday", recorded="19/10/2026"),
    ]

    class Reader:
        def __init__(self, spreadsheet_id, **kwargs):
            assert spreadsheet_id == source.spreadsheet_id
            self.previous_batch = kwargs.get("previous_batch")
            self.selected_actor = kwargs.get("selected_actor")
            self.target_date = kwargs.get("target_date")
            self.refreshed_row_numbers = None

        def read_tab(self, sheet_id):
            assert sheet_id == source.sheet_id
            if self.previous_batch is None:
                incoming = list(rows)
                full_scan = True
            else:
                old = latest_row_snapshots(source.spreadsheet_id, source.sheet_id)
                selected = [row for row in rows if matches_operator_day(row["cells"], self.selected_actor, self.target_date)]
                self.refreshed_row_numbers = {row["row_number"] for row in selected}
                incoming = [row for row in selected if row["row_number"] not in old or any(
                    row["cells"].get(col) != old[row["row_number"]].raw_cells.get(col)
                    for col in "ABCDEFGH"
                )]
                full_scan = False
            return TabData(source.spreadsheet_id, source.sheet_id, "October", HEADERS, incoming, columns="ABCDEFGH", full_scan=full_scan)

    monkeypatch.setattr("app.imports.views.GvizSheetsReader", Reader)
    actor = next(user for user in local_users() if user.display_name == "เคณ")
    client.post(reverse("select_user"), {"employee_id": str(actor.pk)})
    page = client.get(reverse("sources_page"))
    assert 'id="source-refresh-form"' in page.content.decode()
    assert "ตรวจข้อมูลทันทีเมื่อเปิดหน้า และทุก 3 นาที" in page.content.decode()
    baseline, _ = stage_tab(Reader(source.spreadsheet_id), source.sheet_id)
    assume_batch_accepted(baseline, actor, target_date=date(2026, 10, 20))

    def refresh():
        return client.post(
            reverse("import_google"), {"expected_version": source.lock_version},
            HTTP_ACCEPT="application/json",
        )

    first = refresh()
    assert first.status_code == 200 and first.json() == {"updated": False, "accepted": 0, "skipped": 0, "today": "2026-10-20"}
    accepted_original = Acceptance.objects.get()
    assert [row["row_number"] for row in client.get(reverse("sources_page")).context["preview"]["rows"]] == [10]

    repeated = refresh()
    assert repeated.json() == {"updated": False, "accepted": 0, "skipped": 0, "today": "2026-10-20"}
    assert ImportBatch.objects.count() == 1 and Acceptance.objects.count() == 1

    rows[0] = source_row(10, 1, "original announcement")
    rows[0]["cells"]["H"] = "เหนือ"  # A–H, including the last column, must be compared.
    rows[1] = source_row(11, 2, "changed Pond", name="ปอนด์")
    rows[2] = source_row(12, 3, "changed yesterday", recorded="19/10/2026")
    rows.append(source_row(13, 4, "new announcement"))
    changed = refresh()
    assert changed.status_code == 200 and changed.json() == {"updated": True, "accepted": 2, "skipped": 0, "today": "2026-10-20"}
    assert ImportBatch.objects.count() == 2 and Acceptance.objects.count() == 3
    assert list(ImportBatch.objects.order_by("-completed_at").first().rows.values_list("row_number", flat=True)) == [10, 13]
    latest = latest_row_snapshots(source.spreadsheet_id, source.sheet_id)
    assert latest[11].formatted_cells["E"] == "Pond announcement"
    assert latest[12].formatted_cells["E"] == "yesterday"
    assert [row["row_number"] for row in client.get(reverse("sources_page")).context["preview"]["rows"]] == [13, 10]
    accepted_original.refresh_from_db()
    assert accepted_original.revision.status == "superseded"
    assert accepted_original.revision.logical_record.current_accepted_revision_id != accepted_original.revision_id
    assert RecordRevision.objects.filter(source_snapshot__row_number=10, revision_no=2, status="accepted").exists()
    assert not LogicalRecord.objects.get(pk=accepted_original.revision.logical_record_id).source_changed
    assert refresh().json() == {"updated": False, "accepted": 0, "skipped": 0, "today": "2026-10-20"}
    assert Acceptance.objects.count() == 3


@pytest.mark.django_db
def test_automatic_refresh_returns_errors_without_importing_stale_source(client, monkeypatch):
    source = set_source_url("https://docs.google.com/spreadsheets/d/synthetic-refresh/edit?gid=900001", 0)
    actor = next(user for user in local_users() if user.display_name == "เคณ")
    url = reverse("import_google")
    assert client.post(url, {"expected_version": source.lock_version}, HTTP_ACCEPT="application/json").status_code == 401
    client.post(reverse("select_user"), {"employee_id": str(actor.pk)})
    stale = client.post(url, {"expected_version": 999}, HTTP_ACCEPT="application/json")
    assert stale.status_code == 409 and "URL สำหรับนำเข้าเปลี่ยนแล้ว" in stale.json()["error"]

    def unavailable(*args, **kwargs):
        raise SheetsUnavailable("อ่าน Google Sheets ไม่สำเร็จ")

    monkeypatch.setattr("app.imports.views.GvizSheetsReader", unavailable)
    failed = client.post(url, {"expected_version": source.lock_version}, HTTP_ACCEPT="application/json")
    assert failed.status_code == 503 and "อ่าน Google Sheets ไม่สำเร็จ" in failed.json()["error"]
    assert not ImportBatch.objects.exists()
