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
