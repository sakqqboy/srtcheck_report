from copy import deepcopy
from io import BytesIO
from zipfile import ZipFile

import pytest
from django.template.loader import render_to_string
from lxml import etree as ET, html

from app.employees.services import local_users
from app.reports.models import MonthlyWordReport
from app.reports.monthly_word import SHIFTS, make_manifest
from app.reports.monthly_word_detail import DETAIL_HEADERS, assign_records, detail_groups
from app.reports.monthly_word_render import render_word
from app.reports.monthly_word_text import plain_layout_text
from tests.test_monthly_word import fixture_source, MONTH, NOW, NS


def web_tables(markup):
    tree = html.fromstring(markup)
    return tree.xpath('//table[contains(concat(" ",normalize-space(@class)," ")," mw-output-table ")]')


def word_text(cell):
    return plain_layout_text("".join(node.text or "" if node.tag.endswith("}t") else "\n"
                   for node in cell.iter() if node.tag.endswith("}t") or node.tag.endswith("}br")))


@pytest.mark.django_db
def test_shared_preview_and_docx_match_every_header_cell_order_and_record():
    source = fixture_source()
    source["records"][0]["text"] = '<script>alert("x")</script>\n\nภาษาไทย & English ⚠\n\nบรรทัดสุดท้าย'
    source["records"][3]["text"] = 'TTS\n\nคงบรรทัดว่างเดิม'
    source["records"][1]["raw_time"] = "00:00\n01:10"
    assignments = {"2026-10-01": "4"}
    overrides = {"PID:10": "1", "TTS:10": "2", "PID:11": "unknown"}
    records = assign_records(source, assignments, overrides)
    groups = detail_groups(records, source["label"], SHIFTS)
    assert groups[0]["rows"][0]["values"][1] == '<script>alert("x")</script>\nภาษาไทย & English\nบรรทัดสุดท้าย'
    assert any(row["values"][5] == 'TTS\n\nคงบรรทัดว่างเดิม' for group in groups for row in group["rows"])
    assert [g["shift"] for g in groups] == ["1", "2", "4", None]
    assert groups[0]["heading"] == "ผลัดที่ 1 | วันที่ 1 ตุลาคม พ.ศ. 2569 (เวลา 23:00–08:00 น.)"
    assert "ผู้คุม/ตรวจ" in groups[2]["heading"] and "08:30–17:30" in groups[2]["heading"]
    assert "ยังไม่ระบุเวลาผลัด" in groups[3]["heading"]
    markup = render_to_string("monthly_word_details.html", {"detail_groups": groups, "detail_headers": DETAIL_HEADERS})
    web = web_tables(markup)
    assert '<script>' not in markup and '&lt;script&gt;' in markup
    manifest = make_manifest(source, "", assignments, overrides)
    with ZipFile(BytesIO(render_word(manifest, "shared-preview", NOW))) as z:
        doc = ET.fromstring(z.read("word/document.xml"))
    tables = doc.findall(".//w:tbl", NS)[1:]
    assert len(tables) == len(web) == 4
    keys = []
    for group, webpage, word in zip(groups, web, tables):
        word_rows = word.findall("w:tr", NS)
        assert [word_text(c) for c in word_rows[1].findall("w:tc", NS)] == [group["heading"]]
        assert webpage.xpath('thead/tr[2]/th')[0].text_content() == group["heading"]
        assert [word_text(c) for c in word_rows[0].findall("w:tc", NS)] == list(DETAIL_HEADERS)
        assert [c.text_content() for c in webpage.xpath('thead/tr[1]/th')] == list(DETAIL_HEADERS)
        for row in word_rows[:2]:
            assert row.find("w:trPr/w:tblHeader", NS) is not None
        for expected, web_row, word_row in zip(group["rows"], webpage.xpath('tbody/tr'), word_rows[2:]):
            assert [c.text_content() for c in web_row.xpath('td')] == expected["values"]
            assert [word_text(c) for c in word_row.findall("w:tc", NS)] == expected["values"]
            keys.extend(expected["keys"])
            assert word_row.find("w:trPr/w:cantSplit", NS) is not None
        assert len(webpage.xpath('tbody/tr')) == len(word_rows) - 2 == len(group["rows"])
    assert sorted(keys) == sorted(r["key"] for r in source["records"])
    # Different days and missing shifts remain separate; an off day still includes all records.
    second_day = deepcopy(records[0]); second_day["day"] = "2026-10-02"; second_day["shift"] = "3"
    ordered = detail_groups([second_day, *records], source["label"], SHIFTS)
    assert ordered[-1]["day"] == "2026-10-02" and "15:00–24:00" in ordered[-1]["heading"]
    holiday = detail_groups(assign_records(source, {"2026-10-01": "0"}), source["label"], SHIFTS)
    assert len(holiday) == 1 and sum(len(row["keys"]) for row in holiday[0]["rows"]) == 6


@pytest.mark.django_db
def test_preview_endpoint_matches_export_and_rejects_stale_invalid_or_unauthorized(client, tmp_path, settings):
    settings.MONTHLY_WORD_STORAGE = tmp_path
    source = fixture_source()
    form = {"month": "2026-10", "recorder": "เจมส์", "capture": str(source["capture"].pk),
            "shift_2026-10-01": "1", "record_TTS:10": "3"}
    url = "/reports/monthly/word/preview"
    assert client.post(url, form).status_code == 403
    session = client.session; session["selected_employee_id"] = str(local_users()[0].pk); session.save()
    response = client.post(url, form)
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    first = web_tables(response.json()["html"])
    assert [t.get("data-shift") for t in first] == ["1", "3"]
    assert MonthlyWordReport.objects.count() == 0
    form["shift_2026-10-01"] = "2"
    response = client.post(url, form)
    rendered = web_tables(response.json()["html"])
    assert [t.get("data-shift") for t in rendered] == ["2", "3"]
    assert client.post("/reports/monthly/word/generate", form).status_code == 302
    report = MonthlyWordReport.objects.get()
    groups = detail_groups(report.manifest["records"], report.manifest["label"], report.manifest["shift_times"])
    assert [t.xpath('thead/tr[2]/th')[0].text_content() for t in rendered] == [g["heading"] for g in groups]
    for table, group in zip(rendered, groups):
        assert [[c.text_content() for c in row.xpath('td')] for row in table.xpath('tbody/tr')] == [r["values"] for r in group["rows"]]
    assert report.template_version == "monthly-owner-template-7"
    for invalid in ({"capture": "outdated"}, {"schedule_revision": "outdated"}, {"record_PID:999": "1"}, {"shift_2026-10-01": "9"}):
        response = client.post(url, {**form, **invalid})
        assert response.status_code == 400 and "error" in response.json()
    assert MonthlyWordReport.objects.count() == 1
