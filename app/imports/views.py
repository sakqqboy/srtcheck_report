import json

from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.decorators.http import require_GET

from .adapters import GOOGLE_IMPORT_COLUMNS, GoogleSheetsReader, GvizSheetsReader, MockSheetsReader, SheetsUnavailable
from .history import operator_history
from .latest import latest_row_snapshots
from .models import ImportBatch, ImportSourceSetting, RecordRevision
from .services import required_headers, stage_tab
from .schema import channel_config, snapshot_columns
from .presentation import display_headers, present_source_rows
from .selection import bangkok_today, matches_operator_day, thai_date
from .source_config import SourceSettingConflict, current_source, set_source_url
from .today import StaleTodayRow, cause_groups, save_today_row, today_rows
from app.employees.services import local_users, selected_user
from app.reviews.acceptance import AcceptanceConflict, assume_batch_accepted
from app.validation.services import validate_batch


def home(request):
    return redirect("sources_page" if selected_user(request) else "change_user")


@require_POST
def select_user(request):
    users = local_users()
    selected_id = request.POST.get("employee_id")
    if not any(str(user.id) == str(selected_id) for user in users):
        messages.error(request, "เลือกชื่อจากรายชื่อที่กำหนด")
        return redirect("home")
    request.session["selected_employee_id"] = str(selected_id)
    request.session.modified = True
    return redirect("sources_page")


@require_GET
def change_user(request):
    return render(request, "change_user.html", {"users": local_users()})


@require_POST
def logout(request):
    request.session.flush()
    return redirect("change_user")


@require_POST
def save_source_url(request):
    if settings.APP_ENV != "dev":
        raise Http404()
    if selected_user(request) is None:
        return redirect("change_user")
    try:
        set_source_url(request.POST.get("source_url", ""), request.POST.get("expected_version", ""))
        messages.success(request, "บันทึก URL ของ Google Sheets สำหรับการนำเข้าแล้ว")
    except (ValueError, SourceSettingConflict) as exc:
        messages.error(request, str(exc))
    return redirect("import_settings")


@require_POST
def import_mock(request):
    if not settings.MOCK_SHEETS or not request.session.get("allow_mock_demo"):
        raise Http404()
    reader = MockSheetsReader()
    sheet_id = reader.list_tabs()[0]["sheet_id"]
    batch, _ = stage_tab(reader, sheet_id)
    validate_batch(batch)
    return redirect("home")


def source_tabs(request):
    if settings.APP_ENV != "dev":
        raise Http404()
    if selected_user(request) is None:
        return JsonResponse({"error": "เลือกชื่อผู้ใช้งานก่อน"}, status=401)
    source = current_source()
    if source is None:
        return JsonResponse({"error": "กรุณากรอก URL ของ Google Sheets ก่อน"}, status=400)
    try:
        reader = GoogleSheetsReader(source.spreadsheet_id)
        tabs = [tab for tab in reader.list_tabs() if tab["sheet_id"] == source.sheet_id]
    except (ValueError, SheetsUnavailable) as exc:
        return JsonResponse({"error": str(exc)}, status=503)
    return JsonResponse({"tabs": tabs})


def sources_page(request):
    if settings.APP_ENV != "dev":
        raise Http404()
    actor = selected_user(request)
    if actor is None:
        return redirect("home")
    channel = "TTS" if request.GET.get("channel") == "TTS" else "PID"
    today = bangkok_today()
    source = current_source()
    spreadsheet_id = source.spreadsheet_id if source else None
    preview = None
    batches = ImportBatch.objects.select_related("mapping", "source").filter(
        source__spreadsheet_id=spreadsheet_id, sheet_id=source.sheet_id if source else -1,
        source__is_mock=False, status="staged",
    )
    batch = batches.order_by("-completed_at", "-started_at").first()
    if batch:
        source_rows = []
        for snapshot in sorted(latest_row_snapshots(spreadsheet_id, batch.sheet_id).values(), key=lambda row: -row.row_number):
            cells = snapshot.formatted_cells
            presence = "CDE" if channel == "PID" else channel_config("TTS", snapshot_columns(snapshot))["presence"]
            if matches_operator_day(cells, actor, today) and any(
                str(cells.get(column) or "").strip() for column in presence
            ):
                source_rows.append(snapshot)
        preview = {
            "spreadsheet_title": batch.source.name, "sheet_title": batch.mapping.sheet_title_observed,
            "sheet_id": batch.sheet_id, "read_at": batch.completed_at,
            "headers": display_headers(channel),
            "rows": present_source_rows(source_rows, channel),
        }
    return render(request, "sources.html", {
        "preview": preview, "today": today, "today_label": thai_date(today), "channel": channel,
        "selected_user": actor, "source_setting": source, "page_batch": batch.pk if batch else "",
    })


