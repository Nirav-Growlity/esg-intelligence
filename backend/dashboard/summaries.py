"""A site's GHG summaries: one scope question by question, and every scope together (today's
`scope-summary` and `summary` pages, ADR 0036). The figures are the totals engine's, so they are
the dashboard's own (A10); the gates are the pages' (`ghg` or the scope's feature), not the
dashboard's.
"""

from decimal import Decimal, localcontext
from typing import Annotated, Any, Final, Literal
from uuid import UUID

from django.http import HttpRequest
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import User
from accounts.principal import Principal
from core.problems import Problem
from dashboard.periods import YEARS, methods_out, period_of, resolve_site, window_of, window_out
from dashboard.schemas import (
    ScopeSummary,
    SiteSummary,
    SummaryCategory,
    SummaryPrevious,
    SummaryProgress,
    SummarySource,
    SummaryYear,
)
from ghg import entry_rules as rules
from ghg.models import Entry
from ghg.questions import CATEGORIES, by_scope
from ghg.totals import engine
from ghg.totals.rows import EXACT, DetailRow, detail_rows
from ghg.totals.sources import SourceTotal, source_totals
from ghg.totals.window import Window
from orgs.models import Organization, Scope3Method
from sites.models import Site

router = Router(tags=["dashboard"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {401: Problem, 403: Problem, 404: Problem, 422: Problem}

ScopeKey = Literal["1", "2", "3", "3-ghg"]
FEATURES: Final[dict[str, str]] = {
    "1": "ghg.scope1",
    "2": "ghg.scope2",
    "3": "ghg.scope3.defra",
    "3-ghg": "ghg.scope3.protocol",
}
# The engine's monthly cells per scope total.
CELLS: Final[dict[str, str]] = {
    "1": "scope1",
    "2": "scope2",
    "3": "scope3Defra",
    "3-ghg": "scope3Protocol",
}

FromYear = Annotated[int | None, Query(alias="fromYear", **YEARS)]
FromMonth = Annotated[int, Query(alias="fromMonth", ge=1, le=12)]
ToYear = Annotated[int | None, Query(alias="toYear", **YEARS)]
ToMonth = Annotated[int, Query(alias="toMonth", ge=1, le=12)]
SiteId = Annotated[UUID, Query(alias="siteId")]


def _caller(request: HttpRequest, *features: str) -> tuple[User, Organization]:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    org = Organization.objects.filter(pk=user.org_id).first() if user.org_id else None
    if org is None or not all(rules.feature_on(org, key) for key in features):
        raise HttpError(403, "Feature unavailable")
    return user, org


@router.get(
    "/scope-summary",
    response={200: ScopeSummary, **ERRORS},
    operation_id="dashboard_scope_summary",
)
def scope_summary(
    request: HttpRequest,
    site_id: SiteId,
    scope: ScopeKey,
    from_year: FromYear = None,
    from_month: FromMonth = 1,
    to_year: ToYear = None,
    to_month: ToMonth = 12,
    timeframe: bool = False,
) -> ScopeSummary:
    """Every question of the scope with its sources or methods, its months, and for Scope 1 and 2
    the period before. `timeframe` says the window is a hand-picked one, which moves back by the
    calendar years it touches instead of by one."""
    user, org = _caller(request, "ghg", FEATURES[scope])
    site = resolve_site(user, org, str(site_id))
    window = window_of(from_year, from_month, to_year, to_month)
    rows = detail_rows(org, [site.pk], window)
    sources = source_totals(org, [site.pk], window)
    questions = engine.monthly_cells_by_year(rows, window.years)
    totals = engine.scope_cells_by_year(rows, window.years)
    monthly_codes = engine.MONTHLY_CODES.get(scope, ())
    return ScopeSummary(
        site_name=site.name,
        window=window_out(window),
        total=_total(scope, rows),
        previous=(
            _previous(org, site, scope, window, timeframe=timeframe)
            if scope in ("1", "2")
            else None
        ),
        progress=_progress(org, site, scope, window),
        categories=_categories(scope, rows, sources),
        years=[
            SummaryYear(
                year=year,
                total=totals[year][CELLS[scope]],
                monthly={code: questions[year][code] for code in monthly_codes},
            )
            for year in window.years
        ],
    )


@router.get(
    "/site-summary",
    response={200: SiteSummary, **ERRORS},
    operation_id="dashboard_site_summary",
)
def site_summary(
    request: HttpRequest,
    site_id: SiteId,
    from_year: FromYear = None,
    from_month: FromMonth = 1,
    to_year: ToYear = None,
    to_month: ToMonth = 12,
) -> SiteSummary:
    """The dashboard's period figures for one site, with Scope 1 and 2 question by question."""
    user, org = _caller(request, "ghg")
    site = resolve_site(user, org, str(site_id))
    window = window_of(from_year, from_month, to_year, to_month)
    rows = detail_rows(org, [site.pk], window)
    return SiteSummary(
        site_name=site.name,
        scope3_selection=org.scope_3_selection or Scope3Method.BOTH,
        period=period_of(org, [site.pk], window),
        scope1=_categories("1", rows, {}),
        scope2=_categories("2", rows, {}),
    )


def _codes(scope: str) -> list[str]:
    if scope == "3-ghg":
        return [c.code for c in sorted(CATEGORIES.values(), key=lambda c: c.number)]
    return [q.code for q in by_scope(scope)]


def _total(scope: str, rows: list[DetailRow]) -> Decimal:
    t = engine.totals(rows)
    return {
        "1": t.scope1,
        "2": t.scope2,
        "3": t.scope3_defra,
        "3-ghg": t.scope3_protocol,
    }[scope]


def _in_scope(row: DetailRow, scope: str) -> bool:
    """The rows the engine adds into the scope's total, and Q19 beside Scope 2's."""
    if scope == "3-ghg":
        return row.is_protocol
    if row.question_code == engine.AVOIDED:
        return scope == "2"
    return row.is_defra and row.scope == scope


def _categories(
    scope: str, rows: list[DetailRow], sources: dict[str, list[SourceTotal]]
) -> list[SummaryCategory]:
    """The scope's own questions in order, then any other code stored under the scope, so the
    list adds up to the scope's total."""
    emissions: dict[str, Decimal] = {}
    counts: dict[str, int] = {}
    mine = [r for r in rows if _in_scope(r, scope)]
    with localcontext(EXACT):
        for r in mine:
            code = r.question_code
            emissions[code] = emissions.get(code, Decimal(0)) + r.emission
            counts[code] = counts.get(code, 0) + r.entry_count
    protocol = engine.totals(mine).protocol_categories if scope == "3-ghg" else {}
    codes = list(dict.fromkeys([*_codes(scope), *sorted(emissions)]))
    return [
        SummaryCategory(
            code=code,
            emission=(
                protocol[code].emission if code in protocol else emissions.get(code, Decimal(0))
            ),
            entry_count=counts.get(code, 0),
            sources=[
                SummarySource(name=s.name, emission=s.emission) for s in sources.get(code, [])
            ],
            methods=methods_out(protocol[code]) if code in protocol else [],
        )
        for code in codes
    ]


def _previous(
    org: Organization, site: Site, scope: str, window: Window, *, timeframe: bool
) -> SummaryPrevious:
    """A calendar or financial year against the one before; a Timeframe moved back by the calendar
    years it touches (scope-summary/[year]/[month]/page.tsx:111-134)."""
    back = window.to_year - window.from_year + 1 if timeframe else 1
    before = Window(
        window.from_year - back, window.from_month, window.to_year - back, window.to_month
    )
    return SummaryPrevious(
        window=window_out(before), total=_total(scope, detail_rows(org, [site.pk], before))
    )


def _progress(org: Organization, site: Site, scope: str, window: Window) -> SummaryProgress:
    """The entry screens' progress rule (get.ts:380) over the window: any live row answers its
    question, whatever its approval."""
    codes = _codes(scope)
    answered = (
        Entry.objects.live()
        .filter(window.q(), org_id=org.pk, site_id=site.pk, question_code__in=codes)
        .values("question_code")
        .distinct()
        .count()
    )
    return SummaryProgress(answered=answered, total=len(codes))
