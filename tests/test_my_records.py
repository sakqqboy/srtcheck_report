import pytest
from django.urls import reverse

from app.employees.services import local_users
from app.imports.adapters import TabData
from app.imports.history import announcement_number
from app.imports.services import required_headers, stage_tab
from app.imports.schema import GOOGLE_IMPORT_COLUMNS, LEGACY_COLUMNS, channel_config


HEADERS = {"A": "ชื่อ", "B": "วัน/เดือน/ปี", "C": "จำนวนประกาศ", "D": "เลขขบวน", "E": "PID", "F": "เวลาแจ้งประกาศ", "G": "G", "H": "สาย"}


def stage_history_tab(spreadsheet_id, sheet_id, rows, columns="ABCDEFGH"):
    tab = TabData(spreadsheet_id, sheet_id, "ต.ค. 69", required_headers(columns), rows, columns=columns)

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
    assert 'href="?page=1&amp;channel=PID"' in html and 'href="?page=3&amp;channel=PID"' in html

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


@pytest.mark.django_db
@pytest.mark.parametrize("columns", [GOOGLE_IMPORT_COLUMNS, LEGACY_COLUMNS])
def test_history_uses_shared_pid_tts_table_and_preserves_channel_on_paging(client, columns):
    actor = next(user for user in local_users() if user.display_name == "ปอนด์")
    config = channel_config("TTS", columns)
    def tts(number, day, text, name="ปอนด์"):
        return {"row_number": number, "cells": {
            "A": name, "B": day, config["sequence"]: str(number), config["text"]: text,
            config["time"]: "09:30", config["delay"]: "0",
        }}
    both = tts(12, "15/11/2026", "both-tts")
    both["cells"].update({"C": "2", "E": "both-pid"})
    stage_history_tab("history-channels", 44, [
        row(10, "ปอนด์", "15/11/2026", "1", "pid-only"),
        tts(11, "15/11/2026", "tts-only"), both,
        tts(13, "15/11/2026", "other-user", "เจมส์"),
        tts(14, "16/11/2026", "next-day-tts"),
    ], columns)
    client.post(reverse("select_user"), {"employee_id": str(actor.pk)})
    pid = client.get(reverse("my_records"))
    assert pid.context["channel"] == "PID"
    assert [entry["row_number"] for entry in pid.context["page_obj"][0]["rows"]] == [10, 12]
    assert "source_rows.html" in [template.name for template in pid.templates]
    assert pid.content.decode().count('id="translation-modal"') == 1
    assert 'data-translation-url=' in pid.content.decode()
    assert "ดูคำแปลแนะนำ" in pid.content.decode()
    assert 'class="source-tabs"' in pid.content.decode() and 'aria-current="page">PID' in pid.content.decode()
    response = client.get(reverse("my_records"), {"channel": "TTS"})
    records = response.context["page_obj"][0]["rows"]
    assert response.context["total_records"] == 3 and response.context["total_days"] == 2
    assert [entry["row_number"] for entry in records] == [11, 12]
    assert [cell["column"] for cell in records[0]["display_cells"]] == list("A" + config["presence"])
    assert records[0]["display_cells"][-1]["value"] == "0"
    assert records[0]["source_url"].endswith(f"range={config['sequence']}11:{config['delay']}11")
    assert records[0]["translation_url"].endswith("/TTS/")
    html = response.content.decode()
    assert "tts-only" in html and "pid-only" not in html and "other-user" not in html
    assert "ตรวจเลขขบวนกับสาย" not in html and "tts-table" in html
    assert 'name="channel" value="TTS"' in html and 'href="?page=2&amp;channel=TTS"' in html
    next_page = client.get(reverse("my_records"), {"channel": "TTS", "page": "2"})
    assert "next-day-tts" in next_page.content.decode() and "tts-only" not in next_page.content.decode()
