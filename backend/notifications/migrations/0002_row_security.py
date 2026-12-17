from django.db import migrations

from tenancy.rls import policies

# A user-inbox row is its org's; a Super Admin's row has no org, so only platform scope reaches
# it: no org scope, and no scope at all. Staff read every row in platform scope.
OWN = "(org_id = app_org_id() OR (org_id IS NULL AND app_scope() = 'platform'))"


class Migration(migrations.Migration):
    dependencies = [
        ("notifications", "0001_initial"),
        ("tenancy", "0001_scope_functions"),
    ]
    operations = [
        policies(
            "notifications",
            {
                "tenant_read": f"FOR SELECT USING ({OWN} OR app_scope() = 'platform')",
                "tenant_insert": f"FOR INSERT WITH CHECK ({OWN})",
                "tenant_update": f"FOR UPDATE USING ({OWN}) WITH CHECK ({OWN})",
                "tenant_delete": f"FOR DELETE USING ({OWN})",
            },
        ),
    ]
