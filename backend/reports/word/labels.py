"""The Word report's fixed text and its translation (today's ghg-word-report/labels.ts and
translateLabels.ts; `ai-features.md`, "Report authoring").

- English is the source. Another language is translated by the text model: same keys, same
  placeholders, same digits and kept names, the three direction labels distinct. A key that still
  fails after the second attempt stays English.
- A fully valid translation serves every later report in that language (in-memory cache).
- No model (no key) gives English.
"""

import json
import re
import threading
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any, Final

import structlog

from reports.word import ai

log = structlog.get_logger(__name__)

LABELS_TIMEOUT: Final = 120.0

LABELS_EN: Final[dict[str, str]] = {
    "scope1Title": "Scope 1: Direct Emissions",
    "scope2Title": "Scope 2: Indirect Emissions from Purchased Energy",
    "scope3Title": "Scope 3: Other Indirect (Value Chain) Emissions",
    "scopeName": "Scope {n}",
    "yearSpan": "{first} to {last}",
    "coverAltName": "{org} GHG emissions report cover",
    "coverAltTitle": "GHG inventory report for {years}",
    "coverAltDescription": (
        "{org} greenhouse gas inventory report cover for {years}; includes the report title and "
        "company logo when available."
    ),
    "headerTitle": "GHG Emissions Report | {years}",
    "coverTitle": "GHG Emissions Report",
    "coverYearLabel": "Reporting Year",
    "coverYearsLabel": "Reporting Years",
    "tocHeading": "Table of Contents",
    "executiveSummaryHeading": "Executive Summary",
    "introductionHeading": "Introduction",
    "purposeObjectivesHeading": "Purpose & Objectives of the Report",
    "purposeHeading": "Purpose of the Report",
    "objectivesHeading": "Objectives",
    "boundaryLocationsHeading": "Organizational Boundary & Reporting Locations",
    "boundaryHeading": "Organizational Boundary",
    "facilitiesHeading": "Facilities Included",
    "standardsMethodologyHeading": "Reporting Standards & Methodology",
    "standardsHeading": "Reporting Standards",
    "scopesCoveredHeading": "Emission Scopes Covered",
    "methodologyHeading": "Calculation Methodology",
    "resultsHeading": "GHG Emissions Results",
    "conclusionHeading": "Conclusion & Sign-Off",
    "reviewMechanismHeading": "Review Mechanism",
    "notSeparatelyReported": "not separately reported",
    "valueReportedZero": "{value} tCO₂e (reported zero)",
    "valuePartialSourceData": "{value} tCO₂e (partial source data)",
    "partialSuffix": " (partial)",
    "listSeparator": ", ",
    "componentSeparator": ", and ",
    "reasonSeparator": " and ",
    "partialCoverage": "Partial reporting coverage applies to {periods}.",
    "noPartialCoverage": "No selected reporting period is marked as partial in the report data.",
    "siteCoverageOne": "The assessment includes 1 selected reporting site.",
    "siteCoverageMany": "The assessment includes {count} selected reporting sites.",
    "siteCoverageNone": "No site metadata was supplied for the selected assessment.",
    "summaryMetrics": (
        "For {period}, gross GHG emissions were {gross}. The separately reported scope amounts "
        "are {amounts}. These scope figures distinguish the direct, purchased-energy, and "
        "value-chain portions of the selected inventory. The selected reporting periods are "
        "{coverage}. {siteCoverage} {partialCoverage} Category emission totals and "
        "reporting-status notes are shown in the results tables."
    ),
    "hotspots": "The highest-emitting source entries for {year} include {hotspots}.",
    "noHotspots": (
        "No positive-emission source entry is listed among the supplied hotspots for {year}."
    ),
    "avoidedSolarNotReported": (
        "On-site solar-generation data is listed for the latest period, but no avoided-emissions "
        "amount was separately reported."
    ),
    "avoidedNotReported": (
        "No avoided-emissions amount was separately reported for the latest period."
    ),
    "avoidedValue": "Avoided emissions: {value}.",
    "sourcesAndAvoided": (
        "{hotspots} The ranking reflects the supplied source summary for the latest selected "
        "period; category emission totals and reporting-status notes are shown in the results "
        "tables. {avoided} Avoided emissions are disclosed separately and are not deducted from "
        "gross inventory emissions."
    ),
    "comparisonSinglePeriod": (
        "Only one reporting period is included, so the report does not draw a multi-year trend "
        "conclusion."
    ),
    "comparisonPartialData": (
        "Some selected periods or scope totals have partial or unreported coverage; interpret "
        "their values with the reporting-status notes rather than as a like-for-like trend."
    ),
    "comparisonEndpointsNote": (
        "The Section 5 comparison notes compare the earliest and latest selected periods only "
        "({first} and {last}); all selected period totals are shown in the tables, and no cause "
        "is inferred."
    ),
    "conclusionAvoidedSolarNotReported": (
        "On-site solar-generation data is present, but no avoided-emissions amount was "
        "separately reported for the latest period."
    ),
    "conclusionAvoidedNotReported": (
        "No avoided-emissions amount was separately reported for the latest period."
    ),
    "conclusionAvoidedValue": "The separate avoided-emissions disclosure is {value}.",
    "conclusionInterpretation": (
        "{context} This qualification matters because selected-period coverage determines "
        "whether totals support a like-for-like interpretation. Missing or partially reported "
        "source information is not equivalent to a reported zero. {avoided} Avoided emissions "
        "are not deducted from gross inventory emissions."
    ),
    "cardGross": "GROSS EMISSIONS",
    "cardSubtitleYear": "tCO₂e, {year}",
    "cardSubtitleShare": "tCO₂e, {share}",
    "cardShareOfTotal": "{percent}% of total",
    "cardShareUnavailable": "share unavailable",
    "purposeText": (
        "This report has been prepared to present the greenhouse gas emissions arising from the "
        "operations of {org} within the defined reporting boundary. The inventory is intended to "
        "help recognize the activities contributing to its GHG footprint, establish a reliable "
        "reference for future comparisons and identify areas where improvements in data "
        "collection and emissions management may be pursued."
    ),
    "objectivesIntro": (
        "The GHG inventory provides {org} with a consistent assessment of its greenhouse gas "
        "emissions and key sources. It aims to:"
    ),
    "objectiveQuantify": (
        "Quantify Scope 1, Scope 2 and selected Scope 3 emissions across designated operational "
        "boundaries."
    ),
    "objectiveTrack": (
        "Track emissions performance over time across historical reporting periods."
    ),
    "objectiveIdentify": (
        "Identify major emission sources and operational decarbonization opportunities."
    ),
    "objectiveSupport": (
        "Support sustainability planning, statutory ESG compliance, and stakeholder disclosures."
    ),
    "boundaryText": (
        "The organizational boundary for this GHG inventory has been defined using the "
        "operational control approach, consistent with the GHG Protocol Corporate Accounting and "
        "Reporting Standard. Under this approach, {org} accounts for the GHG emissions from "
        "operations over which it exercises operational control."
    ),
    "boundaryTableIntro": (
        "The operational units, facilities, and Registered Office included within the reporting "
        "boundary are listed in Table 1 below."
    ),
    "tableCaption": "Table {n}: {text}",
    "facilitiesCaption": "Operational units and registered addresses",
    "facilitiesUnitHeader": "Name of Operational Unit",
    "facilitiesAddressHeader": "Registered / Operational Address",
    "registeredOffice": "Registered Office",
    "corporateAddressFallback": "Corporate Office Address on Record",
    "facilityAddressFallback": "Operational Facility Address on Record",
    "standardsIntro": (
        "The GHG inventory has been compiled with reference to the following international "
        "standards:"
    ),
    "standardCorporate": (
        "Comprehensive framework for Scope 1 and Scope 2 accounting (WRI / WBCSD)."
    ),
    "standardScope3": (
        "Corporate Value Chain Standard for relevant upstream and downstream activities."
    ),
    "standardIso": (
        "Specification with guidance at the organization level for quantification and reporting "
        "of GHG emissions."
    ),
    "scopesCoveredCaption": "Emission scopes covered",
    "scopeTableScopeHeader": "Scope",
    "scopeTableCoverageHeader": "Coverage in this inventory",
    "scopeRowDirect": "Direct GHG from owned/controlled sources: {description}",
    "scopeRowIndirect": "Indirect GHG from purchased energy: {description}",
    "scopeRowValueChain": "Other indirect value-chain emissions: {description}.",
    "scope1NoPositive": (
        "reported direct Scope 1 sources had no positive emissions in the supplied periods."
    ),
    "scope1NoSources": (
        "no direct Scope 1 emission sources were reported within the operational boundary."
    ),
    "scope1Fallback": (
        "stationary combustion of operational fuels and fugitive refrigerant emissions."
    ),
    "scope1Stationary": "stationary combustion of fuels ({fuels})",
    "scope1Mobile": "mobile combustion from company-owned operational vehicles",
    "scope1Fugitive": (
        "fugitive emissions from refrigerant gas top-ups across HVAC and chilling systems"
    ),
    "scope1Other": "other reported direct emissions",
    "scope2Description": (
        "purchased grid electricity and other purchased energy consumed across included sites."
    ),
    "scope2DescriptionSolar": (
        "purchased grid electricity and other purchased energy consumed across included sites, "
        "with separate reporting for on-site renewable solar generation."
    ),
    "scope3DefaultCategories": (
        "purchased goods and services, capital goods, waste generated in operations, business "
        "travel, and employee commuting"
    ),
    "fuelFacility": "facility fuels",
    "fuelDiesel": "diesel",
    "fuelFurnaceOil": "furnace oil",
    "fuelLpg": "LPG",
    "fuelCng": "CNG",
    "fuelNaturalGas": "natural gas",
    "fuelButane": "butane",
    "fuelPetrol": "petrol",
    "fuelCoal": "coal",
    "fuelBiomass": "biomass",
    "methodologyIntro": (
        "Emissions are calculated using an activity-data × emission-factor approach across all "  # noqa: RUF001
        "operational units and aggregated to entity level:"
    ),
    "equationTitle": "Quantification Equation & Emission Factors Applied",
    "equationText": "GHG Emissions (tCO₂e) = Activity Data × Emission Factor",  # noqa: RUF001
    "emissionFactorsText": (
        "Emission factors: CEA Baseline Database v20 (grid electricity), UK DEFRA (fuels), IPCC "
        "AR6 GWPs (refrigerants)."
    ),
    "categoryStationaryCombustion": "Stationary Combustion",
    "categoryMobileCombustion": "Mobile Combustion",
    "categoryFugitiveEmissions": "Fugitive Emissions",
    "categoryDirectEmissions": "Direct Emissions",
    "categoryPurchasedElectricity": "Purchased Electricity (Location Based)",
    "categoryPurchasedGoods": "Purchased Goods & Services",
    "categoryCapitalGoods": "Capital Goods",
    "categoryFuelEnergyRelated": "Fuel- and Energy-Related Activities",
    "categoryTransmissionLosses": "Transmission & Distribution Losses",
    "categoryUpstreamTransport": "Upstream Transportation & Distribution",
    "categoryWaste": "Waste Generated in Operations",
    "categoryBusinessTravel": "Business Travel",
    "categoryEmployeeCommuting": "Employee Commuting",
    "categoryDownstreamTransport": "Downstream Transportation & Distribution",
    "categoryUseOfSoldProducts": "Use of Sold Products",
    "categoryEndOfLife": "End-of-Life Treatment of Sold Products",
    "categoryWaterSupply": "Water Supply",
    "categoryWaterTreatment": "Water Treatment",
    "categoryHotel": "Hotel Accommodation",
    "categoryFood": "Food Consumption",
    "resultsIntro": (
        "The following table summarizes total GHG emissions by scope in tonnes of carbon dioxide "
        "equivalent (tCO₂e) across the assessed reporting periods:"
    ),
    "summaryCaption": "GHG emissions by scope (tCO₂e)",
    "figureCaption": "Figure 1: Year-on-year scope-wise GHG emissions (tCO₂e)",
    "chartTitle": "Total Year on Year Scope wise GHG Emission (tCO₂e)",
    "chartAlt": "Clustered columns for Scope 1, Scope 2 and Scope 3, by reporting period.",
    "totalGhgEmissions": "Total GHG Emissions",
    "totalScopeEmissions": "Total Scope {n} GHG Emissions",
    "totalAvoidedEmissions": "Total Avoided Emissions",
    "headerCategory": "Category",
    "headerSubcategory": "Subcategory",
    "headerUnit": "Unit",
    "noCategoryEmissions": "No category emissions were reported for the selected periods.",
    "legendNotReported": "— not reported or unavailable",
    "legendReportedZero": "0.00 reported zero",
    "legendPartial": "† partially reported",
    "legendPartialYear": "* partial year: {period}",
    "scopeCategoryCaption": "Scope {n} emissions and activity data by category",
    "avoidedCaption": "Avoided emissions and activity data from on-site solar generation",
    "scope2Intro": (
        "Scope 2 emissions from purchased electricity have been calculated using the applicable "
        "emission factors for the reporting period. Purchased electricity has been assessed using "
        "a location-based approach based on the applicable grid-average emission factor."
    ),
    "scope2NoteTitle": "Methodological Note: Scope 2 Electricity Quantification",
    "scope2NoteText": (
        "Scope 2 emissions are calculated using actual electricity consumption data (kWh) "
        "obtained from utility invoices and sub-meters in accordance with GHG Protocol standards."
    ),
    "solarNoteTitle": "Accounting Protocol: On-site Renewable Solar Generation",
    "solarNoteText": (
        "On-site renewable electricity generated and consumed within the Company's operational "
        "boundary is reported separately as avoided emissions and is not deducted from gross "
        "emissions."
    ),
    "scope3Intro": (
        "The Scope 3 inventory includes only those categories for which relevant activity data "
        "was available and assessed during the reporting period:"
    ),
    "scope3NotCalculatedNote": (
        "Values marked as '—' have not been calculated for the respective reporting period due to "
        "the unavailability of relevant activity data at the time of reporting."
    ),
    "conclusionSummary": (
        "For {period}, gross GHG emissions totalled {gross}. The reported scope amounts are "
        "{amounts}. This paragraph summarizes the latest selected period under the chosen Scope 3 "
        "accounting option; totals for the other selected periods remain in the results tables. "
        "Read these headline figures with the category reporting-status and coverage notes, "
        "which distinguish complete records from partial, unreported, or reported-zero values."
    ),
    "reviewMechanismText": (
        "This report will be reviewed annually by the Sustainability Officer, or earlier if "
        "required, to assess progress against the organization’s GHG emission reduction "  # noqa: RUF001
        "objectives, evaluate the effectiveness of the measures implemented, and identify "
        "opportunities for further improvement."
    ),
    "signApprovedBy": "Approved by:",
    "signDesignation": "Designation:",
    "signDate": "Date: {date}",
    "signStamp": "Sign & Stamp:",
    "comparisonNoPeriods": "{scope} period comparison: no reporting periods are available.",
    "comparisonOnePeriod": (
        "{scope} period comparison: a year-to-year comparison is not available because only one "
        "reporting period is included."
    ),
    "comparisonDuplicateYears": (
        "{scope} period comparison: no directional comparison is stated because the selected "
        "data contains duplicate financial years."
    ),
    "comparisonIncomplete": (
        "{scope} period comparison: no directional comparison is stated because {reasons}. "
        "Review the year-by-year table and reporting-status notes when interpreting these values."
    ),
    "reasonPartialPeriods": "one or more periods have partial coverage",
    "reasonIncompleteTotals": (
        "one or more scope totals are partial, unreported, or not interpretable"
    ),
    "comparisonEndpoints": (
        "{scope} period comparison: {firstValue} tCO₂e in {firstYear} versus {lastValue} tCO₂e in "
        "{lastYear}. {direction} This is an endpoint comparison only; it does not attribute a "
        "cause or describe the intervening years."
    ),
    "directionHigher": "The latest endpoint is higher than the first.",
    "directionLower": "The latest endpoint is lower than the first.",
    "directionUnchanged": "The endpoint totals are unchanged at the displayed precision.",
}

