import json
import uuid

import pytest
from django.conf import settings
from django.utils import timezone

from app.audit.models import AuditEvent
from app.employees.models import Employee, EmployeeAlias
from app.imports.adapters import MockSheetsReader, SheetsUnavailable
from app.imports.models import RecordRevision
from app.imports.services import stage_tab
from app.masterdata.mock import mock_master_bytes
from app.masterdata.services import activate_master, preview_master
from app.reviews.acceptance import AcceptanceConflict, accept_revision, assume_batch_accepted
from app.reviews.models import Acceptance
from app.validation.services import validate_revision


def setup_review(tmp_path, monkeypatch):
    fixture = MockSheetsReader().fixture_path
    monkeypatch.setattr(settings, "BASE_DIR", tmp_path)
    master, _ = preview_master(mock_master_bytes())
    activate_master(master.id, None)
    owner = Employee.objects.create(display_name="พนักงานตัวอย่าง ก")
    actor = Employee.objects.create(display_name="ผู้ตรวจตัวอย่าง")
    EmployeeAlias.objects.create(employee=owner, raw_name_normalized="พนักงานตัวอย่าง ก", verified_at=timezone.now(), verified_by="local_test")
    batch, _ = stage_tab(MockSheetsReader(fixture), 900001)
    revision = RecordRevision.objects.get(source_snapshot__batch=batch, source_snapshot__row_number=10, channel="TTS")
    run = validate_revision(revision)
    revision.refresh_from_db()
    return fixture, actor, revision, run


@pytest.mark.django_db
def test_acceptance_is_explicit_fresh_and_idempotent(tmp_path, monkeypatch):
    fixture, actor, revision, run = setup_review(tmp_path, monkeypatch)
    assert run.issues.count() == 0
    key = uuid.uuid4()
    receipt = accept_revision(revision.id, actor.id, revision.content_hash, revision.lock_version, run.id, key, MockSheetsReader(fixture))
    assert receipt.last_source_check_at and receipt.source_hash_at_check == revision.content_hash
    repeated = accept_revision(revision.id, actor.id, revision.content_hash, revision.lock_version, run.id, key, MockSheetsReader(fixture))
    assert repeated.id == receipt.id
    assert Acceptance.objects.count() == 1 and AuditEvent.objects.count() == 1
    revision.refresh_from_db()
    assert revision.status == "accepted"
    assert revision.logical_record.current_accepted_revision_id == revision.id


@pytest.mark.django_db
def test_acceptance_rejects_stale_source_and_unreachable_source(tmp_path, monkeypatch):
    fixture, actor, revision, run = setup_review(tmp_path, monkeypatch)
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    payload["tabs"][0]["rows"][0]["cells"]["N"] = "ข้อมูลจำลอง: ต้นทางเปลี่ยน"
    changed = tmp_path / "changed.json"
    changed.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(AcceptanceConflict, match="Source changed"):
        accept_revision(revision.id, actor.id, revision.content_hash, revision.lock_version, run.id, uuid.uuid4(), MockSheetsReader(changed))

    class Unreachable:
        def read_tab(self, sheet_id):
            raise SheetsUnavailable("503")

    with pytest.raises(AcceptanceConflict, match="unavailable"):
        accept_revision(revision.id, actor.id, revision.content_hash, revision.lock_version, run.id, uuid.uuid4(), Unreachable())
    assert Acceptance.objects.count() == 0


@pytest.mark.django_db
def test_new_accepted_revision_supersedes_old_only_after_explicit_accept(tmp_path, monkeypatch):
    fixture, actor, old, old_run = setup_review(tmp_path, monkeypatch)
    accept_revision(old.id, actor.id, old.content_hash, old.lock_version, old_run.id, uuid.uuid4(), MockSheetsReader(fixture))
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    payload["tabs"][0]["rows"][0]["cells"]["N"] = "ข้อมูลจำลอง: ขบวน 630 รายงานเหตุใหม่"
    changed = tmp_path / "updated.json"
    changed.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    batch, _ = stage_tab(MockSheetsReader(changed), 900001)
    new = RecordRevision.objects.get(source_snapshot__batch=batch, source_snapshot__row_number=10, channel="TTS")
    assert new.logical_record_id == old.logical_record_id
    old.refresh_from_db()
    assert old.status == "accepted"
    run = validate_revision(new)
    new.refresh_from_db()
    accept_revision(new.id, actor.id, new.content_hash, new.lock_version, run.id, uuid.uuid4(), MockSheetsReader(changed))
    old.refresh_from_db()
    new.refresh_from_db()
    assert old.status == "superseded" and old.superseded_at
    assert new.status == "accepted"
    assert Acceptance.objects.count() == 2


@pytest.mark.django_db
def test_finalized_revision_cannot_be_revalidated_or_reused_with_different_request(tmp_path, monkeypatch):
    fixture, actor, revision, run = setup_review(tmp_path, monkeypatch)
    key = uuid.uuid4()
    accept_revision(revision.id, actor.id, revision.content_hash, revision.lock_version, run.id, key, MockSheetsReader(fixture))
    with pytest.raises(ValueError, match="Finalized"):
        validate_revision(revision.__class__.objects.get(id=revision.id))
    other = Employee.objects.create(display_name="ผู้ตรวจอีกคน")
    with pytest.raises(AcceptanceConflict, match="Idempotency"):
        accept_revision(revision.id, other.id, revision.content_hash, revision.lock_version, run.id, key, MockSheetsReader(fixture))
    assert AuditEvent.objects.count() == 1


@pytest.mark.django_db
def test_owner_assumption_is_audited_separately_from_validation(tmp_path, monkeypatch):
    fixture, actor, revision, run = setup_review(tmp_path, monkeypatch)
    batch = revision.source_snapshot.batch
    batch.source.is_mock = False
    batch.source.save(update_fields=["is_mock"])
    revision.refresh_from_db()
    assert revision.employee_id is not None
    accepted, skipped = assume_batch_accepted(batch, revision.employee)
    assert accepted > 0 and skipped == 0
    revision.refresh_from_db()
    assert revision.status == "accepted"
    assert revision.acceptance.method == "owner_assumed"
    assert revision.acceptance.selected_actor_id == revision.employee_id
    assert revision.acceptance.validation_run.status == "not_run"
    assert AuditEvent.objects.filter(action="owner_assumed_acceptance").count() == accepted
    repeated = assume_batch_accepted(batch, actor)
    assert repeated == (0, 0)
