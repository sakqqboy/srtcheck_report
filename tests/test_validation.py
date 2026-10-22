import json
from datetime import date

import pytest
from django.conf import settings
from django.utils import timezone

from app.employees.models import Employee, EmployeeAlias
from app.imports.adapters import MockSheetsReader
from app.imports.models import RecordRevision
from app.imports.services import stage_tab
from app.masterdata.services import activate_master, preview_master
from app.validation.services import parse_record_date, validate_revision
from tests.test_masterdata import workbook_bytes


@pytest.mark.parametrize("value,expected", [
    ("17/10/2569", date(2026, 10, 17)),
    ("2026-10-17", date(2026, 10, 17)),
    ("๒๙/๐๒/๒๕๖๗", date(2024, 2, 29)),
])
def test_record_date_calendars(value, expected):
    assert parse_record_date(value) == (expected, None)


@pytest.mark.parametrize("value", ["29/02/2569", "17/10/69", "25:71", ""])
def test_invalid_or_ambiguous_dates_are_unknown(value):
    parsed, reason = parse_record_date(value)
    assert parsed is None and reason


@pytest.mark.django_db
def test_validation_keeps_tts_only_independent_and_reports_train_mismatch(tmp_path, monkeypatch):
    fixture_path = MockSheetsReader().fixture_path
    monkeypatch.setattr(settings, "BASE_DIR", tmp_path)
    master, _ = preview_master(workbook_bytes())
    activate_master(master.id, None, acknowledge_conflicts=True)
    employee = Employee.objects.create(display_name="พนักงานตัวอย่าง ก")
    EmployeeAlias.objects.create(employee=employee, raw_name_normalized="พนักงานตัวอย่าง ก", verified_at=timezone.now(), verified_by="local_test")
    payload = json.loads(fixture_path.read_text(encoding="utf-8"))
    payload["tabs"][0]["rows"][1]["cells"]["D"] = "486"
    payload["tabs"][0]["rows"][1]["cells"]["H"] = "เหนือ"
    payload["tabs"][0]["rows"][0]["cells"]["N"] = "ข้อมูลจำลอง: ขบวน 630 ดีเซล 4519"
    file = tmp_path / "edited.json"
    file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    batch, _ = stage_tab(MockSheetsReader(file), 900001)
    pid = RecordRevision.objects.get(source_snapshot__batch=batch, source_snapshot__row_number=11, channel="PID")
    pid_run = validate_revision(pid)
    assert pid_run.issues.filter(rule_code="VAL-TRAIN-02", severity="error").exists()
    assert not pid_run.issues.filter(rule_code="VAL-LANG-01").exists()
    assert pid_run.issues.filter(rule_code="VAL-TRAIN-02").first().source_cells == ["D11", "E11"]
    route_issue = pid_run.issues.get(rule_code="VAL-ROUTE-01")
    assert route_issue.observed["train_no"] == "486"
    assert route_issue.source_cells == ["D11", "H11"]
    pid.refresh_from_db()
    assert pid.employee_id == employee.id and pid.record_date == date(2026, 10, 17)
    tts = RecordRevision.objects.get(source_snapshot__batch=batch, source_snapshot__row_number=10, channel="TTS")
    tts_run = validate_revision(tts)
    assert not tts_run.issues.filter(rule_code="VAL-CAUSE-01").exists()
    assert not tts_run.issues.filter(observed__train_no="4519").exists()
    assert tts_run.issues.filter(rule_code="VAL-TRAIN-01", observed__train_no="630").exists()
