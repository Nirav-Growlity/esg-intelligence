from django.db import migrations

from tenancy.rls import org_policies


class Migration(migrations.Migration):
    dependencies = [
        ("agents", "0001_initial"),
        ("tenancy", "0001_scope_functions"),
    ]
    operations = [
        org_policies("agents_access"),
        org_policies("agents_pending_action"),
    ]
