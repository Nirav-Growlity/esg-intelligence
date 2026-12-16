"""The client-ready report's data (`reports.md`, "GHG client-ready options" and "generate";
today's ghg-client-ready-report.ts), shared by the deck, the PDF deck and the Word report.

- Financial years run April to March (`Window.financial_year`); each one's figures come from
  `summary.build` for the chosen sites: scope totals, both grand totals and avoided emissions are
  the engine's.
- Sources, their activity and emission, and Facility Contribution are built from the entries as
  today's `buildClientReadyYearReport` does (ADR 0022 keeps those sums; they live in `sums.py`).
- The financial-year options read counted entries (today's default connection applies the
  maker-checker and site-lock plugins, database.tsx:42), ignore future months and start at 2021.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal, localcontext
from typing import Any, Final
from uuid import UUID
from zoneinfo import ZoneInfo

from django.utils import timezone

from core.messages import message
from ghg.calc.jsnum import js_string, truthy
from ghg.fields import exact_dumps
from ghg.totals.rows import EXACT, counted_entries
from ghg.totals.window import Window, fy_label, fy_start
from orgs.models import Organization, Scope3Method
from reports import columns, summary, sums
from reports.summary import PROTOCOL_SCOPE, ReportEntry, ScopeTotal, Summary
from sites.models import Site

MIN_START_YEAR: Final = 2021
MAX_FINANCIAL_YEARS: Final = 4
SCOPE_ORDER: Final = ("1", "2", "3", PROTOCOL_SCOPE)
AVOIDED: Final = "Q19"
MONTHS: Final = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
# `toLocaleString("en-IN", {dateStyle: "medium"})` writes September as "Sept".
_IN_MONTHS: Final = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sept",
    "Oct",
    "Nov",
    "Dec",
)
KOLKATA: Final = ZoneInfo("Asia/Kolkata")
_ACRONYMS: Final = re.compile(
    r"\b(cng|lpg|png|lng|hvac|sf6|nf3|co2|ch4|n2o|hfc|hcfc|cfc|pfc|hfe)\b", re.I | re.ASCII
)
_PROTOCOL_MONTHLY: Final = re.compile(r"C\d{1,2}", re.ASCII)


class ClientReadyError(Exception):
    """A refusal the user sees, with today's status and message."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True)
class ClientReadySite:
    id: UUID
    name: str
    site_code: str
    type: str
    address: str


@dataclass(frozen=True)
class FinancialYearOption:
    start_year: int
    label: str
    period_label: str
    is_complete: bool


@dataclass(frozen=True)
class SourceValue:
    key: str
    scope: str
    question_code: str
    name: str
    activity_label: str | None
    activity_value: Decimal | None
    emission: Decimal
    # reported, reported_zero, not_reported or partially_reported
    emission_status: str
    is_avoided: bool


@dataclass(frozen=True)
class SiteContribution:
    site_name: str
    emission: Decimal


@dataclass(frozen=True)
class YearReport:
    start_year: int
    label: str
    period_label: str
    is_complete: bool
    total_defra: Decimal
    total_ghg_protocol: Decimal
    avoided_emission: Decimal
    scope_totals: tuple[ScopeTotal, ...]
    sources: tuple[SourceValue, ...]
    site_contributions: tuple[SiteContribution, ...]

    def scope_total(self, scope: str) -> Decimal | None:
        """The scope's total, None when the year has no entry for it ("Not reported")."""
        return next((t.total for t in self.scope_totals if t.scope == scope), None)


@dataclass(frozen=True)
class OrganizationInfo:
    name: str
    website: str
    sector: str
    sub_sector: str
    country: str
    address: str
    scope3_selection: str


@dataclass(frozen=True)
class PresentationData:
    organization: OrganizationInfo
    sites: tuple[ClientReadySite, ...]
    # Oldest first.
    years: tuple[YearReport, ...]
    generated_at_label: str


# Financial years


def current_fy_start(today: date | None = None) -> int:
    today = today or timezone.now().date()
    return fy_start(today.year, today.month)


