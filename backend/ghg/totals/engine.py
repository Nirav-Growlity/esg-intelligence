"""GHG totals from detail rows: pure functions, `Decimal` throughout, never rounded (ADR 0016).

The reference is the dashboard and report path (A9, A10; GetReportSummary.tsx:374-437,
GetGHGDashboardData.ts:210-342):

- DEFRA rows (Q codes) add into Scope 1, 2 and 3 by the scope stored on the row; any other scope
  value adds nothing (:418-420). Q19 is in no scope and no total: it is summed apart as avoided
  emissions (:406-416).
- GHG Protocol rows (C codes, scope "3-ghg" in the same table, ADR 0019) give Scope 3 GHG
  Protocol through the lowest-method rule per category and site-month (`protocol.py`).
- Total DEFRA = S1 + S2 + S3 DEFRA; total GHG Protocol = S1 + S2 + S3 GHG Protocol (:428-437).

Which rows count, and their sums, come from `rows.detail_rows`.
"""

from collections.abc import Callable, Hashable, Iterable
from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from typing import Final
from uuid import UUID

from ghg.totals.protocol import pick_monthly_minimums
from ghg.totals.rows import EXACT, DetailRow
from ghg.totals.window import fy_start

AVOIDED: Final = "Q19"
DEFRA_SCOPES: Final = ("1", "2", "3")
# The dashboard's monthly cells (dashboard.md C5): only these codes have chart cells.
MONTHLY_CODES: Final = {"1": ("Q1", "Q2", "Q3"), "2": ("Q4", "Q5", "Q19")}


@dataclass(frozen=True)
class MethodTotal:
    method: str
    emission: Decimal
    # Picked as the lowest in at least one site-month.
    picked: bool


@dataclass(frozen=True)
class CategoryTotal:
    """A GHG Protocol category: the sum of its picks, and each method summed over every month
    (processScope3GhgCategories)."""

    code: str
    emission: Decimal
    methods: tuple[MethodTotal, ...]


@dataclass(frozen=True)
class Totals:
    scope1: Decimal = Decimal(0)
    scope2: Decimal = Decimal(0)
    scope3_defra: Decimal = Decimal(0)
    scope3_protocol: Decimal = Decimal(0)
    avoided: Decimal = Decimal(0)
    # Scope 3 DEFRA per question code, in question order.
    defra_categories: dict[str, Decimal] = field(default_factory=dict)
    # Per C code, in category order.
    protocol_categories: dict[str, CategoryTotal] = field(default_factory=dict)

    @property
    def total_defra(self) -> Decimal:
        with localcontext(EXACT):
            return self.scope1 + self.scope2 + self.scope3_defra

    @property
    def total_protocol(self) -> Decimal:
        with localcontext(EXACT):
            return self.scope1 + self.scope2 + self.scope3_protocol


def _number(code: str) -> int:
    return int(code[1:]) if code[1:].isdigit() else 0


def totals(rows: Iterable[DetailRow]) -> Totals:
    scopes = dict.fromkeys(DEFRA_SCOPES, Decimal(0))
    avoided = Decimal(0)
    defra: dict[str, Decimal] = {}
    protocol: dict[str, list[DetailRow]] = {}
    with localcontext(EXACT):
        for r in rows:
            if r.is_protocol:
                protocol.setdefault(r.question_code, []).append(r)
            elif not r.is_defra:
                continue
            elif r.question_code == AVOIDED:
                avoided += r.emission
            elif r.scope in scopes:
                scopes[r.scope] += r.emission
                if r.scope == "3":
                    defra[r.question_code] = defra.get(r.question_code, Decimal(0)) + r.emission
        categories = {
            code: _category(code, protocol[code]) for code in sorted(protocol, key=_number)
        }
        return Totals(
            scope1=scopes["1"],
            scope2=scopes["2"],
            scope3_defra=scopes["3"],
            scope3_protocol=sum((c.emission for c in categories.values()), Decimal(0)),
            avoided=avoided,
            defra_categories={code: defra[code] for code in sorted(defra, key=_number)},
            protocol_categories=categories,
        )


