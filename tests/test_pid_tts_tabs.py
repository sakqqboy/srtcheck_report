from datetime import date
from unittest.mock import Mock

import pytest
from django.urls import reverse

from app.employees.services import local_users
from app.imports.adapters import GvizSheetsReader, TabData
from app.imports.models import RecordRevision, SourceRowSnapshot
from app.imports.schema import GOOGLE_IMPORT_COLUMNS, GOOGLE_READ_COLUMNS
from app.imports.services import required_headers, stage_tab
from app.imports.source_config import set_source_url
from app.reports.services import _record
from app.reviews.acceptance import _read_fresh_source
from app.translation.services import EXAMPLES, translate
from app.validation.srt_terminology_agent import review_pid_translation
from app.validation.translation_check import split_pid


THAI = EXAMPLES[0][1]
ENGLISH = "Train 173 is delayed by 20 minutes and is expected to arrive at Sawi at 05:01 due to disruptions caused by construction work."


class Reader:
    def __init__(self, tab):
        self.tab = tab

    def read_tab(self, sheet_id):
        return self.tab


@pytest.fixture
def imported(client, monkeypatch):
    monkeypatch.setattr("app.imports.views.bangkok_today", lambda: date(2026, 11, 16))
    source = set_source_url("https://docs.google.com/spreadsheets/d/tab-fixture/edit?gid=42", 0)
    actor = next(user for user in local_users() if user.display_name == "เคณ")
    client.post(reverse("select_user"), {"employee_id": str(actor.pk)})
    rows = [
        {"row_number": 10, "cells": {"A": "เคณ", "B": "16/11/2026", "C": "1", "E": THAI + "\n\n" + ENGLISH}},
        {"row_number": 11, "cells": {"A": "เคณ", "B": "16/11/2026", "L": "2", "M": THAI + "\n\n" + ENGLISH, "N": "09:15", "O": "0"}},
        {"row_number": 12, "cells": {"A": "เคณ", "B": "16/11/2026", "C": "3", "E": THAI, "L": "3", "M": THAI, "N": "09:20", "O": "20"}},
        {"row_number": 13, "cells": {"A": "ปอนด์", "B": "16/11/2026", "M": "other operator"}},
        {"row_number": 14, "cells": {"A": "เคณ", "B": "15/11/2026", "M": "yesterday"}},
    ]
    tab = TabData(source.spreadsheet_id, source.sheet_id, "พ.ย. 69", required_headers(GOOGLE_IMPORT_COLUMNS), rows, columns=GOOGLE_IMPORT_COLUMNS)
    reader = Reader(tab)
    batch, _ = stage_tab(reader, 42)
    return batch, reader, actor


@pytest.mark.django_db
def test_tabs_separate_tts_only_rows_and_share_owner_date(client, imported):
    pid = client.get(reverse("sources_page"))
    assert pid.context["channel"] == "PID"
    assert [r["row_number"] for r in pid.context["preview"]["rows"]] == [12, 10]
    tts = client.get(reverse("sources_page"), {"channel": "TTS"})
    assert [r["row_number"] for r in tts.context["preview"]["rows"]] == [12, 11]
    row = tts.context["preview"]["rows"][1]
    assert [c["column"] for c in row["display_cells"]] == list("ALMNO")
    assert row["display_cells"][-1]["value"] == "0"
    assert row["route_check"] is None and row["cause_check"] is None
    assert row["source_url"].endswith("range=L11:O11")
    assert "ดูคำแปลแนะนำ" in tts.content.decode()
    assert 'id="translation-modal"' in tts.content.decode()
    assert 'data-translation-url=' in tts.content.decode()
    assert 'target="_blank" rel="noopener">ดูคำแปลแนะนำ' not in tts.content.decode()
    assert 'channel=TTS" aria-current="page"' in tts.content.decode()
    assert client.get(reverse("sources_page"), {"channel": "invalid"}).context["channel"] == "PID"


@pytest.mark.django_db
def test_tts_mapping_uses_l_m_n_o_for_revision_freshness_and_report(imported):
    batch, reader, actor = imported
    assert batch.mapping.version == 3
    revision = RecordRevision.objects.get(source_snapshot__batch=batch, source_snapshot__row_number=11, channel="TTS")
    assert revision.source_sequence == "2" and revision.raw_text == THAI + "\n\n" + ENGLISH
    assert not RecordRevision.objects.filter(source_snapshot__row_number=11, channel="PID").exists()
    assert _read_fresh_source(revision, reader)
    revision.record_date = date(2026, 11, 16)
    result = _record(revision)
    assert result["source_cell"] == "M11" and result["time"] == "09:15"
    assert result["source_sequence"] == "2" and result["delay_minutes"] == 0
    _, created = stage_tab(reader, 42)
    assert not created


def test_web_reader_does_not_shift_tts_into_skipped_i_j_k():
    cells = {col: col + "-value" for col in GOOGLE_READ_COLUMNS}
    reader = GvizSheetsReader.__new__(GvizSheetsReader)
    row = reader._decode_row(27, {"c": [{"v": cells[col]} for col in GOOGLE_READ_COLUMNS]})
    assert row["cells"]["L"] == "L-value" and row["cells"]["M"] == "M-value"
    assert row["cells"]["N"] == "N-value" and row["cells"]["O"] == "O-value"
    assert not set("IJK").intersection(row["cells"])


