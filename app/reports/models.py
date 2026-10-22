import uuid

from django.db import models
from django.db.models import Q


class ReportJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT)
    period_type = models.CharField(max_length=10)
    period_start = models.DateField()
    period_end_exclusive = models.DateField()
    cutoff = models.DateTimeField()
    params_hash = models.CharField(max_length=64)
    template_version = models.CharField(max_length=50)
    status = models.CharField(max_length=20)
    file_key = models.CharField(max_length=500, null=True, blank=True)
    checksum = models.CharField(max_length=64, null=True, blank=True)
    coverage = models.JSONField(default=dict)
    manifest = models.JSONField(default=dict)
    generated_at = models.DateTimeField(null=True, blank=True)
    replaces_report = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT)
    error = models.TextField(blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(period_end_exclusive__gt=models.F("period_start")), name="report_valid_period")]


class ReportItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(ReportJob, on_delete=models.PROTECT, related_name="items")
    accepted_revision = models.ForeignKey("imports.RecordRevision", on_delete=models.PROTECT)
    channel = models.CharField(max_length=3)
    order_no = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["job", "accepted_revision"], name="unique_report_revision")]
