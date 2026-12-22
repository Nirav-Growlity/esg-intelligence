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
