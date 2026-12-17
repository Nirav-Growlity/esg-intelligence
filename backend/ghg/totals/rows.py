"""Which entries count (A9, A10; maker-checker/predicate.ts:6-18), and their sums at the finest
grain any total needs.

Approvals, the site list, the dashboard, intensity and reports all read through
`counted_entries` (the staff landing through `counted_everywhere`, the same rule over every
org), so they give the same numbers.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from decimal import MAX_EMAX, MAX_PREC, MIN_EMIN, Context, Decimal, localcontext
from typing import Any, Final
from uuid import UUID

from django.db.models import Count, Q, QuerySet, Sum
from django.db.models.fields.json import KeyTransform

from ghg.calc.jsnum import truthy
from ghg.models import ApprovalStatus, Entry
from ghg.totals.window import Window
from orgs.models import Organization

# Code families share `ghg_entry` (ADR 0019); split them by code, never by scope.
DEFRA_CODES = Q(question_code__istartswith="Q")
PROTOCOL_CODES = Q(question_code__istartswith="C")

# ghgProtocolServerCalculator callers name a row's method `info.methodology` when truthy.
DEFAULT_METHOD: Final = "Default"

# Totals are never rounded (ADR 0016): sums run in a context wide enough to stay exact, since the
# default 28 digits would round a long stored value plus a large one.
EXACT: Final = Context(prec=MAX_PREC, Emax=MAX_EMAX, Emin=MIN_EMIN)


def counted_entries(org: Organization) -> QuerySet[Entry]:
    """Undeleted rows of live sites; only approved ones while maker-checker is on."""
    rows = Entry.objects.live().filter(org_id=org.pk)
    if org.maker_checker_enabled:
        rows = rows.filter(approval_status=ApprovalStatus.APPROVED)
    return rows


def counted_everywhere() -> QuerySet[Entry]:
    """`counted_entries` over every undeleted org at once (the staff landing's total,
    GetTotalDetail.tsx:75-124). Needs platform scope."""
    approved = Q(org__maker_checker_enabled=False) | Q(approval_status=ApprovalStatus.APPROVED)
    return Entry.objects.live().filter(org__is_deleted=False).filter(approved)


@dataclass(frozen=True)
class DetailRow:
    """Counted rows of one site, question and month (and, for C rows, one method), summed in SQL
    (GetReportSummary.tsx:68-71). A skipped row (null emission) is neither counted nor summed."""

    site_id: UUID
    scope: str
    question_code: str
    year: int
    month: int
    # None for DEFRA rows; the method name for C rows.
    methodology: str | None
    entry_count: int
    emission: Decimal

    @property
    def is_defra(self) -> bool:
        return self.question_code[:1].upper() == "Q"

    @property
    def is_protocol(self) -> bool:
        return self.question_code[:1].upper() == "C"


def detail_rows(
    org: Organization,
    site_ids: Iterable[UUID] | None = None,
    window: Window | None = None,
) -> list[DetailRow]:
    """Every total's input, for the given sites (all of the org's when None) and window (all
    time when None). The caller decides who reaches which site (`sites.access.reachable_sites`)."""
    rows = counted_entries(org)
    if site_ids is not None:
        rows = rows.filter(site_id__in=list(site_ids))
    if window is not None:
        rows = rows.filter(window.q())
    return detail_rows_of(rows)


def detail_rows_of(rows: QuerySet[Entry]) -> list[DetailRow]:
    """Counted rows summed at the detail grain. Site ids are unique across orgs, so rows of
    several orgs group apart by site."""
    rows = rows.filter(emission__isnull=False)
    grain = ("site_id", "scope", "question_code", "year", "month")
    sums = {"n": Count("id"), "total": Sum("emission")}
    out = [
        DetailRow(**_fields(r), methodology=None)
        for r in rows.filter(DEFRA_CODES).values(*grain).annotate(**sums).order_by(*grain)
    ]
    protocol = (
        rows.filter(PROTOCOL_CODES)
        .annotate(method=KeyTransform("methodology", "info"))
        .values(*grain, "method")
        .annotate(**sums)
        .order_by(*grain, "method")
    )
    out += [DetailRow(**_fields(r), methodology=_method(r["method"])) for r in protocol]
    return _merge(out)


def _fields(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "site_id": row["site_id"],
        "scope": row["scope"],
        "question_code": row["question_code"],
        "year": row["year"],
        "month": row["month"],
        "entry_count": row["n"],
        "emission": row["total"],
    }


def _method(value: Any) -> str:
    """`if (parsedInfo?.methodology) methodology = parsedInfo.methodology`: JSON null, "", 0 and
    false fall back to Default, which merges them with rows that carry no method."""
    if not truthy(value):
        return DEFAULT_METHOD
    return value if isinstance(value, str) else str(value)


def _merge(rows: list[DetailRow]) -> list[DetailRow]:
    """Falsy method values group apart in SQL but are one method, Default, to the rule."""
    merged: dict[tuple[Any, ...], DetailRow] = {}
    with localcontext(EXACT):
        for r in rows:
            key = (r.site_id, r.scope, r.question_code, r.year, r.month, r.methodology)
            seen = merged.get(key)
            merged[key] = (
                r
                if seen is None
                else replace(
                    seen,
                    entry_count=seen.entry_count + r.entry_count,
                    emission=seen.emission + r.emission,
                )
            )
    return list(merged.values())
