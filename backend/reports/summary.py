"""The GHG report's data: today's `getReportSummary` (GetReportSummary.tsx), built on the totals
engine (`ghg.totals`).

- Which entries count is `counted_entries`: live sites, undeleted, approved only under
  maker-checker (today's default connection applies both, database.tsx:42), plus a stored
  emission and the caller's sites in the window (:68-101).
- Scope blocks follow the entries: one block per stored scope, C codes in "3 (GHG Protocol)"
  (:342-345), ordered 1, 2, 3, 3 (GHG Protocol); questions by number, entries by year and month.
- Scope totals, the two grand totals and avoided emissions (Q19) are the engine's (:374-437).
- The organization's Scope 3 choice drops the other method's block and total (route.tsx:325).

Figures that today's renderers add up from entries themselves are in `sums.py` (ADR 0022).
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from ghg.totals import engine
from ghg.totals.engine import Totals
from ghg.totals.rows import DetailRow, counted_entries, detail_rows
from ghg.totals.window import Window
from orgs.models import Organization, Scope3Method
from sites.models import Site

PROTOCOL_SCOPE: Final = "3 (GHG Protocol)"
SCOPE_ORDER: Final = ("1", "2", "3", PROTOCOL_SCOPE)


@dataclass(frozen=True)
class ReportEntry:
    """One counted entry, as a detail table row reads it."""

    id: UUID
    site_id: UUID
    site_name: str
    question_code: str
    scope: str
    year: int
    month: int
    created_at: datetime
    info: dict[str, Any]
    emission: Decimal

    @property
    def is_protocol(self) -> bool:
        return is_protocol_code(self.question_code)


@dataclass(frozen=True)
class QuestionBlock:
    code: str
    entries: tuple[ReportEntry, ...]


@dataclass(frozen=True)
class ScopeBlock:
    scope: str
    questions: tuple[QuestionBlock, ...]


@dataclass(frozen=True)
class ScopeTotal:
    scope: str
    total: Decimal


@dataclass(frozen=True)
class Summary:
    scope3_selection: str
    totals: Totals
    scopes: tuple[ScopeBlock, ...]
    scope_totals: tuple[ScopeTotal, ...]
    # The engine's input, for per-question figures (`question_totals`).
    rows: tuple[DetailRow, ...] = field(repr=False)

    @property
    def show_defra_total(self) -> bool:
        return self.scope3_selection in (Scope3Method.DEFRA, Scope3Method.BOTH)

    @property
    def show_protocol_total(self) -> bool:
        return self.scope3_selection in (Scope3Method.GHG_PROTOCOL, Scope3Method.BOTH)

    @property
    def is_empty(self) -> bool:
        return not self.scopes


def is_protocol_code(code: str) -> bool:
    """`ques_code.startsWith("C") && ques_code.length <= 3` (:341-344)."""
    return code[:1] == "C" and len(code) <= 3


def scope_of(entry_scope: str, code: str) -> str:
    return PROTOCOL_SCOPE if is_protocol_code(code) or entry_scope == "3-ghg" else entry_scope


def _number(code: str) -> int:
    return int(code[1:]) if code[1:].isdigit() else 0


def _scope_key(scope: str) -> tuple[int, str]:
    return (SCOPE_ORDER.index(scope), scope) if scope in SCOPE_ORDER else (len(SCOPE_ORDER), scope)


def selection(org: Organization, requested: str | None = None) -> str:
    """The request's choice when it names one method, else the organization's (default both)."""
    if requested in (Scope3Method.DEFRA, Scope3Method.GHG_PROTOCOL):
        return requested
    return org.scope_3_selection or Scope3Method.BOTH


def keeps(scope: str, scope3_selection: str) -> bool:
    if scope3_selection == Scope3Method.DEFRA:
        return scope != PROTOCOL_SCOPE
    if scope3_selection == Scope3Method.GHG_PROTOCOL:
        return scope != "3"
    return True


def report_entries(
    org: Organization, site_ids: Iterable[UUID] | None, window: Window | None
) -> list[ReportEntry]:
    """Counted entries with a stored emission, in year and month order. Run in the org's scope."""
    rows = counted_entries(org).filter(emission__isnull=False)
    if site_ids is not None:
        rows = rows.filter(site_id__in=list(site_ids))
    if window is not None:
        rows = rows.filter(window.q())
    names = dict(Site.objects.filter(org_id=org.pk).values_list("id", "name"))
    fields = (
        "id",
        "site_id",
        "question_code",
        "scope",
        "year",
        "month",
        "created_at",
        "info",
        "emission",
    )
    return [
        ReportEntry(
            id=r["id"],
            site_id=r["site_id"],
            site_name=names.get(r["site_id"], ""),
            question_code=r["question_code"],
            scope=r["scope"],
            year=r["year"],
            month=r["month"],
            created_at=r["created_at"],
            info=r["info"] if isinstance(r["info"], dict) else {},
            emission=r["emission"],
        )
        for r in rows.order_by("year", "month", "created_at", "id").values(*fields)
    ]


def build(
    org: Organization,
    site_ids: Iterable[UUID] | None,
    window: Window | None,
    scope3_selection: str,
) -> Summary:
    ids = list(site_ids) if site_ids is not None else None
    entries = report_entries(org, ids, window)
    rows = detail_rows(org, ids, window)
    whole = engine.totals(rows)

    grouped: dict[str, dict[str, list[ReportEntry]]] = {}
    for e in entries:
        grouped.setdefault(scope_of(e.scope, e.question_code), {}).setdefault(
            e.question_code, []
        ).append(e)
    scopes = tuple(
        ScopeBlock(
            scope=scope,
            questions=tuple(
                QuestionBlock(code, tuple(grouped[scope][code]))
                for code in sorted(grouped[scope], key=lambda c: (_number(c), c))
            ),
        )
        for scope in sorted(grouped, key=_scope_key)
        if keeps(scope, scope3_selection)
    )
    by_scope = {
        "1": whole.scope1,
        "2": whole.scope2,
        "3": whole.scope3_defra,
        PROTOCOL_SCOPE: whole.scope3_protocol,
    }
    scope_totals = tuple(
        ScopeTotal(block.scope, by_scope.get(block.scope, Decimal(0))) for block in scopes
    )
    return Summary(
        scope3_selection=scope3_selection,
        totals=whole,
        scopes=scopes,
        scope_totals=scope_totals,
        rows=tuple(rows),
    )


def question_total(summary: Summary, code: str) -> Decimal:
    """The engine's figure for one question: its scope sum, Q19's avoided sum, or a GHG Protocol
    category's month-wise lowest method (`calculateCategoryMinimumEmission`)."""
    t = engine.totals(r for r in summary.rows if r.question_code == code)
    if is_protocol_code(code):
        category = t.protocol_categories.get(code)
        return category.emission if category else Decimal(0)
    if code == engine.AVOIDED:
        return t.avoided
    return t.scope1 + t.scope2 + t.scope3_defra
