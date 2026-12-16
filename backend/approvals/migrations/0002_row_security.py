from django.db import migrations

from tenancy.rls import platform_policies


class Migration(migrations.Migration):
    dependencies = [
        ("approvals", "0001_initial"),
        ("tenancy", "0001_scope_functions"),
    ]
    operations = [
        platform_policies("approvals_change_request"),
        # The sign-in path checks a staff member's own grant on every request (principal.py).
        platform_policies("approvals_access_request", auth_reads_own="requester_id"),
    ]