Labels = Mapping[str, str]
KEYS: Final = tuple(LABELS_EN)

# Today's languages (constants/languages.ts): code to English name.
LANGUAGES: Final = {
    "en": "English",
    "de": "German",
    "fr": "French",
    "es": "Spanish",
    "it": "Italian",
    "nl": "Dutch",
    "pt": "Portuguese",
    "pl": "Polish",
    "sv": "Swedish",
    "da": "Danish",
    "fi": "Finnish",
    "ja": "Japanese",
    "zh": "Chinese",
    "hi": "Hindi",
}


def normalize_locale(value: object) -> str:
    """One of today's languages, else English. A tag such as "hi-IN" reads as its language."""
    if not isinstance(value, str):
        return "en"
    locale = value.strip().lower()
    if locale in LANGUAGES:
        return locale
    primary = locale.split("-")[0]
    return primary if primary in LANGUAGES else "en"


_TOKEN: Final = re.compile(r"\{(\w+)\}")


def format_label(template: str, values: Mapping[str, object]) -> str:
    """Fills `{name}` tokens; unknown tokens stay as written."""
    return _TOKEN.sub(lambda m: str(values[m[1]]) if m[1] in values else m[0], template)


def _placeholders(template: str) -> str:
    return ",".join(sorted(set(re.findall(r"\{\w+\}", template))))


