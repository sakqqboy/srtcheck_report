from dataclasses import replace
from datetime import date, datetime, timezone as dt_timezone
from types import SimpleNamespace
from pathlib import Path

import pytest
from django.urls import reverse
from django.utils import timezone

from app.employees.services import local_users
from app.imports.adapters import MockSheetsReader, SheetsUnavailable
from app.imports.models import ImportBatch, RecordRevision
from app.imports.services import stage_tab
from app.imports.selection import bangkok_today, matches_operator_day
from app.imports.source_config import set_source_url
from app.reviews.models import Acceptance
from app.reviews.acceptance import assume_batch_accepted
from tests.test_import_scope_and_user import first_eight


def test_current_day_uses_bangkok_even_when_active_timezone_differs(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: datetime(2026, 10, 19, 17, 1, tzinfo=dt_timezone.utc))
    with timezone.override("UTC"):
        assert bangkok_today() == date(2026, 10, 20)


@pytest.mark.parametrize("name,day,expected", [
    ("เคณ", "20/10/2569", True),
    ("เคณ", "๒๐/๑๐/๒๕๖๙", True),
    ("เคณ", "2026-10-20", True),
    ("เคณ", "19/10/2026", False),
    ("เคณ", "21/10/2026", False),
    ("เคณ", "31/02/2569", False),
    ("เคณ", "20/10/69", False),
    ("เคณ", None, False),
    ("บัง", "20/10/2026", False),
    ("เคณ ", "20/10/2026", False),
    ("เคณคล้าย", "20/10/2026", False),
    (None, "20/10/2026", False),
])
def test_exact_source_name_and_valid_current_date(name, day, expected):
    assert matches_operator_day({"A": name, "B": day}, SimpleNamespace(display_name="เคณ"), date(2026, 10, 20)) is expected


@pytest.mark.django_db
def test_import_result_filters_session_operator_and_today_and_empty_state(client, settings, tmp_path, monkeypatch):
    settings.BASE_DIR = tmp_path
    monkeypatch.setenv("GOOGLE_SPREADSHEET_ALLOWLIST", "synthetic-current-day")
    monkeypatch.setattr("app.imports.views.bangkok_today", lambda: date(2026, 10, 20))
    pairs = [
        ("เคณ", "20/10/2569"), ("เคณ", "2026-10-20"), ("บังนัน", "20/10/2026"),
        ("เคณ", "19/10/2026"), ("เคณ", "21/10/2026"),
        ("เคณ ", "20/10/2026"), ("เคณ", "31/02/2569"),
    ]
    rows = [{"row_number": i + 10, "cells": {"A": name, "B": day, "C": str(i + 1), "D": "37", "E": f"synthetic-pid-{i}", "F": "08:00", "G": "1", "H": "ใต้"}} for i, (name, day) in enumerate(pairs)]
    tab = replace(first_eight(MockSheetsReader(Path(__file__).parent / "fixtures" / "mock_sheets.json").read_tab(900001)), spreadsheet_id="synthetic-current-day", rows=rows)

    class Reader:
        def __init__(self, spreadsheet_id, **kwargs):
            assert spreadsheet_id == tab.spreadsheet_id
            self.refreshed_row_numbers = set()

        def read_tab(self, sheet_id):
            assert sheet_id == tab.sheet_id
            return replace(tab, rows=[], full_scan=False)

        def list_tabs(self):
            return [{"sheet_id": tab.sheet_id, "title": "Synthetic tab"}]

    monkeypatch.setattr("app.imports.views.GvizSheetsReader", Reader)
    setting = set_source_url("https://docs.google.com/spreadsheets/d/synthetic-current-day/edit?gid=900001", 0)
    users = {user.display_name: user for user in local_users()}
    class BaselineReader:
        def read_tab(self, sheet_id):
            assert sheet_id == tab.sheet_id
            return tab

    baseline, _ = stage_tab(BaselineReader(), tab.sheet_id)
    assume_batch_accepted(baseline, users["เคณ"], target_date=date(2026, 10, 20))
    client.post(reverse("select_user"), {"employee_id": str(users["เคณ"].pk)})
    request_data = {"spreadsheet_id": "spoofed", "sheet_id": "123", "employee_id": str(users["บังนัน"].pk), "date": "2026-10-19", "expected_version": setting.lock_version}
    response = client.post(reverse("import_google"), request_data, follow=True)
    assert response.status_code == 200 and response.redirect_chain[-1][0] == reverse("sources_page")
    assert [row["row_number"] for row in response.context["preview"]["rows"]] == [11, 10]
    content = response.content.decode()
    assert all(f"synthetic-pid-{i}" not in content for i in range(2, 7))
    assert Acceptance.objects.count() == 2
    assert set(Acceptance.objects.values_list("selected_actor_id", flat=True)) == {users["เคณ"].pk}
    assert RecordRevision.objects.filter(status="imported").count() == 5
    client.post(reverse("import_google"), request_data)
    assert ImportBatch.objects.count() == 1 and Acceptance.objects.count() == 2

    client.post(reverse("select_user"), {"employee_id": str(users["บังนัน"].pk)})
    response = client.get(reverse("sources_page"))
    assert [row["row_number"] for row in response.context["preview"]["rows"]] == [12]
    assert "synthetic-pid-0" not in response.content.decode()
    client.post(reverse("import_google"), request_data)
    assert Acceptance.objects.count() == 2

    client.post(reverse("select_user"), {"employee_id": str(users["ตั้ง"].pk)})
    response = client.post(reverse("import_google"), request_data, follow=True)
    assert response.context["preview"]["rows"] == []
    assert "ยังไม่มีการบันทึก" in response.content.decode()
    assert "synthetic-pid-" not in response.content.decode()
    assert Acceptance.objects.count() == 2
    # Midnight re-filters the stored snapshot; yesterday's rows cannot persist.
    monkeypatch.setattr("app.imports.views.bangkok_today", lambda: date(2026, 10, 22))
    client.post(reverse("select_user"), {"employee_id": str(users["เคณ"].pk)})
    assert client.get(reverse("sources_page")).context["preview"]["rows"] == []


@pytest.mark.django_db
def test_failed_fetch_is_not_reported_as_no_recordings(client, settings, tmp_path, monkeypatch):
    settings.BASE_DIR = tmp_path
    monkeypatch.setenv("GOOGLE_SPREADSHEET_ALLOWLIST", "synthetic-current-day")

    def unavailable(*args, **kwargs):
        raise SheetsUnavailable("อ่าน Google Sheets ไม่สำเร็จ")

    monkeypatch.setattr("app.imports.views.GvizSheetsReader", unavailable)
    setting = set_source_url("https://docs.google.com/spreadsheets/d/synthetic-current-day/edit?gid=900001", 0)
    client.post(reverse("select_user"), {"employee_id": str(local_users()[0].pk)})
    response = client.post(reverse("import_google"), {"expected_version": setting.lock_version}, follow=True)
    assert "อ่าน Google Sheets ไม่สำเร็จ" in response.content.decode()
    assert "ยังไม่มีการบันทึก" not in response.content.decode()
    assert not ImportBatch.objects.exists()
