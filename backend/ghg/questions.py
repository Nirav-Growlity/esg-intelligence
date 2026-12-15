"""The DEFRA questions Q1 to Q19: scope, feature, slug and order (today's `questions` rows).

Today these rows live only in the database. The scopes are the stored `entries.scope` values of
the golden export (every Q6 to Q18 row is "3", Q4, Q5 and Q19 are "2"); the slugs are
`ghg-slug-resolver.ts`; the order is by number, which is how the seed lists them. Names and
titles are messages (`messages/en/ghg.json`), keyed by code.
"""

import re
from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class Question:
    code: str
    scope: str
    slug: str

    @property
    def number(self) -> int:
        return int(self.code[1:])

    @property
    def scope_slug(self) -> str:
        return f"scope-{self.scope}"

    @property
    def feature(self) -> str:
        """`ghgFeatureForQuestion` (feature-access/catalog.ts:236): by number, not by scope, so Q17
        and Q19 gate on Scope 3 DEFRA."""
        n = self.number
        if n <= 3:
            return "ghg.scope1"
        if n <= 5:
            return "ghg.scope2"
        return "ghg.scope3.defra"


QUESTIONS: Final[dict[str, Question]] = {
    q.code: q
    for q in (
        Question("Q1", "1", "stationary-combustion"),
        Question("Q2", "1", "mobile-combustion"),
        Question("Q3", "1", "process-fugitive-emissions"),
        Question("Q4", "2", "purchased-electricity"),
        Question("Q5", "2", "purchased-steam-heat-cooling"),
        Question("Q6", "3", "purchased-goods-services"),
        Question("Q7", "3", "capital-goods"),
        Question("Q8", "3", "purchased-goods-materials"),
        Question("Q9", "3", "upstream-transportation-distribution"),
        Question("Q10", "3", "waste-generated-operations"),
        Question("Q11", "3", "business-travel"),
        Question("Q12", "3", "employee-commuting"),
        Question("Q13", "3", "upstream-freight-transport"),
        Question("Q14", "3", "downstream-transportation-distribution"),
        Question("Q15", "3", "processing-sold-products"),
        Question("Q16", "3", "use-of-sold-products"),
        Question("Q17", "3", "end-of-life-treatment"),
        Question("Q18", "3", "downstream-freight-transport"),
        Question("Q19", "2", "renewable-avoided-emissions"),
    )
}

# Legacy scope-3 slugs still map to a question (ghg-slug-resolver.ts:100).
LEGACY_SLUGS: Final[dict[str, str]] = {
    "fuel-energy-related-activities": "Q8",
    "upstream-leased-assets": "Q13",
    "downstream-leased-assets": "Q18",
}

# An unknown slug falls back by scope: scope-2 to Q4, scope-3 to Q6, anything else to Q1.
FALLBACK_BY_SCOPE: Final[dict[str, str]] = {"scope-2": "Q4", "scope-3": "Q6"}


def by_scope(scope: str) -> list[Question]:
    return sorted((q for q in QUESTIONS.values() if q.scope == scope), key=lambda q: q.number)


def from_slugs(scope_slug: str, category_slug: str) -> Question:
    """`ghgSlugToQuesCode` for the DEFRA questions."""
    for q in QUESTIONS.values():
        if q.scope_slug == scope_slug and q.slug == category_slug:
            return q
    if scope_slug == "scope-3" and category_slug in LEGACY_SLUGS:
        return QUESTIONS[LEGACY_SLUGS[category_slug]]
    return QUESTIONS[FALLBACK_BY_SCOPE.get(scope_slug, "Q1")]


_PROTOCOL_CODE = re.compile(r"C(?:[1-9]|1[0-5])")
_DEFRA_CODE = re.compile(r"Q(?:[1-9]|1[0-9])")


def feature_for_code(code: str) -> str | None:
    """`ghgFeatureForQuestion` (feature-access/catalog.ts:236) for any code a caller sends: the
    code is upper-cased first, so `q1` maps to Scope 1; anything outside Q1 to Q19 and C1 to
    C15 has no feature, and every entry route answers "Feature unavailable"."""
    upper = code.upper()
    if _PROTOCOL_CODE.fullmatch(upper):
        return "ghg.scope3.protocol"
    if not _DEFRA_CODE.fullmatch(upper):
        return None
    number = int(upper[1:])
    if number <= 3:
        return "ghg.scope1"
    if number <= 5:
        return "ghg.scope2"
    return "ghg.scope3.defra"


def lookup(code: str) -> Question | None:
    """Today's `questions` row for a sent code. MySQL compares codes case-insensitively, so
    `q1` finds Q1; the calculation still dispatches on the code as sent."""
    return QUESTIONS.get(code.upper())
