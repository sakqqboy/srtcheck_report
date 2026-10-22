from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from django.urls import reverse

from app.employees.models import Employee
from app.employees.services import local_users


@pytest.mark.django_db
def test_added_employee_is_selectable_and_available_for_reports(client, monkeypatch):
    ken = next(user for user in local_users() if user.display_name == "เคณ")
    name = "ผู้บันทึกเพิ่มใหม่สำหรับทดสอบ"
    response = client.post(reverse("employees_add"), {"display_name": name, "alias": name}, follow=True)
    assert response.status_code == 200
    employee = Employee.objects.get(display_name=name)
    assert f'value="{employee.pk}"' in client.get(reverse("change_user")).content.decode()
    client.post(reverse("select_user"), {"employee_id": str(employee.pk)})
    assert client.session["selected_employee_id"] == str(employee.pk)
    response = client.get(reverse("reports_index"))
    assert response.context["selected_user"].pk == employee.pk
    assert response.context["report_employee"].pk == employee.pk

    create = Mock(return_value=SimpleNamespace(id="synthetic-report"))
    monkeypatch.setattr("app.reports.views.create_report", create)
    # New users can generate their own report; posting another name doesn't widen scope.
    client.post(reverse("reports_generate"), {"employee_id": str(ken.pk)})
    assert create.call_args.args[0] == str(employee.pk)

    client.post(reverse("select_user"), {"employee_id": str(ken.pk)})
    response = client.get(reverse("reports_index"), {"employee_id": str(employee.pk)})
    assert response.context["report_employee"].pk == employee.pk
    assert employee.pk in {item.pk for item in response.context["employees"]}
    assert f'value="{employee.pk}"' in response.content.decode()
    client.post(reverse("reports_generate"), {"employee_id": str(employee.pk)})
    assert create.call_args.args[0] == str(employee.pk)


@pytest.mark.django_db
def test_selectors_exclude_inactive_and_synthetic_employees_without_reactivation(client):
    original = local_users()
    disabled = original[0]
    disabled.active = False
    disabled.save(update_fields=["active"])
    client.post(reverse("employees_add"), {"display_name": "ผู้บันทึกปิดใช้งาน", "alias": "ผู้บันทึกปิดใช้งาน"})
    Employee.objects.filter(display_name="ผู้บันทึกปิดใช้งาน").update(active=False)
    client.post(reverse("employees_mock"))
    selectable = local_users()
    assert disabled.pk not in {employee.pk for employee in selectable}
    assert not any(employee.display_name in ("ผู้บันทึกปิดใช้งาน", "พนักงานตัวอย่าง ก", "พนักงานตัวอย่าง ข", "ผู้ตรวจตัวอย่าง") for employee in selectable)
    disabled.refresh_from_db()
    assert not disabled.active
    client.post(reverse("select_user"), {"employee_id": str(disabled.pk)})
    assert "selected_employee_id" not in client.session
