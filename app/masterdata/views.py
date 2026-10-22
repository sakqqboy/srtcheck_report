from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.db.models import Count

from app.employees.services import selected_user

from .models import MasterVersion, TrainReference
from .mock import mock_master_bytes
from .services import activate_master, preview_master
from .train_lookup import THAI_DIGITS, active_master


def _local_only():
    if settings.APP_ENV != "dev":
        raise Http404()


def index(request):
    _local_only()
    versions = MasterVersion.objects.order_by("-imported_at")[:20]
    selected = versions[0] if versions else None
    return render(request, "master.html", {"versions": versions, "selected": selected, "issues": selected.issues.all()[:100] if selected else []})


def train_catalog(request):
    _local_only()
    actor = selected_user(request)
    if actor is None:
        return redirect("change_user")
    master = active_master()
    query = request.GET.get("q", "").strip()[:32].translate(THAI_DIGITS)
    selected_route = request.GET.get("route", "").strip()[:100]
    routes = []
    page = None
    entries = []
    if master:
        base = TrainReference.objects.filter(version=master)
        routes = list(base.exclude(route__isnull=True).exclude(route="").values("route").annotate(count=Count("train_no", distinct=True)).order_by("route"))
        valid_routes = {item["route"] for item in routes}
        if selected_route and selected_route not in valid_routes:
            selected_route = ""
        filtered = base
        if selected_route:
            filtered = filtered.filter(route=selected_route)
        if query:
            filtered = filtered.filter(train_no__icontains=query)
        numbers = list(filtered.values_list("train_no", flat=True).distinct())
        numbers.sort(key=lambda number: (not number.isdigit(), int(number) if number.isdigit() else number))
        page = Paginator(numbers, 50).get_page(request.GET.get("page"))
        by_number = {}
        for ref in base.filter(train_no__in=page.object_list).only("train_no", "route", "train_type"):
            by_number.setdefault(ref.train_no, []).append(ref)
        for number in page.object_list:
            refs = by_number[number]
            known_routes = sorted({ref.route for ref in refs if ref.route})
            types = sorted({ref.train_type for ref in refs if ref.train_type})
            entries.append({
                "number": number,
                "routes": known_routes,
                "types": types,
                "uncertain": len(known_routes) != 1 or any(not ref.route for ref in refs),
            })
    return render(request, "train_catalog.html", {
        "selected_user": actor,
        "master": master,
        "routes": routes,
        "query": query,
        "selected_route": selected_route,
        "page": page,
        "entries": entries,
    })


@require_POST
def upload(request):
    _local_only()
    uploaded = request.FILES.get("file")
    if uploaded is None or not uploaded.name.lower().endswith(".xlsx") or uploaded.size > 20_000_000:
        messages.error(request, "เลือกไฟล์ XLSX ขนาดไม่เกิน 20 MB")
        return redirect("master_index")
    try:
        version, created = preview_master(uploaded.read())
        messages.success(request, "นำเข้าเวอร์ชันสำหรับตรวจแล้ว" if created else "ไฟล์นี้เคยนำเข้าแล้ว")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect("master_index")


@require_POST
def load_mock(request):
    _local_only()
    version, _ = preview_master(mock_master_bytes())
    messages.success(request, f"โหลด master จำลอง {version.file_hash[:12]} แล้ว กรุณาเปิดใช้เวอร์ชัน")
    return redirect("master_index")


@require_POST
def activate(request, version_id):
    _local_only()
    current = MasterVersion.objects.filter(status="active").first()
    expected = request.POST.get("expected_active_id") or None
    if (str(current.id) if current else None) != expected:
        messages.error(request, "เวอร์ชันอ้างอิงเปลี่ยนแล้ว กรุณาเปิดหน้าใหม่")
        return redirect("master_index")
    try:
        activate_master(version_id, current.id if current else None, request.POST.get("acknowledge_conflicts") == "on")
        messages.success(request, "เปิดใช้ master version แล้ว")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect("master_index")
