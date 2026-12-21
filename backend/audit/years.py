"""Audit financial years (audit.md, "Financial year and hot window"; `src/utils/audit/archive.ts`).

A year runs 1 April to 1 April in Indian time, whatever the server's zone. The last three years
stay in `audit_log`; older ones may be archived, one org and one year at a time.
"""

from datetime import datetime, timedelta, timezone
from typing import Final

IST: Final = timezone(timedelta(hours=5, minutes=30))
HOT_YEARS: Final = 3


def start_of(year: int) -> datetime:
    return datetime(year, 4, 1, tzinfo=IST)


def window(year: int) -> tuple[datetime, datetime]:
    return start_of(year), start_of(year + 1)


def label(year: int) -> str:
    """`FY2023-24`."""
    return f"FY{year}-{(year + 1) % 100:02d}"


def year_of(moment: datetime) -> int:
    local = moment.astimezone(IST)
    return local.year if local.month >= 4 else local.year - 1


def hot_start(now: datetime) -> int:
    """The oldest year that stays in `audit_log`."""
    return year_of(now) - (HOT_YEARS - 1)
