"""Freshness-checked, idempotent acceptance transaction."""

import uuid

from django.db import IntegrityError, transaction
from django.utils import timezone

from app.audit.models import AuditEvent
from app.employees.models import Employee, EmployeeAlias
from app.imports.adapters import GoogleSheetsReader, MockSheetsReader, SheetsUnavailable
from app.imports.models import LogicalRecord, ReconciliationCandidate, RecordRevision
from app.imports.services import required_headers, review_hash, canonical_hash
from app.imports.selection import matches_operator_day
from app.masterdata.models import MasterVersion
from app.validation.models import ValidationRun
from app.validation.services import RULE_VERSION
from app.validation.services import parse_record_date

from .models import Acceptance, IssueDecision


class AcceptanceConflict(ValueError):
    pass


def _current_run(revision):
    return ValidationRun.objects.filter(revision=revision).order_by("-completed_at").first()


def _check_review(revision, validation_run_id):
    batch = revision.source_snapshot.batch
    run = _current_run(revision)
    master = MasterVersion.objects.filter(status="active").first()
    if batch.status != "staged" or batch.coverage.get("full_scan") is not True:
        raise AcceptanceConflict("Source snapshot is incomplete")
    if not run or run.id != validation_run_id or run.status != "completed" or run.input_hash != revision.content_hash or run.rule_version != RULE_VERSION or run.master_version_id != (master.id if master else None):
        raise AcceptanceConflict("Validation or master changed; revalidate")
    if not revision.employee_id or not revision.record_date or not revision.raw_text or not revision.raw_text.strip():
        raise AcceptanceConflict("Required reporting fields are incomplete")
    if ReconciliationCandidate.objects.filter(source_snapshot=revision.source_snapshot, channel=revision.channel, status="pending").exists():
        raise AcceptanceConflict("Source identity needs reconciliation")
    for issue in run.issues.all():
        if issue.severity == "blocker":
            raise AcceptanceConflict("Unresolved blocker")
        if issue.severity in {"error", "warning"} and not IssueDecision.objects.filter(issue=issue, action__in=["accepted_exception", "dismissed_with_evidence"]).exclude(reason="").exists():
            raise AcceptanceConflict("Issue decision with reason is required")
    return run


def _read_fresh_source(revision, reader=None):
    source = revision.source_snapshot.batch.source
    try:
        if reader is None:
            reader = MockSheetsReader() if source.is_mock else GoogleSheetsReader(source.spreadsheet_id)
        tab = reader.read_tab(revision.source_snapshot.sheet_id)
    except (SheetsUnavailable, OSError, ValueError) as exc:
        raise AcceptanceConflict("Source unavailable; retry after refresh") from exc
    if tab.columns != revision.source_snapshot.batch.coverage.get("columns", "ABCDEFGHIJKLMNOPQRST"):
        raise AcceptanceConflict("Source column scope changed; refresh")
    if tab.spreadsheet_id != source.spreadsheet_id or any(tab.headers.get(col) != name for col, name in required_headers(tab.columns).items()):
        raise AcceptanceConflict("Source mapping changed; refresh")
    matches = []
    for row in tab.rows:
        raw = {col: row["cells"].get(col) for col in tab.columns}
        observed = row.get("formatted_cells") or {}
        formatted = {col: "" if observed.get(col, raw[col]) is None else str(observed.get(col, raw[col])) for col in raw}
        if review_hash(revision.channel, raw, formatted, tab.columns) == revision.content_hash:
            matches.append(row)
    if len(matches) != 1:
        raise AcceptanceConflict("Source changed or identity is ambiguous; refresh")
    return timezone.now()


