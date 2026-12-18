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
- Labels come from `reports.ghgFile` in the locale of the request's cookie (`ui_locale`): today's
  next-intl config loads the cookie's messages whatever locale the route asks for
  (i18n/request.ts). Question names follow the body's `locale` (`jsonLocale`), and so do the
  Excel's fixed English-or-German labels and today's German header table (`locale === "de"`).
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final
from uuid import UUID

from django.utils import timezone

from core.messages import has, message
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
STANDARDS: Final = f"Standards {EN_DASH} GHG Protocol & ISO 14064"
# The labels today reads from `reports`, `esg` and `common` (generate/route.tsx:212-240,
# export-excel/route.tsx:290-316, :421-488, :704-746) live in `reports.ghgFile`. English holds what
# today prints: a key English lacked printed the key (`esg."Org Address"`; `common.methodology`
# gives "methodology"; i18n/request.ts:87).
LABELS: Final = "reports.ghgFile"
# The PDF's header list and the message each was found under in every one of today's locales
# (`ghg.excelHeaders`, then `esg`, `reports`, `common`; generate/route.tsx:100-178). The rest of
# the list had a message in none.
PDF_HEADER_KEYS: Final = {
    "Date": "date",
    "Entry Period": "entryPeriod",
    "Site Name": "siteName",
    "Source": "source",
    "Emission Factor": "emissionFactor",
    "GHG Emissions (TCO2Eq)": "ghgEmissions",
    "Avoided Emissions (TCO2Eq)": "avoidedEmissions",
    "Remarks": "remarks",
    "Type": "type",
    "Fuel": "fuel",
    "Type of Fuel": "typeOfFuel",
    "Type of Fuels": "typeOfFuels",
    "Consumption": "consumption",
    "Unit of Measurement": "unitOfMeasurement",
    "Supporting Document": "supportingDocument",
    "Mode of Travel": "modeOfTravel",
    "Type of Vehicle": "typeOfVehicle",
    "Name of Country": "nameOfCountry",
    "Class": "class",
    "Energy (GJ)": "energyGj",
    "Generation": "generation",
    "Group": "group",
    "Loop": "loop",
    "Period": "period",
    "Number of Nights Per Room": "nightsPerRoom",
    "Number of Passenger": "passengers",
    "Number of Tonnes": "tonnes",
    "Number of occupied Rooms": "occupiedRooms",
    "Travelled Distance": "travelledDistance",
    "Kilo meters Travelled": "kilometersTravelled",
    "Type of Goods": "typeOfGoods",
    "Type of Refrigerant": "typeOfRefrigerant",
    "Units": "units",
    "Quantity": "quantity",
    "Category": "category",
    "Distance Travelled": "distanceTravelled",
    "Waste Type": "wasteType",
    "Disposal Method": "disposalMethod",
    "Supplier Name": "supplierName",
    "Methodology": "methodology",
}
# Today's whole PDF header list (generate/route.tsx:100-148): the keyed ones and those no locale
# named. Only these are looked up, the German table included.
REPORT_HEADERS: Final = frozenset(
    {
        *PDF_HEADER_KEYS,
        "Facility Name",
        "Distance",
        "Number of Employees",
        "Hotel Stay",
        "Water Source",
        "Activity Data",
        "Activity Type",
    }
)
# GHG form headers the Excel found as a top-level key of `esg`, `reports` or `common` in any of
# today's locales (`translateHeader`, export-excel/route.tsx:191-210).
EXCEL_HEADER_KEYS: Final = {
    "%": "percent",
    "Consumption": "consumption",
    "consumption": "consumption",
    "Country": "country",
    "Currency": "currency",
    "Date": "date",
    "Description": "description",
    "Location": "location",
    "Method": "method",
    "Notes": "notes",
    "Quantity": "quantity",
    "Remarks": "remarks",
    "Reporting Year": "reportingYear",
    "Source": "source",
    "Tonnes": "tonnes",
    "Total Employees": "totalEmployees",
    "Type": "type",
    "Unit": "unit",
    "Waste Type": "wasteType",
}
# Today's German header table, used when the body's locale is exactly "de" and no message named
# the header (generate/route.tsx:180-212, export-excel/route.tsx:207-235).
GERMAN_HEADERS: Final = {
    "Date": "Datum",
    "Entry Period": "Erfassungszeitraum",
    "Site Name": "Standortname",
    "Facility Name": "Name der Einrichtung",
    "Fuel Type": "Kraftstoffart",
    "Units": "Einheiten",
    "Quantity": "Menge",
    "Remarks": "Bemerkungen",
    "Category": "Kategorie",
    "GHG Emissions (TCO2Eq)": "THG-Emissionen (t CO₂-Äq.)",
    "Avoided Emissions (TCO2Eq)": "Vermiedene Emissionen (t CO₂-Äq.)",
    "Mode of Travel": "Reiseart",
    "Type of Vehicle": "Fahrzeugtyp",
    "Distance": "Entfernung",
    "Distance Travelled": "Zurückgelegte Strecke",
    "Number of Employees": "Anzahl der Mitarbeiter",
    "Supporting Document": "Nachweisdokument",
    "Name of Country": "Ländername",
    "Hotel Stay": "Hotelaufenthalt",
    "Waste Type": "Abfallart",
    "Disposal Method": "Entsorgungsmethode",
    "Water Source": "Wasserquelle",
    "Supplier Name": "Lieferantenname",
    "Activity Data": "Aktivitätsdaten",
    "Activity Type": "Aktivitätsart",
    "Emission Factor": "Emissionsfaktor",
    "Methodology": "Methodik",
}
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
    # The request cookie's locale (core.locale.request_locale), set by the route: the labels'.
    ui_locale: str = "en"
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
    ui_locale: str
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
        return f"{label(self, 'title')} - {self.site_label}"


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


