"""Every model declares how it is isolated; the cross-org test fails on any model that does not."""

from typing import Literal

from django.apps import apps
from django.conf import settings
from django.db import models

# org:      rows of one org with the standard policies (tenancy.rls.org_policies); a table whose
#           `org_id` may be NULL (audit_log) writes its own policy for those rows.
# tenant:   the organizations table itself, keyed by `id`.
# identity: users and their sign-in data; a row is visible to its user, its org and staff.
# person:   rows of one person of an org (tenancy.rls.person_policies): not their colleagues', their
#           org admin's or staff's, also not while staff are logged in as them.
# platform: rows only staff read (platform scope); writers run in the auth or platform scope.
# global:   reference or framework data with no org meaning.
Kind = Literal["org", "tenant", "identity", "person", "platform", "global"]
KINDS: tuple[Kind, ...] = ("org", "tenant", "identity", "person", "platform", "global")


def kind_of(model: type[models.Model]) -> Kind | None:
    declared = getattr(model, "tenancy", None)
    if declared is None:
        declared = settings.TENANCY_THIRD_PARTY.get(model._meta.label_lower)
    return declared if declared in KINDS else None


def all_models() -> list[type[models.Model]]:
    # Auto-created many-to-many tables count too, so a new M2M can't skip the check.
    models_ = apps.get_models(include_auto_created=True)
    return [m for m in models_ if not m._meta.proxy and m._meta.managed]
