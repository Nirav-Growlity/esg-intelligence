from django.db import migrations

from tenancy.rls import policies

# Users: yourself, your org's users, everyone for staff (platform, read) and sign-in (auth).
# Staff-only accounts have no org; staff write them in platform scope.
READ = (
    "id = app_user_id() OR org_id = app_org_id() OR app_scope() IN ('platform', 'auth')"
)
PLATFORM_ROW = "(org_id IS NULL AND app_scope() = 'platform')"
# Sign-in data follows the visibility of its user.
VIA_USER = "EXISTS (SELECT 1 FROM accounts_user u WHERE u.id = user_id)"


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("tenancy", "0001_scope_functions"),
        ("account", "0009_emailaddress_unique_primary_email"),
    ]
    operations = [
        policies(
            "accounts_user",
            {
                "identity_read": f"FOR SELECT USING ({READ})",
                "identity_insert": f"FOR INSERT WITH CHECK (org_id = app_org_id() OR {PLATFORM_ROW})",
                "identity_update": (
                    "FOR UPDATE USING (id = app_user_id() OR org_id = app_org_id()"
                    f" OR app_scope() = 'auth' OR {PLATFORM_ROW})"
                    " WITH CHECK (org_id IS NOT DISTINCT FROM app_org_id()"
                    f" OR app_scope() = 'auth' OR {PLATFORM_ROW})"
                ),
            },
        ),
        policies(
            "accounts_one_time_link",
            {"identity_all": f"FOR ALL USING ({VIA_USER}) WITH CHECK ({VIA_USER})"},
        ),
        policies(
            "account_emailaddress",
            {"identity_all": f"FOR ALL USING ({VIA_USER}) WITH CHECK ({VIA_USER})"},
        ),
    ]
