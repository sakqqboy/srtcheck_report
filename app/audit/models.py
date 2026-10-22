import uuid

from django.db import models


class AuditEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    occurred_at = models.DateTimeField()
    action = models.CharField(max_length=100)
    target_type = models.CharField(max_length=100)
    target_id = models.UUIDField()
    selected_actor = models.ForeignKey("employees.Employee", null=True, on_delete=models.PROTECT)
    gateway_subject = models.CharField(max_length=255, null=True, blank=True)
    before_hash = models.CharField(max_length=64, null=True, blank=True)
    after_hash = models.CharField(max_length=64, null=True, blank=True)
    reason = models.TextField(blank=True)
    correlation_id = models.UUIDField()
