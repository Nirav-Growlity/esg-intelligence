"""Seeds an active Super Admin for the staff approvals browser spec (approvals.spec.ts).

Run from backend/ with the dev.env variables and E2E_SUPER_PASSWORD set (E2E_SUPER_EMAIL
defaults to e2e-super-admin@example.com):
    uv run python manage.py shell -c "$(cat ../frontend/e2e/seed-super-admin.py)"
Idempotent: an existing user is reset to an active Super Admin with the password.
"""

import os

from django.conf import settings
from django.db import transaction

from accounts.models import AccountStatus, PlatformRole, User
from tenancy.scope import Scope, scoped

# Like DEV_ENDPOINTS (config/settings.py): never against a deployed database.
if not settings.DEBUG:
    raise SystemExit("seed scripts run against a local DEBUG stack only")

password = os.environ["E2E_SUPER_PASSWORD"]
email = os.environ.get("E2E_SUPER_EMAIL", "e2e-super-admin@example.com")

with transaction.atomic(), scoped(Scope(kind="platform")):
    user = User.objects.filter(email__iexact=email).first() or User(email=email)
    user.name = "E2E Super Admin"
    user.org = None
    user.role = ""
    user.platform_role = PlatformRole.SUPER_ADMIN
    # A Super Admin holds every grant by role; the list is only for Admin and Admin User.
    user.staff_permissions = []
    user.status = AccountStatus.ACTIVE
    user.is_active = True
    user.is_deleted = False
    user.set_password(password)
    user.save()
    print("seeded", user.email)
