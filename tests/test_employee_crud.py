import json
from datetime import date

import pytest
from django.test import Client
from django.urls import reverse

from app.audit.models import AuditEvent
from app.employees.models import Employee, EmployeeAlias
from app.employees.services import create_employee, update_employee, set_employee_active, local_users, EmployeeConflict
from app.imports.models import SavedSheetRow


@pytest.mark.django_db
def test_crud_preserves_identity_history_and_audit():
    employee = create_employee("คนทดสอบ", ["คนทดสอบ", "ชื่อในชีต"])
    saved = SavedSheetRow.objects.create(employee=employee, spreadsheet_id="synthetic", sheet_id=1, row_number=10,
        record_date=date(2026, 10, 20), source_hash="a" * 64, raw_cells={"A": "คนทดสอบ"})
    employee = update_employee(employee.pk, 0, "ชื่อที่แก้แล้ว", ["ชื่อใหม่", "ชื่อในชีต"], True)
    assert employee.lock_version == 1
    assert set(employee.employeealias_set.values_list("raw_name_normalized", flat=True)) == {"ชื่อใหม่", "ชื่อในชีต"}
    employee = set_employee_active(employee.pk, 1, False)
    assert employee.pk not in {item.pk for item in local_users()}
    saved.refresh_from_db()
    assert saved.employee_id == employee.pk and saved.raw_cells == {"A": "คนทดสอบ"}
    employee = set_employee_active(employee.pk, 2, True)
    assert employee.pk in {item.pk for item in local_users()}
    events = list(AuditEvent.objects.filter(target_id=employee.pk).order_by("occurred_at"))
    assert [event.action for event in events] == ["employee_created", "employee_updated", "employee_archived", "employee_restored"]
    assert json.loads(events[1].reason)["before"]["name"] == "คนทดสอบ"


@pytest.mark.django_db
def test_duplicate_alias_and_stale_edit_roll_back_every_change():
    first = create_employee("คนหนึ่ง", ["alias-one"])
    second = create_employee("คนสอง", ["alias-two"])
    count = Employee.objects.count()
    with pytest.raises(EmployeeConflict):
        create_employee("ต้องไม่ค้าง", ["ALIAS-ONE"])
    assert Employee.objects.count() == count
    with pytest.raises(EmployeeConflict):
        update_employee(second.pk, 0, "ห้ามเปลี่ยน", ["alias-one"], False)
    second.refresh_from_db()
    assert second.active and second.display_name == "คนสอง" and second.lock_version == 0
    assert EmployeeAlias.objects.get(raw_name_normalized="alias-two").employee_id == second.pk
    update_employee(first.pk, 0, "แก้ครั้งแรก", ["alias-one"], True)
    for action in (
        lambda: update_employee(first.pk, 0, "หน้าเก่า", ["alias-old"], True),
        lambda: set_employee_active(first.pk, 0, False),
        lambda: set_employee_active(first.pk, None, False),
    ):
        with pytest.raises(EmployeeConflict):
            action()
    first.refresh_from_db()
    assert first.display_name == "แก้ครั้งแรก" and first.active
    assert AuditEvent.objects.count() == 3


@pytest.mark.django_db
def test_initial_user_rename_and_archive_are_not_undone_by_selector():
    owner = Employee.objects.get(display_name="เคณ", can_view_all_reports=True)
    owner = update_employee(owner.pk, 0, "ชื่อใหม่ของเคณ", ["ชื่อใหม่ของเคณ"], True)
    local_users()
    assert not Employee.objects.filter(display_name="เคณ").exists()
    assert not EmployeeAlias.objects.filter(raw_name_normalized="เคณ").exists()
    other = create_employee("เคณ", ["เคณ"])
    assert not other.can_view_all_reports
    assert owner.can_view_all_reports
    set_employee_active(owner.pk, 1, False)
    local_users()
    owner.refresh_from_db()
    assert not owner.active


@pytest.mark.django_db
def test_web_edit_archive_restore_csrf_and_stale_post(client):
    employee = create_employee("ทดสอบเว็บ", ["ทดสอบเว็บ"])
    client.post(reverse("select_user"), {"employee_id": str(employee.pk)})
    edit_url = reverse("employees_edit", args=[employee.pk])
    archive_url = reverse("employees_archive", args=[employee.pk])
    restore_url = reverse("employees_restore", args=[employee.pk])
    assert client.get(edit_url).status_code == 200
    assert client.get(archive_url).status_code == 405
    assert Client(enforce_csrf_checks=True).post(archive_url, {"expected_version": 0}).status_code == 403
    response = client.post(edit_url, {"display_name": "<script>test</script>", "aliases": "ทดสอบเว็บ\nชื่ออีกแบบ", "active": "on", "expected_version": 0, "can_view_all_reports": "on"}, follow=True)
    assert response.status_code == 200
    assert "&lt;script&gt;test&lt;/script&gt;" in response.content.decode()
    assert "<script>test</script>" not in response.content.decode()
    employee.refresh_from_db()
    assert not employee.can_view_all_reports
    assert client.post(archive_url, {"expected_version": 0}).status_code == 409
    response = client.post(archive_url, {"expected_version": 1}, follow=True)
    assert response.status_code == 200
    assert "selected_employee_id" not in client.session
    assert str(employee.pk) not in client.get(reverse("change_user")).content.decode()
    assert client.post(restore_url, {"expected_version": 2}, follow=True).status_code == 200
    assert str(employee.pk) in client.get(reverse("change_user")).content.decode()


@pytest.mark.django_db
def test_employee_management_http_is_local_only(client, settings):
    employee = create_employee("ทดสอบขอบเขต", ["ทดสอบขอบเขต"])
    settings.APP_ENV = "prod"
    assert client.get(reverse("employees_index")).status_code == 404
    assert client.get(reverse("employees_edit", args=[employee.pk])).status_code == 404
    assert client.post(reverse("employees_archive", args=[employee.pk]), {"expected_version": 0}).status_code == 404
    assert client.post(reverse("employees_restore", args=[employee.pk]), {"expected_version": 0}).status_code == 404


@pytest.mark.django_db
def test_report_scope_survives_rename_and_cannot_be_gained_by_same_name(client):
    owner = Employee.objects.get(display_name="เคณ", can_view_all_reports=True)
    update_employee(owner.pk, 0, "เจ้าของชื่อใหม่", ["เจ้าของชื่อใหม่"], True)
    other = create_employee("เคณ", ["เคณ"])
    client.post(reverse("select_user"), {"employee_id": str(owner.pk)})
    assert client.get(reverse("reports_index")).context["is_ken"] is True
    client.post(reverse("select_user"), {"employee_id": str(other.pk)})
    response = client.get(reverse("reports_index"), {"employee_id": str(owner.pk)})
    assert response.context["is_ken"] is False and response.context["report_employee"].pk == other.pk
