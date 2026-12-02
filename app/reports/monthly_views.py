from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.http import require_POST

from app.employees.services import selected_user
from app.imports.adapters import SheetsUnavailable, read_csv_export
from app.imports.source_config import current_source
from .monthly import (BANGKOK, build_dashboard, capture_source, forecast_history, latest_captures,
                      parse_month, save_forecast_set)
from .views import _local_only


def _selection(request):
    params = request.POST if request.method == "POST" else request.GET
    today = timezone.localdate(timezone=BANGKOK)
    month = parse_month(params.get("month"), today)
    scope = params.get("recorder", "").strip()
    if len(scope) > 255:
        raise ValueError("ชื่อผู้บันทึกยาวเกินกำหนด")
    return month, scope


def index(request):
    _local_only()
    if selected_user(request) is None:
        return redirect("home")
    try:
        month, scope = _selection(request)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("monthly_report")
    context = build_dashboard(month, scope)
    context["detail_page"] = Paginator(context.pop("source_rows"), 30).get_page(request.GET.get("page"))
    response = render(request, "monthly_report.html", context)
    response["Cache-Control"] = "no-store"
    return response


@require_POST
def persist(request):
    _local_only()
    if selected_user(request) is None:
        return JsonResponse({"error": "เลือกชื่อผู้ใช้งานก่อน"}, status=403)
    try:
        month, scope = _selection(request)
        forecast = save_forecast_set(month, scope, expected_hash=request.POST.get("forecast_hash"))
        kind = "retrospective" if month < timezone.localdate(timezone=BANGKOK).replace(day=1) else "forward"
        history = forecast_history(scope, persist=True, kind=kind)
        return JsonResponse({"saved": forecast is not None, "id": str(forecast.id) if forecast else None,
                             "issued_at": timezone.localtime(forecast.issued_at, BANGKOK).strftime("%d/%m/%Y %H:%M") if forecast else None,
                             "evaluated_months": history["evaluated_months"],
                             "retrospective": kind == "retrospective",
                             "history_html": render_to_string("monthly_forecast_history.html", {"history": history})})
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)


@require_POST
def refresh(request):
    _local_only()
    if selected_user(request) is None:
        return JsonResponse({"error": "เลือกชื่อผู้ใช้งานก่อน"}, status=403)
    try:
        month, scope = _selection(request)
        prior = latest_captures().get(month)
        if prior:
            spreadsheet_id, sheet_id, title = prior.spreadsheet_id, prior.sheet_id, prior.title
        else:
            source = current_source()
            if not source or month != timezone.localdate(timezone=BANGKOK).replace(day=1):
                raise ValueError("เดือนนี้ยังไม่ได้กำหนดแท็บข้อมูลรายงาน")
            spreadsheet_id, sheet_id, title = source.spreadsheet_id, source.sheet_id, month.strftime("%Y-%m")
        _, lines = read_csv_export(spreadsheet_id, sheet_id)
        capture_source({"spreadsheet_id": spreadsheet_id, "sheet_id": sheet_id, "title": title,
                        "rows": lines, "read_at": timezone.now().isoformat()}, month)
        save_forecast_set(month, scope)
        kind = "retrospective" if month < timezone.localdate(timezone=BANGKOK).replace(day=1) else "forward"
        forecast_history(scope, persist=True, kind=kind)
        return JsonResponse({"ok": True})
    except (ValueError, SheetsUnavailable) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
