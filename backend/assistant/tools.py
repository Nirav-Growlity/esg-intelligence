"""What the assistant can look up (ADR 0038, decisions 3 to 5). Never SQL: each tool is a typed
question to the code behind a screen, with that screen's feature and the person's own sites.

A tool's full result goes to the panel; the model reads a short, capped wording of it
(assistant.wording). Text people typed into entries (remarks, comments, free text answers) is left
out, so an entry can't talk to the model.
"""

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from typing import Any, Final, Literal, cast
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db.models import F, Q
from django.utils import timezone
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from assistant.access import Caller
from assistant.parts import (
    Answered,
    EmissionsResult,
    EmissionsRow,
    EntriesResult,
    EntryLine,
    GapRow,
    GapsResult,
    Result,
    SiteRef,
)
from factors.models import DatedFactor, Factor
from ghg.brief import answered
from ghg.config import ConfigNotFound, entry_config
from ghg.legacy_config import MissingFormData
from ghg.models import Entry
from ghg.questions import CATEGORIES, QUESTIONS, feature_for_code, is_protocol_code
from ghg.totals import engine
from ghg.totals.rows import EXACT, DetailRow, detail_rows
from ghg.totals.window import Window, fy_label, month_index
from orgs.features import effective_state, org_states
from orgs.models import MeasurementYear, Organization, Scope3Method
from sites.access import reachable_sites

# The dashboard's own gate (dashboard.api); one site's figures are also on its summary page.
DASHBOARD: Final = ("ghg", "dashboards.ghg")
SITE_SUMMARY: Final = ("ghg",)
MAX_MONTHS: Final = 120
MAX_GAP_MONTHS: Final = 24
MAX_ENTRIES: Final = 25
MAX_GAPS: Final = 200
# Answers of these kinds come from the form's own lists or are numbers; the rest is typed text.
SHOWN_FIELDS: Final = frozenset({"select", "number"})
_NUMBER: Final = re.compile(r"[-+]?[\d.,]{1,30}([eE][-+]?\d{1,3})?")

YEAR_MONTH: Final = r"^20\d\d-(0[1-9]|1[0-2])$"


class ToolRefused(Exception):
    """A request the model can put right, or tell the person about."""


@dataclass(frozen=True)
class Desk:
    """What a tool runs with: the person as checked for this step, and the sites by the numbers
    the model was given at the start of the answer."""

    caller: Caller
    places: list[SiteRef]


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: str = Field(pattern=YEAR_MONTH, description="First month, as YYYY-MM.")
    end: str = Field(pattern=YEAR_MONTH, description="Last month, included, as YYYY-MM.")
    sites: list[int] = Field(
        default_factory=list,
        max_length=200,
        description="Site numbers from the site list. Leave out for every site.",
    )


class EmissionsArgs(_Args):
    group_by: Literal["none", "site", "month", "year", "category"] = Field(
        default="none",
        description="One row per site, month, reporting year or emission category.",
    )
    compare_start: str | None = Field(
        default=None, pattern=YEAR_MONTH, description="First month of a period to compare with."
    )
    compare_end: str | None = Field(default=None, pattern=YEAR_MONTH)


class EntriesArgs(_Args):
    questions: list[str] = Field(
        default_factory=list,
        max_length=34,
        description="Question codes such as Q4 or C6. Leave out for all.",
    )
    order: Literal["newest", "largest"] = "newest"


class GapsArgs(_Args):
    pass


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: type[_Args]
    run: Callable[[Desk, Any], Result]

    def spec(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": _schema(self.args),
        }


def _schema(args: type[BaseModel]) -> dict[str, Any]:
    """The arguments' schema without the titles Pydantic adds, which only cost tokens."""

    def bare(node: Any) -> Any:
        if isinstance(node, list):
            return [bare(item) for item in node]
        if not isinstance(node, dict):
            return node
        kept = {key: value for key, value in node.items() if key != "title"}
        # An argument may itself be called "title".
        properties = {name: bare(value) for name, value in kept.pop("properties", {}).items()}
        out = {key: bare(value) for key, value in kept.items()}
        return {**out, "properties": properties} if properties else out

    return cast(dict[str, Any], bare(args.model_json_schema()))


# Shared checks


def _month(text: str) -> tuple[int, int]:
    return int(text[:4]), int(text[5:])


def _window(start: str, end: str, most: int) -> Window:
    window = Window(*_month(start), *_month(end))
    months = month_index(*_month(end)) - month_index(*_month(start)) + 1
    if months < 1:
        raise ToolRefused("The period ends before it starts.")
    if months > most:
        raise ToolRefused(f"Ask for at most {most} months at a time.")
    return window