def _month_label(start_year: int, index: int) -> str:
    month = index + 4 if index <= 8 else index - 8
    year = start_year if index <= 8 else start_year + 1
    return f"{MONTHS[month - 1]} {year}"


def build_financial_year_options(
    periods: Iterable[tuple[int, int]], today: date | None = None
) -> list[FinancialYearOption]:
    """`buildFinancialYearOptions` (:249-304): (year, month) pairs with data, newest year first.
    Future months are dropped, years before 2021 or after the current one too; a year is
    complete with all 12 months, and its period runs from its first to its last month."""
    today = today or timezone.now().date()
    latest = current_fy_start(today)
    months: dict[int, set[int]] = {}
    for year, month in periods:
        if not 1 <= month <= 12:
            continue
        if year > today.year or (year == today.year and month > today.month):
            continue
        start = fy_start(year, month)
        if start < MIN_START_YEAR or start > latest:
            continue
        months.setdefault(start, set()).add(month - 4 if month >= 4 else month + 8)
    return [
        FinancialYearOption(
            start_year=start,
            label=fy_label(start),
            period_label=(
                f"{_month_label(start, min(months[start]))} to "
                f"{_month_label(start, max(months[start]))}"
            ),
            is_complete=len(months[start]) == 12,
        )
        for start in sorted(months, reverse=True)
    ]


def financial_year_options(
    org: Organization, site_ids: Sequence[UUID], today: date | None = None
) -> list[FinancialYearOption]:
    """Years with at least one counted entry with an emission at the sites (:306-339)."""
    if not site_ids:
        return []
    periods = (
        counted_entries(org)
        .filter(emission__isnull=False, site_id__in=list(site_ids))
        .values_list("year", "month")
        .distinct()
    )
    return build_financial_year_options(periods, today)


# Sites


def _joined(*parts: str) -> str:
    return ", ".join(p for p in parts if p)


def resolve_sites(
    org: Organization, reachable: Sequence[UUID], requested: Sequence[UUID] | None
) -> list[ClientReadySite]:
    """`resolveClientReadySites` (:138-210): the caller's live sites, or the requested ones when
    every one of them is reachable."""
    by_id = {s.pk: s for s in Site.objects.filter(org_id=org.pk, pk__in=list(reachable))}
    accessible = [by_id[pk] for pk in reachable if pk in by_id]
    if not accessible:
        raise ClientReadyError(403, "No accessible sites are available for this report.")
    selected = accessible
    if requested is not None:
        wanted = set(requested)
        if any(pk not in by_id for pk in wanted):
            raise ClientReadyError(
                403, "One or more selected sites are not available to this user."
            )
        selected = [s for s in accessible if s.pk in wanted]
    if not selected:
        raise ClientReadyError(400, "Select at least one site for the report.")
    return [
        ClientReadySite(
            id=s.pk,
            name=s.name or f"Site {s.pk}",
            site_code=s.site_code or "",
            type=s.type or "",
            address=_joined(s.address, s.city, s.state, s.country, s.zip_code),
        )
        for s in selected
    ]


# Sources


def title_case(value: Any) -> str:
    """`titleCase` (:384-391)."""
    text = "" if value is None else value if isinstance(value, str) else js_string(value)
    text = re.sub(r"\s+", " ", re.sub(r"[_-]+", " ", text)).strip()
    text = re.sub(r"\b\w", lambda m: m.group().upper(), text, flags=re.ASCII)
    return _ACRONYMS.sub(lambda m: m.group().upper(), text)


@dataclass(frozen=True)
class Activity:
    key: str
    label: str
    value: Decimal


