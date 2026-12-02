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


class MonthlyCapture(models.Model):
    """Owner-selected reporting data; independent of the review/acceptance workflow."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    spreadsheet_id = models.CharField(max_length=200)
    sheet_id = models.BigIntegerField()
    title = models.CharField(max_length=200)
    month = models.DateField()
    read_at = models.DateTimeField()
    source_hash = models.CharField(max_length=64)
    schema = models.JSONField()
    rows = models.JSONField()
    quality = models.JSONField(default=dict)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["spreadsheet_id", "sheet_id", "source_hash"], name="unique_monthly_capture")]
        indexes = [models.Index(fields=["month", "read_at"])]


class MonthlyForecast(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source_month = models.DateField()
    target_month = models.DateField()
    scope = models.CharField(max_length=255)  # empty = all; otherwise exact source recorder
    issued_at = models.DateTimeField()
    model_version = models.CharField(max_length=50)
    kind = models.CharField(max_length=20, default="forward", choices=[("forward", "Forward issued"), ("retrospective", "Calculated retrospectively")])
    input_hash = models.CharField(max_length=64)
    inputs = models.JSONField()
    prediction = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source_month", "scope", "model_version", "kind", "input_hash"], name="unique_monthly_forecast"),
            models.CheckConstraint(condition=Q(target_month__gt=models.F("source_month")), name="forecast_target_after_source"),
        ]
        indexes = [models.Index(fields=["scope", "target_month", "issued_at"])]


class MonthlyForecastEvaluation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    forecast = models.ForeignKey(MonthlyForecast, on_delete=models.PROTECT, related_name="evaluations")
    evaluated_at = models.DateTimeField()
    actual_hash = models.CharField(max_length=64)
    actual = models.JSONField()
    errors = models.JSONField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["forecast", "actual_hash"], name="unique_forecast_evaluation")]


class MonthlyWordReport(models.Model):
    """Frozen owner-requested source report, independent of accepted ReportJob."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    capture = models.ForeignKey(MonthlyCapture, on_delete=models.PROTECT)
    recorder = models.CharField(max_length=255)
    full_name = models.CharField(max_length=255)
    generated_at = models.DateTimeField()
    template_version = models.CharField(max_length=64)
    manifest = models.JSONField()
    manifest_hash = models.CharField(max_length=64, unique=True)
    file_key = models.CharField(max_length=500)
    checksum = models.CharField(max_length=64)

    class Meta:
        indexes = [models.Index(fields=["recorder", "generated_at"])]
