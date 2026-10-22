from django.db import migrations
from django.utils import timezone


def seed_requested_names(apps, schema_editor):
    Employee = apps.get_model("employees", "Employee")
    Alias = apps.get_model("employees", "EmployeeAlias")
    db = schema_editor.connection.alias
    for name in ("ปอนด์", "บังนัน"):
        employee = Employee.objects.using(db).filter(display_name=name).first()
        if employee is None:
            employee = Employee.objects.using(db).create(display_name=name)
        Alias.objects.using(db).get_or_create(
            raw_name_normalized=name.casefold(),
            defaults={"employee_id": employee.pk, "verified_at": timezone.now(), "verified_by": "owner_requested_selector_20261020"},
        )


class Migration(migrations.Migration):
    dependencies = [("employees", "0002_employee_management")]
    operations = [migrations.RunPython(seed_requested_names, migrations.RunPython.noop)]
