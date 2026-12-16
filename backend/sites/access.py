"""Who reaches which site, in one place (sites.md, "Assignment"; auth-and-permissions.md).

Org admins reach every site of their org; everyone else reaches the live sites assigned to
them. Entries (M4) and every other site-scoped read go through `reachable_sites`.
"""

from typing import Literal
from uuid import UUID

from django.db.models import QuerySet

from accounts.models import ClientRole, User
from accounts.principal import Principal
from orgs.models import Organization
from sites.limits import over_limit
from sites.models import Site, SiteAssignment, SiteStatus

SiteGate = Literal["ok", "no_assign", "site_locked", "lock_sites"]


def reaches_all_sites(user: User) -> bool:
    return user.role == ClientRole.ORG_ADMIN


def assigned_site_ids(user: User) -> QuerySet[SiteAssignment, UUID]:
    return SiteAssignment.objects.filter(user_id=user.pk).values_list("site_id", flat=True)


def reachable_sites(user: User) -> QuerySet[Site]:
    """Live sites of the user's org the user may work on. Run in the user's org scope."""
    sites = Site.objects.filter(org_id=user.org_id, status=SiteStatus.LIVE)
    if reaches_all_sites(user):
        return sites
    return sites.filter(pk__in=assigned_site_ids(user))


def site_gate(principal: Principal) -> SiteGate:
    """Where a client is sent before any org page, in today's order (the user layout).

    Assignment first, for everyone but the org admin: no assigned site that is live or locked
    sends to no-assign, only locked ones to site-locked. Then the site limit: an org over it is
    blocked, the org admin at lock-sites and the rest at site-locked. Staff and login as skip
    both, as today.
    """
    user = principal.user
    if principal.staff is not None or principal.is_impersonating or user.org_id is None:
        return "ok"
    if not reaches_all_sites(user):
        states = set(
            Site.objects.filter(
                org_id=user.org_id,
                pk__in=assigned_site_ids(user),
                status__in=(SiteStatus.LIVE, SiteStatus.LOCKED),
            ).values_list("status", flat=True)
        )
        if SiteStatus.LIVE not in states:
            return "site_locked" if states else "no_assign"
    org = Organization.objects.filter(pk=user.org_id).first()
    if org is not None and over_limit(org):
        return "lock_sites" if reaches_all_sites(user) else "site_locked"
    return "ok"
