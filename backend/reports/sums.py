"""Sums today's report renderers make from entries themselves, kept on purpose (ADR 0022).

Every other report figure comes from `ghg.totals` (`summary.build`, `summary.question_total`).
Each function names the line it reproduces; sums run in `Decimal` (ADR 0016: everything after
the row is `Decimal`), so only float noise below the shown 5 places can differ from today.
"""

import re
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation, localcontext
from typing import Any, Final

from ghg.totals.rows import EXACT
from reports.summary import ReportEntry, Summary, is_protocol_code, question_total

# ECMAScript whitespace, which `Number()` and `parseFloat()` skip.
_JS_SPACE: Final = (
    "\t\n\v\f\r \xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
    "\u2028\u2029\u202f\u205f\u3000\ufeff"
)
_DECIMAL: Final = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _finite(text: str) -> Decimal | None:
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def js_number(value: Any) -> Decimal | None:
    """`Number(value)`, None where JavaScript gives NaN (infinities count as NaN here)."""
    if value is None:
        return Decimal(0)
    if isinstance(value, bool):
        return Decimal(int(value))
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, int | float):
        return _finite(str(value))
    if isinstance(value, str):
        text = value.strip(_JS_SPACE)
        if not text:
            return Decimal(0)
        if re.fullmatch(r"0[xX][0-9a-fA-F]+|0[bB][01]+|0[oO][0-7]+", text):
            return Decimal(int(text, 0))
        return _finite(text) if _DECIMAL.fullmatch(text) else None
    return None


def js_parse_float(value: Any) -> Decimal | None:
    """`parseFloat(value)`: the longest leading decimal literal, None for NaN."""
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, int | float) and not isinstance(value, bool):
        return _finite(str(value))
    if not isinstance(value, str):
        return None
    # "1e" or "12abc" parse as far as the number goes.
    match = _DECIMAL.match(value.lstrip(_JS_SPACE))
    return _finite(match.group()) if match else None


def _sum(values: Iterable[Decimal]) -> Decimal:
    with localcontext(EXACT):
        return sum(values, Decimal(0))


def _or_value(entry: ReportEntry) -> Any:
    emissions = entry.info.get("emissions")
    truthy = emissions not in (None, "", False) and not (
        isinstance(emissions, Decimal | int | float) and not emissions
    )
    return emissions if truthy else entry.emission


def pdf_entry_sum(entries: Iterable[ReportEntry]) -> Decimal:
    """`Number(entry.formPayload?.emissions || entry.emission) || 0`, added up: the GHG PDF's
    question total for DEFRA questions (generate-pdfkit-report.ts:503-505) and each GHG Protocol
    methodology's "Total" (:519). `||` lets a stored 0 or "" fall through to the column."""
    return _sum(js_number(_or_value(e)) or Decimal(0) for e in entries)


def pdf_question_total(summary: Summary, code: str, entries: Iterable[ReportEntry]) -> Decimal:
    """The GHG PDF's "Total GHG Emissions" per question: a GHG Protocol category's month-wise
    lowest methodology (`calculateCategoryMinimumEmission`, generate-pdfkit-report.ts:496-502,
    the engine's `question_total`), any other question the entry sum above."""
    if is_protocol_code(code):
        return question_total(summary, code)
    return pdf_entry_sum(entries)


def excel_question_total(entries: Iterable[ReportEntry]) -> Decimal:
    """`parseFloat(entry.formPayload.emissions ?? entry.emission ?? "0")`, unparsable rows
    skipped: the Excel "Total Emissions" (export-excel/route.tsx:771-785) and, for a GHG Protocol
    category, "Total Category Emissions", the plain sum over every methodology (:923-937)."""
    picked = (
        js_parse_float(e.info["emissions"] if e.info.get("emissions") is not None else e.emission)
        for e in entries
    )
    return _sum(v for v in picked if v is not None)


# The client-ready report (deck, PDF deck and Word): ghg-client-ready-report.ts.


def client_ready_number(value: Any) -> Decimal | None:
    """`numberValue`: None for null, undefined and "", else `Number(value)` when finite
    (ghg-client-ready-report.ts:354-358)."""
    if value is None or (isinstance(value, str) and value == ""):
        return None
    return js_number(value)


def client_ready_emission(entry: ReportEntry) -> Decimal:
    """`entryEmission`: `numberValue(payload.emissions ?? entry.emission) ?? 0` (:360-363). `??`
    only skips null, so a stored "" counts as no number, not as the column."""
    emissions = entry.info.get("emissions")
    value = client_ready_number(emissions if emissions is not None else entry.emission)
    return value if value is not None else Decimal(0)


def client_ready_source_emission(entries: Iterable[ReportEntry]) -> Decimal:
    """A source's emission: its rows' `entryEmission` added up (:588). Sources rank the deck's
    Scope 3 slides and fill every source card."""
    return _sum(client_ready_emission(e) for e in entries)


def client_ready_site_contributions(
    rows: Iterable[tuple[str, ReportEntry]], scope3_selection: str
) -> list[tuple[str, Decimal]]:
    """Facility Contribution (:554-562, :616-618): `entryEmission` summed by site NAME, so two
    sites with one name are one bar. Q19 never counts; GHG Protocol rows (already cut to the
    lowest method per site-month) count unless the selection is both. Rows without a site name
    are skipped. Largest first; equal sums keep the order their sites first appeared in.

    `rows` are (the entry's report scope, the entry)."""
    sums: dict[str, Decimal] = {}
    with localcontext(EXACT):
        for scope, entry in rows:
            if entry.question_code == "Q19" or not entry.site_name:
                continue
            if scope3_selection == "both" and scope == "3 (GHG Protocol)":
                continue
            sums[entry.site_name] = sums.get(entry.site_name, Decimal(0)) + client_ready_emission(
                entry
            )
    return sorted(sums.items(), key=lambda item: item[1], reverse=True)
