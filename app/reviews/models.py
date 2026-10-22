import uuid

from django.db import models


class IssueDecision(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    issue = models.ForeignKey("validation.ValidationIssue", on_delete=models.PROTECT)
    action = models.CharField(max_length=40)
    reason = models.TextField(blank=True)
    selected_actor = models.ForeignKey("employees.Employee", on_delete=models.PROTECT)
    session_id = models.CharField(max_length=100)
    gateway_subject = models.CharField(max_length=255, null=True, blank=True)
    decided_at = models.DateTimeField()


class Acceptance(models.Model):
    METHOD_CHOICES = [("explicit", "Explicit reviewer acceptance"), ("owner_assumed", "Owner assumed accepted")]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    revision = models.OneToOneField("imports.RecordRevision", on_delete=models.PROTECT)
    validation_run = models.ForeignKey("validation.ValidationRun", on_delete=models.PROTECT)
    selected_actor = models.ForeignKey("employees.Employee", on_delete=models.PROTECT)
    acknowledged_at = models.DateTimeField()
    last_source_check_at = models.DateTimeField()
    source_hash_at_check = models.CharField(max_length=64)
    manifest_hash = models.CharField(max_length=64)
    accepted_at = models.DateTimeField()
    idempotency_key = models.UUIDField(unique=True)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default="explicit")
