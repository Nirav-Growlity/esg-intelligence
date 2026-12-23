"""The GHG dashboard's response (dashboard.md "Result shape"), camelCase on the wire. Amounts are
decimal strings with every stored digit; rounding is the screen's (C8)."""

from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import PlainSerializer

from core.schema import Schema

# `format(d, "f")`, so a sum of "0.0000000000" rows reads "0.0000000000", never "0E-10".
Amount = Annotated[Decimal, PlainSerializer(lambda d: format(d, "f"), return_type=str)]


class DashboardSite(Schema):
    id: UUID
    name: str


class DashboardWindow(Schema):
    from_year: int
    from_month: int
    to_year: int
    to_month: int


class DashboardDefraCategory(Schema):
    # A Scope 3 DEFRA question; the screen names it from the messages.
    code: str
    emission: Amount


class DashboardProtocolMethod(Schema):
    method: str
    emission: Amount
    # The lowest method in at least one site-month.
    picked: bool


class DashboardProtocolCategory(Schema):
    code: str
    # The sum of the per site-month picks.
    emission: Amount
    methods: list[DashboardProtocolMethod]


class DashboardYear(Schema):
    """One calendar year of the window, for the charts' year picker (C6)."""

    year: int
    monthly: dict[str, list[Amount]]
    # scope1, scope2, scope3Defra, scope3Protocol: twelve cells each, January first, that add up
    # to the scope totals (ADR 0031). Months outside the window hold 0.
    scope_monthly: dict[str, list[Amount]]
    defra_categories: list[DashboardDefraCategory]
    protocol_categories: list[DashboardProtocolCategory]


class DashboardPeriod(Schema):
    window: DashboardWindow
    # Scope 1 + 2 + 3 DEFRA, and Scope 1 + 2 + 3 GHG Protocol; Q19 in neither.
    total_defra: Amount
    total_protocol: Amount
    scope1: Amount
    scope2: Amount
    scope3_defra: Amount
    scope3_protocol: Amount
    # Q19, kept out of every scope and total.
    avoided: Amount
    # Q1 to Q5 and Q19: twelve cells, January first, summed over the window's years (C5).
    monthly: dict[str, list[Amount]]
    defra_categories: list[DashboardDefraCategory]
    protocol_categories: list[DashboardProtocolCategory]
    years: list[DashboardYear]


class GhgDashboard(Schema):
    # The live sites the caller reaches, for the site picker.
    sites: list[DashboardSite]
    has_all_sites_access: bool
    # The org has a live site at all, whoever asks (the empty dashboard, O1 rule 3).
    org_has_sites: bool
    # `defra`, `ghg_protocol` or `both`: which Scope 3 the screen shows.
    scope3_selection: str
    current: DashboardPeriod
    baseline: DashboardPeriod | None


class SummarySource(Schema):
    # As the entries name it: the factor's source, or what was entered when they name none.
    name: str
    emission: Amount


class SummaryCategory(Schema):
    """A question or GHG Protocol category of a scope, listed even with nothing entered."""

    code: str
    emission: Amount
    entry_count: int
    # DEFRA questions, largest first.
    sources: list[SummarySource]
    # GHG Protocol categories.
    methods: list[DashboardProtocolMethod]


class SummaryYear(Schema):
    """One calendar year of the window; months outside the window hold 0."""

    year: int
    # The scope's total by month, January first; Q19 left out.
    total: list[Amount]
    # Scope 1 and 2 questions, Q19 included.
    monthly: dict[str, list[Amount]]


class SummaryPrevious(Schema):
    window: DashboardWindow
    total: Amount


class SummaryProgress(Schema):
    # Questions with any live row in the window, skips and rows in review included.
    answered: int
    total: int


class ScopeSummary(Schema):
    """One scope of one site (ADR 0036)."""

    site_name: str
    window: DashboardWindow
    # Q19 left out.
    total: Amount
    # Scope 1 and 2 only, as today.
    previous: SummaryPrevious | None
    progress: SummaryProgress
    categories: list[SummaryCategory]
    years: list[SummaryYear]


class SiteSummary(Schema):
    """Every scope of one site (ADR 0036)."""

    site_name: str
    scope3_selection: str
    period: DashboardPeriod
    scope1: list[SummaryCategory]
    scope2: list[SummaryCategory]
