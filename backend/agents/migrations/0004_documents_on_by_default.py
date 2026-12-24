from django.db import migrations, models

# Row security is forced on the owner too, and a migration runs in no org's scope, so without
# lifting it the update would match no row and still succeed.
TURN_ON = """
ALTER TABLE agents_access NO FORCE ROW LEVEL SECURITY;
UPDATE agents_access SET documents_enabled = true WHERE NOT documents_enabled;
ALTER TABLE agents_access FORCE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    """Document reading comes with the AI assistant (ADR 0040). The rows so far say off only
    because that was the default."""

    dependencies = [
        ("agents", "0003_document_reader"),
    ]

    operations = [
        migrations.AlterField(
            model_name="agentaccess",
            name="documents_enabled",
            field=models.BooleanField(db_default=True, default=True),
        ),
        migrations.RunSQL(TURN_ON, reverse_sql=migrations.RunSQL.noop),
    ]
