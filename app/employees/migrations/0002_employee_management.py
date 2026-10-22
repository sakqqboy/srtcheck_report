from django.db import migrations, models
from django.utils import timezone


def seed_initial_names(apps, schema_editor):
    Employee = apps.get_model("employees", "Employee")
    Alias = apps.get_model("employees", "EmployeeAlias")
    db = schema_editor.connection.alias
    for name in ("เคณ", "บัง", "ตั้ง", "ปอน", "เจมส์"):
        alias = Alias.objects.using(db).filter(raw_name_normalized=name.casefold()).first()
        if alias:
            employee = Employee.objects.using(db).get(pk=alias.employee_id)
        else:
            employee = Employee.objects.using(db).filter(display_name=name).first()
            if employee is None:
                employee = Employee.objects.using(db).create(display_name=name)
            Alias.objects.using(db).create(employee_id=employee.pk, raw_name_normalized=name.casefold(), verified_at=timezone.now(), verified_by="owner_defined_local_selector")
        if name == "เคณ":
            Employee.objects.using(db).filter(pk=employee.pk).update(can_view_all_reports=True)


class Migration(migrations.Migration):
    dependencies = [("employees", "0001_initial")]
    operations = [
        migrations.AddField(model_name="employee", name="lock_version", field=models.PositiveIntegerField(default=0)),
        migrations.AddField(model_name="employee", name="can_view_all_reports", field=models.BooleanField(default=False)),
        migrations.RunPython(seed_initial_names, migrations.RunPython.noop),
    ]
