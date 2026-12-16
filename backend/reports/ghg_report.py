"""The GHG report's request and header, shared by the PDF, the Excel file and the page preview
(`reports.md`, "GHG report PDF" rules 1 to 5 and "GHG report Excel"; generate/route.tsx:42-370,
export-excel/route.tsx:93-420).

- Measurement year: the request's `myear` (cy or fy) wins, else the organization's setting,
  else calendar. No dates means the current measurement period.
- `start` and `end` are `yyyy-MM-dd` (a time after "T" is dropped), read as JavaScript's
  `new Date(y, m - 1, d)` does; swapped when the start is later. The forms are the start year's.
- `siteId` is a comma list cut to the sites the caller reaches; none means every reachable site.
  The label is "All Sites", the client's name for several sites, or the one site's name and
  address; an id the caller can't see falls back to the client's name.
- The organization's Scope 3 choice drops the other method's block and total.
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Final
from uuid import UUID

from django.utils import timezone

from core.messages import message
from geo.catalog import catalog, country_name
from ghg import entry_rules as rules
from ghg.totals.window import Window
from orgs.models import MeasurementYear, Organization
from reports import access, summary
from reports.columns import Config, configs_for
from reports.summary import PROTOCOL_SCOPE, Summary
from reports.sums import js_number
from sites.access import reachable_sites
from sites.models import Site

EN_DASH: Final = "\u2013"
ALL_SITES: Final = "All Sites"
SELECTED_SITES: Final = "Select Sites"
STANDARDS: Final = f"Standards {EN_DASH} GHG Protocol & ISO 14064"
# Today's English messages (src/messages/en): `reports.hub.cards.ghgReport` and the PDF's labels
# (generate/route.tsx:212-240). A missing key prints the key itself (i18n/request.ts:87).
TITLE: Final = "GHG Inventory Report"
METHODOLOGY: Final = "methodology"  # common.methodology has no English message
TOTAL: Final = "Total:"  # common.total, printed "Total:: <n>"
# PDF column headers renamed by `ghg.excelHeaders` (generate/route.tsx:100-178).
PDF_HEADERS: Final = {
    "GHG Emissions (TCO2Eq)": "GHG Emissions (tCO2e)",
    "Avoided Emissions (TCO2Eq)": "Avoided Emissions (tCO2e)",
    "Type of Fuel": "Fuel Type",
    "Type of Fuels": "Fuel Type",
    "Type of Vehicle": "Vehicle Type",
    "Name of Country": "Country",
    "Number of Passenger": "Number of Passengers",
    "Number of occupied Rooms": "Number of Occupied Rooms",
    "Travelled Distance": "Distance Travelled",
    "Kilo meters Travelled": "Kilometers Travelled",
    "Type of Goods": "Goods Type",
    "Type of Refrigerant": "Refrigerant Type",
}
# Excel headers found in the esg, reports or common messages with another English text
# (`translateHeader`, export-excel/route.tsx:191-210); of every GHG form header, only this one.
EXCEL_HEADERS: Final = {"consumption": "Consumption"}
UNIT: Final = "TCO2Eq"
MONTHS_SHORT: Final = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


@dataclass(frozen=True)
class ReportRequest:
    locale: str = "en"
    site_id: str | None = None
    myear: str | None = None
    start: str | None = None
    end: str | None = None
    exported_at_label: str | None = None
    site_name: str | None = None


@dataclass(frozen=True)
class Detail:
    label: str
    value: str


@dataclass(frozen=True)
class Card:
    label: str
    value: Decimal


@dataclass(frozen=True)
class GhgReport:
    org: Organization
    locale: str
    year_type: str  # "cy" or "fy"
    start: date
    end: date
    site_param: str | None
    site_ids: list[UUID]
    site_label: str
    site_address: str
    generated_at: str
    summary: Summary
    configs: dict[str, Config | None] = field(repr=False)

    @property
    def entry_year(self) -> int:
        return self.start.year

    @property
    def measurement_year_label(self) -> str:
        return MeasurementYear.FINANCIAL if self.year_type == "fy" else MeasurementYear.CALENDAR

    @property
    def period_label(self) -> str:
        """`format(start, "MMM yyyy")`, an en dash, `format(end, "MMM yyyy")`."""
        return f"{_month_year(self.start)} {EN_DASH} {_month_year(self.end)}"

    @property
    def org_address(self) -> str:
        return ", ".join(v for v in address_parts(self.org) if v)

    @property
    def title(self) -> str:
        return f"{TITLE} - {self.site_label}"


def address_parts(place: Organization | Site) -> tuple[str, ...]:
    """Address, city, state, country and postcode, with state and country named as the other
    screens show them (ADR 0012 stores ISO codes)."""
    state = catalog().states.get(place.country, {}).get(place.state)
    return (
        place.address,
        place.city,
        state.name if state else place.state,
        country_name(place.country),
        place.zip_code,
    )


def pdf_header(header: str) -> str:
    return PDF_HEADERS.get(header, header)


def excel_header(header: str) -> str:
    return EXCEL_HEADERS.get(header.strip(), header)


def _month_year(day: date) -> str:
    return f"{MONTHS_SHORT[day.month - 1]} {day.year}"


def _part(text: str) -> int | None:
    number = js_number(text)
    if number is None or number == 0:
        return None
    return int(number)


def parse_date(value: str | None) -> date | None:
    """`parseDateParam`: `new Date(y, m - 1, d)` rolls over out-of-range months and days, and
    reads years 0 to 99 as 1900 to 1999. Anything else is no date."""
    if not value:
        return None
    pieces = value.split("T")[0].split("-")
    parts = [_part(p) for p in pieces[:3]] + [None] * (3 - len(pieces[:3]))
    y, m, d = parts
    if y is None or m is None or d is None:
        return None
    if 0 <= y <= 99:
        y += 1900
    try:
        first = date(y + (m - 1) // 12, (m - 1) % 12 + 1, 1)
        return first + timedelta(days=d - 1)
    except ValueError, OverflowError:
        return None


def year_type(org: Organization, myear: str | None) -> str:
    if myear in ("cy", "fy"):
        return myear
    return "fy" if (org.measurement_year or "").lower() == "financial year" else "cy"


def current_period(kind: str, today: date) -> tuple[date, date]:
    """`getCurrentMeasurementPeriodRange`: this calendar year, or the April-to-March year that
    holds today."""
    if kind == "cy":
        return date(today.year, 1, 1), date(today.year, 12, 31)
    start = today.year if today.month >= 4 else today.year - 1
    return date(start, 4, 1), date(start + 1, 3, 31)


def _site_ids(raw: str | None) -> list[UUID] | None:
    if not raw:
        return None
    return [pk for pk in (rules.as_uuid(p.strip()) for p in raw.split(",")) if pk is not None]


def _site_label(who: access.Caller, raw: str | None, client_name: str | None) -> tuple[str, str]:
    if not raw:
        return ALL_SITES, ""
    if len(raw.split(",")) > 1:
        return client_name or SELECTED_SITES, ""
    pk = rules.as_uuid(raw.strip())
    site = reachable_sites(who.user).filter(pk=pk).first() if pk else None
    if site is None:
        return client_name or SELECTED_SITES, ""
    return site.name, ", ".join(p for p in address_parts(site) if p) + "."


def generated_label(exported_at_label: str | None, now: datetime | None = None) -> str:
    if exported_at_label:
        return exported_at_label
    at = (now or datetime.now(UTC)).astimezone(UTC)
    return f"{at.day} {MONTHS_SHORT[at.month - 1]} {at.year}, {at:%H:%M} (UTC)"


def build(
    who: access.Caller,
    request: ReportRequest,
    *,
    today: date | None = None,
    now: datetime | None = None,
) -> GhgReport:
    kind = year_type(who.org, request.myear)
    default_start, default_end = current_period(kind, today or timezone.localdate())
    start = parse_date(request.start) or default_start
    end = parse_date(request.end) or default_end
    if start > end:
        start, end = end, start
    site_ids = access.site_ids(who, _site_ids(request.site_id))
    label, address = _site_label(who, request.site_id, request.site_name)
    data = summary.build(
        who.org,
        site_ids,
        Window(start.year, start.month, end.year, end.month),
        summary.selection(who.org),
    )
    codes = [q.code for block in data.scopes for q in block.questions]
    return GhgReport(
        org=who.org,
        locale=request.locale or "en",
        year_type=kind,
        start=start,
        end=end,
        site_param=request.site_id or None,
        site_ids=site_ids,
        site_label=label,
        site_address=address,
        generated_at=generated_label(request.exported_at_label, now),
        summary=data,
        configs=configs_for(codes, start.year),
    )


def pdf_details(report: GhgReport) -> list[Detail]:
    """The PDF header lines, empty ones skipped (generate-pdfkit-report.ts:394-409). Site,
    Reporting Year and Reporting Period always print; site code and type never did. Labels are
    today's English messages: the year line reads `config.reportingPeriod` too (route.tsx:222)."""
    org = report.org
    lines = [
        ("Prepared for:", org.company_name),
        ("Website", org.website),
        ("Org Address", report.org_address),
        ("Sector", org.sector),
        ("Site", report.site_label),
        ("Site Address", report.site_address),
        ("Reporting Period", report.measurement_year_label),
        ("Reporting Period", report.period_label),
        ("Generated On:", report.generated_at),
    ]
    return [Detail(label, value) for label, value in lines if value]