@require_GET
def my_records(request):
    if settings.APP_ENV != "dev":
        raise Http404()
    actor = selected_user(request)
    if actor is None:
        return redirect("change_user")
    channel = "TTS" if request.GET.get("channel") == "TTS" else "PID"
    groups = operator_history(actor, channel)
    total_days = sum(group["date"] is not None for group in groups)
    total_records = sum(len(group["rows"]) for group in groups)
    page_obj = Paginator(groups, 1).get_page(request.GET.get("page"))
    # Only analyse the visible day's rows, not every historical announcement.
    for group in page_obj.object_list:
        presented = present_source_rows([row["snapshot"] for row in group["rows"]], channel)
        for row, display in zip(group["rows"], presented):
            row.update(display)
    return render(request, "my_records.html", {
        "groups": groups, "page_obj": page_obj, "total_days": total_days,
        "total_records": total_records, "selected_user": actor,
        "channel": channel, "headers": display_headers(channel),
    })


@require_GET
def import_settings(request):
    if settings.APP_ENV != "dev":
        raise Http404()
    actor = selected_user(request)
    if actor is None:
        return redirect("change_user")
    return render(request, "import_settings.html", {
        "source_setting": current_source(),
        "selected_user": actor,
    })


def today_page(request):
    if settings.APP_ENV != "dev":
        raise Http404()
    actor = selected_user(request)
    if actor is None:
        return redirect("home")
    try:
        payload, rows = today_rows(actor)
        error = None
    except (KeyError, ValueError) as exc:
        payload, rows, error = {}, [], f"ยังอ่านข้อมูลที่นำเข้าไม่ได้: {exc}"
    return render(request, "today_rows.html", {"payload": payload, "rows": rows, "cause_groups": cause_groups(), "error": error, "selected_user": actor, "today": bangkok_today()})


@require_POST
def save_today(request, row_number):
    actor = selected_user(request)
    if actor is None:
        return redirect("home")
    try:
        save_today_row(actor, row_number, expected_hash=request.POST.get("source_hash"), confirm=request.POST.get("confirm") == "1")
        messages.success(request, f"บันทึกแถว {row_number} ลงฐานข้อมูล local แล้ว (ไม่แก้ Google Sheets)")
    except StaleTodayRow as exc:
        messages.warning(request, f"{exc} หากตรวจสอบแล้วให้กดบันทึกซ้ำเพื่อยืนยัน")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect("today_page")


@require_POST
def save_today_all(request):
    actor = selected_user(request)
    if actor is None:
        return redirect("home")
    try:
        _, rows = today_rows(actor)
        saved_count = 0
        stale = []
        for row in rows:
            if not row["saved"] or request.POST.get("confirm") == "1":
                try:
                    save_today_row(actor, row["row_number"], confirm=request.POST.get("confirm") == "1")
                    saved_count += 1
                except StaleTodayRow:
                    stale.append(str(row["row_number"]))
        if stale:
            messages.warning(request, "แถวที่ต้องยืนยันก่อนบันทึก: " + ", ".join(stale))
        else:
            messages.success(request, f"บันทึก {saved_count} รายการลงฐานข้อมูล local แล้ว")
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        messages.error(request, f"บันทึกทั้งหมดไม่ได้: {exc}")
    return redirect("today_page")


