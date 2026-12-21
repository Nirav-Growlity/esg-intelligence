"""The GHG dashboard read, mounted at /api/v1/dashboard (dashboard.md O1, Calculations).

Any client role of an org with `ghg` and `dashboards.ghg` on. The figures are the totals engine's
over the sites the caller reaches; today's second implementation, `/api/ghg-dashboard`, is not
rebuilt (A10, dashboard.md "Two implementations").
"""

from typing import Annotated, Any, Final
from uuid import UUID

from django.http import HttpRequest
from django.utils import timezone
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import User
from accounts.principal import Principal
from core.problems import Problem
from dashboard import staff
from dashboard.schemas import (
    DashboardDefraCategory,
    DashboardPeriod,
    DashboardProtocolCategory,
    DashboardProtocolMethod,
    DashboardSite,
    DashboardWindow,
    DashboardYear,
    GhgDashboard,
)
from ghg import entry_rules as rules
from ghg.totals import engine
from ghg.totals.rows import detail_rows
from ghg.totals.window import Window
from orgs.models import Organization, Scope3Method
from sites.access import reachable_sites, reaches_all_sites
from sites.models import Site, SiteStatus

router = Router(tags=["dashboard"], by_alias=True, auth=SessionAuth())
router.add_router("/staff", staff.router)

ERRORS: dict[int, Any] = {401: Problem, 403: Problem, 404: Problem, 422: Problem}
FEATURES: Final = ("ghg", "dashboards.ghg")
ALL_SITES: Final = "allsites"
# The page's accepted range (O1 rule 6).
YEARS: Final = {"ge": 1900, "le": 2100}


def _caller(request: HttpRequest) -> tuple[User, Organization]:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    org = Organization.objects.filter(pk=user.org_id).first() if user.org_id else None
    if org is None or not all(rules.feature_on(org, key) for key in FEATURES):
        raise HttpError(403, "Feature unavailable")
    return user, org


def resolve_site(user: User, org: Organization, site: str) -> Site:
    """site-token-resolver.ts:37-63: unknown in the org is 404, outside the caller's
    assignment 403. A locked site is hidden, as today's site-lock plugin hides it."""
    pk = rules.as_uuid(site)
    if pk is None:
        raise HttpError(404, "Invalid or malformed site token")
    found = Site.objects.filter(pk=pk, org_id=org.pk, status=SiteStatus.LIVE).first()
    if found is None:
        raise HttpError(404, "Site not found in your organization")
    if not reachable_sites(user).filter(pk=found.pk).exists():
        raise HttpError(403, "You do not have permission to view dashboard data for this site.")
    return found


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
    start = from_year or timezone.localdate().year
    window = Window(start, from_month, to_year or start, to_month)
    if (window.from_year, window.from_month) > (window.to_year, window.to_month):
        window = Window(window.to_year, window.to_month, window.to_year, window.to_month)
    org_sites = Site.objects.filter(org_id=org.pk, status=SiteStatus.LIVE).count()
    return GhgDashboard(
        sites=[DashboardSite(id=s.pk, name=s.name) for s in reachable],
        has_all_sites_access=reaches_all_sites(user) or len(reachable) == org_sites,
        org_has_sites=org_sites > 0,
        scope3_selection=org.scope_3_selection or Scope3Method.BOTH,
        current=_period(org, site_ids, window),
        baseline=(
            _period(org, site_ids, window.baseline(baseline_year))
            if baseline_year is not None
            else None
        ),
    )


def _period(org: Organization, site_ids: list[UUID], window: Window) -> DashboardPeriod:
    rows = detail_rows(org, site_ids, window)
    whole = engine.totals(rows)
    years = engine.by_calendar_year(rows, window.years)
    cells = engine.monthly_cells_by_year(rows, window.years)
    scope_cells = engine.scope_cells_by_year(rows, window.years)
    return DashboardPeriod(
        window=DashboardWindow(
            from_year=window.from_year,
            from_month=window.from_month,
            to_year=window.to_year,
            to_month=window.to_month,
        ),
        total_defra=whole.total_defra,
        total_protocol=whole.total_protocol,
        scope1=whole.scope1,
        scope2=whole.scope2,
        scope3_defra=whole.scope3_defra,
        scope3_protocol=whole.scope3_protocol,
        avoided=whole.avoided,
        monthly=engine.monthly_cells(rows),
        defra_categories=_defra(whole),
        protocol_categories=_protocol(whole),
        years=[
            DashboardYear(
                year=year,
                monthly=cells[year],
                scope_monthly=scope_cells[year],
                defra_categories=_defra(years[year]),
                protocol_categories=_protocol(years[year]),
            )
            for year in window.years
        ],
    )


def _defra(t: engine.Totals) -> list[DashboardDefraCategory]:
    return [DashboardDefraCategory(code=c, emission=e) for c, e in t.defra_categories.items()]


def _protocol(t: engine.Totals) -> list[DashboardProtocolCategory]:
    return [
        DashboardProtocolCategory(
            code=c.code,
            emission=c.emission,
            methods=[
                DashboardProtocolMethod(method=m.method, emission=m.emission, picked=m.picked)
                for m in c.methods
            ],
        )
        for c in t.protocol_categories.values()
    ]
