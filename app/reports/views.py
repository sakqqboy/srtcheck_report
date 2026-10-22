import hashlib
from datetime import datetime

from django.conf import settings
from django.contrib import messages
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from app.employees.models import Employee
from app.employees.services import local_users, selected_user

from .models import ReportJob
from .services import create_report, private_report_path


def _local_only():
    if settings.APP_ENV != "dev":
        raise Http404()


def _real_jobs():
    return ReportJob.objects.filter(Q(items__accepted_revision__source_snapshot__batch__source__is_mock=False) | Q(items__isnull=True)).distinct()


def index(request):
    _local_only()
    user = selected_user(request)
    if user is None:
        return redirect("home")
    is_ken = user.can_view_all_reports
    employees = local_users()
    requested_id = request.GET.get("employee_id", "all" if is_ken else str(user.id))
    if not is_ken:
        requested_id = str(user.id)
    if requested_id == "all" and is_ken:
        report_employee = None
        jobs = _real_jobs().select_related("employee").order_by("-generated_at", "-cutoff")[:100]
    else:
        report_employee = next((employee for employee in employees if str(employee.id) == requested_id), None)
        if report_employee is None:
            report_employee = user
            requested_id = str(user.id)
        jobs = _real_jobs().select_related("employee").filter(employee=report_employee).order_by("-generated_at", "-cutoff")[:100]
    return render(request, "reports.html", {
        "employees": employees,
        "jobs": jobs, "selected_user": user, "is_ken": is_ken,
        "report_employee": report_employee, "requested_employee_id": requested_id,
        "today": timezone.localdate(),
    })


@require_POST
def generate(request):
    _local_only()
    try:
        user = selected_user(request)
        if user is None:
            return redirect("home")
        requested_employee_id = request.POST.get("employee_id") if user.can_view_all_reports else str(user.id)
        allowed_ids = {str(item.id) for item in local_users()}
        if requested_employee_id not in allowed_ids:
            raise ValueError("เลือกผู้บันทึกจากรายชื่อที่กำหนด")
        cutoff_raw = request.POST.get("cutoff") or timezone.now().isoformat()
        cutoff = datetime.fromisoformat(cutoff_raw)
        if timezone.is_naive(cutoff):
            cutoff = timezone.make_aware(cutoff, timezone.get_current_timezone())
        job = create_report(
            requested_employee_id, request.POST.get("period_type"), request.POST.get("period_value", ""), cutoff,
            allow_partial=request.POST.get("allow_partial") == "on",
            include_details=request.POST.get("include_details") != "off",
            replaces_report_id=request.POST.get("replaces_report_id") or None,
            date_from=request.POST.get("date_from"), date_to=request.POST.get("date_to"),
        )
        messages.success(request, f"สร้างรายงาน {job.id} แล้ว ข้อมูลยืนยันบางส่วนตาม cutoff")
    except (ValueError, Employee.DoesNotExist, ReportJob.DoesNotExist) as exc:
        messages.error(request, str(exc))
    return redirect("reports_index")


def download(request, job_id):
    _local_only()
    job = get_object_or_404(_real_jobs(), id=job_id)
    user = selected_user(request)
    if user is None or (not user.can_view_all_reports and job.employee_id != user.id):
        raise Http404()
    try:
        path = private_report_path(job)
    except ValueError:
        raise Http404() from None
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != job.checksum:
        raise Http404("Report file failed integrity check")
    response = FileResponse(path.open("rb"), as_attachment=True, filename=f"srtcheck_report_{job.period_type}_{job.period_start}_{job.id}.docx")
    response["Cache-Control"] = "no-store"
    return response
