import pytest
from django.urls import reverse

from app.employees.services import local_users
from app.imports.adapters import TabData
from app.imports.history import announcement_number
from app.imports.services import stage_tab


HEADERS = {"A": "ชื่อ", "B": "วัน/เดือน/ปี", "C": "จำนวนประกาศ", "D": "เลขขบวน", "E": "PID", "F": "เวลาแจ้งประกาศ", "G": "G", "H": "สาย"}


def stage_history_tab(spreadsheet_id, sheet_id, rows):
    tab = TabData(spreadsheet_id, sheet_id, "ต.ค. 69", HEADERS, rows, columns="ABCDEFGH")

    class Reader:
        def read_tab(self, requested_sheet_id):
            assert requested_sheet_id == sheet_id
            return tab

    return stage_tab(Reader(), sheet_id)


def row(number, name, day, count, pid):
    return {"row_number": number, "cells": {"A": name, "B": day, "C": count, "D": "38", "E": pid, "F": "08:00", "H": "ใต้"}}


def test_announcement_number_keeps_unknown_out_of_numeric_order():
    assert announcement_number("๒") == 2
    assert announcement_number(" 10 ") == 10
    assert announcement_number("28 (เพิ่ม5)") is None


@pytest.mark.django_db
def test_my_records_groups_all_imported_months_by_gregorian_day_and_numeric_count(client):
    users = {user.display_name: user for user in local_users()}
    october = [
        row(10, "ปอนด์", "20/10/2569", "10", "oct-ten-old"),
        row(11, "ปอนด์", "20/10/2569", "2", "oct-two"),
        row(12, "เจมส์", "20/10/2569", "1", "other-user"),
        row(13, "ปอนด์", "21/10/2026", "1", "oct-next-day"),
        {"row_number": 14, "cells": {"A": "ปอนด์", "B": "20/10/2569", "C": "", "D": "", "E": "", "F": "09:00"}},
        row(15, "ปอนด์", "invalid", "5", "unknown-day"),
    ]
    stage_history_tab("history-october", 42, october)
    october[0] = row(10, "ปอนด์", "20/10/2569", "10", "oct-ten-new")
    stage_history_tab("history-october", 42, october)
    stage_history_tab("history-september", 43, [
        row(20, "ปอนด์", "30/09/2026", "๒", "sep-two"),
        row(21, "ปอนด์", "30/09/2026", "1", "sep-one"),
    ])

    assert client.get(reverse("my_records")).status_code == 302
    client.post(reverse("select_user"), {"employee_id": str(users["ปอนด์"].pk)})
    response = client.get(reverse("my_records"))
    assert response.status_code == 200
    groups = response.context["groups"]
    assert response.context["total_days"] == 3
    assert response.context["total_records"] == 6
    assert [group["label"] for group in groups] == ["30 กันยายน 2026", "20 ตุลาคม 2026", "21 ตุลาคม 2026", "ไม่ทราบวันที่"]
    assert [[entry["row_number"] for entry in group["rows"]] for group in groups] == [[21, 20], [11, 10], [13], [15]]
    assert response.context["page_obj"].number == 1
    html = response.content.decode()
    assert "sep-one" in html and "sep-two" in html
    assert "oct-ten-new" not in html
    assert "other-user" not in html
    assert 'aria-label="เปิดแถว 14 ใน Google Sheets"' not in html
    assert "#gid=43&amp;range=A21:H21" in html
    assert 'name="page"' in html and 'max="4"' in html
    assert "หน้า 1 จาก 4" in html
    assert "เรียกดูบันทึกของตัวเอง" in html
    assert html.count("บันทึกรวมทั้งหมด 3 วัน 6 รายการ") == 1

    response = client.get(reverse("my_records"), {"page": "2"})
    assert response.context["page_obj"].number == 2
    html = response.content.decode()
    assert "oct-ten-new" in html and "oct-ten-old" not in html
    assert "oct-two" in html and "sep-one" not in html
    assert "other-user" not in html
    assert "บันทึกรวมทั้งหมด 3 วัน 6 รายการ" in html
    assert 'href="?page=1"' in html and 'href="?page=3"' in html

    response = client.get(reverse("my_records"), {"page": "4"})
    assert response.context["page_obj"].number == 4
    assert "วันที่ในคอลัมน์ B ไม่ถูกต้อง" in response.content.decode()
    assert "unknown-day" in response.content.decode()
    assert client.get(reverse("my_records"), {"page": "abc"}).context["page_obj"].number == 1
    assert client.get(reverse("my_records"), {"page": "999"}).context["page_obj"].number == 4

    client.post(reverse("select_user"), {"employee_id": str(users["เจมส์"].pk)})
    response = client.get(reverse("my_records"))
    assert [[entry["row_number"] for entry in group["rows"]] for group in response.context["groups"]] == [[12]]
    assert response.context["total_records"] == 1
    assert response.context["total_days"] == 1
    assert "oct-ten-new" not in response.content.decode()
