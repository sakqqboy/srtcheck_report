from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import pytest
from django.conf import settings
from django.db import DatabaseError, transaction
from lxml import etree as ET

from app.employees.services import local_users
from app.reports.models import MonthlyWordReport
from app.reports.monthly import capture_source
from app.reports.monthly_word import (FULL_NAMES, SHIFTS, make_manifest, create_word_report, report_path, word_source)
from app.reports.monthly_word_render import render_word
from tests.test_monthly_analytics import payload, TZ

MONTH = date(2026, 10, 1)
NOW = datetime(2026, 11, 17, 15, tzinfo=TZ)
NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def fixture_source():
    p = payload(MONTH, legacy=True, recorder="เจมส์", text="MARK_PID_ONE", read_at=NOW)
    p["rows"][-1][5] = "07:30"  # overlapping shifts must not drop or duplicate a row
    p["rows"][-1][7] = "อีสาน"
    p["rows"][-1][13] = "MARK_TTS_ONE"
    p["rows"][-1][14] = "15:30"
    duplicate = p["rows"][-1].copy(); p["rows"].append(duplicate)
    tts = p["rows"][-1].copy(); tts[4] = ""; tts[13] = "MARK_TTS_ONLY"; p["rows"].append(tts)
    pid = p["rows"][-1].copy(); pid[4] = "MARK_PID_UNKNOWN"; pid[6] = "?"; pid[7] = ""; pid[13] = ""; p["rows"].append(pid)
    other = p["rows"][-1].copy(); other[0] = "ศักดิ์"; p["rows"].append(other)
    capture_source(p, MONTH)
    return word_source(MONTH, "เจมส์", NOW)


@pytest.mark.django_db
def test_all_rows_overlap_exact_duplicates_counts_names_and_source_coordinates():
    source = fixture_source()
    assert source["names"] == ["ศักดิ์", "เจมส์"]
    assert source["pid"] == source["tts"] == 3
    assert source["summary_rows"][0]["values"] == [0, 2, 0, 0, 0, 0]
    assert source["classified_pid"] == 2 and source["unclassified_pid"] == 1
    assert {r["cell"] for r in source["records"] if r["channel"] == "TTS"} == {"N10", "N11", "N12"}
    assert {r["key"] for r in source["records"]} == {"PID:10", "TTS:10", "PID:11", "TTS:11", "TTS:12", "PID:13"}
    assert FULL_NAMES == {"เจมส์": "นายชัชนันท์ ไชยยะ", "ตั้ง": "นายยุทธนา ภูมิ่งเดือน", "ปอนด์": "นายธนภัทร ลาเลิศ", "บังนัน": "นายอนันต์ สาและ", "เคณ": "นายภูวณัฐ ชูสุวรรณ์"}
    assert list(SHIFTS) == ["1", "2", "3", "4"]


@pytest.mark.django_db
def test_manifest_shift_handover_supervisor_switch_and_missing_fields_are_explicit():
    source = fixture_source()
    manifest = make_manifest(source, "cannot override confirmed name", {"2026-10-01": "4"}, {"PID:10": "1", "TTS:10": "2", "PID:11": "unknown"})
    assert manifest["full_name"] == FULL_NAMES["เจมส์"]
    assert len(manifest["records"]) == 6
    by_key = {r["key"]: r for r in manifest["records"]}
    assert by_key["PID:10"]["shift"] == "1" and by_key["TTS:10"]["shift"] == "2"
    assert by_key["TTS:11"]["shift"] == "4" and by_key["PID:11"]["shift"] is None
    assert {r["day"] for r in manifest["records"]} == {"2026-10-01"}
    assert manifest["unassigned_records"] == 1
    for assignments, overrides in [({"2026-09-01": "1"}, {}), ({"2026-10-01": "5"}, {}), ({}, {"TTS:999": "1"})]:
        with pytest.raises(ValueError): make_manifest(source, "", assignments, overrides)
    unknown = word_source(MONTH, "ศักดิ์", NOW)
    with pytest.raises(ValueError): make_manifest(unknown, "", {})
    assert make_manifest(unknown, "ชื่อจริงที่ระบุเอง", {})["full_name"] == "ชื่อจริงที่ระบุเอง"


@pytest.mark.django_db
def test_docx_two_sections_full_text_counts_pairing_and_preserved_package():
    source = fixture_source()
    manifest = make_manifest(source, "", {"2026-10-01": "4"}, {"TTS:10": "2"})
    data = render_word(manifest, "test-report", NOW)
    template = settings.BASE_DIR / "private/report-templates/monthly-1.docx"
    before = template.read_bytes()
    with ZipFile(template) as original, ZipFile(BytesIO(data)) as rendered:
        assert original.namelist() == rendered.namelist()
        for part in original.namelist():
            if part != "word/document.xml": assert original.read(part) == rendered.read(part)
        xml = ET.fromstring(rendered.read("word/document.xml"))
    assert template.read_bytes() == before
    text = "\n".join(xml.xpath("//w:t/text()", namespaces=NS))
    assert text.count("MARK_PID_ONE") == text.count("MARK_TTS_ONE") == 2
    assert text.count("MARK_TTS_ONLY") == text.count("MARK_PID_UNKNOWN") == 1
    assert text.count(FULL_NAMES["เจมส์"]) == 2 and "นายอนันต์" not in text
    assert "กันยายน" not in text and text.count("เดือนตุลาคม 2569") == 2
    assert "ผู้คุม/ตรวจ" in text and "ผลัดที่ 2" in text
    assert len(xml.findall(".//w:sectPr", NS)) == 2
    tables = xml.findall(".//w:tbl", NS)[1:]
    assert len(tables) == 2
    for table in tables:
        assert table.find("w:tr/w:trPr/w:tblHeader", NS) is not None
        assert len(table.findall("w:tr/w:trPr/w:tblHeader", NS)) >= 2
    pairs = ["|".join(row.xpath(".//w:t/text()", namespaces=NS)) for table in tables for row in table.findall("w:tr", NS)]
    assert sum("MARK_PID_ONE" in row and "MARK_TTS_ONE" in row for row in pairs) == 1  # only same row AND same shift