def accept_revision(revision_id, selected_actor_id, expected_hash, expected_lock_version, validation_run_id, idempotency_key, reader=None):
    prior = Acceptance.objects.filter(idempotency_key=idempotency_key).first()
    if prior:
        if prior.revision_id != revision_id or prior.selected_actor_id != selected_actor_id or prior.source_hash_at_check != expected_hash or prior.validation_run_id != validation_run_id:
            raise AcceptanceConflict("Idempotency key belongs to another acceptance request")
        return prior
    revision = RecordRevision.objects.select_related("source_snapshot__batch__source", "logical_record").get(id=revision_id)
    actor = Employee.objects.get(id=selected_actor_id, active=True)
    if revision.content_hash != expected_hash or revision.lock_version != expected_lock_version:
        raise AcceptanceConflict("Revision changed; refresh")
    if revision.status in {"accepted", "superseded", "revoked"}:
        raise AcceptanceConflict("Revision is already finalized")
    run = _check_review(revision, validation_run_id)
    checked_at = _read_fresh_source(revision, reader)
    try:
        with transaction.atomic():
            logical = LogicalRecord.objects.select_for_update().get(id=revision.logical_record_id)
            locked = RecordRevision.objects.select_for_update().get(id=revision_id)
            if locked.lock_version != expected_lock_version or locked.content_hash != expected_hash or _current_run(locked).id != run.id:
                raise AcceptanceConflict("Revision changed during acceptance")
            _check_review(locked, validation_run_id)
            now = timezone.now()
            receipt = Acceptance.objects.create(
                revision=locked, validation_run=run, selected_actor=actor,
                acknowledged_at=now, last_source_check_at=checked_at,
                source_hash_at_check=locked.content_hash,
                manifest_hash=canonical_hash({"revision": str(locked.id), "run": str(run.id), "actor": str(actor.id), "hash": locked.content_hash}),
                accepted_at=now, idempotency_key=idempotency_key,
            )
            old_id = logical.current_accepted_revision_id
            if old_id and old_id != locked.id:
                old = RecordRevision.objects.select_for_update().get(id=old_id)
                old.status = "superseded"
                old.superseded_at = now
                old.save(update_fields=["status", "superseded_at"])
            locked.status = "accepted"
            locked.accepted_at = now
            locked.lock_version += 1
            locked.save(update_fields=["status", "accepted_at", "lock_version"])
            logical.current_accepted_revision = locked
            logical.source_changed = False
            logical.save(update_fields=["current_accepted_revision", "source_changed"])
            AuditEvent.objects.create(
                occurred_at=now, action="accept_revision", target_type="record_revision", target_id=locked.id,
                selected_actor=actor, after_hash=locked.content_hash,
                correlation_id=uuid.uuid4(), reason="Explicit local acceptance; actor self-declared",
            )
            return receipt
    except IntegrityError:
        prior = Acceptance.objects.filter(idempotency_key=idempotency_key).first()
        if prior and prior.revision_id == revision_id:
            return prior
        raise AcceptanceConflict("Acceptance was already recorded by another request")


def revoke_revision(revision_id, selected_actor_id, expected_lock_version, reason):
    if not reason.strip():
        raise AcceptanceConflict("Revocation requires a reason")
    actor = Employee.objects.get(id=selected_actor_id, active=True)
    with transaction.atomic():
        identity = RecordRevision.objects.get(id=revision_id)
        logical = LogicalRecord.objects.select_for_update().get(id=identity.logical_record_id)
        revision = RecordRevision.objects.select_for_update().get(id=revision_id)
        if revision.lock_version != expected_lock_version or logical.current_accepted_revision_id != revision.id or revision.status != "accepted":
            raise AcceptanceConflict("Accepted revision changed; refresh")
        now = timezone.now()
        revision.revoked_at = now
        revision.status = "revoked"
        revision.lock_version += 1
        revision.save(update_fields=["revoked_at", "status", "lock_version"])
        logical.current_accepted_revision = None
        logical.save(update_fields=["current_accepted_revision"])
        AuditEvent.objects.create(
            occurred_at=now, action="revoke_revision", target_type="record_revision", target_id=revision.id,
            selected_actor=actor, before_hash=revision.content_hash, reason=reason.strip(), correlation_id=uuid.uuid4(),
        )
        return revision


