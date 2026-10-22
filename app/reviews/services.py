"""Explicit, immutable human decisions for validation issues."""

from django.db import transaction
from django.utils import timezone

from app.imports.models import RecordRevision
from app.validation.models import ValidationRun

from .models import IssueDecision


def decide_issue(issue, selected_actor, action, reason, expected_lock_version, session_id="local"):
    if action not in {"accepted_exception", "dismissed_with_evidence"} or not reason.strip():
        raise ValueError("Issue decision needs an allowed action and reason")
    if issue.severity == "blocker":
        raise ValueError("Blocker cannot be bypassed")
    with transaction.atomic():
        revision = RecordRevision.objects.select_for_update().get(id=issue.run.revision_id)
        current_run = ValidationRun.objects.filter(revision=revision).order_by("-completed_at").first()
        if current_run.id != issue.run_id or revision.lock_version != expected_lock_version:
            raise ValueError("Review changed; refresh before deciding")
        decision = IssueDecision.objects.create(
            issue=issue, action=action, reason=reason.strip(), selected_actor=selected_actor,
            session_id=session_id, decided_at=timezone.now(),
        )
        revision.lock_version += 1
        revision.save(update_fields=["lock_version"])
        return decision
