from django.db import migrations


TABLES = ("reports_monthlycapture", "reports_monthlyforecast", "reports_monthlyforecastevaluation")


def freeze(apps, schema_editor):
    schema_editor.execute("""
        CREATE FUNCTION protect_monthly_history() RETURNS trigger AS $$
        BEGIN RAISE EXCEPTION 'Monthly reporting history is immutable; create a new version'; END;
        $$ LANGUAGE plpgsql;
    """)
    for table in TABLES:
        schema_editor.execute(f"CREATE TRIGGER freeze_monthly_history BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION protect_monthly_history()")
    schema_editor.execute("""
        ALTER TABLE reports_monthlyforecast ADD CONSTRAINT forecast_issued_before_target
        CHECK ((issued_at AT TIME ZONE 'Asia/Bangkok')::date < target_month
          AND date_trunc('month', issued_at AT TIME ZONE 'Asia/Bangkok')::date = source_month);
    """)


def unfreeze(apps, schema_editor):
    for table in TABLES:
        schema_editor.execute(f"DROP TRIGGER freeze_monthly_history ON {table}")
    schema_editor.execute("DROP FUNCTION protect_monthly_history()")
    schema_editor.execute("ALTER TABLE reports_monthlyforecast DROP CONSTRAINT forecast_issued_before_target")


class Migration(migrations.Migration):
    dependencies = [("reports", "0003_monthly_analytics")]
    operations = [migrations.RunPython(freeze, unfreeze)]
