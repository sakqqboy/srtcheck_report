from django.db import migrations, models
from django.db.models import Q


def seed_current_sheet(apps, schema_editor):
    Setting = apps.get_model("imports", "ImportSourceSetting")
    Setting.objects.using(schema_editor.connection.alias).get_or_create(
        pk=1,
        defaults={
            "url": "https://docs.google.com/spreadsheets/d/1gOQbczq_HBKzppOdNRxcgegCKAcBA3NPG-kWoKcZB24/edit?gid=674540540#gid=674540540",
            "spreadsheet_id": "1gOQbczq_HBKzppOdNRxcgegCKAcBA3NPG-kWoKcZB24",
            "sheet_id": 674540540,
        },
    )


class Migration(migrations.Migration):
    dependencies = [("imports", "0003_savedsheetrow")]
    operations = [
        migrations.CreateModel(
            name="ImportSourceSetting",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, primary_key=True, serialize=False)),
                ("url", models.URLField(max_length=500)),
                ("spreadsheet_id", models.CharField(max_length=200)),
                ("sheet_id", models.BigIntegerField()),
                ("lock_version", models.PositiveIntegerField(default=0)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"constraints": [models.CheckConstraint(condition=Q(id=1), name="one_import_source_setting")]},
        ),
        migrations.RunPython(seed_current_sheet, migrations.RunPython.noop),
    ]