def assume_batch_accepted(
    batch, selected_actor, *, target_date=None, new_rows_only=False,
    existing_row_numbers=frozenset(), allow_partial=False,
    refreshed_row_numbers=None, accept_changed=False,
):
    """Record an owner-authorized assumption, distinct from human validation."""
    if batch.source.is_mock or batch.status != "staged" or (batch.coverage.get("full_scan") is not True and not allow_partial):
        raise AcceptanceConflict("Assumed acceptance is only available for a complete real Google Sheets import")
    accepted = skipped = 0
    revision_ids = list(RecordRevision.objects.filter(source_snapshot__batch=batch).values_list("id", flat=True))
    with transaction.atomic():
        for revision_id in revision_ids:
            identity = RecordRevision.objects.only("logical_record_id").get(id=revision_id)
            logical = LogicalRecord.objects.select_for_update().get(id=identity.logical_record_id)
            revision = RecordRevision.objects.select_for_update().select_related("source_snapshot").get(id=revision_id)
            if revision.status in {"accepted", "superseded", "revoked"}:
                continue
            cells = revision.source_snapshot.formatted_cells
            if target_date is not None and not matches_operator_day(cells, selected_actor, target_date):
                continue
            if refreshed_row_numbers is not None and revision.source_snapshot.row_number not in refreshed_row_numbers:
                continue
            if new_rows_only and (revision.revision_no > 1 or revision.source_snapshot.row_number in existing_row_numbers):
                # A refreshed locator or an existing logical record needs review before replacing accepted content.
                continue
            if accept_changed and logical.current_accepted_revision_id:
                current = RecordRevision.objects.get(pk=logical.current_accepted_revision_id)
                if current.content_hash == revision.content_hash:
                    continue
            name = str(cells.get("A") or "").strip().casefold()
            alias = EmployeeAlias.objects.select_related("employee").filter(raw_name_normalized=name, employee__active=True).first() if name else None
            employee = alias.employee if alias else None
            record_date, date_reason = parse_record_date(cells.get("B") or revision.source_snapshot.raw_cells.get("B"))
            text = (revision.raw_text or "").strip()
            pending_identity = ReconciliationCandidate.objects.filter(source_snapshot=revision.source_snapshot, channel=revision.channel, status="pending").exists()
            if alias is None or date_reason or not text or pending_identity:
                reasons = []
                if alias is None:
                    reasons.append("employee_mapping_pending")
                if date_reason:
                    reasons.append(date_reason)
                if not text:
                    reasons.append("missing_channel_text")
                if pending_identity:
                    reasons.append("reconciliation_pending")
                revision.employee = employee
                revision.record_date = record_date
                revision.unknown_reason = ", ".join(reasons)
                revision.parse_status = "incomplete"
                revision.status = "needs_review"
                revision.save(update_fields=["employee", "record_date", "unknown_reason", "parse_status", "status"])
                skipped += 1
                continue
            logical = LogicalRecord.objects.select_for_update().get(id=revision.logical_record_id)
            now = timezone.now()
            revision.employee = employee
            revision.record_date = record_date
            revision.unknown_reason = None
            revision.parse_status = "owner_assumed"
            revision.normalized = {"assumption": "owner_assumed_accepted", "source_row": revision.source_snapshot.row_number}
            revision.status = "accepted"
            revision.accepted_at = now
            revision.lock_version += 1
            revision.save(update_fields=["employee", "record_date", "unknown_reason", "parse_status", "normalized", "status", "accepted_at", "lock_version"])
            run = ValidationRun.objects.create(
                revision=revision, input_hash=revision.content_hash, master_version=MasterVersion.objects.filter(status="active").first(),
                rule_version="owner-assumed-acceptance-v1", parser_version="not_run", completed_at=None, status="not_run",
            )
            manifest_hash = canonical_hash({"revision": str(revision.id), "hash": revision.content_hash, "method": "owner_assumed", "batch": str(batch.id)})
            receipt = Acceptance.objects.create(
                revision=revision, validation_run=run, selected_actor=selected_actor,
                acknowledged_at=now, last_source_check_at=revision.source_snapshot.read_at,
                source_hash_at_check=revision.content_hash, manifest_hash=manifest_hash,
                accepted_at=now, idempotency_key=uuid.uuid5(uuid.NAMESPACE_URL, f"owner-assumed:{revision.id}"),
                method="owner_assumed",
            )
            old_id = logical.current_accepted_revision_id
            if old_id and old_id != revision.id:
                old = RecordRevision.objects.select_for_update().get(id=old_id)
                if old.status == "accepted":
                    old.status = "superseded"
                    old.superseded_at = now
                    old.save(update_fields=["status", "superseded_at"])
            logical.current_accepted_revision = revision
            logical.source_changed = False
            logical.save(update_fields=["current_accepted_revision", "source_changed"])
            AuditEvent.objects.create(
                occurred_at=now, action="owner_assumed_acceptance", target_type="record_revision", target_id=revision.id,
                selected_actor=selected_actor, after_hash=revision.content_hash,
                correlation_id=uuid.uuid4(), reason="Owner instruction: assume accepted for read-only report display; not a human validation",
            )
            accepted += 1
    return accepted, skipped