# Acronyms like GHG, LPG or HVAC are translated in some languages, so only names that stay Latin
# are pinned.
_KEPT_NAMES: Final = ("GHG Protocol", "CEA", "DEFRA", "IPCC", "WRI", "WBCSD", "FY")
_VERSION_TOKEN: Final = re.compile(r"\b(?:[A-Za-z]+\d[A-Za-z\d]*|[a-z]+[A-Z][A-Za-z]*)\b", re.ASCII)
# These templates only state a count of one, which languages write as a word or a digit.
_SINGULAR_COUNT_KEYS: Final = frozenset(
    {
        "siteCoverageOne",
        "comparisonSinglePeriod",
        "comparisonOnePeriod",
        "reasonPartialPeriods",
        "reasonIncompleteTotals",
    }
)
_DIRECTION_KEYS: Final = ("directionHigher", "directionLower", "directionUnchanged")
_LINE_BREAK: Final = re.compile("[\r\n  ]")  # noqa: RUF001


def _digit_runs(text: str, ignore_one: bool) -> str:
    runs = set(re.findall(r"\d+", text))
    return ",".join(sorted(run for run in runs if not (ignore_one and run == "1")))


def _fact_problem(label: str, template: str, ignore_one: bool) -> str | None:
    """A translation may reword the sentence but not change its figures, versions or names."""
    folded = unicodedata.normalize("NFKC", label)
    source = unicodedata.normalize("NFKC", template)
    # German compounds hyphenate names: "GHG-Protocol-Standards".
    spaced = re.sub("[-‐-―]", " ", folded)  # noqa: RUF001
    tokens = [name for name in _KEPT_NAMES if name in source] + _VERSION_TOKEN.findall(source)
    digits = _digit_runs(folded, ignore_one)
    expected = _digit_runs(source, ignore_one)
    if digits != expected:
        return f"digits [{digits}] should be [{expected}]"
    missing = [token for token in tokens if token not in spaced]
    return f"missing {', '.join(missing)}" if missing else None


