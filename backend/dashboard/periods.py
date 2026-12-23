"""A period's figures for a set of sites, shared by the dashboard (`api.py`) and a site's
summaries (`summaries.py`), so both show the same numbers (A10)."""

from typing import Any, Final
from uuid import UUID

from django.utils import timezone
from ninja.errors import HttpError

from accounts.models import User
from dashboard.schemas import (
    DashboardDefraCategory,
    DashboardPeriod,
    DashboardProtocolCategory,
    DashboardProtocolMethod,
    DashboardWindow,
    DashboardYear,
)
from ghg import entry_rules as rules
from ghg.totals import engine
from ghg.totals.rows import detail_rows
from ghg.totals.window import Window
from orgs.models import Organization
from sites.access import reachable_sites
from sites.models import Site, SiteStatus

# The page's accepted range (O1 rule 6).
YEARS: Final[dict[str, Any]] = {"ge": 1900, "le": 2100}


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


def window_of(from_year: int | None, from_month: int, to_year: int | None, to_month: int) -> Window:
    """This calendar year by default; a start after the end collapses to the end month, as the
    page's Custom rule does (O1 rule 8)."""
    start = from_year or timezone.localdate().year
    window = Window(start, from_month, to_year or start, to_month)
    if (window.from_year, window.from_month) > (window.to_year, window.to_month):
        return Window(window.to_year, window.to_month, window.to_year, window.to_month)
    return window


def window_out(window: Window) -> DashboardWindow:
    return DashboardWindow(
        from_year=window.from_year,
        from_month=window.from_month,
        to_year=window.to_year,
        to_month=window.to_month,
    )


def period_of(org: Organization, site_ids: list[UUID], window: Window) -> DashboardPeriod:
    rows = detail_rows(org, site_ids, window)
    whole = engine.totals(rows)
    years = engine.by_calendar_year(rows, window.years)
    cells = engine.monthly_cells_by_year(rows, window.years)
    scope_cells = engine.scope_cells_by_year(rows, window.years)
    return DashboardPeriod(
        window=window_out(window),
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
            methods=methods_out(c),
        )
        for c in t.protocol_categories.values()
    ]


def methods_out(category: engine.CategoryTotal) -> list[DashboardProtocolMethod]:
    return [
        DashboardProtocolMethod(method=m.method, emission=m.emission, picked=m.picked)
        for m in category.methods
    ]