def excel_details(report: GhgReport) -> list[Detail]:
    """ORGANIZATION DETAILS, empty values skipped (export-excel/route.tsx:550-560)."""
    org = report.org
    site = report.site_label + (f" {EN_DASH} {report.site_address}" if report.site_address else "")
    lines = [
        ("Organization", org.company_name),
        ("Website", org.website),
        ("Address", report.org_address),
        ("Sector", "Real Estate" if org.sector == "real_estate" else org.sector),
        ("Site", site),
        ("Reporting Year", report.measurement_year_label),
        ("Reporting Period", report.period_label),
        ("Report Generated", report.generated_at),
    ]
    return [Detail(label, value) for label, value in lines if value]


def scope_label(scope: str) -> str:
    """A scope's card and summary row label."""
    if scope == "3":
        return "Scope 3 (DEFRA)"
    if scope == PROTOCOL_SCOPE:
        return "Scope 3 (GHG Protocol)"
    return f"Scope {scope}"


def scope_heading(scope: str) -> str:
    """The detail block's heading: "Scope 3 (GHG Protocol)" is "Scope " plus the scope key."""
    return f"Scope {scope}"


def cards(report: GhgReport) -> list[Card]:
    """The "Scope Emission" cards and the Excel summary rows, in today's order
    (generate-pdfkit-report.ts:426-470, export-excel/route.tsx:592-700)."""
    data = report.summary
    out: list[Card] = []
    if data.show_defra_total:
        out.append(Card("Total GHG Emissions (DEFRA)", data.totals.total_defra))
    if data.show_protocol_total:
        out.append(Card("Total GHG Emissions (GHG Protocol)", data.totals.total_protocol))
    out.append(Card("Avoided Emissions", data.totals.avoided))
    out += [Card(scope_label(t.scope), t.total) for t in data.scope_totals]
    return out


def question_name(code: str, locale: str = "en") -> str:
    """English only until M9 brings the other locales."""
    try:
        return message(f"ghg.questions.{code}.name")
    except KeyError, TypeError:
        return code


def is_avoided(code: str) -> bool:
    return code.startswith("Q19")


def standard_methodology_label(methodology: str, config: Config | None) -> str:
    """`getMethodologyLabel` (generate-pdfkit-report.ts:54-66): "Standard Methodology" for the
    default group, else the form's option label, else the key title-cased word by word."""
    if methodology == "default":
        return "Standard Methodology"
    for f in (config or {}).get("fields") or []:
        if f.get("id") == "methodology":
            static = (f.get("options") or {}).get("static")
            for option in static if isinstance(static, list) else []:
                if option.get("value") == methodology and option.get("label"):
                    return str(option["label"])
            break
    return " ".join(w[:1].upper() + w[1:] for w in methodology.split("_"))
