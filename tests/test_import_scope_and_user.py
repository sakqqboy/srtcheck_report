import json
from datetime import date
from dataclasses import replace

import pytest
from django.test import Client
from django.urls import reverse

from app.employees.services import local_users
from app.imports.adapters import MockSheetsReader
from app.imports.models import RecordRevision, ReconciliationCandidate
from app.imports.services import stage_tab
from app.reviews.acceptance import AcceptanceConflict, _read_fresh_source


class SnapshotReader:
    def __init__(self, tab):
        self.tab = tab

    def read_tab(self, sheet_id):
        return self.tab


def first_eight(tab):
    return replace(tab, columns="ABCDEFGH", headers={**{k: v for k, v in tab.headers.items() if k in "ABCDEFGH"}, "G": "G", "H": "สาย"}, rows=[
        {**row, "cells": {k: v for k, v in row["cells"].items() if k in "ABCDEFGH"}}
        for row in tab.rows
    ])


@pytest.mark.django_db
def test_scope_change_keeps_history_and_does_not_mark_tts_as_deleted():
    old_tab = MockSheetsReader().read_tab(900001)
    old_batch, _ = stage_tab(SnapshotReader(old_tab), 900001)
    tts = RecordRevision.objects.get(source_snapshot__batch=old_batch, source_snapshot__row_number=10)
    logical = tts.logical_record
    logical.current_accepted_revision = tts
    logical.save()
    tab = first_eight(old_tab)
    reader = SnapshotReader(tab)
    batch, created = stage_tab(reader, 900001)
    assert created and batch.mapping.version == 2 and old_batch.mapping.version == 1
    assert batch.coverage["columns"] == "ABCDEFGH" and batch.coverage["channels"] == ["PID"]
    assert RecordRevision.objects.filter(source_snapshot__batch=batch, channel="PID").count() == 3
    assert not RecordRevision.objects.filter(source_snapshot__batch=batch, channel="TTS").exists()
    for row in batch.rows.all():
        assert set(row.raw_cells) == set(row.formatted_cells) == set(row.source_cells) == set("ABCDEFGH")
        assert row.source_cells["H"] == f"H{row.row_number}" and row.read_at
    assert old_batch.rows.get(row_number=10).raw_cells["N"]
    logical.refresh_from_db()
    assert not logical.source_changed
    assert not ReconciliationCandidate.objects.filter(batch=batch, channel="TTS").exists()
    repeated, created_again = stage_tab(reader, 900001)
    assert not created_again and repeated.pk == batch.pk
    pid = RecordRevision.objects.get(source_snapshot__batch=batch, source_snapshot__row_number=11, channel="PID")
    assert _read_fresh_source(pid, reader)
    tab.rows[1]["cells"]["E"] = "changed source"
    with pytest.raises(AcceptanceConflict, match="changed"):
        _read_fresh_source(pid, reader)
    with pytest.raises(AcceptanceConflict, match="scope changed"):
        _read_fresh_source(tts, reader)


@pytest.mark.django_db
def test_eight_column_mapping_rejects_header_drift_and_extra_cells():
    tab = first_eight(MockSheetsReader().read_tab(900001))
    tab.headers["H"] = "unexpected"
    with pytest.raises(ValueError, match="mapping review"):
        stage_tab(SnapshotReader(tab), 900001)
    tab.headers["H"] = "สาย"
    tab.rows[0]["cells"]["N"] = "out of scope"
    with pytest.raises(ValueError, match="unexpected column"):
        stage_tab(SnapshotReader(tab), 900001)


@pytest.mark.django_db
def test_switch_user_applies_across_pages_and_preserves_other_sessions(client):
    users = local_users()
    ken = next(user for user in users if user.display_name == "เคณ")
    bang = next(user for user in users if user.display_name == "บังนัน")
    client.post(reverse("select_user"), {"employee_id": str(ken.pk)})
    other = Client()
    other.post(reverse("select_user"), {"employee_id": str(ken.pk)})
    for route in ("employees_index", "master_index", "reports_index", "change_user"):
        response = client.get(reverse(route))
        assert response.status_code == 200
        assert reverse("logout") in response.content.decode()
        assert response.context["selected_user"].pk == ken.pk
    assert client.get(reverse("home")).url == reverse("sources_page")
    assert client.get(reverse("select_user")).status_code == 405
    assert Client(enforce_csrf_checks=True).post(reverse("select_user"), {"employee_id": str(bang.pk)}).status_code == 403
    client.post(reverse("select_user"), {"employee_id": "unknown"})
    assert client.session["selected_employee_id"] == str(ken.pk)
    client.post(reverse("select_user"), {"employee_id": str(bang.pk)})
    response = client.get(reverse("reports_index"), {"employee_id": str(ken.pk)})
    assert response.context["report_employee"].pk == bang.pk
    assert response.context["selected_user"].pk == bang.pk
    assert other.session["selected_employee_id"] == str(ken.pk)


@pytest.mark.django_db
def test_preview_ignores_stale_local_snapshot_file(client, settings, tmp_path, monkeypatch):
    monkeypatch.setattr("app.imports.views.bangkok_today", lambda: date(2026, 10, 20))
    settings.BASE_DIR = tmp_path
    monkeypatch.setenv("GOOGLE_SPREADSHEET_ALLOWLIST", "synthetic-sheet")
    monkeypatch.delenv("GOOGLE_CREDENTIALS_REF", raising=False)
    path = tmp_path / "private" / "inspection" / "live_sheet_preview.json"
    path.parent.mkdir(parents=True)
    data = {"sheet_id": 900001, "range": "Example!A9:T18", "headers": list("ABCDEFGHIJKLMNOPQRST"), "rows": [{"row_number": 10, "values": ["เคณ", "20/10/2569", "excluded-value"]}]}
    path.write_text(json.dumps(data), encoding="utf-8")
    original = path.read_bytes()
    client.post(reverse("select_user"), {"employee_id": str(local_users()[0].pk)})
    response = client.get(reverse("sources_page"))
    assert response.context["preview"] is None
    assert "excluded-value" not in response.content.decode()
    assert "flash-error" not in response.content.decode()
    assert path.read_bytes() == original