def _label_problem(key: str, label: object) -> str | None:
    if not isinstance(label, str) or not label.strip():
        return "missing or empty"
    if _LINE_BREAK.search(label):
        return "contains a line break"
    template = LABELS_EN[key]
    if _placeholders(label) != _placeholders(template):
        return f"placeholders [{_placeholders(label)}] should be [{_placeholders(template)}]"
    return _fact_problem(label, template, key in _SINGULAR_COUNT_KEYS)


def _identity(value: object) -> object:
    """`new Set(...)` tells strings, numbers and null apart by value, other values by identity."""
    return value if value is None or isinstance(value, str | int | float | bool) else id(value)


def label_problems(candidate: Mapping[str, object], keys: Sequence[str]) -> dict[str, str]:
    problems: dict[str, str] = {}
    for key in keys:
        problem = _label_problem(key, candidate.get(key))
        if problem:
            problems[key] = problem
    # Identical values mean the model collapsed or swapped the endpoint comparison, so the three
    # are accepted or retried together.
    collapsed = len({_identity(candidate.get(key)) for key in _DIRECTION_KEYS}) != 3
    if any(key in _DIRECTION_KEYS for key in keys) and (
        collapsed or any(key in problems for key in _DIRECTION_KEYS)
    ):
        for key in _DIRECTION_KEYS:
            problems.setdefault(
                key, "direction labels must each be valid and differ from one another"
            )
    return problems


