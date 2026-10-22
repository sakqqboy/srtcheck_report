import uuid

from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from app.employees.models import Employee
from app.imports.models import ImportBatch, RecordRevision
from app.employees.services import selected_user

from .models import ValidationRun
from .services import validate_batch, validate_revision


def _local_only():
    if settings.APP_ENV != "dev":
        raise Http404()


def queue(request):
    _local_only()
    if selected_user(request) is None:
        return redirect("home")
    batch = ImportBatch.objects.filter(status="staged", source__is_mock=False).order_by("-completed_at").first()
    revisions = RecordRevision.objects.select_related("source_snapshot", "employee").filter(source_snapshot__batch=batch).order_by("source_snapshot__row_number", "channel") if batch else []
    return render(request, "review_queue.html", {"batch": batch, "revisions": revisions})


def detail(request, revision_id):
    _local_only()
    if selected_user(request) is None:
        return redirect("home")
    revision = get_object_or_404(RecordRevision.objects.select_related("source_snapshot", "source_snapshot__batch", "employee", "logical_record"), id=revision_id)
    if revision.source_snapshot.batch.source.is_mock:
        raise Http404()
    run = ValidationRun.objects.filter(revision=revision).order_by("-completed_at").first()
    previous = RecordRevision.objects.filter(logical_record=revision.logical_record, revision_no__lt=revision.revision_no).order_by("-revision_no").first()
    source = revision.source_snapshot.batch.source
    source_url = None if source.is_mock else f"https://docs.google.com/spreadsheets/d/{source.spreadsheet_id}/edit#gid={revision.source_snapshot.sheet_id}&range={'E' if revision.channel == 'PID' else 'N'}{revision.source_snapshot.row_number}"
    return render(request, "revision_detail.html", {
        "revision": revision, "run": run, "issues": run.issues.all() if run else [],
        "previous": previous, "source_url": source_url, "actors": Employee.objects.filter(active=True).order_by("display_name"),
        "idempotency_key": uuid.uuid4(),
        "cells": [(col, revision.source_snapshot.source_cells.get(col, f"{col}{revision.source_snapshot.row_number}"), revision.source_snapshot.formatted_cells.get(col)) for col in revision.source_snapshot.raw_cells],
    })


@require_POST
def validate_one(request, revision_id):
    _local_only()
    if selected_user(request) is None:
        return redirect("home")
    revision = get_object_or_404(RecordRevision, id=revision_id)
    try:
        validate_revision(revision)
        messages.success(request, "ตรวจรายการใหม่แล้ว")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect("revision_detail", revision_id=revision.id)


@require_POST
def validate_latest_batch(request):
    _local_only()
    if selected_user(request) is None:
        return redirect("home")
    batch = ImportBatch.objects.filter(status="staged", source__is_mock=False).order_by("-completed_at").first()
    if batch is None:
        raise Http404()
    count = validate_batch(batch)
    messages.success(request, f"ตรวจ {count} รายการแล้ว")
    return redirect("review_queue")
