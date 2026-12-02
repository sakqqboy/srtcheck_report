from datetime import date
from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from app.reports.monthly import month_label
from app.reports.views import _local_only
from .models import ShiftScheduleDraft, ShiftScheduleRevision
from .services import selected_user
from .shifts import (ROSTER, CoverageWarning, ScheduleConflict, ScheduleValidation, calendar_days,
                     can_manage, latest_revision, parse_schedule_month, save_draft, save_schedule)


def _month_link(month, offset):
    value = month.year * 12 + month.month - 1 + offset
    return date(value // 12, value % 12 + 1, 1).strftime("%Y-%m") if 1900 * 12 <= value < 9999 * 12 else ""


@require_http_methods(["GET", "POST"])
def index(request):
    _local_only()
    actor = selected_user(request)
    if actor is None:
        return redirect("home")
    editable = can_manage(actor)
    if request.method == "POST" and not editable:
        raise PermissionDenied("เฉพาะผู้ตรวจที่บันทึกตารางผลัดได้")
    params = request.POST if request.method == "POST" else request.GET
    try:
        month = parse_schedule_month(params.get("month"))
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("shift_schedule")
    days = calendar_days(month)
    revision = latest_revision(month)
    version = revision.version if revision else 0
    grid = revision.assignments if revision else {p["key"]: {d["value"]: "" for d in days} for p in ROSTER}
    draft = ShiftScheduleDraft.objects.filter(schedule__month=month).select_related("saved_by").first() if editable else None
    if draft and draft.active:
        grid, version = draft.assignments, draft.base_version
    context = {"month_value": month.strftime("%Y-%m"), "month_label": month_label(month),
               "can_open_report": month <= timezone.localdate().replace(day=1),
               "days": days, "can_manage": editable, "revision": revision, "version": version,
               "draft": draft if draft and draft.active else None, "draft_version": draft.version if draft else 0,
               "previous_month": _month_link(month, -1), "next_month": _month_link(month, 1),
               "history": ShiftScheduleRevision.objects.filter(schedule__month=month).select_related("saved_by").order_by("-version")[:12]}
    status, invalid = 200, set()
    if request.method == "POST":
        grid = {p["key"]: {d["value"]: request.POST.get(f"shift_{p['key']}_{d['value']}", "")
                          for d in days} for p in ROSTER}
        context["version"] = request.POST.get("version", "")
        context["draft_version"] = request.POST.get("draft_version", "0")
        try:
            if any(len(request.POST.getlist(k)) != 1 for k in request.POST if k.startswith("shift_")):
                raise ValueError("พบช่องผลัดที่ส่งค่ามามากกว่าหนึ่งค่า กรุณาตรวจตาราง")
            action = request.POST.get("action", "publish")
            if action == "draft":
                saved, created = save_draft(month, grid, actor, request.POST.get("version"), request.POST.get("draft_version", "0"))
                messages.success(request, f"บันทึกฉบับร่าง {month_label(month)} แล้ว เปิดกลับมาทำต่อได้" if created else "ฉบับร่างนี้บันทึกไว้แล้ว")
            elif action == "publish":
                saved, created = save_schedule(month, grid, actor, request.POST.get("version"), request.POST.get("confirmation", ""), request.POST.get("draft_version", "0"))
                messages.success(request, f"บันทึกตารางผลัด {month_label(month)} ฉบับที่ {saved.version} แล้ว" if created else "ตารางนี้บันทึกไว้แล้ว ไม่มีการสร้างฉบับซ้ำ")
            else:
                raise ValueError("เลือกรูปแบบการบันทึกให้ถูกต้อง")
            return redirect(reverse("shift_schedule") + "?" + urlencode({"month": month.strftime("%Y-%m")}))
        except CoverageWarning as exc:
            context["warning_days"] = [{**item, "number": date.fromisoformat(item["date"]).day} for item in exc.missing]
            context["confirmation"] = exc.token
        except ScheduleValidation as exc:
            context["error"], invalid, status = str(exc), set(exc.cells), 400
        except ScheduleConflict as exc:
            context["error"], context["conflict"], status = str(exc), True, 409
        except ValueError as exc:
            context["error"], status = str(exc), 400
    rows = []
    for person in ROSTER:
        cells = []
        for day in days:
            name = f"shift_{person['key']}_{day['value']}"
            cells.append({**day, "name": name, "shift": grid[person["key"]][day["value"]], "invalid": name in invalid})
        rows.append({**person, "cells": cells})
    context["rows"] = rows
    context["filled"] = sum(v in ("0", "1", "2", "3", "4") for row in grid.values() for v in row.values())
    context["total"] = len(days) * len(ROSTER)
    response = render(request, "shift_schedule.html", context, status=status)
    response["Cache-Control"] = "no-store"
    return response
