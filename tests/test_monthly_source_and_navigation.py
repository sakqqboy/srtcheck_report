from datetime import date

import pytest
from django.test import Client
from django.urls import reverse

from app.employees.services import local_users
from app.imports.adapters import TabData
from app.imports.models import ImportSourceSetting
from app.imports.services import stage_tab
from app.imports.source_config import SourceSettingConflict, parse_sheet_url, set_source_url


HEADERS = {"A": "ชื่อ", "B": "วัน/เดือน/ปี", "C": "จำนวนประกาศ", "D": "เลขขบวน", "E": "PID", "F": "เวลาแจ้งประกาศ", "G": "G", "H": "สาย"}


def test_sheet_url_requires_real_google_host_and_one_tab_id():
    canonical, spreadsheet_id, sheet_id = parse_sheet_url("https://docs.google.com/spreadsheets/d/abc_123/edit?gid=42#gid=42")
    assert (canonical, spreadsheet_id, sheet_id) == ("https://docs.google.com/spreadsheets/d/abc_123/edit?gid=42#gid=42", "abc_123", 42)
    for invalid in (
        "http://docs.google.com/spreadsheets/d/abc/edit?gid=42",
        "https://docs.google.com.evil.example/spreadsheets/d/abc/edit?gid=42",
        "https://docs.google.com/spreadsheets/d/abc/edit",
        "https://docs.google.com/spreadsheets/d/abc/edit?gid=42#gid=43",
        "https://docs.google.com/spreadsheets/d/abc/edit?gid=not-a-number",
    ):
        with pytest.raises(ValueError):
            parse_sheet_url(invalid)


@pytest.mark.django_db
def test_monthly_url_switch_hides_previous_month_until_new_source_imported(client, monkeypatch):
    monkeypatch.setattr("app.imports.views.bangkok_today", lambda: date(2026, 10, 20))
    user = next(item for item in local_users() if item.display_name == "ปอนด์")
    client.post(reverse("select_user"), {"employee_id": str(user.pk)})
    old = ImportSourceSetting.objects.get(pk=1)
    tab = TabData(old.spreadsheet_id, old.sheet_id, "ต.ค. 69", HEADERS, [{"row_number": 10, "cells": {"A": "ปอนด์", "B": "20/10/2026", "C": "1", "E": "old month"}}], columns="ABCDEFGH")

    class Reader:
        def read_tab(self, sheet_id):
            return tab

    stage_tab(Reader(), old.sheet_id)
    assert len(client.get(reverse("sources_page")).context["preview"]["rows"]) == 1
    url = "https://docs.google.com/spreadsheets/d/next_month_123/edit?gid=7654321#gid=7654321"
    response = client.post(reverse("save_source_url"), {"source_url": url, "expected_version": old.lock_version}, follow=True)
    assert response.status_code == 200
    assert response.redirect_chain[-1][0] == reverse("import_settings")
    assert response.context["source_setting"].sheet_id == 7654321
    page = client.get(reverse("sources_page"))
    assert page.context["preview"] is None
    assert "old month" not in page.content.decode()
    assert client.get(reverse("today_page")).context["rows"] == []
    with pytest.raises(SourceSettingConflict):
        set_source_url("https://docs.google.com/spreadsheets/d/another/edit?gid=7", old.lock_version)
    assert ImportSourceSetting.objects.get(pk=1).url == url


@pytest.mark.django_db
def test_chooser_header_and_logout_are_scoped_to_one_session(client, monkeypatch):
    monkeypatch.setattr("app.imports.views.bangkok_today", lambda: date(2026, 11, 9))
    chooser = client.get(reverse("change_user"))
    names = [item.display_name for item in chooser.context["users"]]
    assert names == ["ปอนด์", "เจมส์", "ตั้ง", "บังนัน", "เคณ"]
    assert "<aside" not in chooser.content.decode()
    other = Client()
    user = chooser.context["users"][0]
    for browser in (client, other):
        assert browser.post(reverse("select_user"), {"employee_id": str(user.pk)}).url == reverse("sources_page")
    page = client.get(reverse("sources_page"))
    html = page.content.decode()
    assert "นำเข้าข้อมูลจาก Google Sheet ของวันที่ 9 พฤศจิกายน 2569" in html
    assert "จัดการผู้ใช้งาน" in html and "ออกจากระบบ" in html
    assert f'href="{reverse("import_settings")}"' in html
    assert "URL สำหรับนำเข้าข้อมูล" not in html
    assert 'id="source_url"' not in html
    settings_page = client.get(reverse("import_settings"))
    assert settings_page.status_code == 200
    assert "URL สำหรับนำเข้าข้อมูล" in settings_page.content.decode()
    assert 'id="source_url"' in settings_page.content.decode()
    assert "Spreadsheet ID:" not in settings_page.content.decode()
    assert "ดึงข้อมูลจาก URL นี้" not in settings_page.content.decode()
    assert "credential" not in settings_page.content.decode()
    assert "ภาพรวม" not in html
    assert Client(enforce_csrf_checks=True).post(reverse("logout")).status_code == 403
    assert client.post(reverse("logout")).url == reverse("change_user")
    assert "selected_employee_id" not in client.session
    assert other.session["selected_employee_id"] == str(user.pk)
