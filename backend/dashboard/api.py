"""The GHG dashboard read, mounted at /api/v1/dashboard (dashboard.md O1, Calculations).

Any client role of an org with `ghg` and `dashboards.ghg` on. The figures are the totals engine's
over the sites the caller reaches; today's second implementation, `/api/ghg-dashboard`, is not
rebuilt (A10, dashboard.md "Two implementations").
"""

from typing import Annotated, Any, Final

from django.http import HttpRequest
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import User
from accounts.principal import Principal
from core.problems import Problem
from dashboard import staff, summaries
from dashboard.periods import YEARS, period_of, resolve_site, window_of
from dashboard.schemas import DashboardSite, GhgDashboard
from ghg import entry_rules as rules
from orgs.models import Organization, Scope3Method
from sites.access import reachable_sites, reaches_all_sites
from sites.models import Site, SiteStatus

router = Router(tags=["dashboard"], by_alias=True, auth=SessionAuth())
router.add_router("/staff", staff.router)
router.add_router("", summaries.router)

ERRORS: dict[int, Any] = {401: Problem, 403: Problem, 404: Problem, 422: Problem}
FEATURES: Final = ("ghg", "dashboards.ghg")
ALL_SITES: Final = "allsites"


def _caller(request: HttpRequest) -> tuple[User, Organization]:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    org = Organization.objects.filter(pk=user.org_id).first() if user.org_id else None
    if org is None or not all(rules.feature_on(org, key) for key in FEATURES):
        raise HttpError(403, "Feature unavailable")
    return user, org


@router.get("/ghg", response={200: GhgDashboard, **ERRORS}, operation_id="dashboard_ghg")
def ghg_dashboard(
    request: HttpRequest,
    site: str = ALL_SITES,
    from_year: Annotated[int | None, Query(alias="fromYear", **YEARS)] = None,
    from_month: Annotated[int, Query(alias="fromMonth", ge=1, le=12)] = 1,
    to_year: Annotated[int | None, Query(alias="toYear", **YEARS)] = None,
    to_month: Annotated[int, Query(alias="toMonth", ge=1, le=12)] = 12,
    baseline_year: Annotated[int | None, Query(alias="baselineYear", **YEARS)] = None,
) -> GhgDashboard:
    """Totals for the window, both Scope 3 methods, and the baseline when asked (C7). The
    window defaults to this calendar year; a start after the end collapses to the end month,
    as the page's Custom rule does (O1 rule 8)."""
    user, org = _caller(request)
    return build(user, org, site, from_year, from_month, to_year, to_month, baseline_year)


def build(
    user: User,
    org: Organization,
    site: str,
    from_year: int | None,
    from_month: int,
    to_year: int | None,
    to_month: int,
    baseline_year: int | None,
) -> GhgDashboard:
    """The dashboard for this user, also printed by the dashboard PDF (reports/dashboard_pdf.py).
    Run in the user's org scope."""
    reachable = list(reachable_sites(user).order_by("created_at"))
    site_ids = (
        [resolve_site(user, org, site).pk] if site != ALL_SITES else [s.pk for s in reachable]
    )
    window = window_of(from_year, from_month, to_year, to_month)
    org_sites = Site.objects.filter(org_id=org.pk, status=SiteStatus.LIVE).count()
    return GhgDashboard(
        sites=[DashboardSite(id=s.pk, name=s.name) for s in reachable],
        has_all_sites_access=reaches_all_sites(user) or len(reachable) == org_sites,
        org_has_sites=org_sites > 0,
        scope3_selection=org.scope_3_selection or Scope3Method.BOTH,
        current=period_of(org, site_ids, window),
        baseline=(
            period_of(org, site_ids, window.baseline(baseline_year))
            if baseline_year is not None
            else None
        ),
    )