@require_POST
def import_google(request):
    if settings.APP_ENV != "dev":
        raise Http404()
    wants_json = "application/json" in request.headers.get("Accept", "")
    try:
        actor = selected_user(request)
        if actor is None:
            if wants_json:
                return JsonResponse({"error": "กรุณาเลือกชื่อผู้บันทึกข้อมูลก่อน"}, status=401)
            return redirect("home")
        source = current_source()
        if source is None:
            raise ValueError("กรุณากรอก URL ของ Google Sheets ก่อน")
        if str(source.lock_version) != request.POST.get("expected_version", ""):
            raise SourceSettingConflict("URL สำหรับนำเข้าเปลี่ยนแล้ว กรุณาโหลดหน้าใหม่")
        batches = ImportBatch.objects.filter(
            source__spreadsheet_id=source.spreadsheet_id, sheet_id=source.sheet_id,
            source__is_mock=False, status="staged",
        ).order_by("-completed_at", "-started_at", "-id")
        previous_batch = batches.first()
        target_date = bangkok_today()
        reader = GvizSheetsReader(
            source.spreadsheet_id, previous_batch=previous_batch,
            target_date=target_date, selected_actor=actor,
        )
        tab_data = reader.read_tab(source.sheet_id)
        if bangkok_today() != target_date:
            raise ValueError("วันปัจจุบันเปลี่ยนระหว่างอ่าน กรุณารีเฟรชอีกครั้ง")
        if any(not matches_operator_day(row.get("formatted_cells") or row["cells"], actor, target_date) for row in tab_data.rows):
            raise ValueError("แหล่งข้อมูลส่งแถวที่ไม่ใช่ของวันนี้หรือผู้บันทึกที่เลือก จึงยังไม่บันทึก")
        with transaction.atomic():
            latest_source = ImportSourceSetting.objects.select_for_update().filter(pk=1).first()
            if latest_source is None or latest_source.lock_version != source.lock_version:
                raise SourceSettingConflict("URL สำหรับนำเข้าเปลี่ยนระหว่างอ่าน กรุณาตรวจ URL แล้วดึงข้อมูลใหม่")
            if batches.values_list("pk", flat=True).first() != (previous_batch.pk if previous_batch else None):
                raise SourceSettingConflict("มีการรีเฟรชแท็บนี้ระหว่างอ่าน กรุณารีเฟรชอีกครั้งเพื่อดูข้อมูลล่าสุด")
            batch, created = stage_tab(reader, source.sheet_id, tab_data=tab_data)
            if created:
                accepted, skipped = assume_batch_accepted(
                    batch, actor, target_date=target_date, allow_partial=not batch.coverage.get("full_scan"),
                    refreshed_row_numbers=getattr(reader, "refreshed_row_numbers", None), accept_changed=True,
                )
            else:
                accepted = skipped = 0
        if wants_json:
            result = {"updated": created, "accepted": accepted, "skipped": skipped, "today": target_date.isoformat()}
            if "page_batch" in request.POST:
                result["reload"] = request.POST["page_batch"] != str(batch.pk)
            return JsonResponse(result)
        messages.success(request, f"รีเฟรชข้อมูลล่าสุดแล้ว บันทึกใหม่หรืออัปเดต {accepted} รายการ")
        if skipped:
            messages.warning(request, f"มี {skipped} รายการของวันนี้ที่ยังยอมรับไม่ได้ กรุณาตรวจข้อมูลให้ครบ")
    except (ValueError, OSError, SheetsUnavailable, AcceptanceConflict) as exc:
        if wants_json:
            status = 409 if isinstance(exc, SourceSettingConflict) else 503 if isinstance(exc, (OSError, SheetsUnavailable)) else 400
            return JsonResponse({"error": str(exc)}, status=status)
        messages.error(request, str(exc))
        return redirect("sources_page" if current_source() else "import_settings")
    return redirect(reverse("sources_page") + ("?channel=TTS" if request.POST.get("channel") == "TTS" else ""))


def live(request):
    return JsonResponse({"status": "live"})


def ready(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ready"})
