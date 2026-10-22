import uuid

from django.db import models
from django.db.models import Q


class MasterVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_hash = models.CharField(max_length=64, unique=True)
    object_key = models.CharField(max_length=500)
    parser_version = models.CharField(max_length=50)
    imported_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=[("preview", "Preview"), ("active", "Active"), ("retired", "Retired")], default="preview")
    quality_summary = models.JSONField(default=dict)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["status"], condition=Q(status="active"), name="one_active_master_version")]


class MasterQualityIssue(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    version = models.ForeignKey(MasterVersion, on_delete=models.PROTECT, related_name="issues")
    code = models.CharField(max_length=50)
    severity = models.CharField(max_length=10)
    source_sheet = models.CharField(max_length=100)
    source_cells = models.JSONField()
    detail = models.TextField()


class TrainReference(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    version = models.ForeignKey(MasterVersion, on_delete=models.PROTECT)
    train_no = models.CharField(max_length=32)
    route = models.CharField(max_length=100, null=True, blank=True)
    train_type = models.CharField(max_length=100, null=True, blank=True)
    source_sheet = models.CharField(max_length=100)
    source_block = models.CharField(max_length=10)
    source_cells = models.JSONField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["version", "source_sheet", "source_block", "source_cells"], name="unique_train_occurrence")]


class StationReference(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    version = models.ForeignKey(MasterVersion, on_delete=models.PROTECT)
    abbreviation = models.CharField(max_length=50, null=True, blank=True)
    name_th = models.CharField(max_length=255)
    station_code = models.CharField(max_length=50, null=True, blank=True)
    route = models.CharField(max_length=100)
    source_sheet = models.CharField(max_length=100)
    source_cells = models.JSONField()


class CauseReference(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    version = models.ForeignKey(MasterVersion, on_delete=models.PROTECT)
    kind = models.CharField(max_length=20, choices=[("main", "Main"), ("detail", "Detail")])
    group_code = models.CharField(max_length=100, null=True, blank=True)
    text_th = models.TextField()
    text_en = models.TextField(null=True, blank=True)
    source_sheet = models.CharField(max_length=100)
    source_cells = models.JSONField()