def label(report: GhgReport, key: str, values: dict[str, Any] | None = None) -> str:
    return message(f"{LABELS}.{key}", values, locale=report.ui_locale)


def _header(
    report: GhgReport, group: str, key: str | None, header: str, fallback: str, german: bool
) -> str:
    """The locale's message, else today's German table for a German body, else English. Today
    printed the form's own header when the locale lacked the message (M9 build notes)."""
    if key and has(f"{LABELS}.{group}.{key}", report.ui_locale):
        return label(report, f"{group}.{key}")
    if german and report.locale == "de" and header in GERMAN_HEADERS:
        return GERMAN_HEADERS[header]
    if key:
        return message(f"{LABELS}.{group}.{key}")
    return fallback


def pdf_header(report: GhgReport, header: str) -> str:
    # The PDF's German table covers only its own list, which lacks "Fuel Type".
    german = header in REPORT_HEADERS
    return _header(report, "pdfHeaders", PDF_HEADER_KEYS.get(header), header, header, german)


def excel_header(report: GhgReport, header: str) -> str:
    trimmed = header.strip()
    return _header(report, "excelHeaders", EXCEL_HEADER_KEYS.get(trimmed), trimmed, header, True)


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


def _site_label(
    who: access.Caller, raw: str | None, client_name: str | None, ui_locale: str
) -> tuple[str, str]:
    if not raw:
        return message(f"{LABELS}.allSites", locale=ui_locale), ""
    selected = message(f"{LABELS}.selectSites", locale=ui_locale)
    if len(raw.split(",")) > 1:
        return client_name or selected, ""
    pk = rules.as_uuid(raw.strip())
    site = reachable_sites(who.user).filter(pk=pk).first() if pk else None
    if site is None:
        return client_name or selected, ""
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
    site_label, address = _site_label(who, request.site_id, request.site_name, request.ui_locale)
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
        ui_locale=request.ui_locale,
        year_type=kind,
        start=start,
        end=end,
        site_param=request.site_id or None,
        site_ids=site_ids,
        site_label=site_label,
        site_address=address,
        generated_at=generated_label(request.exported_at_label, now),
        summary=data,
        configs=configs_for(codes, start.year),
    )


def pdf_details(report: GhgReport) -> list[Detail]:
    """The PDF header lines, empty ones skipped (generate-pdfkit-report.ts:394-409). Site,
    Reporting Year and Reporting Period always print; site code and type never did. The
    year line reads `reportingPeriod` too, as today (route.tsx:222)."""
    org = report.org
    lines = [
        ("preparedFor", org.company_name),
        ("website", org.website),
        ("orgAddress", report.org_address),
        ("sector", org.sector),
        ("site", report.site_label),
        ("siteAddress", report.site_address),
        ("reportingPeriod", report.measurement_year_label),
        ("reportingPeriod", report.period_label),
        ("generatedOn", report.generated_at),
    ]
    return [Detail(label(report, key), value) for key, value in lines if value]


