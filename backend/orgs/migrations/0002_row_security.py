from django.db import migrations

from tenancy.rls import org_policies, policies

# The tenant row: visible to its own org, to staff (platform scope) and to sign-in (auth scope,
# which checks the subscription expiry). Writes name the org they change.
MINE = "id = app_org_id()"


class Migration(migrations.Migration):
    dependencies = [("orgs", "0001_initial"), ("tenancy", "0001_scope_functions")]
    operations = [
        policies(
            "orgs_organization",
            {
                "tenant_read": f"FOR SELECT USING ({MINE} OR app_scope() IN ('platform', 'auth'))",
                "tenant_insert": f"FOR INSERT WITH CHECK ({MINE})",
                "tenant_update": f"FOR UPDATE USING ({MINE}) WITH CHECK ({MINE})",
            },
        ),
        org_policies("orgs_feature_access"),
    ]