@pytest.mark.django_db
def test_source_drafts_translate_thai_only_and_leave_snapshots_untouched(client, imported, monkeypatch):
    batch, _, _ = imported
    external = Mock(side_effect=AssertionError("Source GET must not contact an external translator"))
    monkeypatch.setattr("app.translation.services.requests.post", external)
    counts = (SourceRowSnapshot.objects.count(), RecordRevision.objects.count())
    for number, channel in [(10, "PID"), (11, "TTS")]:
        row = batch.rows.get(row_number=number)
        original = row.formatted_cells.copy()
        url = reverse("source_translation", args=[row.id, channel])
        page = client.get(url)
        assert page.status_code == 302 and page.url.endswith(f"?channel={channel}")
        response = client.post(url, {"engine": "offline"})
        assert response.status_code == 200
        assert response.json()["text"] == ENGLISH
        assert response.json()["copy_allowed"]
        assert response.json()["message"] == ""
        row.refresh_from_db()
        assert row.formatted_cells == original
    assert counts == (SourceRowSnapshot.objects.count(), RecordRevision.objects.count())
    assert not external.called
    other = batch.rows.get(row_number=13)
    assert client.get(reverse("source_translation", args=[other.id, "TTS"])).status_code == 404
    assert client.get(reverse("source_translation", args=[other.id, "invalid"])).status_code == 404


@pytest.mark.parametrize("opening,closing", [("(", ")"), ("[", "]"), ("{", "}")])
def test_bracket_variants_do_not_report_false_translation_errors(opening, closing):
    text = THAI + "\n\n" + ENGLISH.replace("Sawi", opening + "Sawi" + closing)
    result = review_pid_translation(text)
    assert not result["issues"] and not result["suggestion"]
    wrong = review_pid_translation(text.replace("Train 173", "Train 174"))
    assert wrong["issues"]


def test_split_keeps_thai_paragraphs_and_accepts_thai_only_tts():
    thai = "ข. 173 มีเหตุขัดข้อง\n\nเจ้าหน้าที่กำลังแก้ไข"
    english = "Train 173 has a fault.\nStaff are working on the problem."
    assert split_pid(thai + "\n\n" + english) == (thai, english)
    assert split_pid(thai) == (thai, "")
    assert split_pid(THAI + " " + ENGLISH) == (THAI, ENGLISH)


@pytest.mark.django_db
def test_offline_template_handles_common_pid_grammar_and_plural():
    text = "ข.37/45 ล่าช้า 1 นาที คาดการณ์ถึงสถานีหัวหิน เวลา 00:20 น. เนื่องจากเหตุรอการโดยสาร"
    result = translate(text, "offline")
    assert result.text == "Trains 37/45 are delayed by 1 minute and are expected to arrive at Hua Hin at 00:20 due to passenger boarding."
    assert result.copy_allowed


def test_local_model_protects_sourced_and_unknown_station_names():
    from app.translation.offline import _protect_stations
    text, names = _protect_stations("ข. 452 มีเหตุขัดข้องที่วัดควนมีดเนื่องจากรถจักรขัดข้อง", [])
    assert "วัดควนมีด" not in text
    assert names == {"STATION_A": "วัดควนมีด"}
    text, names = _protect_stations("ข. 173 มีเหตุขัดข้องที่สวีเนื่องจากรถจักรขัดข้อง", [])
    assert names == {"STATION_A": "Sawi"}


@pytest.mark.django_db
def test_local_model_changed_numbers_cannot_be_copied(monkeypatch):
    monkeypatch.setattr("app.translation.offline.translate_sentence", lambda text, terms: "Train 174 has a fault.")
    result = translate("ข. 173 มีเหตุขัดข้อง", "offline")
    assert not result.copy_allowed
    assert any("ตัวเลข" in note for note in result.warnings)


@pytest.mark.parametrize("final,code", [
    ("Train 174 has a fault at STATION_A. TM has no power.", "offline_grammar_facts"),
    ("Train 173 has a fault at a station. TM has no power.", "offline_station"),
])
def test_grammar_pass_rejects_changed_facts_and_missing_station(monkeypatch, final, code):
    import json
    from app.translation.offline import _generate
    from app.translation.services import TranslationError
    responses = [
        {"choices": [{"finish_reason": "stop", "message": {"content": "Train 173 has a fault at STATION_A, TM has no power."}}]},
        {"choices": [{"finish_reason": "stop", "message": {"content": final}}]},
    ]
    model = Mock()
    model.tokenize.return_value = [1]
    model.create_chat_completion.side_effect = responses
    monkeypatch.setattr("app.translation.offline._engine", lambda: model)
    _generate.cache_clear()
    with pytest.raises(TranslationError) as exc:
        _generate(json.dumps({"text": "ข. 173 มีเหตุขัดข้องที่ STATION_A"}), (("STATION_A", "Sawi"),))
    assert exc.value.code == code
    assert model.create_chat_completion.call_count == 2