def _category(code: str, rows: list[DetailRow]) -> CategoryTotal:
    picks = pick_monthly_minimums(
        ((r.site_id, r.year, r.month), r.methodology or "", r.emission) for r in rows
    )
    methods: dict[str, Decimal] = {}
    for r in rows:
        name = r.methodology or ""
        methods[name] = methods.get(name, Decimal(0)) + r.emission
    return CategoryTotal(
        code=code,
        emission=picks.total,
        methods=tuple(
            MethodTotal(method=name, emission=total, picked=name in picks.selected)
            for name, total in methods.items()
        ),
    )


def grouped[K: Hashable](
    rows: Iterable[DetailRow], key: Callable[[DetailRow], K], keys: Iterable[K] = ()
) -> dict[K, Totals]:
    """Totals per key; `keys` are present even without rows. The protocol rule never spans two
    site-months, so any grouping by site or by period gives the same picks as the whole."""
    parts: dict[K, list[DetailRow]] = {k: [] for k in keys}
    for r in rows:
        parts.setdefault(key(r), []).append(r)
    return {k: totals(v) for k, v in parts.items()}


def by_site(rows: Iterable[DetailRow]) -> dict[UUID, Totals]:
    return grouped(rows, lambda r: r.site_id)


def by_site_month(rows: Iterable[DetailRow]) -> dict[tuple[UUID, int, int], Totals]:
    return grouped(rows, lambda r: (r.site_id, r.year, r.month))


def by_calendar_year(rows: Iterable[DetailRow], years: Iterable[int] = ()) -> dict[int, Totals]:
    return grouped(rows, lambda r: r.year, years)


def by_financial_year(rows: Iterable[DetailRow]) -> dict[int, Totals]:
    """Keyed by the start year (April to March, `window.fy_label` names it)."""
    return grouped(rows, lambda r: fy_start(r.year, r.month))


def monthly_cells(rows: Iterable[DetailRow]) -> dict[str, list[Decimal]]:
    """C5: twelve calendar-month cells for Q1 to Q3 (scope "1" rows) and Q4, Q5 (scope "2"
    rows), and Q19 whatever its scope. Other codes under these scopes are in the totals but in no
    cell (GetGHGDashboardData.ts:253-270)."""
    cells = {code: [Decimal(0)] * 12 for codes in MONTHLY_CODES.values() for code in codes}
    with localcontext(EXACT):
        for r in rows:
            code = r.question_code
            if code == AVOIDED or code in MONTHLY_CODES.get(r.scope, ()):
                cells[code][r.month - 1] += r.emission
    return cells


def monthly_cells_by_year(
    rows: Iterable[DetailRow], years: Iterable[int] = ()
) -> dict[int, dict[str, list[Decimal]]]:
    parts: dict[int, list[DetailRow]] = {y: [] for y in years}
    for r in rows:
        parts.setdefault(r.year, []).append(r)
    return {y: monthly_cells(v) for y, v in parts.items()}


def scope_cells(rows: Iterable[DetailRow]) -> dict[str, list[Decimal]]:
    """Twelve calendar-month cells per scope total (ADR 0031). Unlike the C5 cells, each month is
    `totals` of that month's rows, so the cells add up to the scope totals exactly; the protocol
    pick never spans two site-months, so picking per month changes nothing."""
    months = grouped(rows, lambda r: r.month, range(1, 13))
    ordered = [months[m] for m in range(1, 13)]
    return {
        "scope1": [t.scope1 for t in ordered],
        "scope2": [t.scope2 for t in ordered],
        "scope3Defra": [t.scope3_defra for t in ordered],
        "scope3Protocol": [t.scope3_protocol for t in ordered],
    }


def scope_cells_by_year(
    rows: Iterable[DetailRow], years: Iterable[int] = ()
) -> dict[int, dict[str, list[Decimal]]]:
    parts: dict[int, list[DetailRow]] = {y: [] for y in years}
    for r in rows:
        parts.setdefault(r.year, []).append(r)
    return {y: scope_cells(v) for y, v in parts.items()}