def activity_metric(payload: dict[str, Any]) -> Activity | None:
    """`activityMetric` (:393-423): the first numeric of consumption, travel, no_of_tonne,
    no_of_passenger, no_of_rooms, no_of_nights, with its label title-cased."""
    unit = next((v for v in (payload.get("unitLabel"), payload.get("unit")) if truthy(v)), None)
    candidates = (
        ("consumption", unit if unit is not None else "Activity"),
        ("travel", unit if unit is not None else "Distance"),
        ("no_of_tonne", "Tonnes"),
        ("no_of_passenger", "Passengers"),
        ("no_of_rooms", "Rooms"),
        ("no_of_nights", "Nights"),
    )
    for key, label in candidates:
        value = sums.client_ready_number(payload.get(key))
        if value is not None:
            return Activity(key, title_case(label), value)
    return None


def source_identity(payload: dict[str, Any]) -> tuple[str, str]:
    """`sourceIdentity` (:425-445): (key, label) from type, fuel_type, class, air_type and loop,
    else the source label or source."""
    values = [
        v
        for v in (payload.get(k) for k in ("type", "fuel_type", "class", "air_type", "loop"))
        if truthy(v)
    ]
    source = next(
        (v for v in (payload.get("source_label"), payload.get("source")) if truthy(v)), None
    )
    if not values and source is not None:
        values.append(source)
    label = " - ".join(t for t in (title_case(v) for v in values) if t)
    key = "|".join(v if isinstance(v, str) else js_string(v) for v in values) or "default"
    return key, label


def _status(entry: ReportEntry) -> str:
    emissions = entry.info.get("emissions")
    value = sums.client_ready_number(emissions if emissions is not None else entry.emission)
    if value is None:
        return "not_reported"
    return "reported_zero" if value == 0 else "reported"


def _grouped_status(entries: Sequence[ReportEntry]) -> str:
    statuses = [_status(e) for e in entries]
    if all(s == "not_reported" for s in statuses):
        return "not_reported"
    if "not_reported" in statuses:
        return "partially_reported"
    if all(s == "reported_zero" for s in statuses):
        return "reported_zero"
    return "reported"


def _methodology(payload: dict[str, Any]) -> str:
    value = payload.get("methodology")
    return (value if isinstance(value, str) else js_string(value)) if truthy(value) else "default"


def selected_protocol_entries(entries: Sequence[ReportEntry]) -> list[ReportEntry]:
    """`selectedGhgProtocolEntries` (:487-508): per site-month, the rows of the method whose
    total is lowest above 0; site-months with no positive method give nothing."""
    site_months: dict[tuple[UUID, int, int], dict[str, list[ReportEntry]]] = {}
    for e in entries:
        methods = site_months.setdefault((e.site_id, e.year, e.month), {})
        methods.setdefault(_methodology(e.info), []).append(e)
    picked: list[ReportEntry] = []
    for methods in site_months.values():
        totals = [(rows, sums.client_ready_source_emission(rows)) for rows in methods.values()]
        positive = sorted((t for t in totals if t[1] > 0), key=lambda t: t[1])
        if positive:
            picked.extend(positive[0][0])
    return picked


# Word: the compacted summary


def _key_part(value: Any) -> Any:
    """`JSON.stringify` tells values apart by type; null and undefined print alike."""
    if value is None:
        return None
    if isinstance(value, bool):
        return ("b", value)
    if isinstance(value, int | Decimal):
        return ("n", Decimal(value))
    if isinstance(value, str):
        return ("s", value)
    return ("j", exact_dumps(value))


def _raw_emission(entry: ReportEntry) -> Decimal:
    """`parseFloat(String(entry.emission || "0")) || 0`."""
    return entry.emission if entry.emission else Decimal(0)


