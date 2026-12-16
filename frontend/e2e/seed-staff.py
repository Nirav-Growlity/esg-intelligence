"""Seeds two active Admin staff users for the factor-publication browser spec.

Run from backend/ with the dev.env variables and E2E_STAFF_PASSWORD set:
    uv run python manage.py shell -c "$(cat ../frontend/e2e/seed-staff.py)"
Idempotent: an existing user is reset to an active Admin with the default grants and the password.
"""

import os

from django.db import transaction

from accounts.models import AccountStatus, PlatformRole, User
from accounts.staff import DEFAULT_GRANTS
from tenancy.scope import Scope, scoped

password = os.environ["E2E_STAFF_PASSWORD"]
emails = ("e2e-staff-a@example.com", "e2e-staff-b@example.com")

with transaction.atomic(), scoped(Scope(kind="platform")):
    for index, email in enumerate(emails):
        user = User.objects.filter(email__iexact=email).first() or User(email=email)
        user.name = f"E2E Staff {'AB'[index]}"
        user.org = None
        user.role = ""
        user.platform_role = PlatformRole.ADMIN
        user.staff_permissions = list(DEFAULT_GRANTS[PlatformRole.ADMIN])
        user.status = AccountStatus.ACTIVE
        user.is_active = True
        user.is_deleted = False
        user.set_password(password)
        user.save()
        print("seeded", user.email)
