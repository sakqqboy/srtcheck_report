from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods

from .models import Employee, EmployeeAlias
from .forms import CreateEmployeeForm, EditEmployeeForm
from .services import create_employee, update_employee, set_employee_active, selected_user, EmployeeConflict


def _local_only():
    if settings.APP_ENV != "dev":
        raise Http404()


def index(request):
    _local_only()
    return _index(request)


def _index(request, form=None, status=200):
    return render(request, "employees.html", {"employees": Employee.objects.prefetch_related("employeealias_set").order_by("-active", "display_name", "id"), "form": form if form is not None else CreateEmployeeForm()}, status=status)


@require_POST
def add(request):
    _local_only()
    form = CreateEmployeeForm(request.POST)
    if not form.is_valid():
        return _index(request, form, status=422)
    try:
        create_employee(form.cleaned_data["display_name"], [form.cleaned_data["alias"]], selected_user(request))
    except ValueError as exc:
        form.add_error(None, str(exc))
        return _index(request, form, status=409)
    messages.success(request, "เพิ่มผู้บันทึกแล้ว สามารถเลือกชื่อนี้เพื่อใช้งานได้ทันที")
    return redirect("employees_index")


@require_http_methods(["GET", "POST"])
def edit(request, employee_id):
    _local_only()
    employee = get_object_or_404(Employee, pk=employee_id)
    status = 200
    if request.method == "POST":
        form = EditEmployeeForm(request.POST)
        if form.is_valid():
            try:
                employee = update_employee(employee.pk, form.cleaned_data["expected_version"], form.cleaned_data["display_name"],
                    form.cleaned_data["aliases"].splitlines(), form.cleaned_data["active"], selected_user(request))
                _clear_inactive_session(request, employee)
                messages.success(request, "บันทึกการแก้ไขผู้บันทึกแล้ว")
                return redirect("employees_index")
            except ValueError as exc:
                form.add_error(None, str(exc))
                status = 409
        else:
            status = 422
    else:
        form = EditEmployeeForm(initial={"display_name": employee.display_name,
            "aliases": "\n".join(employee.employeealias_set.order_by("raw_name_normalized").values_list("raw_name_normalized", flat=True)),
            "active": employee.active, "expected_version": employee.lock_version})
    return render(request, "employee_edit.html", {"employee": employee, "form": form}, status=status)


def _clear_inactive_session(request, employee):
    if not employee.active and request.session.get("selected_employee_id") == str(employee.pk):
        request.session.pop("selected_employee_id", None)


@require_POST
def archive(request, employee_id):
    return _change_active(request, employee_id, False)


@require_POST
def restore(request, employee_id):
    return _change_active(request, employee_id, True)


def _change_active(request, employee_id, active):
    _local_only()
    get_object_or_404(Employee, pk=employee_id)
    try:
        employee = set_employee_active(employee_id, request.POST.get("expected_version"), active, selected_user(request))
        _clear_inactive_session(request, employee)
    except EmployeeConflict as exc:
        messages.error(request, str(exc))
        return _index(request, status=409)
    messages.success(request, "นำผู้บันทึกกลับมาใช้งานแล้ว" if active else "ลบจากรายชื่อที่เลือกได้แล้ว โดยเก็บประวัติเดิมไว้ สามารถคืนค่าได้")
    return redirect("employees_index")


@require_POST
def load_mock(request):
    _local_only()
    for name in ("พนักงานตัวอย่าง ก", "พนักงานตัวอย่าง ข", "ผู้ตรวจตัวอย่าง"):
        if not EmployeeAlias.objects.filter(raw_name_normalized=name.casefold()).exists():
            employee = Employee.objects.create(display_name=name)
            EmployeeAlias.objects.create(employee=employee, raw_name_normalized=name.casefold(), verified_at=timezone.now(), verified_by="synthetic_fixture")
    messages.success(request, "โหลดรายชื่อจำลองแล้ว")
    return redirect("employees_index")