@pytest.mark.django_db
def test_reports_idempotent_frozen_versions_and_stale_preview(tmp_path, settings):
    settings.MONTHLY_WORD_STORAGE = tmp_path
    source = fixture_source()
    report = create_word_report(source, "", {}, str(source["capture"].id))
    content = report_path(report).read_bytes()
    assert sha256(content).hexdigest() == report.checksum
    assert create_word_report(source, "", {}, str(source["capture"].id)).id == report.id
    second = create_word_report(source, "", {"2026-10-01": "1"}, str(source["capture"].id))
    assert second.id != report.id and report_path(report).read_bytes() == content
    with pytest.raises(ValueError): create_word_report(source, "", {}, "stale-capture")
    with pytest.raises(DatabaseError), transaction.atomic():
        MonthlyWordReport.objects.filter(pk=report.id).update(full_name="mutated")


@pytest.mark.django_db
def test_export_web_flow_session_invalid_input_download_and_integrity(client, tmp_path, settings):
    settings.MONTHLY_WORD_STORAGE = tmp_path
    source = fixture_source()
    url = "/reports/monthly/word/"
    assert client.get(url).status_code == 302
    session = client.session; session["selected_employee_id"] = str(local_users()[0].id); session.save()
    response = client.get(url, {"month": "2026-10", "recorder": "เจมส์"})
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    assert "นายชัชนันท์ ไชยยะ" in response.content.decode() and 'name="record_PID:10"' in response.content.decode()
    form = {"month": "2026-10", "recorder": "เจมส์", "capture": str(source["capture"].id), "shift_2026-10-01": "4", "record_TTS:10": "2"}
    response = client.post(url + "generate", form)
    assert response.status_code == 302 and "word-history" in response.url
    report = MonthlyWordReport.objects.get()
    dl = url + f"{report.id}/download"
    response = client.get(dl)
    assert response.status_code == 200
    assert b"PK" == b"".join(response.streaming_content)[:2]
    bad = {**form, "record_TTS:999": "2"}
    assert client.post(url + "generate", bad).status_code == 400
    assert MonthlyWordReport.objects.count() == 1
    report_path(report).write_bytes(b"corrupt")
    assert client.get(dl).status_code == 404
    client.session.flush()


@pytest.mark.django_db
def test_dates_tts_only_current_month_and_other_person_do_not_leak():
    month = date(2026, 11, 1)
    p = payload(month, recorder="เคณ", text="", read_at=NOW)
    for name, day in [("เคณ", "bad"), ("เคณ", "1/10/2569"), ("เคณ", "30/11/2569"), ("คนอื่น", "1/11/2569")]:
        row = p["rows"][-1].copy(); row[0], row[1] = name, day; p["rows"].append(row)
    capture_source(p, month)
    source = word_source(month, "เคณ", NOW)
    assert source["pid"] == 0 and source["tts"] == 1
    assert source["excluded"] == {"unknown_date": 1, "outside_month": 1, "future_date": 1}
    assert len(make_manifest(source, "", {})["records"]) == 1
    assert source["full_name"] == FULL_NAMES["เคณ"]


@pytest.mark.django_db
def test_word_inherits_template_font_and_blocks_faulty_development_layout(client, tmp_path, settings):
    settings.MONTHLY_WORD_STORAGE = tmp_path
    source = fixture_source()
    source["records"][0]["text"] = "⚠แจ้งเหตุ " + source["records"][0]["text"]
    report = create_word_report(source, "", {}, str(source["capture"].id))
    with ZipFile(report_path(report)) as z:
        xml = ET.fromstring(z.read("word/document.xml"))
    for p in xml.findall(".//w:p", NS):
        if any("MARK_" in text for text in p.xpath(".//w:t/text()", namespaces=NS)):
            for run in p.findall("w:r", NS):
                content = "".join(run.xpath("w:t/text()", namespaces=NS))
                assert "⚠" not in content
                expected_font = "Arial" if content in {"\u2060", "\u200b"} else "Sarabun"
                assert run.xpath("w:rPr/w:rFonts/@w:ascii", namespaces=NS) == [expected_font]
    last_paragraph = xml.find("w:body", NS)[-2]
    assert last_paragraph.tag.endswith("}p")
    assert last_paragraph.find("w:pPr/w:spacing", NS).get("{" + NS["w"] + "}line") == "20"
    old = MonthlyWordReport.objects.create(capture=report.capture, recorder=report.recorder, full_name=report.full_name,
        generated_at=NOW, template_version="monthly-owner-template-1", manifest=report.manifest, manifest_hash="old-faulty",
        file_key=report.file_key, checksum=report.checksum)
    session = client.session; session["selected_employee_id"] = str(local_users()[0].id); session.save()
    assert client.get(f"/reports/monthly/word/{old.id}/download").status_code == 404
