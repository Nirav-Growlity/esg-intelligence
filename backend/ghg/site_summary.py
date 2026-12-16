"""What the site list shows of each site's GHG entries for a month (GetSites.tsx), and where a
person with one site lands (sites/page.tsx, feature-access/routes.ts:6)."""

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Final
from uuid import UUID

from django.db.models import Count, Sum

from ghg import entry_rules as rules
from ghg.models import ApprovalStatus, Entry
from ghg.questions import by_scope
from orgs.models import Organization

# The site list's scope keys: today's `questions` rows per scope, C1 to C15 as "3-ghg".
SCOPE_TOTALS: Final = {
    "1": len(by_scope("1")),
    "2": len(by_scope("2")),
    "3": len(by_scope("3")),
    "3-ghg": 15,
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
    # Distinct questions with an approved row (a skip counts), per scope key.
    answered: dict[str, int] = field(default_factory=lambda: dict.fromkeys(SCOPE_TOTALS, 0))
    # Sum of approved emissions per scope key, 0 when none.
    emission: dict[str, Decimal] = field(
        default_factory=lambda: dict.fromkeys(SCOPE_TOTALS, Decimal(0))
    )


def site_summaries(
    org: Organization, site_ids: list[UUID], month: int, year: int
) -> dict[UUID, SiteSummary]:
    """Approved rows only while maker-checker is on (approvedSql), deleted rows and locked sites
    left out. GHG Protocol rows ("3-ghg") arrive with M5."""
    rows = Entry.objects.live().filter(org_id=org.pk, site_id__in=site_ids, month=month, year=year)
    if org.maker_checker_enabled:
        rows = rows.filter(approval_status=ApprovalStatus.APPROVED)
    out: defaultdict[UUID, SiteSummary] = defaultdict(SiteSummary)
    for site_id, scope, count in (
        rows.values("site_id", "scope")
        .annotate(n=Count("question_code", distinct=True))
        .values_list("site_id", "scope", "n")
    ):
        out[site_id].answered[_key(scope)] += count
    for site_id, scope, total in (
        rows.values("site_id", "scope")
        .annotate(t=Sum("emission"))
        .values_list("site_id", "scope", "t")
    ):
        if total is not None:
            out[site_id].emission[_key(scope)] += total
    return {pk: out[pk] for pk in site_ids}


def _key(scope: str) -> str:
    # `CASE WHEN scope = '3-ghg' THEN scope WHEN scope LIKE '3%' THEN '3' ELSE scope END`
    if scope == "3-ghg":
        return scope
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
