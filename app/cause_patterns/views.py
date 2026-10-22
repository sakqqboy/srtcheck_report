import uuid

from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from app.employees.services import selected_user
from app.imports.adapters import SheetsUnavailable
from app.imports.source_config import current_source

from .models import CauseCollectionRun
from .services import CollectionConflict, collect_latest
from .statistics import build_statistics


def _ken(request):
    actor = selected_user(request)
    if settings.APP_ENV != "dev" or actor is None or actor.display_name != "เคณ":
        raise Http404()
    return actor


@require_GET
def index(request):
    _ken(request)
    runs = list(CauseCollectionRun.objects.select_related("master").order_by("-completed_at")[:10])
    latest = runs[0] if runs else None
    statistics = build_statistics(
        period=request.GET.get("period"), year=request.GET.get("year"), month=request.GET.get("month"),
    )
    return render(request, "cause_patterns.html", {
        "runs": runs, "latest": latest, "statistics": statistics,
        "codes": latest.master.codes.order_by("code") if latest else [],
        "source_setting": current_source(), "idempotency_key": uuid.uuid4(),
    })


@require_POST
def collect(request):
    actor = _ken(request)
    try:
        run, created = collect_latest(
            actor=actor, expected_version=request.POST.get("expected_version"),
            idempotency_key=request.POST.get("idempotency_key"),
        )
        if created:
            messages.success(request, f"เก็บข้อมูลจากชีตล่าสุด {run.observation_count} แถวแล้ว")
        else:
            messages.info(request, "คำสั่งนี้บันทึกแล้ว ไม่มีการสร้างข้อมูลซ้ำ")
    except (CollectionConflict, SheetsUnavailable, ValueError) as exc:
        messages.error(request, str(exc))
    return redirect("cause_patterns_index")
