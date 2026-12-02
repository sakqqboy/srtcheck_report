import hashlib
from urllib.parse import urlencode

from django.contrib import messages
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.http import require_POST

from app.employees.services import selected_user
from .models import MonthlyWordReport
from .monthly import BANGKOK, latest_captures, month_label
from .monthly_views import _selection
from .monthly_word import FULL_NAMES, INVALID_DEVELOPMENT_LAYOUTS, SHIFTS, create_word_report, report_path, word_source
from .monthly_word_detail import DETAIL_HEADERS, assign_records, detail_groups
from .views import _local_only


def _context(request, month, recorder):
    context = word_source(month, recorder)
    months = set(latest_captures()) | {timezone.localdate(timezone=BANGKOK).replace(day=1), month}
    context["months"] = [{"value": m.strftime("%Y-%m"), "label": month_label(m)} for m in sorted(months, reverse=True)]
    history = MonthlyWordReport.objects.filter(capture__month=month, recorder=recorder).order_by("-generated_at")
    previous = history.first() if context["recorder"] else None
    assignments = previous.manifest.get("assignments", {}) if previous else {}
    overrides = previous.manifest.get("overrides", {}) if previous and previous.capture_id == context["capture"].id else {}
    schedule = context["shift_schedule"]
    if schedule:
        assignments = {day["value"]: schedule["planned"][day["value"]] for day in context["days"]}
        if not previous or previous.manifest.get("shift_schedule", {}).get("revision_id") != schedule["revision_id"]:
            overrides = {}
    if request.method == "POST":
        assignments, overrides = _assignments(request)
        context["full_name"] = FULL_NAMES.get(recorder, request.POST.get("full_name", ""))
    elif previous and not context["full_name"]:
        context["full_name"] = previous.full_name
    context["name_fixed"] = recorder in FULL_NAMES
    context["history"] = history[:20] if recorder else []
    for report in context["history"]:
        report.layout_valid = report.template_version not in INVALID_DEVELOPMENT_LAYOUTS
    records_by_day = {}
    for record in context["records"]:
        record["override"] = overrides.get(record["key"], "")
        records_by_day.setdefault(record["day"], []).append(record)
    for day in context["days"]:
        day["shift"] = assignments.get(day["value"], "")
        day["records"] = records_by_day[day["value"]]
    context["detail_headers"] = DETAIL_HEADERS
    try:
        context["detail_groups"] = detail_groups(assign_records(context, assignments, overrides), context["label"], SHIFTS)
    except ValueError as exc:
        context["detail_groups"], context["preview_error"] = [], str(exc)
    return context


def _assignments(request):
    assignments = {k.removeprefix("shift_"): v for k, v in request.POST.items() if k.startswith("shift_") and v}
    overrides = {k.removeprefix("record_"): v for k, v in request.POST.items() if k.startswith("record_") and v}
    return assignments, overrides


def index(request):
    _local_only()
    if selected_user(request) is None:
        return redirect("home")
    try:
        month, recorder = _selection(request)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("monthly_word")
    response = render(request, "monthly_word.html", _context(request, month, recorder))
    response["Cache-Control"] = "no-store"
    return response


@require_POST
def preview(request):
    _local_only()
    if selected_user(request) is None:
        return JsonResponse({"error": "เลือกชื่อผู้ใช้งานก่อน"}, status=403)
    try:
        month, recorder = _selection(request)
        context = _context(request, month, recorder)
        if not context["capture"] or not context["recorder"]:
            raise ValueError("เลือกผู้บันทึกที่มีข้อมูลในเดือนนี้")
        if str(context["capture"].pk) != request.POST.get("capture", ""):
            raise ValueError("ชุดข้อมูลเปลี่ยนแล้ว กรุณาเปิดหน้ารายงานใหม่")
        if (context["shift_schedule"] or {}).get("revision_id", "") != request.POST.get("schedule_revision", ""):
            raise ValueError("ตารางผลัดเปลี่ยนแล้ว กรุณาเปิดหน้ารายงานใหม่")
        if context.get("preview_error"):
            raise ValueError(context["preview_error"])
        response = JsonResponse({"html": render_to_string("monthly_word_details.html", context, request=request)})
    except ValueError as exc:
        response = JsonResponse({"error": str(exc)}, status=400)
    response["Cache-Control"] = "no-store"
    return response


@require_POST
def generate(request):
    _local_only()
    if selected_user(request) is None:
        return redirect("home")
    try:
        month, recorder = _selection(request)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("monthly_word")
    context = _context(request, month, recorder)
    try:
        assignments, overrides = _assignments(request)
        report = create_word_report(context, request.POST.get("full_name", ""), assignments,
                                    request.POST.get("capture", ""), overrides,
                                    expected_schedule=request.POST.get("schedule_revision", ""))
    except (ValueError, FileNotFoundError) as exc:
        context["error"] = str(exc) if isinstance(exc, ValueError) else "ไม่พบแบบฟอร์มรายงาน กรุณาตรวจการติดตั้ง"
        response = render(request, "monthly_word.html", context, status=400)
        response["Cache-Control"] = "no-store"
        return response
    messages.success(request, f"สร้างรายงานของ {report.full_name} แล้ว ดาวน์โหลดได้ในประวัติรายงาน")
    return redirect(reverse("monthly_word") + "?" + urlencode({"month": month.strftime("%Y-%m"), "recorder": recorder}) + "#word-history")


def download(request, report_id):
    _local_only()
    if selected_user(request) is None:
        raise Http404()
    report = get_object_or_404(MonthlyWordReport, pk=report_id)
    if report.template_version in INVALID_DEVELOPMENT_LAYOUTS:
        raise Http404("ฉบับทดสอบนี้ยังไม่ผ่านการตรวจรูปแบบ กรุณาสร้างรายงานฉบับใหม่")
    try:
        path = report_path(report)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != report.checksum:
            raise Http404("ไฟล์รายงานไม่ผ่านการตรวจความครบถ้วน")
    except ValueError:
        raise Http404() from None
    filename = f"รายงานประจำเดือน_{report.recorder}_{report.capture.month:%Y-%m}_{str(report.id)[:8]}.docx"
    response = FileResponse(path.open("rb"), as_attachment=True, filename=filename)
    response["Cache-Control"] = "no-store"
    return response
