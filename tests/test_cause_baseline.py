from datetime import date

import pytest

from app.cause_patterns.baseline import (
    CHECK_START, MONTH_TABS, ConfirmationConflict, assess_cause, collect_baseline,
    parse_cause_and_english, resolve_baseline_conflict,
)
from app.cause_patterns.models import CauseBaselineTab, CauseLexiconEntry
from app.employees.models import Employee
from app.imports.adapters import TabData
from app.imports.models import ImportSourceSetting
from app.imports.services import stage_tab
from django.urls import reverse


def test_cause_parser_keeps_thai_boundary_and_only_supported_english_clause():
    text = "ข.31 ล่าช้า เนื่องจากเหตุรอหลีกขบวนรถ\n\nTrain 31 delayed due to waiting for another train to pass."
    assert parse_cause_and_english(text) == ("เหตุรอหลีกขบวนรถ", "waiting for another train to pass")
    assert parse_cause_and_english("เนื่องจากผ่านเขตก่อสร้าง ขออภัยในความไม่สะดวก") == ("ผ่านเขตก่อสร้าง", None)
    assert parse_cause_and_english("ข.1 เนื่องจากเหตุรอทาง\nTrain 1 due to waiting. ข.2 เนื่องจากรถจักรขัดข้อง") == (None, None)
    assert assess_cause("ข.1 เนื่องจากเหตุรอทาง\nข.2 เนื่องจากรถจักรขัดข้อง", "5", CHECK_START) is None
    assert parse_cause_and_english("ไม่มีข้อความสาเหตุ") == (None, None)


def _row(number, cells):
    return {"row_number": number, "cells": cells, "formatted_cells": cells.copy()}


@pytest.mark.django_db
def test_baseline_keeps_cross_group_conflict_and_checks_only_from_requested_date():
    class Reader:
        def read_all(self, sheet_id):
            rows = {n: _row(n, {"F": str(n - 2), "G": f"ชื่อกลุ่ม {n - 2}"}) for n in range(3, 9)}
            rows[10] = _row(10, {"B": "23/01/2569", "E": "เนื่องจากเหตุเดียว Train 1 delayed due to one cause.", "G": "1"})
            rows[11] = _row(11, {"B": "24/01/2569", "E": "เนื่องจากเหตุเดียว Train 2 delayed due to one cause.", "G": "2" if sheet_id == MONTH_TABS[1][1] else "1"})
            rows[12] = _row(12, {"B": "24/10/2569", "E": "เนื่องจากนอกช่วง Train 3 delayed due to later event.", "G": "3"})
            return rows, str(sheet_id).zfill(64)

    result = collect_baseline(reader_factory=lambda _: Reader())
    assert result["tabs"] == 10 and CauseBaselineTab.objects.count() == 10
    entry = CauseLexiconEntry.objects.get(cause_key="เหตุเดียว")
    assert entry.status == "conflict" and entry.group_code is None
    assert entry.evidence_count == 20 and entry.english_variants[0]["text"] == "one cause"
    assert not CauseLexiconEntry.objects.filter(cause_key="นอกช่วง").exists()
    assert assess_cause("เนื่องจากเหตุเดียว", "1", date(2026, 1, 23)) is None
    warning = assess_cause("เนื่องจากเหตุเดียว", "1", CHECK_START)
    assert warning and warning["suggested_code"] is None
    assert assess_cause("เนื่องจากเหตุใหม่", "3", CHECK_START)["code"] == 3
    assert collect_baseline(reader_factory=lambda _: Reader())["entries"] == 1
    assert CauseBaselineTab.objects.count() == 10
    actor = Employee.objects.get(display_name="เคณ")
    with pytest.raises(ConfirmationConflict):
        resolve_baseline_conflict(entry_id=entry.pk, code_raw="3", actor=actor, expected_version=entry.lock_version)
    chosen = resolve_baseline_conflict(entry_id=entry.pk, code_raw="1", actor=actor, expected_version=entry.lock_version)
    assert chosen.status == "confirmed" and chosen.group_code == 1 and chosen.resolutions.count() == 1
    assert assess_cause("เนื่องจากเหตุเดียว", "2", CHECK_START)["suggested_code"] == 1
    with pytest.raises(ConfirmationConflict):
        resolve_baseline_conflict(entry_id=entry.pk, code_raw="2", actor=actor, expected_version=entry.lock_version)


@pytest.mark.django_db
def test_import_page_warns_for_other_group_and_confirmation_uses_current_snapshot(client, monkeypatch):
    monkeypatch.setattr("app.imports.views.bangkok_today", lambda: date(2026, 1, 24))
    actor = Employee.objects.get(display_name="เคณ")
    client.post(reverse("select_user"), {"employee_id": str(actor.pk)})
    setting = ImportSourceSetting.objects.get(pk=1)
    headers = {"A": "ชื่อ", "B": "วัน/เดือน/ปี", "C": "จำนวนประกาศ", "D": "เลขขบวน", "E": "PID", "F": "เวลาแจ้งประกาศ", "G": "G", "H": "สาย"}
    tab = TabData(setting.spreadsheet_id, setting.sheet_id, "ต.ค. 69", headers, [{
        "row_number": 10, "cells": {"A": "เคณ", "B": "24/01/2569", "C": "1", "D": "31", "E": "ข.31 ล่าช้า เนื่องจากเหตุเดิม\nTrain 31 delayed due to old cause.", "G": "1"},
    }], columns="ABCDEFGH")

    class Reader:
        def read_tab(self, _):
            return tab

    stage_tab(Reader(), setting.sheet_id)
    CauseLexiconEntry.objects.create(cause_key="เหตุเดิม", group_code=2, status="proposed")
    response = client.get(reverse("sources_page"))
    row = response.context["preview"]["rows"][0]
    assert row["cause_check"]["suggested_code"] == 2
    assert "แนะนำให้ตรวจกลุ่ม 2" in response.content.decode()
    confirm = client.post(reverse("cause_patterns_confirm", args=[row["snapshot_id"]]), {"expected_version": row["cause_check"]["version"]}, follow=True)
    assert confirm.status_code == 200
    entry = CauseLexiconEntry.objects.get(cause_key="เหตุเดิม")
    assert entry.group_code == 1 and entry.status == "confirmed" and entry.decisions.count() == 1
    assert client.get(reverse("sources_page")).context["preview"]["rows"][0]["cause_check"] is None
