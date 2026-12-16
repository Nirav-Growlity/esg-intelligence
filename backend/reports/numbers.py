"""Shown numbers in reports (`reports.md`, "Calculations", number formats).

Today's `formatReportNumber` (number-format.ts:1-80) rounds with `toFixed` and adds "," every
three digits. Display rounding runs in `Decimal`, half away from zero (ADR 0016: everything after
the row is `Decimal`).
"""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Final

from ghg.totals.rows import EXACT

REPORT_DECIMALS: Final = 5
DASH: Final = "-"


def parse(value: object) -> Decimal | None:
    """`parseReportNumber`: numbers as they are; text without commas and spaces; anything else,
    blank and "-" are None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, int | float):
        try:
            number = Decimal(str(value)) if isinstance(value, float) else Decimal(value)
        except InvalidOperation:
            return None
        return number if number.is_finite() else None
    if isinstance(value, str):
        text = "".join(value.strip().replace(",", "").split())
        if text in ("", "-"):
            return None
        try:
            number = Decimal(text)
        except InvalidOperation:
            return None
        return number if number.is_finite() else None
    return None


def rounded(value: Decimal, decimals: int) -> Decimal:
    """`toFixed(decimals)` on the exact value; negative zero becomes 0."""
    with localcontext(EXACT):
        out = value.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    return out.copy_abs() if out.is_zero() else out


def format_report_number(
    value: object, *, max_decimals: int = REPORT_DECIMALS, min_decimals: int = REPORT_DECIMALS
) -> str:
    """`formatReportNumber`: "-" for no number, else `max_decimals` places with trailing zeros cut
    back to `min_decimals`, and a "," every three digits of the whole part."""
    number = parse(value)
    if number is None:
        return DASH
    text = f"{rounded(number, max_decimals):f}"
    if "." in text and max_decimals > min_decimals:
        whole, decimals = text.split(".")
        decimals = decimals.rstrip("0")
        decimals = decimals + "0" * (min_decimals - len(decimals))
        text = f"{whole}.{decimals}" if decimals else whole
    if min_decimals > 0 and "." not in text:
        text = f"{text}.{'0' * min_decimals}"
    whole, _, decimals = text.partition(".")
    sign = "-" if whole.startswith("-") else ""
    digits = whole.lstrip("-")
    grouped = f"{int(digits):,}" if digits else digits
    return f"{sign}{grouped}.{decimals}" if decimals else f"{sign}{grouped}"


def two_places(value: object) -> str:
    """The deck, the client-ready PDF and the Word report: always 2 places."""
    return format_report_number(value, max_decimals=2, min_decimals=2)


def share(part: Decimal, total: Decimal) -> str:
    """`(part / total * 100).toFixed(1)`, "0.0" when the total is not above 0."""
    if total <= 0:
        return "0.0"
    with localcontext(EXACT) as ctx:
        ctx.prec = 60
        ratio = part / total * 100
    return f"{rounded(ratio, 1):f}"


def change(earliest: Decimal, latest: Decimal) -> str:
    """`((latest - earliest) / earliest * 100).toFixed(1)`; callers show it only when the earliest
    total is above 0."""
    with localcontext(EXACT) as ctx:
        ctx.prec = 60
        ratio = (latest - earliest) / earliest * 100
    return f"{rounded(ratio, 1):f}"
