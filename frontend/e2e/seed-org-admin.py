"""Seeds an active org admin for the GHG entry browser specs, in the org of E2E_ORG_ADMIN_OF.

Run from backend/ with the dev.env variables, E2E_ORG_ADMIN_OF (an existing user's email whose
org has a site) and E2E_PASSWORD set:
    uv run python manage.py shell -c "$(cat ../frontend/e2e/seed-org-admin.py)"
Idempotent: an existing user is reset to an active org admin with the password.
"""

import os

from django.db import transaction

from accounts.models import AccountStatus, User
from tenancy.scope import Scope, scoped

password = os.environ["E2E_PASSWORD"]
email = os.environ.get("E2E_EMAIL", "e2e-org-admin@example.com")

with transaction.atomic(), scoped(Scope(kind="platform")):
    org_id = User.objects.get(email__iexact=os.environ["E2E_ORG_ADMIN_OF"]).org_id

# The user row is the org's, so it is written in the org's scope (row security).
with transaction.atomic(), scoped(Scope(kind="org", org_id=org_id, actor_kind="system")):
    user = User.objects.filter(email__iexact=email).first() or User(email=email)
    user.name = "E2E Org Admin"
    user.org_id = org_id
    user.role = "org_admin"
    user.platform_role = ""
    user.staff_permissions = []
    user.status = AccountStatus.ACTIVE
    user.is_active = True
    user.is_deleted = False
    user.set_password(password)
    user.save()
    print("seeded", user.email)
