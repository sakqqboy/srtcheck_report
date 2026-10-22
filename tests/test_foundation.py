import json

import pytest
from django.urls import reverse

from app.imports.adapters import MockSheetsReader
from app.imports.models import ImportBatch, ReconciliationCandidate, RecordRevision, SourceRowSnapshot
from app.imports.services import stage_tab
from app.employees.services import local_users


@pytest.mark.django_db
def test_mock_staging_keeps_tts_only_both_channels_and_duplicate_rows():
    batch, created = stage_tab(MockSheetsReader(), 900001)
    assert created is True
    assert batch.coverage["rows_read"] == 5
    assert batch.coverage["ignored_rows"] == 1
    assert batch.coverage["reconciliation_pending"] == 0
    assert SourceRowSnapshot.objects.filter(batch=batch).count() == 5
    assert RecordRevision.objects.filter(channel="PID").count() == 3
    assert RecordRevision.objects.filter(channel="TTS").count() == 2
    tts_only = RecordRevision.objects.get(source_snapshot__row_number=10)
    assert tts_only.channel == "TTS"
    assert tts_only.source_snapshot.sheet_id == 900001
    assert tts_only.source_snapshot.formatted_cells["N"].startswith("ข้อมูลจำลอง")
    assert tts_only.unknown_reason == "employee_mapping_pending, date_parse_pending"
    assert RecordRevision.objects.filter(source_snapshot__row_number=11).count() == 2
    assert RecordRevision.objects.filter(source_snapshot__row_number=12).count() == 0
    duplicates = list(RecordRevision.objects.filter(source_snapshot__row_number__in=[13, 14]).order_by("source_snapshot__row_number"))
    assert len(duplicates) == 2
    assert duplicates[0].content_hash == duplicates[1].content_hash
    assert duplicates[0].logical_record_id != duplicates[1].logical_record_id


@pytest.mark.django_db
def test_same_snapshot_import_is_idempotent():
    reader = MockSheetsReader()
    first, created = stage_tab(reader, 900001)
    second, created_again = stage_tab(reader, 900001)
    assert created and not created_again
    assert first.pk == second.pk
    assert ImportBatch.objects.count() == 1
    assert RecordRevision.objects.count() == 5


@pytest.mark.django_db
def test_header_drift_fails_before_any_snapshot_is_committed(tmp_path):
    payload = json.loads(MockSheetsReader().fixture_path.read_text(encoding="utf-8"))
    payload["tabs"][0]["headers"]["N"] = "unexpected"
    file = tmp_path / "drift.json"
    file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="mapping review"):
        stage_tab(MockSheetsReader(file), 900001)
    assert ImportBatch.objects.count() == 0


@pytest.mark.django_db
def test_bad_row_rolls_back_batch(tmp_path):
    payload = json.loads(MockSheetsReader().fixture_path.read_text(encoding="utf-8"))
    payload["tabs"][0]["rows"].append({"row_number": 11, "cells": {"N": "duplicate locator"}})
    file = tmp_path / "bad.json"
    file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate source row"):
        stage_tab(MockSheetsReader(file), 900001)
    assert ImportBatch.objects.count() == 0


@pytest.mark.django_db
def test_refresh_creates_revision_for_unique_edit_and_keeps_duplicate_multiplicity(tmp_path):
    first_batch, _ = stage_tab(MockSheetsReader(), 900001)
    old_pid = RecordRevision.objects.get(source_snapshot__batch=first_batch, source_snapshot__row_number=11, channel="PID")
    payload = json.loads(MockSheetsReader().fixture_path.read_text(encoding="utf-8"))
    payload["tabs"][0]["rows"][1]["cells"]["E"] = "ข้อมูลจำลอง: แก้ไขประกาศขบวน 37"
    file = tmp_path / "edited.json"
    file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    second_batch, created = stage_tab(MockSheetsReader(file), 900001)
    assert created and second_batch.id != first_batch.id
    new_pid = RecordRevision.objects.get(source_snapshot__batch=second_batch, source_snapshot__row_number=11, channel="PID")
    assert new_pid.logical_record_id == old_pid.logical_record_id
    assert new_pid.revision_no == 2
    assert new_pid.source_snapshot.source_cells["E"] == "E11"
    assert new_pid.source_snapshot.read_at is not None
    assert ReconciliationCandidate.objects.filter(batch=second_batch, reason="ambiguous_identity").count() == 2
    assert RecordRevision.objects.filter(source_snapshot__batch=second_batch, source_snapshot__row_number__in=[13, 14]).count() == 2


@pytest.mark.django_db
def test_web_mock_import_uses_csrf_and_escapes_source_text(client, tmp_path, monkeypatch):
    payload = json.loads(MockSheetsReader().fixture_path.read_text(encoding="utf-8"))
    payload["tabs"][0]["rows"][0]["cells"]["N"] = "<script>alert(1)</script>"
    file = tmp_path / "xss.json"
    file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(MockSheetsReader, "__init__", lambda self: setattr(self, "fixture_path", file))
    from django.test import Client
    csrf_client = Client(enforce_csrf_checks=True)
    assert csrf_client.post(reverse("import_mock")).status_code == 403
    session = client.session
    session["allow_mock_demo"] = True
    session.save()
    response = client.post(reverse("import_mock"), follow=True)
    assert response.status_code == 200
    imported = RecordRevision.objects.get(source_snapshot__row_number=10, channel="TTS")
    source = imported.source_snapshot.batch.source
    source.is_mock = False
    source.save(update_fields=["is_mock"])
    ken = next(user for user in local_users() if user.display_name == "เคณ")
    session = client.session
    session["selected_employee_id"] = str(ken.id)
    session.save()
    content = client.get(reverse("revision_detail", args=[imported.id])).content.decode("utf-8")
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in content
    assert "<script>alert(1)</script>" not in content
    assert client.get(reverse("health_ready")).json() == {"status": "ready"}


@pytest.mark.django_db
def test_root_goes_to_name_chooser_then_import_page(client, monkeypatch):
    monkeypatch.delenv("GOOGLE_SPREADSHEET_ALLOWLIST", raising=False)
    monkeypatch.delenv("GOOGLE_CREDENTIALS_REF", raising=False)
    response = client.get(reverse("home"))
    assert response.status_code == 302 and response.url == reverse("change_user")
    chooser = client.get(response.url).content.decode("utf-8")
    assert "เลือกชื่อผู้บันทึกข้อมูล" in chooser
    assert all(name in chooser for name in ("ปอนด์", "เจมส์", "ตั้ง", "บังนัน", "เคณ"))
    ken = next(user for user in local_users() if user.display_name == "เคณ")
    response = client.post(reverse("select_user"), {"employee_id": str(ken.id)}, follow=True)
    content = response.content.decode("utf-8")
    assert response.status_code == 200 and "เคณ" in content
    assert response.redirect_chain[-1][0] == reverse("sources_page")
    assert "นำเข้าข้อมูลจาก Google Sheet ของวันที่" in content
    assert "เว็บ local ยังไม่มี credential" not in content
    assert "เว็บ local ยังไม่มี credential" not in client.get(reverse("import_settings")).content.decode("utf-8")
    assert "ข้อมูลจำลอง: ขบวน" not in content
