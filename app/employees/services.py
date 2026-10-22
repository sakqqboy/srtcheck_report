"""Owner-defined local name selector; this is not authentication."""

from django.utils import timezone
from django.db.models import Q
from django.db import IntegrityError, transaction
import json
import uuid

from app.audit.models import AuditEvent
from app.imports.services import canonical_hash

from .models import Employee, EmployeeAlias

LOCAL_USER_NAMES = ("ปอนด์", "เจมส์", "ตั้ง", "บังนัน", "เคณ")
HIDDEN_OLD_CHOICES = {"ปอน", "บัง"}


def local_users():
    # Initial names are seeded once by migration, never recreated on page views.
    real_aliases = EmployeeAlias.objects.exclude(verified_by="synthetic_fixture").values("employee_id")
    employees = Employee.objects.filter(active=True).filter(
        Q(employeealias__isnull=True) | Q(id__in=real_aliases),
    ).exclude(display_name__in=HIDDEN_OLD_CHOICES).distinct()
    initial_order = {name: index for index, name in enumerate(LOCAL_USER_NAMES)}
    return sorted(employees, key=lambda employee: (
        initial_order.get(employee.display_name, len(LOCAL_USER_NAMES)),
        employee.display_name.casefold(), str(employee.id),
    ))


def selected_user(request):
    users = local_users()
    selected_id = request.session.get("selected_employee_id")
    return next((employee for employee in users if str(employee.id) == str(selected_id)), None)


class EmployeeConflict(ValueError):
    pass


def _clean(name, aliases):
    name = name.strip()
    if not name or len(name) > 255:
        raise ValueError("กรอกชื่อผู้บันทึกไม่เกิน 255 ตัวอักษร")
    keys = sorted({alias.strip().casefold() for alias in aliases if alias.strip()})
    if not keys or any(len(key) > 255 for key in keys):
        raise ValueError("กรอกชื่อใน Google Sheets อย่างน้อยหนึ่งชื่อ แต่ละชื่อไม่เกิน 255 ตัวอักษร")
    return name, keys


def _state(employee):
    return {"name": employee.display_name, "active": employee.active, "version": employee.lock_version,
            "aliases": sorted(employee.employeealias_set.values_list("raw_name_normalized", flat=True))}


def _audit(employee, action, before, actor):
    after = _state(employee)
    AuditEvent.objects.create(occurred_at=timezone.now(), action=action, target_type="employee", target_id=employee.pk,
        selected_actor=actor, before_hash=canonical_hash(before) if before else None, after_hash=canonical_hash(after),
        reason=json.dumps({"before": before, "after": after}, ensure_ascii=False), correlation_id=uuid.uuid4())


def create_employee(name, aliases, actor=None):
    name, keys = _clean(name, aliases)
    try:
        with transaction.atomic():
            employee = Employee.objects.create(display_name=name)
            for key in keys:
                EmployeeAlias.objects.create(employee=employee, raw_name_normalized=key, verified_at=timezone.now(), verified_by="local_operator_self_declared")
            _audit(employee, "employee_created", None, actor)
            return employee
    except IntegrityError as exc:
        raise EmployeeConflict("ชื่อใน Google Sheets ถูกผูกกับผู้บันทึกแล้ว กรุณาตรวจรายชื่อรวมรายการที่ปิดใช้งาน") from exc


def update_employee(employee_id, expected_version, name, aliases, active, actor=None):
    name, keys = _clean(name, aliases)
    try:
        with transaction.atomic():
            employee = Employee.objects.select_for_update().get(pk=employee_id)
            _check_version(employee, expected_version)
            before = _state(employee)
            if EmployeeAlias.objects.filter(raw_name_normalized__in=keys).exclude(employee=employee).exists():
                raise EmployeeConflict("ชื่อใน Google Sheets ถูกผูกกับผู้บันทึกคนอื่นแล้ว")
            employee.display_name, employee.active = name, active
            employee.lock_version += 1
            employee.save(update_fields=["display_name", "active", "lock_version"])
            employee.employeealias_set.exclude(raw_name_normalized__in=keys).delete()
            for key in keys:
                EmployeeAlias.objects.get_or_create(employee=employee, raw_name_normalized=key,
                    defaults={"verified_at": timezone.now(), "verified_by": "local_operator_self_declared"})
            _audit(employee, "employee_updated", before, actor)
            return employee
    except IntegrityError as exc:
        raise EmployeeConflict("ชื่อใน Google Sheets ถูกใช้งานแล้ว กรุณาโหลดข้อมูลใหม่") from exc


def _check_version(employee, expected_version):
    try:
        version = int(expected_version)
    except (TypeError, ValueError):
        raise EmployeeConflict("กรุณาโหลดหน้ารายชื่อใหม่ก่อนทำรายการ") from None
    if employee.lock_version != version:
        raise EmployeeConflict("รายชื่อนี้ถูกเปลี่ยนแล้ว กรุณาโหลดข้อมูลล่าสุดก่อนทำรายการ")


@transaction.atomic
def set_employee_active(employee_id, expected_version, active, actor=None):
    employee = Employee.objects.select_for_update().get(pk=employee_id)
    _check_version(employee, expected_version)
    if employee.active == active:
        return employee
    before = _state(employee)
    employee.active = active
    employee.lock_version += 1
    employee.save(update_fields=["active", "lock_version"])
    _audit(employee, "employee_restored" if active else "employee_archived", before, actor)
    return employee
