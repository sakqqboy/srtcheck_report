from datetime import date

import pytest
from django.urls import reverse

from app.employees.services import local_users
from app.imports.adapters import TabData
from app.imports.services import stage_tab
from app.imports.source_config import current_source, set_source_url
from app.masterdata.models import MasterVersion, TrainReference
from app.masterdata.train_lookup import assess_route


HEADERS = {"A": "ชื่อ", "B": "วัน/เดือน/ปี", "C": "จำนวนประกาศ", "D": "เลขขบวน", "E": "PID", "F": "เวลาแจ้งประกาศ", "G": "G", "H": "สาย"}


def add_train(master, number, route, coordinate):
    return TrainReference.objects.create(
        version=master, train_no=number, route=route, train_type="ด่วน",
        source_sheet="ขบวนรถ", source_block="A:B", source_cells=[coordinate],
    )


def test_route_assessment_preserves_uncertainty_for_multiple_and_incomplete_references():
    references = {"38": ["ใต้"], "46": ["ใต้"], "44": ["ใต้"], "37": ["เหนือ", "อีสาน"], "99": ["ใต้", None]}
    assert assess_route("๓๘/๔๖", "ใต้", references=references, master_available=True)["status"] == "match"
    wrong = assess_route("38/46", "เหนือ", references=references, master_available=True)
    assert wrong["status"] == "mismatch" and "แก้สายเป็น “ใต้”" in wrong["suggestion"]
    missing = assess_route("44", "", references=references, master_available=True)
    assert missing["status"] == "unknown" and missing["label"] == "ยังไม่ระบุสาย"
    assert missing["suggestion"] == "กรุณากลับไปกรอกสาย “ใต้” ในคอลัมน์ H ของ Google Sheets (ตาม masterdata)"
    ambiguous = assess_route("37", "เหนือ", references=references, master_available=True)
    assert ambiguous["status"] == "ambiguous" and ambiguous["suggestion"] is None
    incomplete = assess_route("99", "ใต้", references=references, master_available=True)
    assert incomplete["status"] == "unknown" and incomplete["suggestion"] is None
    assert assess_route("38/37", "", references=references, master_available=True)["suggestion"] is None
    assert assess_route("38", "ใต้", references={}, master_available=False)["status"] == "unknown"


