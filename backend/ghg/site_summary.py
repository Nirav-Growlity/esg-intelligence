"""What the site list shows of each site's GHG entries for a month (GetSites.tsx), and where a
person with one site lands (sites/page.tsx, feature-access/routes.ts:6)."""

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Final
from uuid import UUID

from ghg import entry_rules as rules
from ghg.questions import PROTOCOL_SCOPE, by_scope
from ghg.totals import engine
from ghg.totals.rows import counted_entries, detail_rows
from ghg.totals.window import Window
from orgs.models import Organization

# The site list's scope keys: today's `questions` rows per scope, C1 to C15 as "3-ghg".
SCOPE_TOTALS: Final = {
    "1": len(by_scope("1")),
    "2": len(by_scope("2")),
    "3": len(by_scope("3")),
    PROTOCOL_SCOPE: 15,
}
# getGhgAssessmentEntryUrl: the first enabled scope's first page.
ENTRY_PAGES: Final = (
    ("ghg.scope1", "Q1", None),
    ("ghg.scope2", "Q4", None),
    ("ghg.scope3.defra", "Q16", None),
    ("ghg.scope3.protocol", "C1", "average_data_method"),
)


@dataclass
class SiteSummary:
    # Distinct questions with a counted row (a skip counts), per scope key.
    answered: dict[str, int] = field(default_factory=lambda: dict.fromkeys(SCOPE_TOTALS, 0))
    # The totals engine's figures per scope key, 0 when none.
    emission: dict[str, Decimal] = field(
        default_factory=lambda: dict.fromkeys(SCOPE_TOTALS, Decimal(0))
    )


def site_summaries(
    org: Organization, site_ids: list[UUID], month: int, year: int
) -> dict[UUID, SiteSummary]:
    """Counted rows only (approved while maker-checker is on, deleted rows and locked sites left
    out). The emissions are the totals engine's, so the list gives the dashboard's numbers (A9,
    A10): Q19 is in no scope, and "3-ghg" is GHG Protocol Scope 3 by the lowest-method rule
    rather than today's plain sum (GetSites.tsx:31)."""
    out: defaultdict[UUID, SiteSummary] = defaultdict(SiteSummary)
    rows = counted_entries(org).filter(site_id__in=site_ids, month=month, year=year)
    answered = {
        (site_id, _key(code, scope), code)
        for site_id, code, scope in rows.values_list("site_id", "question_code", "scope")
        .distinct()
        .order_by()
    }
    for site_id, key, _code in answered:
        if key in SCOPE_TOTALS:
            out[site_id].answered[key] += 1
    window = Window(year, month, year, month)
    for site_id, t in engine.by_site(detail_rows(org, site_ids, window)).items():
        out[site_id].emission.update(
            {"1": t.scope1, "2": t.scope2, "3": t.scope3_defra, PROTOCOL_SCOPE: t.scope3_protocol}
        )
    return {pk: out[pk] for pk in site_ids}


def _key(code: str, scope: str) -> str:
    # C rows share the table with scope "3-ghg" (ADR 0019): tell them apart by code. Q rows keep
    # `CASE WHEN scope LIKE '3%' THEN '3' ELSE scope END`.
    if code[:1].upper() == "C":
        return PROTOCOL_SCOPE
    return "3" if scope.startswith("3") else scope


@dataclass(frozen=True)
class EntryPage:
    question_code: str
    methodology: str | None


def entry_page(org: Organization) -> EntryPage | None:
    for feature, code, methodology in ENTRY_PAGES:
        if rules.feature_on(org, feature):
            return EntryPage(code, methodology)
    return None
