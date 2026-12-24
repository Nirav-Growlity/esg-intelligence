"""A result as the model reads it: short lines of text with figures already written the person's
way, so the model copies them instead of rounding or adding."""

from collections.abc import Iterable
from decimal import Decimal
from typing import Final

from assistant.figures import Figures
from assistant.parts import (
    EmissionsResult,
    EmissionsRow,
    EntriesResult,
    GapsResult,
    Result,
    SiteRef,
)
from core.messages import message

MAX_CHARS: Final = 9_000
MEASURES: Final[dict[str, str]] = {
    "scope1": "Scope 1",
    "scope2": "Scope 2",
    "scope3Defra": "Scope 3 (DEFRA)",
    "scope3Protocol": "Scope 3 (GHG Protocol)",
    "totalDefra": "Total with DEFRA Scope 3",
    "totalProtocol": "Total with GHG Protocol Scope 3",
    "avoided": "Avoided emissions (in no total)",
    "emission": "Emission",
}


def question_name(code: str) -> str:
    return f"{code} {message(f'ghg.questions.{code}.name')}"


def describe(result: Result, ref: str, figures: Figures) -> str:
    lines = [f"Result {ref}"]
    match result:
        case EmissionsResult():
            lines += _emissions(result, figures)
        case EntriesResult():
            lines += _entries(result, figures)
        case GapsResult():
            lines += _gaps(result)
    return _capped(lines)


def _capped(lines: list[str]) -> str:
    out: list[str] = []
    room = MAX_CHARS
    for n, line in enumerate(lines):
        room -= len(line) + 1
        if room < 0:
            out.append(f"({len(lines) - n} more lines left out; the table shows every row)")
            break
        out.append(line)
    return "\n".join(out)


def _where(sites: list[SiteRef], count: int) -> str:
    if sites:
        return "sites: " + ", ".join(site.name for site in sites)
    return f"every site the person can open ({count})"


def _emissions(result: EmissionsResult, figures: Figures) -> Iterable[str]:
    yield (
        f"Emissions in tCO2e, {result.start} to {result.end}, "
        f"{_where(result.sites, result.site_count)}"
    )
    if result.approved_only:
        yield "Approved entries only; entries waiting for approval are not counted."
    if result.compare_start:
        yield f"Each figure is followed by {result.compare_start} to {result.compare_end}."
    if not any(result.total.values.values()) and not any((result.total.previous or {}).values()):
        yield "There is no emission data in this period."
        return
    yield "Total: " + _values(result.total, figures)
    if {"totalDefra", "totalProtocol"} <= result.total.values.keys():
        yield "The two Scope 3 figures are two methods for the same activities. Never add them."
    for row in result.rows:
        name = question_name(row.key) if result.group_by == "category" else row.label or row.key
        yield f"{name}: {_values(row, figures)}"


def _values(row: EmissionsRow, figures: Figures) -> str:
    return "; ".join(_value(name, row, figures) for name in row.values)


def _value(name: str, row: EmissionsRow, figures: Figures) -> str:
    text = figures.amount(row.values[name])
    if name != "emission":
        text = f"{MEASURES[name]}: {text}"
    if row.previous is None or row.change is None or row.percent is None:
        return text
    change, percent = row.change[name], row.percent[name]
    rate = "" if percent is None else f", {_signed(percent, figures.percent(percent))}"
    return (
        f"{text} (before {figures.amount(row.previous[name])}, "
        f"change {_signed(change, figures.amount(change))}{rate})"
    )


def _signed(value: Decimal, text: str) -> str:
    return f"+{text}" if value > 0 else text


def _entries(result: EntriesResult, figures: Figures) -> Iterable[str]:
    yield (
        f"{result.count} entries match, {result.start} to {result.end}, "
        f"{_where(result.sites, result.site_count)}; the {result.order} {len(result.rows)} are:"
    )
    for row in result.rows:
        emission = "none" if row.emission is None else f"{figures.amount(row.emission)} tCO2e"
        bits = [f"{row.month} {row.site.name}, {question_name(row.question_code)}: {emission}"]
        bits += [f"{a.label}: {a.value}" for a in row.answers]
        if row.factor is not None:
            bits.append(f"factor {row.factor.normalize():f} {row.factor_unit} {row.factor_source}")
        if row.approval_status:
            bits.append(f"approval: {row.approval_status}")
        yield "; ".join(bits)


def _gaps(result: GapsResult) -> Iterable[str]:
    yield (
        f"Months without an entry, {result.start} to {result.end}, "
        f"{_where(result.sites, result.site_count)}. Only questions a site had entries for in "
        "this period or the year before are checked."
    )
    yield f"Complete: {result.complete} site and question pairs. Not complete: " + str(
        len(result.rows) + result.more
    )
    for row in result.rows:
        yield (
            f"{row.site.name}, {question_name(row.question_code)}: "
            f"{len(row.missing)} missing ({', '.join(row.missing)})"
        )