def compact(entries: Iterable[ReportEntry]) -> list[ReportEntry]:
    """`createClientReadyReportCompactor` (:447-485), which only the Word report asks for: rows
    of one question, site, year and source merge, adding emissions and activity; GHG Protocol rows
    (C1 to C99) stay per month, because their methods are compared month by month. A merged row
    keeps the first row's place, month and id."""
    groups: dict[tuple[Any, ...], tuple[ReportEntry, dict[str, Any], Decimal]] = {}
    with localcontext(EXACT):
        for e in entries:
            payload = dict(e.info)
            activity = activity_metric(payload)
            status = _status(e)
            raw = _raw_emission(e)
            key = tuple(
                _key_part(v)
                for v in (
                    e.question_code,
                    e.scope,
                    e.site_id and str(e.site_id),
                    e.site_name,
                    e.year,
                    e.month if _PROTOCOL_MONTHLY.fullmatch(e.question_code) else None,
                    payload.get("type"),
                    payload.get("fuel_type"),
                    payload.get("class"),
                    payload.get("air_type"),
                    payload.get("loop"),
                    payload.get("source_label"),
                    payload.get("source"),
                    payload.get("unit"),
                    payload.get("unitLabel"),
                    payload.get("methodology"),
                    activity.key if activity else None,
                    activity.label if activity else None,
                    status,
                    raw > 0,
                )
            )
            seen = groups.get(key)
            if seen is None:
                groups[key] = (e, payload, raw)
                continue
            first, combined, emission = seen
            reported = sums.client_ready_emission(replace(first, info=combined, emission=emission))
            if status != "not_reported":
                combined["emissions"] = reported + sums.client_ready_emission(e)
            else:
                combined["emissions"] = ""
            if activity:
                so_far = sums.client_ready_number(combined.get(activity.key))
                combined[activity.key] = (so_far or Decimal(0)) + activity.value
            groups[key] = (first, combined, emission + raw)
    return [
        replace(first, info=info, emission=emission) for first, info, emission in groups.values()
    ]


# Year report


def question_name(code: str, locale: str = "en") -> str:
    try:
        return message(f"ghg.questions.{code}.name", locale=locale)
    except KeyError:
        return code or "Emission source"


def build_year_report(
    option: FinancialYearOption,
    report: Summary,
    scope3_selection: str,
    *,
    compacted: bool = False,
    locale: str = "en",
) -> YearReport:
    """`buildClientReadyYearReport` (:519-620) from one financial year's summary."""
    codes = [q.code for block in report.scopes for q in block.questions]
    configs = columns.configs_for(codes, option.start_year)
    sources: list[SourceValue] = []
    contributing: list[tuple[str, ReportEntry]] = []
    for block in report.scopes:
        if not summary.keeps(block.scope, scope3_selection):
            continue
        for q in block.questions:
            config = configs.get(q.code)
            rows = compact(q.entries) if compacted else list(q.entries)
            if block.scope == PROTOCOL_SCOPE:
                rows = selected_protocol_entries(rows)
            name = question_name(q.code, locale)
            groups: dict[str, list[tuple[ReportEntry, dict[str, Any]]]] = {}
            for e in rows:
                payload = {
                    **e.info,
                    "unitLabel": columns.unit_label(q.code, e.info, config, e.year),
                }
                identity, _ = source_identity(payload)
                activity = activity_metric(payload)
                key = f"{identity}|{activity.key if activity else 'none'}|"
                key += activity.label if activity else ""
                groups.setdefault(key, []).append((e, payload))
                contributing.append((block.scope, e))
            for key, group in groups.items():
                _, label = source_identity(group[0][1])
                activity = activity_metric(group[0][1])
                value: Decimal | None = None
                if activity:
                    with localcontext(EXACT):
                        value = Decimal(0)
                        for _, payload in group:
                            m = activity_metric(payload)
                            if m and m.key == activity.key and m.label == activity.label:
                                value += m.value
                entries = [e for e, _ in group]
                sources.append(
                    SourceValue(
                        key=f"{block.scope}|{q.code}|{key}",
                        scope=block.scope,
                        question_code=q.code,
                        name=f"{name} - {label}" if label else name,
                        activity_label=activity.label if activity else None,
                        activity_value=value,
                        emission=sums.client_ready_source_emission(entries),
                        emission_status=_grouped_status(entries),
                        is_avoided=q.code == AVOIDED,
                    )
                )
    totals = report.totals
    return YearReport(
        start_year=option.start_year,
        label=option.label,
        period_label=option.period_label,
        is_complete=option.is_complete,
        total_defra=totals.total_defra,
        total_ghg_protocol=totals.total_protocol,
        avoided_emission=totals.avoided,
        scope_totals=tuple(
            t for t in report.scope_totals if summary.keeps(t.scope, scope3_selection)
        ),
        sources=tuple(sources),
        site_contributions=tuple(
            SiteContribution(name, emission)
            for name, emission in sums.client_ready_site_contributions(
                contributing, scope3_selection
            )
        ),
    )