@pytest.mark.django_db
def test_import_page_orders_latest_row_first_links_exact_sheet_row_and_checks_route(client, monkeypatch):
    monkeypatch.setattr("app.imports.views.bangkok_today", lambda: date(2026, 10, 20))
    master = MasterVersion.objects.create(file_hash="a" * 64, object_key="test.xlsx", parser_version="test", status="active")
    add_train(master, "38", "ใต้", "A3")
    add_train(master, "46", "ใต้", "A4")
    add_train(master, "44", "ใต้", "A6")
    add_train(master, "37", "เหนือ", "A5")
    add_train(master, "37", "อีสาน", "D5")

    actor = next(user for user in local_users() if user.display_name == "ปอนด์")
    client.post(reverse("select_user"), {"employee_id": str(actor.pk)})
    current = current_source()
    set_source_url("https://docs.google.com/spreadsheets/d/route-test/edit?gid=42", current.lock_version if current else 0)
    rows = [
        {"row_number": 10, "cells": {"A": "ปอนด์", "B": "20/10/2026", "C": "1", "D": "38/46", "E": "ข.38 ล่าช้า 20 นาที คาดการณ์ถึงสถานีคลองขนาน เวลา 00:28 น. เนื่องจากเหตุรอหลีกขบวนรถ\n\nTrain 38 is delayed by 20 minutes, expected at Khlong Khanan around 00:28 due to waiting for another train to pass.", "H": "ใต้"}},
        {"row_number": 11, "cells": {"A": "ปอนด์", "B": "20/10/2026", "C": "2", "D": "38", "E": "ข.38 ล่าช้า 20 นาที คาดการณ์ถึงสถานีคลองขนาน เวลา 00:28 น. เนื่องจากเหตุรอหลีกขบวนรถ\n\nTrain 39 delayed 30 min, expected at Khlong Khanan around 00:29 due to waiting for another train to pass.", "H": "เหนือ"}},
        {"row_number": 12, "cells": {"A": "ปอนด์", "B": "20/10/2026", "C": "3", "D": "37", "E": "ประกาศ 3", "H": "เหนือ"}},
        {"row_number": 13, "cells": {"A": "ปอนด์", "B": "20/10/2026", "C": "4", "D": "999", "E": "ประกาศ 4", "H": "ใต้"}},
        {"row_number": 14, "cells": {"A": "เจมส์", "B": "20/10/2026", "D": "38", "E": "other-operator-only"}},
        {"row_number": 15, "cells": {"A": "ปอนด์", "B": "19/10/2026", "D": "38", "E": "other-day-only"}},
        {"row_number": 16, "cells": {"A": "ปอนด์", "B": "20/10/2026", "C": "  ", "D": "", "E": "", "F": "12:34", "H": "ใต้"}},
        {"row_number": 17, "cells": {"A": "ปอนด์", "B": "20/10/2026", "C": "5", "D": "44", "E": "ข.44 ล่าช้า", "H": ""}},
    ]
    tab = TabData("route-test", 42, "ต.ค. 69", HEADERS, rows, columns="ABCDEFGH")

    class Reader:
        def read_tab(self, sheet_id):
            return tab

    stage_tab(Reader(), 42)
    response = client.get(reverse("sources_page"))
    assert response.status_code == 200
    preview = response.context["preview"]
    assert [row["row_number"] for row in preview["rows"]] == [17, 13, 12, 11, 10]
    assert "วัน/เดือน/ปี" not in preview["headers"]
    assert [row["route_check"]["status"] for row in preview["rows"]] == ["unknown", "unknown", "ambiguous", "mismatch", "match"]
    assert [row["pid_review"]["status"] for row in preview["rows"]] == ["review", "unknown", "unknown", "mismatch", "partial"]
    assert [row["pid_review"]["show"] for row in preview["rows"]] == [True, False, False, True, False]
    html = response.content.decode()
    assert "แสดงเฉพาะ ปอนด์ ผู้บันทึก" not in html
    assert "<th>ตรวจเลขขบวนกับสาย</th>" in html
    assert 'class="row-number row-number-error"' in html
    assert "ตรงกับสาย" in html and "ไม่ตรงกับสาย" in html
    assert "หลายสาย" in html and "ตรวจไม่ได้" in html
    assert "ขบวน 38: คอลัมน์ H ระบุ เหนือ; masterdata ระบุ ใต้" in html
    assert "กรุณากลับไปกรอกสาย “ใต้” ในคอลัมน์ H ของ Google Sheets (ตาม masterdata)" in html
    assert '<tr class="route-advice"><td colspan="10"><strong>แถว 17:</strong>' in html
    assert 'เปิดแถวนี้ในชีต ↗' in html
    assert "Train 39 delayed 30 min" in html
    assert html.count("ผู้ช่วยตรวจศัพท์ รฟท.") == 2
    assert "เลขขบวนในภาษาอังกฤษ (39) ไม่ตรงกับภาษาไทย (38)" in html
    assert "คำแปลภาษาอังกฤษที่เสนอ" not in html
    assert "translation_copy.js" not in html
    assert 'aria-label="เปิดแถว 16 ใน Google Sheets"' not in html
    assert "ดูรายการวันนี้" not in html
    assert html.index('<th>Google Sheets</th>') > html.index('<th>ตรวจเลขขบวนกับสาย</th>') > html.index('<th>สาย</th>')
    for row in preview["rows"]:
        assert row["source_url"] == f"https://docs.google.com/spreadsheets/d/route-test/edit#gid=42&range=A{row['row_number']}:H{row['row_number']}"
        assert f'aria-label="เปิดแถว {row["row_number"]} ใน Google Sheets"' in html
    assert "other-operator-only" not in html
    assert "other-day-only" not in html


@pytest.mark.django_db
def test_train_catalog_searches_active_master_and_shows_ambiguous_routes(client):
    master = MasterVersion.objects.create(file_hash="b" * 64, object_key="test.xlsx", parser_version="test", status="active")
    add_train(master, "486", "ใต้", "A3")
    add_train(master, "37", "เหนือ", "A4")
    add_train(master, "37", "อีสาน", "D4")
    add_train(master, "999", None, "P5")
    client.post(reverse("select_user"), {"employee_id": str(local_users()[0].pk)})

    response = client.get(reverse("train_catalog"), {"q": "๓๗"})
    assert response.status_code == 200
    assert [entry["number"] for entry in response.context["entries"]] == ["37"]
    assert response.context["entries"][0]["routes"] == ["อีสาน", "เหนือ"]
    assert response.context["entries"][0]["uncertain"] is True
    response = client.get(reverse("train_catalog"), {"route": "ใต้"})
    assert [entry["number"] for entry in response.context["entries"]] == ["486"]
    assert "ดูสายรถไฟและขบวน" in response.content.decode()
