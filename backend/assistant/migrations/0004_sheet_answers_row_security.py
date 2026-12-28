from django.db import migrations

from tenancy.rls import org_policies


class Migration(migrations.Migration):
    dependencies = [
        ("assistant", "0003_sheet_answers"),
    ]
    operations = [
        org_policies("assistant_sheet_answer"),
    ]