_CATEGORY_KEYS: Final = {
    "Stationary Combustion": "categoryStationaryCombustion",
    "Mobile Combustion": "categoryMobileCombustion",
    "Fugitive Emissions": "categoryFugitiveEmissions",
    "Direct Emissions": "categoryDirectEmissions",
    "Purchased Electricity (Location Based)": "categoryPurchasedElectricity",
    "Purchased Goods & Services": "categoryPurchasedGoods",
    "Capital Goods": "categoryCapitalGoods",
    "Fuel- and Energy-Related Activities": "categoryFuelEnergyRelated",
    "Transmission & Distribution Losses": "categoryTransmissionLosses",
    "Upstream Transportation & Distribution": "categoryUpstreamTransport",
    "Waste Generated in Operations": "categoryWaste",
    "Business Travel": "categoryBusinessTravel",
    "Employee Commuting": "categoryEmployeeCommuting",
    "Downstream Transportation & Distribution": "categoryDownstreamTransport",
    "Use of Sold Products": "categoryUseOfSoldProducts",
    "End-of-Life Treatment of Sold Products": "categoryEndOfLife",
    "Water Supply": "categoryWaterSupply",
    "Water Treatment": "categoryWaterTreatment",
    "Hotel Accommodation": "categoryHotel",
    "Food Consumption": "categoryFood",
}