def _months(window: Window) -> list[tuple[int, int]]:
    first = month_index(window.from_year, window.from_month)
    last = month_index(window.to_year, window.to_month)
    return [(at // 12, at % 12 + 1) for at in range(first, last + 1)]


def _text(year: int, month: int) -> str:
    return f"{year}-{month:02d}"


def _sites(desk: Desk, numbers: list[int]) -> list[SiteRef]:
    """The sites asked for, or all, as the person reaches them now."""
    if any(not 1 <= n <= len(desk.places) for n in numbers):
        raise ToolRefused("There is no site with that number in the site list.")
    wanted = [desk.places[n - 1] for n in dict.fromkeys(numbers)] or desk.places
    now = set(
        reachable_sites(desk.caller.user)
        .filter(pk__in=[site.id for site in wanted])
        .values_list("pk", flat=True)
    )
    found = [site for site in wanted if site.id in now]
    if numbers and len(found) < len(wanted):
        raise ToolRefused("The person can no longer open one of these sites.")
    return found


def _require(states: Mapping[str, str], features: Iterable[str]) -> None:
    if not all(effective_state(states, key) == "enabled" for key in features):
        raise PermissionDenied("Feature unavailable")


def codes_on(org: Organization) -> list[str]:
    """The questions the organization can open, in the menu's order."""
    states = org_states(org)
    return [
        code
        for code in (*QUESTIONS, *sorted(CATEGORIES, key=lambda c: CATEGORIES[c].number))
        if (feature := feature_for_code(code)) and effective_state(states, feature) == "enabled"
    ]


# Emissions


def _emissions(desk: Desk, args: EmissionsArgs) -> EmissionsResult:
    org = desk.caller.org
    if (args.compare_start is None) != (args.compare_end is None):
        raise ToolRefused("A comparison needs both its first and its last month.")
    window = _window(args.start, args.end, MAX_MONTHS)
    before = (
        _window(args.compare_start, args.compare_end, MAX_MONTHS)
        if args.compare_start and args.compare_end
        else None
    )
    if before and args.group_by in ("month", "year"):
        raise ToolRefused("Compare totals, sites or categories; months and years are rows already.")
    sites = _sites(desk, args.sites)
    _require(org_states(org), SITE_SUMMARY if len(args.sites) == 1 else DASHBOARD)
    ids = [site.id for site in sites]
    now = detail_rows(org, ids, window)
    then = detail_rows(org, ids, before) if before else None
    method = org.scope_3_selection or Scope3Method.BOTH
    total = _row("", "", _scopes(now, method), None if then is None else _scopes(then, method))
    rows, measures = _grouped(args.group_by, org, sites, window, now, then, method)
    return EmissionsResult(
        group_by=args.group_by,
        start=args.start,
        end=args.end,
        compare_start=args.compare_start,
        compare_end=args.compare_end,
        sites=sites if args.sites else [],
        site_count=len(sites),
        approved_only=org.maker_checker_enabled,
        measures=measures or [key for key in total.values],
        rows=rows,
        total=total,
        at=timezone.now(),
    )


def _scopes(rows: Iterable[DetailRow], method: str) -> dict[str, Decimal]:
    """The scope totals under the organization's Scope 3 methods, each method with its own total."""
    t = engine.totals(rows)
    out = {"scope1": t.scope1, "scope2": t.scope2}
    if method != Scope3Method.GHG_PROTOCOL:
        out["scope3Defra"] = t.scope3_defra
    if method != Scope3Method.DEFRA:
        out["scope3Protocol"] = t.scope3_protocol
    if method != Scope3Method.GHG_PROTOCOL:
        out["totalDefra"] = t.total_defra
    if method != Scope3Method.DEFRA:
        out["totalProtocol"] = t.total_protocol
    if t.avoided:
        out["avoided"] = t.avoided
    return out


def _row(
    key: str,
    label: str,
    values: dict[str, Decimal],
    previous: dict[str, Decimal] | None = None,
) -> EmissionsRow:
    if previous is None:
        return EmissionsRow(key=key, label=label, values=values)
    names = dict.fromkeys([*values, *previous])
    now = {name: values.get(name, Decimal(0)) for name in names}
    then = {name: previous.get(name, Decimal(0)) for name in names}
    with localcontext(EXACT):
        change = {name: now[name] - then[name] for name in names}
    return EmissionsRow(
        key=key,
        label=label,
        values=now,
        previous=then,
        change=change,
        percent={name: _percent(change[name], then[name]) for name in names},
    )


def _percent(change: Decimal, then: Decimal) -> Decimal | None:
    return None if then <= 0 else (change / then * 100).quantize(Decimal("0.01"))


def _grouped(
    group_by: str,
    org: Organization,
    sites: list[SiteRef],
    window: Window,
    now: list[DetailRow],
    then: list[DetailRow] | None,
    method: str,
) -> tuple[list[EmissionsRow], list[str]]:
    if group_by == "category":
        new, old = _by_code(now, method), None if then is None else _by_code(then, method)
        rows = [
            _row(
                code,
                "",
                {"emission": new.get(code, Decimal(0))},
                None if old is None else {"emission": old.get(code, Decimal(0))},
            )
            for code in dict.fromkeys([*new, *(old or {})])
        ]
        return sorted(rows, key=lambda r: -r.values["emission"]), ["emission"]
    if group_by == "site":
        rows = [
            _row(
                str(site.id),
                site.name,
                _scopes([r for r in now if r.site_id == site.id], method),
                None
                if then is None
                else _scopes([r for r in then if r.site_id == site.id], method),
            )
            for site in sites
        ]
        headline = "totalProtocol" if method == Scope3Method.GHG_PROTOCOL else "totalDefra"
        rows.sort(key=lambda r: -r.values[headline])
        return rows, _columns(rows)
    if group_by == "month":
        by_month: dict[tuple[int, int], list[DetailRow]] = {m: [] for m in _months(window)}
        for row in now:
            by_month[row.year, row.month].append(row)
        rows = [_row(_text(*m), "", _scopes(found, method)) for m, found in by_month.items()]
        return rows, _columns(rows)
    if group_by == "year":
        financial = org.measurement_year == MeasurementYear.FINANCIAL
        by_year: dict[int, list[DetailRow]] = {}
        for year, month in _months(window):
            by_year.setdefault(_reporting_year(year, month, financial), [])
        for row in now:
            by_year[_reporting_year(row.year, row.month, financial)].append(row)
        rows = [
            _row(str(y), fy_label(y) if financial else str(y), _scopes(found, method))
            for y, found in by_year.items()
        ]
        return rows, _columns(rows)
    return [], []


def _reporting_year(year: int, month: int, financial: bool) -> int:
    return year - 1 if financial and month < 4 else year


def _columns(rows: list[EmissionsRow]) -> list[str]:
    """Every row's measures; avoided emissions only stand in the rows that have some."""
    names = dict.fromkeys(name for row in rows for name in row.values)
    return sorted(names, key=lambda name: name == "avoided")


def _by_code(rows: list[DetailRow], method: str) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    scopes = {"1", "2"} | (set() if method == Scope3Method.GHG_PROTOCOL else {"3"})
    with localcontext(EXACT):
        for row in rows:
            code = row.question_code
            if row.is_defra and code != engine.AVOIDED and row.scope in scopes:
                out[code] = out.get(code, Decimal(0)) + row.emission
    if method != Scope3Method.DEFRA:
        categories = engine.totals(rows).protocol_categories
        out.update({code: category.emission for code, category in categories.items()})
    return out


# Entries


def _entries(desk: Desk, args: EntriesArgs) -> EntriesResult:
    org = desk.caller.org
    window = _window(args.start, args.end, MAX_MONTHS)
    sites = _sites(desk, args.sites)
    names = {site.id: site for site in sites}
    on = codes_on(org)
    codes = [code.strip().upper() for code in args.questions]
    if unknown := [code for code in codes if code not in on]:
        raise ToolRefused(f"The organization has no question {', '.join(unknown)}.")
    found = (
        Entry.objects.live()
        .filter(org_id=org.pk, site_id__in=list(names), question_code__in=codes or on)
        .filter(window.q())
        .exclude(Q(emission__isnull=True) & Q(info__status="skipped"))
    )
    order = (
        [F("emission").desc(nulls_last=True), "-pk"]
        if args.order == "largest"
        else ["-year", "-month", "-created_at", "-pk"]
    )
    listed = list(found.order_by(*order)[:MAX_ENTRIES])
    forms, sources = _Forms(), _sources(listed)
    return EntriesResult(
        start=args.start,
        end=args.end,
        sites=sites if args.sites else [],
        site_count=len(sites),
        question_codes=codes,
        order=args.order,
        count=found.count(),
        rows=[_line(entry, names[entry.site_id], org, forms, sources) for entry in listed],
        at=timezone.now(),
    )


@dataclass
class _Forms:
    """The forms the listed entries were filled with, each joined once."""

    known: dict[tuple[str, int], dict[str, Any] | None] = field(default_factory=dict)

    def get(self, code: str, year: int) -> dict[str, Any] | None:
        if (code, year) not in self.known:
            method = "ghgp" if is_protocol_code(code) else "defra"
            try:
                self.known[code, year] = entry_config(code, year, None, False, method=method)[0]
            except ConfigNotFound, MissingFormData:
                self.known[code, year] = None
        return self.known[code, year]


def _sources(entries: list[Entry]) -> set[str]:
    """The entries' factor sources that are ours. An entry sent with its own factor names any
    source it likes (ghg.calc.handlers), which would be typed text in the model's hands."""
    names = {entry.factor_source_name for entry in entries if entry.factor_source_name}
    return {
        *Factor.objects.filter(name__in=names).values_list("name", flat=True).distinct(),
        *DatedFactor.objects.filter(source_name__in=names).values_list("source_name", flat=True),
    }


def _line(
    entry: Entry, site: SiteRef, org: Organization, forms: _Forms, sources: set[str]
) -> EntryLine:
    info = entry.info if isinstance(entry.info, dict) else {}
    form = forms.get(entry.question_code, entry.year)
    kinds = {f["id"]: f.get("type") for f in (form or {}).get("fields") or []}
    answers = answered(form, info, year=entry.year, listed_only=True) if form else []
    source = entry.factor_source_name or ""
    category = CATEGORIES.get(entry.question_code)
    methodology = info.get("methodology")
    return EntryLine(
        id=entry.pk,
        site=site,
        question_code=entry.question_code,
        # Ours only: a row can hold any text there.
        methodology=methodology if category and methodology in category.methodologies else "",
        month=_text(entry.year, entry.month),
        emission=entry.emission,
        approval_status=entry.approval_status if org.maker_checker_enabled else None,
        answers=[
            Answered(label=a["label"], value=a["value"])
            for a in answers
            if kinds.get(a["id"]) in SHOWN_FIELDS
            and (kinds[a["id"]] != "number" or _NUMBER.fullmatch(a["value"]))
        ],
        factor=entry.factor_value,
        factor_unit=entry.factor_unit or "",
        factor_source=source if source in sources else "",
        has_file=bool(entry.file_key),
    )


# Gaps


def _gaps(desk: Desk, args: GapsArgs) -> GapsResult:
    """Months without an entry, for the questions a site uses: those with one (or a skip) in the
    period or the year before it. A question nobody ever filled in there is not a gap."""
    org = desk.caller.org
    today = timezone.localdate()
    window = _window(args.start, args.end, MAX_GAP_MONTHS)
    months = [m for m in _months(window) if m <= (today.year, today.month)]
    if not months:
        raise ToolRefused("That period has not started yet.")
    sites = _sites(desk, args.sites)
    names = {site.id: site for site in sites}
    since = Window(window.from_year - 1, window.from_month, *months[-1])
    codes = codes_on(org)
    seen: dict[tuple[UUID, str], set[tuple[int, int]]] = {}
    for site_id, code, year, month in (
        Entry.objects.live()
        .filter(org_id=org.pk, site_id__in=list(names), question_code__in=codes)
        .filter(since.q())
        .values_list("site_id", "question_code", "year", "month")
        .distinct()
    ):
        seen.setdefault((site_id, code), set()).add((year, month))
    rows = [
        GapRow(
            site=names[site_id],
            question_code=code,
            missing=missing,
            filled=len(months) - len(missing),
        )
        for (site_id, code), have in seen.items()
        if (missing := [_text(*m) for m in months if m not in have])
    ]
    position = {code: n for n, code in enumerate(codes)}
    rows.sort(key=lambda r: (r.site.name.lower(), str(r.site.id), position[r.question_code]))
    return GapsResult(
        start=args.start,
        end=_text(*months[-1]),
        sites=sites if args.sites else [],
        site_count=len(sites),
        rows=rows[:MAX_GAPS],
        more=max(0, len(rows) - MAX_GAPS),
        complete=len(seen) - len(rows),
        at=timezone.now(),
    )


TOOLS: Final[dict[str, Tool]] = {
    tool.name: tool
    for tool in (
        Tool(
            "get_emissions",
            "Emission totals in tCO2e by scope for a period, optionally one row per site, month, "
            "year or category, and optionally compared with another period (differences and "
            "percentages are worked out for you).",
            EmissionsArgs,
            _emissions,
        ),
        Tool(
            "list_entries",
            "Single entries with their answers, emission factor and approval status, newest or "
            f"largest first. Returns at most {MAX_ENTRIES} and says how many match.",
            EntriesArgs,
            _entries,
        ),
        Tool(
            "find_gaps",
            "Months in which a site has no entry for a question it normally fills in. Use it for "
            "what is missing or how complete the data is.",
            GapsArgs,
            _gaps,
        ),
    )
}


def specs() -> list[dict[str, Any]]:
    return [tool.spec() for tool in TOOLS.values()]


def run(desk: Desk, name: str, raw: Any) -> Result:
    """Runs one call. Raises ToolRefused with words for the model."""
    tool = TOOLS.get(name)
    if tool is None:
        raise ToolRefused(f"There is no tool named {name}.")
    try:
        args = tool.args.model_validate(raw)
    except ValidationError as err:
        first = err.errors()[0]
        where = ".".join(str(part) for part in first["loc"])
        raise ToolRefused(f"{where}: {first['msg']}") from err
    try:
        return tool.run(desk, args)
    except PermissionDenied as err:
        raise ToolRefused("The organization's plan does not include this.") from err
