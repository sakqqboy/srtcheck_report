"""Immutable, manually captured cause observations from a source tab."""

import uuid

from django.db import models


class CauseMasterVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    spreadsheet_id = models.CharField(max_length=200)
    sheet_id = models.BigIntegerField()
    content_hash = models.CharField(max_length=64)
    read_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["spreadsheet_id", "sheet_id", "content_hash"], name="unique_cause_master_content")]


class CauseCode(models.Model):
    master = models.ForeignKey(CauseMasterVersion, on_delete=models.PROTECT, related_name="codes")
    code = models.PositiveSmallIntegerField()
    label = models.TextField()
    label_cell = models.CharField(max_length=8)
    code_cell = models.CharField(max_length=8)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["master", "code"], name="unique_cause_code_version")]


class CauseCollectionRun(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idempotency_key = models.UUIDField(unique=True)
    master = models.ForeignKey(CauseMasterVersion, on_delete=models.PROTECT)
    spreadsheet_id = models.CharField(max_length=200)
    sheet_id = models.BigIntegerField()
    source_setting_version = models.PositiveIntegerField()
    source_hash = models.CharField(max_length=64, null=True, blank=True)
    selected_actor = models.ForeignKey("employees.Employee", on_delete=models.PROTECT)
    requested_at = models.DateTimeField()
    completed_at = models.DateTimeField()
    last_scanned_row = models.PositiveIntegerField()
    observation_count = models.PositiveIntegerField()
    coverage_note = models.TextField()


class CauseObservation(models.Model):
    run = models.ForeignKey(CauseCollectionRun, on_delete=models.PROTECT, related_name="observations")
    row_number = models.PositiveIntegerField()
    read_at = models.DateTimeField()
    row_hash = models.CharField(max_length=64)
    raw_cells = models.JSONField()
    formatted_cells = models.JSONField()
    source_cells = models.JSONField(default=dict)
    recorder_raw = models.TextField(null=True, blank=True)
    code_raw = models.TextField(null=True, blank=True)
    code = models.PositiveSmallIntegerField(null=True, blank=True)
    reason_raw = models.TextField(null=True, blank=True)
    reason_key = models.TextField(null=True, blank=True)
    unknown_reason = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["run", "row_number"], name="unique_cause_observation_row")]