def category_label(labels: Labels, name: str) -> str:
    """Names outside the fixed set come from the data and stay as supplied."""
    key = _CATEGORY_KEYS.get(name)
    return labels[key] if key else name


# Translation

_translations: dict[str, dict[str, str]] = {}
_lock = threading.Lock()


def _request(
    model: ai.TextModel,
    locale: str,
    keys: Sequence[str],
    rejected: Mapping[str, dict[str, Any]],
    deadline_at: float,
) -> Any:
    retry = bool(rejected)
    system = " ".join(
        [
            "Translate the fixed text of a client-ready corporate GHG inventory report from "
            f"English into {LANGUAGES[locale]}, in a formal register.",
            "The user JSON maps label keys to English templates. Return an object with exactly the "
            "same keys, each value translated from its template.",
            "Every value must contain exactly the same {placeholder} tokens as its template. They "
            "are tokens for the report to fill in, so copy each one verbatim and never replace it "
            "with a name or value; it may move to suit the grammar.",
            'Keep digits as ASCII digits ("Scope 1" keeps its 1), and keep tCO₂e, kWh and other '
            "units, standard names and version numbers (GHG Protocol, CEA, DEFRA, IPCC, WRI, "
            "WBCSD, FY, v20, AR6) exactly as written. Keep the leading or trailing spaces and "
            "punctuation that act as separators. Each value is one line of plain text.",
            "directionHigher, directionLower and directionUnchanged must read differently from "
            "each other.",
            *(
                [
                    "A previous translation of these labels was rejected. The user JSON lists each "
                    "rejected label under rejected, with the translation and the problem found. "
                    "Translate it again and fix the problem."
                ]
                if retry
                else []
            ),
        ]
    )
    payload: dict[str, Any] = {"englishLabels": {key: LABELS_EN[key] for key in keys}}
    if retry:
        payload["rejected"] = rejected
    return model.generate_json(
        system=system,
        input=json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        schema_name="ghg_word_report_labels",
        schema={
            "type": "object",
            "additionalProperties": False,
            "properties": {key: {"type": "string"} for key in keys},
            "required": list(keys),
        },
        timeout=ai.time_for_call(LABELS_TIMEOUT, deadline_at),
    )


def translate(locale: str, *, deadline_at: float = float("inf")) -> dict[str, str]:
    """The labels in `locale`; English for "en", without a model, or key by key on failure."""
    if locale == "en":
        return dict(LABELS_EN)
    model = ai.text_model()
    if model is None:
        return dict(LABELS_EN)
    with _lock:
        cached = _translations.get(locale)
    if cached:
        return dict(cached)

    accepted: dict[str, str] = {}
    pending: list[str] = list(KEYS)
    rejected: dict[str, dict[str, Any]] = {}
    for attempt in range(2):
        if not pending:
            break
        if attempt > 0 and ai.call_budget(LABELS_TIMEOUT, deadline_at) < ai.MIN_RETRY:
            break
        try:
            returned = _request(model, locale, pending, rejected, deadline_at)
        except Exception as error:
            log.warning("word_labels_failed", locale=locale, error=type(error).__name__)
            break
        if not isinstance(returned, dict):
            returned = {}
        problems = label_problems({**returned, **accepted}, pending)
        rejected = {}
        for key in pending:
            if key in problems:
                rejected[key] = {"translation": returned.get(key), "problem": problems[key]}
            else:
                accepted[key] = returned[key]
        pending = [key for key in pending if key in rejected]

    if pending:
        log.warning(
            "word_labels_kept_in_english",
            locale=locale,
            keys={
                key: rejected.get(key, {}).get("problem", "no translation received")
                for key in pending
            },
        )
    out = {key: accepted.get(key, LABELS_EN[key]) for key in KEYS}
    if not pending:
        with _lock:
            _translations[locale] = out
    return dict(out)
