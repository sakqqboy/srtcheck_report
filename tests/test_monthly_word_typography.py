from copy import deepcopy
from io import BytesIO
from zipfile import ZipFile

import pytest
from lxml import etree as ET

from app.reports.monthly_word import SHIFTS, make_manifest
from app.reports.monthly_word_detail import DETAIL_HEADERS, assign_records, detail_groups
from app.reports.monthly_word_render import render_word
from app.reports.monthly_word_text import display_text, text_tokens, word_layout_text, plain_layout_text
from tests.test_monthly_word import fixture_source, NOW, NS


@pytest.mark.django_db
def test_pid_numbering_restarts_daily_but_continues_across_shifts_and_keeps_tts():
    source = fixture_source()
    records = assign_records(source, {"2026-10-01": "1"}, {"PID:11": "2"})
    second = [{**r, "day": "2026-10-02"} for r in deepcopy(records)]
    groups = detail_groups([*records, *second], source["label"], SHIFTS)
    for day in ("2026-10-01", "2026-10-02"):
        assert [row["values"][0] for g in groups if g["day"] == day for row in g["rows"] if row["values"][0]] == ["1", "2", "3"]
    assert [row["values"][4] for g in groups for row in g["rows"] if row["values"][4]] == list("123456")


def test_thai_report_cleanup_preserves_facts_paragraphs_and_atomic_words():
    raw = "⚠️  ข.76\tล่าช้า 20 นาที เวลา 08:21น\r\n\r\n\r\n👩🏽‍💻 สัญญานขัดข้อง ➜ กรุณาสังเกตุ 🚉\nTrain 76 delayed 20 min."
    clean = display_text(raw)
    assert clean == "ข.76 ล่าช้า 20 นาที เวลา 08:21 น.\n\nสัญญาณขัดข้อง กรุณาสังเกต\nTrain 76 delayed 20 min."
    assert display_text(clean) == clean
    assert "08:21" in clean and "20" in clean and "76" in clean
    for value in (clean, "คาดการณ์ถึงสถานีกรุงเทพอภิวัฒน์", "ตะวันออก", "ข.76"):
        assert "".join(text_tokens(value)) == value
        assert plain_layout_text(word_layout_text(value)) == value
    assert "กรุงเทพอภิวัฒน์" in text_tokens("คาดการณ์ถึงสถานีกรุงเทพอภิวัฒน์")
    assert text_tokens("ตะวันออก") == ("ตะวันออก",)
    assert text_tokens("ข.76") == ("ข.76",)
    assert "สภาพราง" in text_tokens("ขัดข้องด้านสภาพราง")
    assert "เนื่องจาก" in text_tokens("ขัดข้องเนื่องจากกซข.ป.2542")
    assert "เ\u2060นื่\u2060อ" in word_layout_text("เนื่องจาก")


@pytest.mark.django_db
def test_frozen_cleaned_presentation_and_document_pagination_contract():
    source = fixture_source()
    raw = "⚠️ ข.76 สัญญานขัดข้อง\n\nTrain 76 delayed 20 min."
    source["records"][0]["text"] = raw
    manifest = make_manifest(source, "", {"2026-10-01": "2"})
    assert source["records"][0]["text"] == manifest["records"][0]["text"] == raw
    assert manifest["text_policy_version"] == "thai-report-2"
    assert manifest["detail_groups"][0]["rows"][0]["values"][1] == "ข.76 สัญญาณขัดข้อง\nTrain 76 delayed 20 min."
    with ZipFile(BytesIO(render_word(manifest, "typography", NOW))) as z:
        doc = ET.fromstring(z.read("word/document.xml"))
    table = doc.findall(".//w:tbl", NS)[1]
    rows = table.findall("w:tr", NS)
    header = rows[0].findall("w:tc", NS)
    assert header[0].xpath(".//w:t/text()", namespaces=NS) == ["จำนวน", "ประกาศ"]
    assert len(header[0].findall(".//w:br", NS)) == 1
    assert all(not c.findall(".//w:br", NS) for c in header[1:])
    assert len(rows[1].findall("w:tc", NS)) == 1
    assert all(r.find("w:trPr/w:cantSplit", NS) is not None for r in rows[2:])
    assert all(p.find("w:wordWrap", NS).get("{" + NS["w"] + "}val") == "1" for p in table.findall(".//w:pPr", NS))
    assert "⚠" not in "".join(doc.xpath("//w:t/text()", namespaces=NS))
