import uuid

from django.db import models
from django.db.models import Q


class ImportSourceSetting(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    url = models.URLField(max_length=500)
    spreadsheet_id = models.CharField(max_length=200)
    sheet_id = models.BigIntegerField()
    lock_version = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(id=1), name="one_import_source_setting")]


class SourceConnection(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    spreadsheet_id = models.CharField(max_length=200, unique=True)
    credential_ref = models.CharField(max_length=200, blank=True)
    is_mock = models.BooleanField(default=False)


class SourceMapping(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.ForeignKey(SourceConnection, on_delete=models.PROTECT)
    sheet_id = models.BigIntegerField()
    sheet_title_observed = models.CharField(max_length=200)
    version = models.PositiveIntegerField()
    header_signature = models.CharField(max_length=64)
    field_columns = models.JSONField()
    date_policy = models.CharField(max_length=100)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source", "sheet_id", "version"], name="unique_source_mapping_version")]


class ImportBatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.ForeignKey(SourceConnection, on_delete=models.PROTECT)
    mapping = models.ForeignKey(SourceMapping, on_delete=models.PROTECT)
    sheet_id = models.BigIntegerField()
    started_at = models.DateTimeField()
    completed_at = models.DateTimeField(null=True, blank=True)
    snapshot_hash = models.CharField(max_length=64)
    status = models.CharField(max_length=20, choices=[("staged", "Staged"), ("partial", "Partial"), ("failed", "Failed")])
    coverage = models.JSONField(default=dict)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source", "sheet_id", "mapping", "snapshot_hash"], name="unique_import_snapshot")]


class SourceRowSnapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    batch = models.ForeignKey(ImportBatch, on_delete=models.PROTECT, related_name="rows")
    sheet_id = models.BigIntegerField()
    row_number = models.PositiveIntegerField()
    raw_cells = models.JSONField()
    formatted_cells = models.JSONField()
    source_cells = models.JSONField(default=dict)
    row_hash = models.CharField(max_length=64)
    read_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["batch", "sheet_id", "row_number"], name="unique_snapshot_row")]


class ReconciliationCandidate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    batch = models.ForeignKey(ImportBatch, on_delete=models.PROTECT)
    source_snapshot = models.ForeignKey(SourceRowSnapshot, null=True, blank=True, on_delete=models.PROTECT)
    channel = models.CharField(max_length=3)
    reason = models.CharField(max_length=50)
    candidate_logical_ids = models.JSONField(default=list)
    status = models.CharField(max_length=20, default="pending")


class LogicalRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    channel = models.CharField(max_length=3, choices=[("PID", "PID"), ("TTS", "TTS")])
    reconciliation_status = models.CharField(max_length=20, default="pending")
    source_changed = models.BooleanField(default=False)
    current_accepted_revision = models.ForeignKey("RecordRevision", null=True, blank=True, on_delete=models.PROTECT, related_name="+")


class RecordRevision(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    logical_record = models.ForeignKey(LogicalRecord, on_delete=models.PROTECT, related_name="revisions")
    source_snapshot = models.ForeignKey(SourceRowSnapshot, on_delete=models.PROTECT)
    revision_no = models.PositiveIntegerField(default=1)
    channel = models.CharField(max_length=3, choices=[("PID", "PID"), ("TTS", "TTS")])
    content_hash = models.CharField(max_length=64)
    employee = models.ForeignKey("employees.Employee", null=True, blank=True, on_delete=models.PROTECT)
    record_date = models.DateField(null=True, blank=True)
    unknown_reason = models.CharField(max_length=255, null=True, blank=True)
    source_sequence = models.CharField(max_length=100, null=True, blank=True)
    raw_text = models.TextField(null=True, blank=True)
    normalized = models.JSONField(default=dict)
    parse_status = models.CharField(max_length=20, default="unparsed")
    status = models.CharField(max_length=20, default="imported")
    lock_version = models.PositiveIntegerField(default=0)
    accepted_at = models.DateTimeField(null=True, blank=True)
    superseded_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["logical_record", "revision_no"], name="unique_logical_revision"),
            models.UniqueConstraint(fields=["source_snapshot", "channel"], name="unique_snapshot_channel"),
            models.CheckConstraint(condition=Q(revision_no__gt=0), name="positive_revision_no"),
        ]
        indexes = [models.Index(fields=["employee", "record_date", "status"])]


class SavedSheetRow(models.Model):
    """Local acknowledgement of a source row; never writes back to Google Sheets."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    spreadsheet_id = models.CharField(max_length=200)
    sheet_id = models.BigIntegerField()
    row_number = models.PositiveIntegerField()
    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT)
    record_date = models.DateField(null=True, blank=True)
    source_hash = models.CharField(max_length=64)
    raw_cells = models.JSONField(default=dict)
    revision_no = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=[("saved", "Saved"), ("superseded", "Superseded")], default="saved")
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["spreadsheet_id", "sheet_id", "row_number", "revision_no"], name="unique_saved_sheet_row_revision"),
        ]
        indexes = [models.Index(fields=["spreadsheet_id", "sheet_id", "row_number", "status"], name="imports_spr_sheet_i_8b69e9_idx")]
