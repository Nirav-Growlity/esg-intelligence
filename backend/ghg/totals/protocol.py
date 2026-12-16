"""The GHG Protocol category rule (dashboard.md C3; ghgProtocolServerCalculator.ts:35-57).

A category's methods estimate the same emissions, so they are never added. Per site and month the
rows of each method are summed and the smallest method total strictly above 0 is picked; a
site-month whose methods are all 0 or below gives nothing. The category total is the sum of the
picks. Negative rows are summed into their method as the dashboard does (A9); the report path's
dropping of rows at or below 0 (GetReportSummary.tsx:386-387) is not followed.
"""

from collections.abc import Hashable, Iterable
from dataclasses import dataclass, field
from decimal import Decimal, localcontext

from ghg.totals.rows import EXACT


@dataclass
class Picks:
    total: Decimal = field(default_factory=Decimal)
    # Methods picked in at least one site-month.
    selected: set[str] = field(default_factory=set)


def pick_monthly_minimums(rows: Iterable[tuple[Hashable, str, Decimal]]) -> Picks:
    """`pickMonthlyMinimums` over (site-month key, method, emission). Methods keep the order they
    are first seen in, so on a tie the first one wins (strict `<`)."""
    groups: dict[Hashable, dict[str, Decimal]] = {}
    out = Picks()
    with localcontext(EXACT):
        for key, method, emission in rows:
            methods = groups.setdefault(key, {})
            methods[method] = methods.get(method, Decimal(0)) + emission
        for methods in groups.values():
            pick: tuple[str, Decimal] | None = None
            for name, total in methods.items():
                if total > 0 and (pick is None or total < pick[1]):
                    pick = (name, total)
            if pick is None:
                continue
            out.total += pick[1]
            out.selected.add(pick[0])
    return out