# The Excel's fixed labels: English, or German when the body's locale is exactly "de"
# (export-excel/route.tsx:542-584, :603-676, :732, :817, :968, :1012, :1139).
GERMAN_EXCEL: Final = {
    "ORGANIZATION DETAILS": "ORGANISATIONSDETAILS",
    "Organization": "Organisation",
    "Website": "Webseite",
    "Address": "Adresse",
    "Sector": "Branche",
    "Real Estate": "Immobilien",
    "Site": "Standort",
    "Reporting Year": "Berichtsjahr",
    "Reporting Period": "Berichtszeitraum",
    "Report Generated": "Bericht erstellt",
    "EMISSIONS SUMMARY": "EMISSIONSZUSAMMENFASSUNG",
    "Total GHG Emissions (DEFRA)": "THG-Gesamtemissionen (DEFRA)",
    "Total GHG Emissions (GHG Protocol)": "THG-Gesamtemissionen (GHG-Protokoll)",
    "Avoided Emissions": "Vermiedene Emissionen",
    "DETAILED EMISSIONS DATA": "DETAILLIERTE EMISSIONSDATEN",
    "Total Emissions": "Gesamtemissionen",
    "Total Category Emissions": "Kategorie-Gesamtemissionen",
    "Methodology": "Methodik",
    "Generated by": "Erstellt von",
}


def excel_text(report: GhgReport, english: str) -> str:
    return GERMAN_EXCEL[english] if report.locale == "de" else english


def excel_details(report: GhgReport) -> list[Detail]:
    """ORGANIZATION DETAILS, empty values skipped (export-excel/route.tsx:550-560)."""
    org = report.org
    site = report.site_label + (f" {EN_DASH} {report.site_address}" if report.site_address else "")
    sector = excel_text(report, "Real Estate") if org.sector == "real_estate" else org.sector
    lines = [
        ("Organization", org.company_name),
        ("Website", org.website),
        ("Address", report.org_address),
        ("Sector", sector),
        ("Site", site),
        ("Reporting Year", report.measurement_year_label),
        ("Reporting Period", report.period_label),
        ("Report Generated", report.generated_at),
    ]
    return [Detail(excel_text(report, name), value) for name, value in lines if value]


def _scope_prefix(report: GhgReport) -> str:
    """`scopeLabel` with an empty scope, trimmed: the PDF writes "<prefix> <scope>"."""
    return label(report, "scopeLabel", {"scope": ""}).strip()


def scope_label(report: GhgReport, scope: str) -> str:
    """A scope's card label (generate-pdfkit-report.ts:443-447)."""
    if scope == "3":
        return label(report, "scope3Defra")
    if scope == PROTOCOL_SCOPE:
        return label(report, "scope3GhgProtocol")
    return f"{_scope_prefix(report)} {scope}"


def scope_heading(report: GhgReport, scope: str) -> str:
    """The PDF's detail heading: "Scope 3 (GHG Protocol)" is the prefix plus the scope key."""
    return f"{_scope_prefix(report)} {scope}"


def excel_scope_label(report: GhgReport, scope: str) -> str:
    """A scope's Excel summary row (export-excel/route.tsx:704-710)."""
    if scope == "3":
        return label(report, "scope3Defra")
    if scope == PROTOCOL_SCOPE:
        return label(report, "scope3GhgProtocol")
    return label(report, "scopeLabel", {"scope": scope})


def excel_scope_heading(report: GhgReport, scope: str) -> str:
    """The Excel's scope banner (export-excel/route.tsx:746)."""
    return label(report, "scopeLabel", {"scope": scope}).upper()


def cards(report: GhgReport) -> list[Card]:
    """The "Scope Emission" cards and the Excel summary rows, in today's order
    (generate-pdfkit-report.ts:426-470, export-excel/route.tsx:592-700)."""
    data = report.summary
    out: list[Card] = []
    if data.show_defra_total:
        out.append(Card(label(report, "totalGhgEmissionsDefra"), data.totals.total_defra))
    if data.show_protocol_total:
        out.append(Card(label(report, "totalGhgEmissionsGhgProtocol"), data.totals.total_protocol))
    out.append(Card(label(report, "avoidedEmissions"), data.totals.avoided))
    out += [Card(scope_label(report, t.scope), t.total) for t in data.scope_totals]
    return out


def question_name(code: str, locale: str = "en") -> str:
    """The question's name in the body's locale, English behind it (`jsonLocale`,
    GetReportSummary.tsx:63)."""
    try:
        return message(f"ghg.questions.{code}.name", locale=locale)
    except KeyError:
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
