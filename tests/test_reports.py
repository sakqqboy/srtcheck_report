import uuid
from io import BytesIO

import pytest
from django.utils import timezone
from docx import Document

from app.imports.adapters import MockSheetsReader
from app.reports.models import ReportItem, ReportJob
from app.reports.services import accepted_at_cutoff, create_report, freeze_manifest, private_report_path
from app.reviews.acceptance import accept_revision, revoke_revision
from app.employees.services import local_users
from tests.test_acceptance import setup_review


def mark_source_real(revision):
    source = revision.source_snapshot.batch.source
    source.is_mock = False
    source.save(update_fields=["is_mock"])


@pytest.mark.django_db
def test_report_freezes_only_active_accepted_revisions_at_cutoff(tmp_path, monkeypatch):
    fixture, actor, revision, run = setup_review(tmp_path, monkeypatch)
    mark_source_real(revision)
    employee = revision.employee
    before = timezone.now()
    assert accepted_at_cutoff(employee, revision.record_date, revision.record_date.replace(day=revision.record_date.day + 1), before) == []
    accept_revision(revision.id, actor.id, revision.content_hash, revision.lock_version, run.id, uuid.uuid4(), MockSheetsReader(fixture))
    revision.refresh_from_db()
    after_accept = timezone.now()
    manifest = freeze_manifest(employee, "daily", revision.record_date.isoformat(), after_accept)
    assert manifest["counts"] == {"PID": 0, "TTS": 1, "exceptions": 0, "issues": 0, "owner_assumed": 0}
    assert manifest["items"][0]["snapshot_id"] == str(revision.source_snapshot_id)
    revoke_revision(revision.id, actor.id, revision.lock_version, "ต้นทางไม่ควรใช้ในรายงานใหม่")
    assert freeze_manifest(employee, "daily", revision.record_date.isoformat(), after_accept)["counts"]["TTS"] == 1
    assert freeze_manifest(employee, "daily", revision.record_date.isoformat(), timezone.now())["counts"]["TTS"] == 0


@pytest.mark.django_db
def test_docx_report_is_immutable_private_and_counts_reconcile(tmp_path, monkeypatch, client):
    fixture, actor, revision, run = setup_review(tmp_path, monkeypatch)
    mark_source_real(revision)
    accept_revision(revision.id, actor.id, revision.content_hash, revision.lock_version, run.id, uuid.uuid4(), MockSheetsReader(fixture))
    with pytest.raises(ValueError, match="partial"):
        create_report(revision.employee_id, "daily", revision.record_date.isoformat(), timezone.now())
    job = create_report(revision.employee_id, "daily", revision.record_date.isoformat(), timezone.now(), allow_partial=True)
    path = private_report_path(job)
    assert job.status == "completed" and path.is_file()
    assert ReportItem.objects.filter(job=job).count() == job.manifest["counts"]["TTS"] == 1
    document = Document(BytesIO(path.read_bytes()))
    assert len(document.tables[0].rows) == 2
    assert revision.raw_text in document.tables[0].rows[1].cells[5].text
    ken = next(employee for employee in local_users() if employee.display_name == "เคณ")
    session = client.session
    session["selected_employee_id"] = str(ken.id)
    session.save()
    response = client.get(f"/reports/{job.id}/download")
    assert response.status_code == 200 and response["Cache-Control"] == "no-store"
    original = path.read_bytes()
    job.refresh_from_db()
    assert original == path.read_bytes() and ReportJob.objects.count() == 1


@pytest.mark.django_db
def test_monthly_and_yearly_counts_use_same_manifest(tmp_path, monkeypatch):
    fixture, actor, revision, run = setup_review(tmp_path, monkeypatch)
    mark_source_real(revision)
    accept_revision(revision.id, actor.id, revision.content_hash, revision.lock_version, run.id, uuid.uuid4(), MockSheetsReader(fixture))
    cutoff = timezone.now()
    month = freeze_manifest(revision.employee, "monthly", revision.record_date.strftime("%Y-%m"), cutoff)
    year = freeze_manifest(revision.employee, "yearly", str(revision.record_date.year), cutoff)
    assert month["counts"]["TTS"] == year["counts"]["TTS"] == 1
    assert sum(bucket["TTS"] for bucket in month["buckets"].values()) == 1
    assert sum(bucket["TTS"] for bucket in year["buckets"].values()) == 1
    ranged = freeze_manifest(revision.employee, "monthly", "", cutoff, date_from="2026-10-01", date_to="2026-10-30")
    assert ranged["period_start"] == "2026-10-01"
    assert ranged["period_end_exclusive"] == "2026-10-31"
    assert ranged["counts"]["TTS"] == 1
    summary = freeze_manifest(revision.employee, "monthly", revision.record_date.strftime("%Y-%m"), cutoff, include_details=False)
    from app.reports.services import render_docx
    rendered = Document(BytesIO(render_docx(summary, uuid.uuid4(), cutoff)))
    assert len(rendered.tables) == 1
