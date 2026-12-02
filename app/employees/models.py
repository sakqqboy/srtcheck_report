import uuid

from django.db import models


class Employee(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    display_name = models.CharField(max_length=255)
    active = models.BooleanField(default=True)
    lock_version = models.PositiveIntegerField(default=0)
    can_view_all_reports = models.BooleanField(default=False)


class EmployeeAlias(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT)
    raw_name_normalized = models.CharField(max_length=255, unique=True)
    verified_at = models.DateTimeField()
    verified_by = models.CharField(max_length=255)


class MonthlyShiftSchedule(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    month = models.DateField(unique=True)
    version = models.PositiveIntegerField(default=0)


class ShiftScheduleRevision(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    schedule = models.ForeignKey(MonthlyShiftSchedule, on_delete=models.PROTECT, related_name="revisions")
    version = models.PositiveIntegerField()
    roster = models.JSONField()
    assignments = models.JSONField()
    missing_shifts = models.JSONField()
    content_hash = models.CharField(max_length=64)
    saved_by = models.ForeignKey(Employee, on_delete=models.PROTECT)
    saved_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["schedule", "version"], name="unique_monthly_shift_revision")]


class ShiftScheduleDraft(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    schedule = models.OneToOneField(MonthlyShiftSchedule, on_delete=models.PROTECT, related_name="draft")
    version = models.PositiveIntegerField(default=1)
    base_version = models.PositiveIntegerField()
    assignments = models.JSONField()
    content_hash = models.CharField(max_length=64)
    saved_by = models.ForeignKey(Employee, on_delete=models.PROTECT)
    saved_at = models.DateTimeField()
    active = models.BooleanField(default=True)
