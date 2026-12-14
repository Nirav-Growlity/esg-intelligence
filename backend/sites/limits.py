"""The site limit (sites.md, "Data": site limit)."""

from uuid import UUID

from orgs.models import Organization, Plan
from sites.models import Site, SiteStatus

PLAN_SITE_LIMIT: dict[str, int] = {Plan.PREMIUM: 20, Plan.PRO: 10, Plan.BASIC: 5}


def site_limit(org: Organization) -> int | None:
    """The org's own limit when set, else the plan's; None when there is none, and 0 means none."""
    limit = org.site_limit if org.site_limit is not None else PLAN_SITE_LIMIT.get(org.subscription)
    return limit or None


def live_count(org_id: UUID) -> int:
    """Locked and deleted sites don't count. Run in a scope that sees the org."""
    return Site.objects.filter(org_id=org_id, status=SiteStatus.LIVE).count()


def over_limit(org: Organization) -> bool:
    limit = site_limit(org)
    return limit is not None and live_count(org.pk) > limit
