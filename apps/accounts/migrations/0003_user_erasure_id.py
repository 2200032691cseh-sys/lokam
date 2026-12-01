import uuid

from django.db import migrations, models


def populate_erasure_ids(apps, schema_editor):
    users = apps.get_model("accounts", "User").objects.using(
        schema_editor.connection.alias
    )
    for pk in users.values_list("pk", flat=True).iterator():
        users.filter(pk=pk).update(erasure_id=uuid.uuid4())


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_auththrottle_accountmail")]
    operations = [
        migrations.AddField(
            model_name="user",
            name="erasure_id",
            field=models.UUIDField(editable=False, null=True),
        ),
        migrations.RunPython(populate_erasure_ids, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="erasure_id",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
    ]
