import uuid

from django.db import models


class ValidationRun(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    revision = models.ForeignKey("imports.RecordRevision", on_delete=models.PROTECT)
    input_hash = models.CharField(max_length=64)
    master_version = models.ForeignKey("masterdata.MasterVersion", null=True, on_delete=models.PROTECT)
    rule_version = models.CharField(max_length=50)
    parser_version = models.CharField(max_length=50)
    completed_at = models.DateTimeField(null=True)
    status = models.CharField(max_length=20)


class ValidationIssue(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run = models.ForeignKey(ValidationRun, on_delete=models.PROTECT, related_name="issues")
    rule_code = models.CharField(max_length=50)
    severity = models.CharField(max_length=10)
    certainty = models.CharField(max_length=20)
    source_cells = models.JSONField()
    observed = models.JSONField()
    expected = models.JSONField(null=True)
    message_th = models.TextField()
    suggestion = models.TextField(blank=True)
    evidence = models.JSONField(default=dict)
