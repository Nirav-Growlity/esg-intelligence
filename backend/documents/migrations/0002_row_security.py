from django.db import migrations

from tenancy.rls import org_policies


class Migration(migrations.Migration):
    dependencies = [
        ("documents", "0001_initial"),
        ("tenancy", "0001_scope_functions"),
    ]
    operations = [
        org_policies("documents_document"),
        org_policies("documents_line"),
    ]