def organization_info(org: Organization, scope3_selection: str) -> OrganizationInfo:
    return OrganizationInfo(
        name=org.company_name or "Organization",
        website=org.website or "",
        sector=org.sector or "",
        sub_sector=org.sub_sector or "",
        country=org.country or "",
        address=_joined(org.address, org.city, org.state, org.country, org.zip_code),
        scope3_selection=scope3_selection,
    )


def build(
    org: Organization,
    sites: Sequence[ClientReadySite],
    financial_years: Iterable[int],
    requested_selection: str | None,
    generated_at_label: str,
    *,
    compacted: bool = False,
    locale: str = "en",
    today: date | None = None,
) -> PresentationData:
    """The report for the sites and years (route.ts:105-212, `buildClientReadyPresentationData`).
    Run in the org's scope."""
    years = sorted(set(financial_years))
    if not years:
        raise ClientReadyError(400, "Select at least one financial year.")
    if len(years) > MAX_FINANCIAL_YEARS:
        raise ClientReadyError(400, "You can select at most 4 financial years.")
    site_ids = [s.id for s in sites]
    options = {o.start_year: o for o in financial_year_options(org, site_ids, today)}
    if any(year not in options for year in years):
        raise ClientReadyError(400, "One or more selected financial years have no reportable data.")
    scope3_selection = summary.selection(org, requested_selection)
    reports = [
        build_year_report(
            options[year],
            summary.build(org, site_ids, Window.financial_year(year), scope3_selection),
            scope3_selection,
            compacted=compacted,
            locale=locale,
        )
        for year in years
    ]
    return PresentationData(
        organization=organization_info(org, scope3_selection),
        sites=tuple(sites),
        years=tuple(reports),
        generated_at_label=generated_at_label,
    )


def generated_at_label(now: datetime | None = None) -> str:
    """`toLocaleString("en-IN", {dateStyle: "medium", timeStyle: "short", timeZone:
    "Asia/Kolkata"}) + " (Asia/Kolkata)"`: "16 Dec 2026, 3:35 pm (Asia/Kolkata)"."""
    at = (now or timezone.now()).astimezone(KOLKATA)
    hour = at.hour % 12 or 12
    half = "am" if at.hour < 12 else "pm"
    return (
        f"{at.day} {_IN_MONTHS[at.month - 1]} {at.year}, {hour}:{at.minute:02d} {half} "
        "(Asia/Kolkata)"
    )


def file_name(org_name: str, financial_years: Sequence[int], extension: str) -> str:
    """`GHG-Client-Ready-<org>-FY-<first>-<yy of last + 1>.<ext>`; the org name keeps letters and
    digits, the rest becomes "-", cut to 130 characters for Word (route.ts:298-311)."""
    first, last = min(financial_years), max(financial_years)
    part = re.sub(r"[^a-z0-9]+", "-", org_name or "Organization", flags=re.I).strip("-")
    part = part or "Organization"
    if extension == "docx":
        part = part[:130]
    return f"GHG-Client-Ready-{part}-FY-{first}-{(last + 1) % 100:02d}.{extension}"


# What every renderer reads the same way


def selection_scope3(data: PresentationData) -> str:
    """The Scope 3 the headline figures use: GHG Protocol only when that is the selection."""
    return (
        PROTOCOL_SCOPE if data.organization.scope3_selection == Scope3Method.GHG_PROTOCOL else "3"
    )


def headline_total(data: PresentationData, year: YearReport) -> Decimal:
    if data.organization.scope3_selection == Scope3Method.GHG_PROTOCOL:
        return year.total_ghg_protocol
    return year.total_defra


