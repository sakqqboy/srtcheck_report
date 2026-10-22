from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("masterdata", "0002_masterqualityissue_alter_masterversion_file_hash_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="causereference",
            name="group_code",
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
    ]
