"""Who may build which report (`reports.md`, "Actors and permissions").

- Each route needs its feature key enabled for the organization (routes.ts:169-177); a key's
  parents must be enabled too (`effective_state`).
- Reports cover the sites the caller reaches; a requested site list is cut to those
  (`applySiteFilter`): nothing reachable gives no rows.
- A read-only "login as" session may not run the GHG PDF, the Excel export or the dashboard
  PDF (readOnlyRoutes.test.ts:11); the client-ready report is not on that list.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final
from uuid import UUID

from django.http import HttpRequest
from ninja.errors import HttpError

from accounts.models import User
from accounts.principal import Principal
from ghg import entry_rules as rules
from operations.core import READ_ONLY
from orgs.models import Organization
from sites.access import reachable_sites

GHG_PREVIEW: Final = "reports.ghg.preview"
GHG_DOWNLOAD: Final = "reports.ghg.download"
CLIENT_READY: Final = "reports.ghg_client_ready"
DASHBOARD: Final = "dashboards.ghg"
# What the dashboard itself needs (dashboard/api.py).
DASHBOARD_FEATURES: Final = ("ghg", "dashboards.ghg")


@dataclass(frozen=True)
class Caller:
    principal: Principal
    user: User
    org: Organization


def caller(request: HttpRequest, *features: str) -> Caller:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    org = Organization.objects.filter(pk=user.org_id).first() if user.org_id else None
    if org is None or not all(rules.feature_on(org, key) for key in features):
        raise HttpError(403, "Feature unavailable")
    return Caller(principal, user, org)


def refuse_read_only(who: Caller) -> None:
    principal = who.principal
    if principal.is_impersonating and not principal.impersonator_may_write:
        raise READ_ONLY


def reachable_ids(who: Caller) -> list[UUID]:
    return list(reachable_sites(who.user).order_by("created_at").values_list("pk", flat=True))


def site_ids(who: Caller, requested: Iterable[UUID] | None) -> list[UUID]:
    """The requested sites the caller reaches, or every reachable site when none is named."""
    reachable = reachable_ids(who)
    if requested is None:
        return reachable
    wanted = set(requested)
    return [pk for pk in reachable if pk in wanted]