def scope_figures(data: PresentationData, year: YearReport) -> tuple[Decimal, Decimal, Decimal]:
    """Scope 1, 2 and 3 as the headline slides show them (0 when not reported)."""
    zero = Decimal(0)
    return (
        year.scope_total("1") or zero,
        year.scope_total("2") or zero,
        year.scope_total(selection_scope3(data)) or zero,
    )


def baseline_change(data: PresentationData) -> Decimal | None:
    """Latest against earliest total, None with one year or an earliest total not above 0."""
    earliest, latest = headline_total(data, data.years[0]), headline_total(data, data.years[-1])
    if len(data.years) < 2 or earliest <= 0:
        return None
    return latest - earliest


def ordered_scopes(data: PresentationData) -> list[str]:
    present = {t.scope for y in data.years for t in y.scope_totals}
    return [s for s in SCOPE_ORDER if s in present]


def _natural(code: str) -> tuple[Any, ...]:
    """`localeCompare(b, undefined, {numeric: true})` on question codes."""
    return tuple(
        (0, int(part), "") if part.isdigit() else (1, 0, part.lower())
        for part in re.findall(r"\d+|\D+", code)
    )


def unique_sources(data: PresentationData, scope: str) -> list[SourceValue]:
    """`uniqueSourcesForScope`: the scope's sources across years, first year's copy kept, Q19
    left out, by question code (numeric aware) then name."""
    seen: dict[str, SourceValue] = {}
    for year in data.years:
        for s in year.sources:
            if s.scope == scope and not s.is_avoided and s.key not in seen:
                seen[s.key] = s
    return sorted(seen.values(), key=lambda s: (_natural(s.question_code), s.name))


def category_of(source: SourceValue) -> str:
    """The text before the first "-" of the source name."""
    return source.name.split("-")[0].strip()


def source_title(source: SourceValue) -> str:
    category = category_of(source)
    return f"{source.question_code} - {category}" if source.question_code else category


def scope3_categories(data: PresentationData) -> list[str]:
    names = unique_sources(data, "3") + unique_sources(data, PROTOCOL_SCOPE)
    return list(dict.fromkeys(c for c in (category_of(s) for s in names) if c))


def annual_scope3_sources(year: YearReport) -> list[SourceValue]:
    """Scope 3 sources above 0, both kinds together (the FIX quirk kept); more than 6 become the
    5 largest plus "Other Scope 3 Sources"."""
    picked = [s for s in year.sources if s.scope.startswith("3") and s.emission > 0]
    if len(picked) <= 6:
        return picked
    ranked = sorted(picked, key=lambda s: s.emission, reverse=True)
    with localcontext(EXACT):
        rest = sum((s.emission for s in ranked[5:]), Decimal(0))
    other = SourceValue(
        key="other_scope3",
        scope="3",
        question_code="OTHER",
        name="Other Scope 3 Sources",
        activity_label=None,
        activity_value=None,
        emission=rest,
        emission_status="reported",
        is_avoided=False,
    )
    return [*ranked[:5], *([other] if rest > 0 else [])]


def top_contributions(
    year: YearReport, other_name: str, *, always_sorted: bool = False
) -> list[SiteContribution]:
    """Facilities above 0; more than 6 become the 5 largest plus `other_name`."""
    picked = [c for c in year.site_contributions if c.emission > 0]
    ranked = sorted(picked, key=lambda c: c.emission, reverse=True)
    if len(picked) <= 6:
        return ranked if always_sorted else picked
    with localcontext(EXACT):
        rest = sum((c.emission for c in ranked[5:]), Decimal(0))
    return [*ranked[:5], *([SiteContribution(other_name, rest)] if rest > 0 else [])]


def site_details(site: ClientReadySite, separator: str = "  |  ") -> str:
    """ "[code] | type | address", empty parts left out."""
    parts = [f"[{site.site_code}]" if site.site_code else "", site.type, site.address]
    return separator.join(p for p in parts if p)
