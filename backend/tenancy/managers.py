"""Layer two of tenant isolation: managers that filter to the active scope in Python.

RLS (layer one) already hides other orgs' rows from the app role. These managers make every
query say which org it means, so a missing scope returns nothing on any connection, and the
intent is visible in the code. `unscoped` exists for the few identity paths that run before an
org is known (sign-in); RLS still applies to it.
"""

from typing import Any

from django.db import models
from django.db.models import Q

from tenancy.scope import current


class OrgScopedManager[M: models.Model](models.Manager[M]):
    """For `org` models: rows of the active org; every org in platform scope, and in the
    archive scope, where RLS shows only the audit tables and only to the owner."""

    def get_queryset(self) -> models.QuerySet[M]:
        queryset = super().get_queryset()
        scope = current()
        if scope.kind in ("platform", "archive"):
            return queryset
        if scope.kind == "org" and scope.org_id is not None:
            return queryset.filter(org_id=scope.org_id)
        return queryset.none()


class PersonScopedManager[M: models.Model](models.Manager[M]):
    """For `person` models: the acting person's own rows, and none while staff act as them."""

    def get_queryset(self) -> models.QuerySet[M]:
        queryset = super().get_queryset()
        scope = current()
        if scope.kind != "org" or scope.user_id is None or scope.impersonator_id is not None:
            return queryset.none()
        return queryset.filter(org_id=scope.org_id, user_id=scope.user_id)


class TenantManager[M: models.Model](models.Manager[M]):
    """For the organizations table: the active org; every org in platform and auth scope."""

    def get_queryset(self) -> models.QuerySet[M]:
        queryset = super().get_queryset()
        scope = current()
        if scope.kind in ("platform", "auth"):
            return queryset
        if scope.kind == "org" and scope.org_id is not None:
            return queryset.filter(id=scope.org_id)
        return queryset.none()


class PlatformManager[M: models.Model](models.Manager[M]):
    """For `platform` models: staff rows, read in platform scope after a permission check. The
    auth scope reads a staff member's own rows (RLS narrows it); every other scope sees none."""

    def get_queryset(self) -> models.QuerySet[M]:
        queryset = super().get_queryset()
        if current().kind in ("platform", "auth"):
            return queryset
        return queryset.none()


def identity_filter(scope_user_field: str = "id") -> Q | None:
    """Users visible in the active scope: yourself and your org; everyone in platform and auth."""
    scope = current()
    if scope.kind in ("platform", "auth"):
        return None
    mine: dict[str, Any] = {scope_user_field: scope.user_id} if scope.user_id else {}
    condition = Q(**mine) if mine else Q(pk__in=[])
    if scope.kind == "org" and scope.org_id is not None:
        org_field = "org_id" if scope_user_field == "id" else "user__org_id"
        condition |= Q(**{org_field: scope.org_id})
    return condition
