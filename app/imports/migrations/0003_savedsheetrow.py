import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("imports", "0002_sourcerowsnapshot_source_cells_and_more")]

    operations = [
        migrations.CreateModel(
            name="SavedSheetRow",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("spreadsheet_id", models.CharField(max_length=200)),
                ("sheet_id", models.BigIntegerField()),
                ("row_number", models.PositiveIntegerField()),
                ("record_date", models.DateField(blank=True, null=True)),
                ("source_hash", models.CharField(max_length=64)),
                ("raw_cells", models.JSONField(default=dict)),
                ("revision_no", models.PositiveIntegerField(default=1)),
                ("status", models.CharField(choices=[("saved", "Saved"), ("superseded", "Superseded")], default="saved", max_length=20)),
                ("saved_at", models.DateTimeField(auto_now_add=True)),
                ("employee", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="employees.employee")),
            ],
            options={"indexes": [models.Index(fields=["spreadsheet_id", "sheet_id", "row_number", "status"], name="imports_spr_sheet_i_8b69e9_idx")], "constraints": [models.UniqueConstraint(fields=("spreadsheet_id", "sheet_id", "row_number", "revision_no"), name="unique_saved_sheet_row_revision")]},
        )
    ]
