"""Period windows (dashboard.md C1, C7; intensity.md C2).

A window is a run of calendar months, both ends included. Rows are compared on
`year * 12 + month - 1` (GetGHGDashboardData.ts:130-139). The financial year is always April to
March, labelled by its start year (reporting-periods.ts:22-27).
"""

from dataclasses import dataclass

from django.db.models import Q


def month_index(year: int, month: int) -> int:
    return year * 12 + month - 1


def fy_start(year: int, month: int) -> int:
    """The start year of the financial year that holds the month."""
    return year if month >= 4 else year - 1


def fy_label(start: int) -> str:
    """`FY 2025-26` (the golden totals and the client-ready report)."""
    return f"FY {start}-{(start + 1) % 100:02d}"


@dataclass(frozen=True)
class Window:
    from_year: int
    from_month: int
    to_year: int
    to_month: int

    @classmethod
    def calendar_year(cls, year: int) -> Window:
        return cls(year, 1, year, 12)

    @classmethod
    def financial_year(cls, start: int) -> Window:
        return cls(start, 4, start + 1, 3)

    @classmethod
    def measurement(cls, year: int, *, financial: bool) -> Window:
        """Intensity's period: the FY option "2025-26" carries 2026, the year it ends in
        (get-year-options.tsx:8, measurement-year.ts:15-36)."""
        return cls.financial_year(year - 1) if financial else cls.calendar_year(year)

    @property
    def is_april_to_march(self) -> bool:
        # The model's only FY test (GetGHGDashboardData.ts:199, :458): months alone, so a
        # two-year Timeframe from April to March counts too.
        return self.from_month == 4 and self.to_month == 3

    @property
    def years(self) -> range:
        """The calendar years the window loads (GetGHGDashboardData.ts:77-79)."""
        return range(self.from_year, self.to_year + 1)

    def contains(self, year: int, month: int) -> bool:
        at = month_index(year, month)
        return (
            month_index(self.from_year, self.from_month)
            <= at
            <= month_index(self.to_year, self.to_month)
        )

    def q(self) -> Q:
        """The same test on `year` and `month` columns, for SQL."""
        after = Q(year__gt=self.from_year) | Q(year=self.from_year, month__gte=self.from_month)
        before = Q(year__lt=self.to_year) | Q(year=self.to_year, month__lte=self.to_month)
        return after & before

    def baseline(self, year: int) -> Window:
        """C7: an April-to-March view compares April of the baseline year to March of the next;
        any other view, Custom included, the whole calendar baseline year (:451-471)."""
        if self.is_april_to_march:
            return Window.financial_year(year)
        return Window.calendar_year(year)
