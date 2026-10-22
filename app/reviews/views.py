import uuid

from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from app.employees.models import Employee
from app.validation.models import ValidationIssue

from .services import decide_issue
from .acceptance import AcceptanceConflict, accept_revision, revoke_revision


@require_POST
def issue_decision(request, issue_id):
    if settings.APP_ENV != "dev":
        raise Http404()
    issue = get_object_or_404(ValidationIssue.objects.select_related("run"), id=issue_id)
    actor = get_object_or_404(Employee, id=request.POST.get("selected_actor_id"), active=True)
    try:
        decide_issue(issue, actor, request.POST.get("action", ""), request.POST.get("reason", ""), int(request.POST.get("expected_lock_version", "-1")), request.session.session_key or "local_self_declared")
        messages.success(request, "บันทึกการตัดสินใจแล้ว ข้อความต้นทางไม่เปลี่ยน")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect("revision_detail", revision_id=issue.run.revision_id)


@require_POST
def accept(request, revision_id):
    if settings.APP_ENV != "dev":
        raise Http404()
    actor = get_object_or_404(Employee, id=request.POST.get("selected_actor_id"), active=True)
    try:
        receipt = accept_revision(
            revision_id, actor.id, request.POST.get("expected_hash", ""),
            int(request.POST.get("expected_lock_version", "-1")),
            uuid.UUID(request.POST.get("validation_run_id", "")),
            uuid.UUID(request.POST.get("idempotency_key", "")),
        )
        messages.success(request, f"บันทึกยืนยันแล้ว เลขหลักฐาน {receipt.id}; ผู้ยืนยันเป็นชื่อที่เลือกเอง")
    except (AcceptanceConflict, ValueError) as exc:
        messages.error(request, str(exc))
    return redirect("revision_detail", revision_id=revision_id)


@require_POST
def revoke(request, revision_id):
    if settings.APP_ENV != "dev":
        raise Http404()
    actor = get_object_or_404(Employee, id=request.POST.get("selected_actor_id"), active=True)
    try:
        revoke_revision(revision_id, actor.id, int(request.POST.get("expected_lock_version", "-1")), request.POST.get("reason", ""))
        messages.success(request, "เพิกถอนฉบับยืนยันแล้ว ประวัติเดิมยังอยู่")
    except (AcceptanceConflict, ValueError) as exc:
        messages.error(request, str(exc))
    return redirect("revision_detail", revision_id=revision_id)
