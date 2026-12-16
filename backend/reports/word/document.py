"""The client-ready Word report, A4 portrait (`reports.md`, "GHG client-ready Word"; today's
generate-ghg-client-ready-docx.ts).

- The cover is its own section: one full-page image, no header, footer or page border. Every other
  page has the border, the header "<organization> ⇥ GHG Emissions Report | <years>" and the page
  number at the right of the footer.
- The contents link to bookmarks on the headings and carry no page numbers.
- Results tables give the label column 55, 44, 36 or 36 % for 1 to 4 years; when the values need
  more room than that leaves the labels, under 2,100 twips is an error, as today.
- Figures are shown with 2 places; "—" is not reported, † partly reported, "*" a partial year.
- Poppins is named, not embedded (ADR 0020); Japanese, Chinese and Hindi name a script font too.
"""

import io
import json
import math
import re
from collections.abc import Callable, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, localcontext
from typing import Final

from django.utils import timezone
from docx import Document as new_document
from docx.document import Document
from docx.enum.section import WD_SECTION_START
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from docx.section import Section
from docx.shared import Twips

from ghg.totals.rows import EXACT
from reports.client_ready import KOLKATA, PresentationData, SourceValue, YearReport
from reports.numbers import format_report_number, two_places
from reports.summary import PROTOCOL_SCOPE
from reports.word import chart, ooxml
from reports.word.cover import Cover, Palette
from reports.word.evidence import NOT_REPORTED, PARTIAL, REPORTED, ZERO, Evidence, WordYear
from reports.word.labels import LABELS_EN, Labels, category_label, format_label
from reports.word.narratives import NarrativeResult, js_length, scope_comparisons
from reports.word.ooxml import NONE, Edge, Element, Font, Spacing

CONTENT_TYPE: Final = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
CONTENT_WIDTH: Final = 9921
PAGE_WIDTH: Final = 11906
PAGE_HEIGHT: Final = 16838
EMU_PER_TWIP: Final = 635
MIN_LABEL_WIDTH: Final = 2100
FONT: Final = "Poppins"
# Poppins covers neither CJK nor Devanagari; these ship with Word, so they are named.
SCRIPT_FONTS: Final = {
    "ja": ("Yu Gothic", "Nirmala UI"),
    "zh": ("Microsoft YaHei", "Nirmala UI"),
    "hi": ("Yu Gothic", "Nirmala UI"),
}
DASH: Final = "—"
TCO2E: Final = "tCO₂e"
TOO_WIDE: Final = "A report value is too wide for a readable Word comparison table."
CHARACTER_WIDTHS: Final = {
    "0": 0.652, "1": 0.376, "2": 0.575, "3": 0.605, "4": 0.677,
    "5": 0.65, "6": 0.637, "7": 0.546, "8": 0.648, "9": 0.63,
    ",": 0.287, ".": 0.282, "-": 0.58, " ": 0.298, "₂": 0.575,
    "&": 0.798, "(": 0.477, ")": 0.477, "/": 0.476,
    "A": 0.737, "B": 0.659, "C": 0.772, "D": 0.727, "E": 0.541, "F": 0.547, "G": 0.778,
    "H": 0.731, "I": 0.295, "J": 0.578, "K": 0.697, "L": 0.477, "M": 0.918, "N": 0.752,
    "O": 0.786, "P": 0.624, "Q": 0.788, "R": 0.652, "S": 0.615, "T": 0.591, "U": 0.705,
    "V": 0.73, "W": 1.052, "X": 0.715, "Y": 0.671, "Z": 0.596,
    "a": 0.679, "b": 0.679, "c": 0.607, "d": 0.679, "e": 0.62, "f": 0.36, "g": 0.679,
    "h": 0.674, "i": 0.295, "j": 0.294, "k": 0.618, "l": 0.295, "m": 1.059, "n": 0.674,
    "o": 0.64, "p": 0.679, "q": 0.679, "r": 0.428, "s": 0.558, "t": 0.406, "u": 0.674,
    "v": 0.626, "w": 0.866, "x": 0.588, "y": 0.632, "z": 0.496,
}  # fmt: skip
SCOPE1_ORDER: Final = (
    "Stationary Combustion",
    "Mobile Combustion",
    "Fugitive Emissions",
    "Direct Emissions",
)
# GHG Protocol category number order.
SCOPE3_ORDER: Final = (
    "Purchased Goods & Services",
    "Capital Goods",
    "Fuel- and Energy-Related Activities",
    "Transmission & Distribution Losses",
    "Upstream Transportation & Distribution",
    "Waste Generated in Operations",
    "Business Travel",
    "Employee Commuting",
    "Downstream Transportation & Distribution",
    "Use of Sold Products",
    "End-of-Life Treatment of Sold Products",
)
# `toLocaleDateString(<locale>, {timeZone: "Asia/Kolkata"})`; English uses en-GB.
DATE_FORMATS: Final = {
    "en": "{dd}/{mm}/{y}",
    "de": "{d}.{m}.{y}",
    "fr": "{dd}/{mm}/{y}",
    "es": "{d}/{m}/{y}",
    "it": "{d}/{m}/{y}",
    "nl": "{d}-{m}-{y}",
    "pt": "{dd}/{mm}/{y}",
    "pl": "{d}.{mm}.{y}",
    "sv": "{y}-{mm}-{dd}",
    "da": "{d}.{m}.{y}",
    "fi": "{d}.{m}.{y}",
    "ja": "{y}/{m}/{d}",
    "zh": "{y}/{m}/{d}",
    "hi": "{d}/{m}/{y}",
}


class TableTooWide(ValueError):
    pass


# Theme


@dataclass(frozen=True)
class Theme:
    font: Font
    accent: str
    heading: str
    header_fill: str
    rule: str = "D5DBE1"
    text: str = "1E293B"
    muted: str = "475569"


def _channels(color: str) -> list[int]:
    value = color.replace("#", "")
    return [int(value[i : i + 2], 16) for i in (0, 2, 4)]


def _hex(values: Sequence[float]) -> str:
    return "".join(f"{math.floor(v + 0.5):02X}" for v in values)


def _luminance(color: str) -> float:
    linear = [
        c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4
        for c in _channels(color)
    ]
    return linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722


def _contrast(first: str, second: str) -> float:
    a, b = _luminance(first), _luminance(second)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def mix(first: str, second: str) -> str:
    return _hex([(a + b) / 2 for a, b in zip(_channels(first), _channels(second), strict=True)])


def _readable_on_white(color: str) -> str:
    value = color.replace("#", "").upper()
    while _contrast(value, "FFFFFF") < 4.5:
        value = "".join(f"{math.floor(c * 0.9):02X}" for c in _channels(value))
    return value


def theme_for(palette: Palette, locale: str) -> Theme:
    scripts = SCRIPT_FONTS.get(locale)
    return Theme(
        font=Font(FONT, scripts[0], scripts[1]) if scripts else Font(FONT, FONT, FONT),
        accent=palette.accent.replace("#", "").upper(),
        heading=_readable_on_white(palette.dark),
        header_fill=_readable_on_white(palette.title),
    )


# Widths


def allocate(weights: Sequence[float], total: int = CONTENT_WIDTH) -> list[int]:
    whole = sum(weights)
    widths = [math.floor((w / whole) * total) for w in weights]
    widths[-1] += total - sum(widths)
    return widths


def _round(value: float) -> int:
    """`Math.round`."""
    return math.floor(value + 0.5)


def text_width(text: str, size: float) -> float:
    return sum(CHARACTER_WIDTHS.get(char, 0.7) * size for char in text)


def column_width(texts: Sequence[str]) -> int:
    return math.ceil(max(text_width(t, 9) for t in texts) * 20) + 200


def year_header(year: YearReport) -> str:
    return year.label if year.is_complete else f"{year.label}*"


def results_widths(
    years: Sequence[YearReport], displays: Sequence[str], preferred_label: float = 0
) -> list[int]:
    """Values never wrap, so year columns keep room for the widest one; the label columns take any
    spare room up to what they prefer and wrap inside the rest."""
    label_weight = (55, 44, 36, 36)[len(years) - 1]
    widths = allocate([label_weight, *[(100 - label_weight) / len(years)] * len(years)])
    widest = max(text_width(t, 9) for t in [*displays, *(year_header(y) for y in years)])
    # 6pt of slack covers rounding in the measured advances.
    year_width = math.ceil((widest + 6) * 20) + 200
    label = min(max(widths[0], preferred_label), CONTENT_WIDTH - year_width * len(years))
    if label == widths[0]:
        return widths
    # Below 700 twips per label column even short words split mid-word.
    if label < MIN_LABEL_WIDTH:
        raise TableTooWide(TOO_WIDE)
    label = int(label)
    return [label, *allocate([1] * len(years), CONTENT_WIDTH - label)]


# Source names


def scope1_category(source: SourceValue) -> str:
    name = source.name.lower()
    if "stationary combustion" in name:
        return "Stationary Combustion"
    if re.search(r"mobile combustion|\bfleet\b|\btruck\b|\bvehicle", name, re.ASCII):
        return "Mobile Combustion"
    if re.search("refrigerant|fugitive", name):
        return "Fugitive Emissions"
    return {
        "Q1": "Stationary Combustion",
        "Q2": "Mobile Combustion",
        "Q3": "Fugitive Emissions",
    }.get(source.question_code, "Direct Emissions")


_S: Final = "[\\s\u00a0\ufeff]"


def normalize_source_label(raw: str) -> str:
    """Today's `normalizeSourceLabel`: prefixes dropped, known names spelled out (each once)."""
    if not raw:
        return "Operational Activity"
    clean = raw
    for pattern, repl in (
        (rf"^Scope{_S}*[123]({_S}*\(GHG Protocol\))?{_S}*-{_S}*", ""),
        (rf"^Stationary Combustion{_S}*-{_S}*", ""),
        (rf"^Mobile Combustion{_S}*-{_S}*", ""),
        (rf"^Fugitive Emissions{_S}*-{_S}*", ""),
        (rf"{_S}*-{_S}*country{_S}+", " — "),
        (rf"{_S}*-{_S}*grid{_S}+", " — Grid "),
    ):
        clean = re.sub(pattern, repl, clean, count=1, flags=re.IGNORECASE)
    clean = re.sub(f"{_S}+", " ", clean).strip()
    for pattern, repl in (
        ("diesel and furnace oil", "Diesel & Furnace Oil"),
        ("furnace oil", "Furnace Oil"),
        ("natural gas", "Natural Gas"),
        ("purchased electricity", "Purchased Grid Electricity"),
        ("refrigerant refilling", "Refrigerant Gas Top-Ups"),
        ("employee commuting", "Employee Commuting"),
        ("business travel", "Business Travel"),
        ("purchased goods and services", "Purchased Goods & Services"),
        ("capital goods", "Capital Goods"),
        ("waste generated in operations", "Waste Generated in Operations"),
    ):
        clean = re.sub(pattern, repl, clean, count=1, flags=re.IGNORECASE)
    if clean == clean.lower():
        clean = re.sub(r"\b\w", lambda m: m[0].upper(), clean, flags=re.ASCII)
    return clean


def scope3_category(raw: str) -> str:
    """Today's `formatScope3CategorySummary`."""
    clean = re.sub(
        rf"^Scope 3{_S}*(\(GHG Protocol\){_S}*)?-{_S}*", "", raw, count=1, flags=re.IGNORECASE
    ).strip()
    prefix = re.split(rf"{_S}*-{_S}*", clean)[0].strip()
    for pattern, name in (
        ("^purchased goods", "Purchased Goods & Services"),
        ("^employee commut", "Employee Commuting"),
        ("^business travel", "Business Travel"),
        ("^transmission.*distribution", "Transmission & Distribution Losses"),
        ("^waste", "Waste Generated in Operations"),
        ("^upstream", "Upstream Transportation & Distribution"),
        ("^downstream", "Downstream Transportation & Distribution"),
        ("^water supply", "Water Supply"),
        ("^water treatment", "Water Treatment"),
        ("^hotel", "Hotel Accommodation"),
        ("^food", "Food Consumption"),
        ("^fuel.*energy.*related", "Fuel- and Energy-Related Activities"),
        ("^capital goods", "Capital Goods"),
        ("^end of life", "End-of-Life Treatment of Sold Products"),
        ("^use of sold", "Use of Sold Products"),
    ):
        if re.search(pattern, prefix, re.IGNORECASE):
            return name
    return normalize_source_label(prefix)


def _total(values: Sequence[Decimal]) -> Decimal:
    with localcontext(EXACT):
        return sum(values, Decimal(0))


def hotspots(data: PresentationData) -> list[tuple[str, Decimal]]:
    """The fact sheet's five largest sources of the latest year, not-reported sources left out:
    each Scope 1 source, purchased electricity as one, Scope 3 by category."""
    if not data.years:
        return []
    latest = data.years[-1]
    key3 = PROTOCOL_SCOPE if data.organization.scope3_selection == "ghg_protocol" else "3"
    spots: list[tuple[str, Decimal]] = []
    grid: list[Decimal] = []
    categories: dict[str, list[Decimal]] = {}
    for s in latest.sources:
        if s.emission_status == NOT_REPORTED or s.is_avoided or s.emission <= 0:
            continue
        if s.scope == "1":
            spots.append((normalize_source_label(s.name), s.emission))
        elif s.scope == "2":
            grid.append(s.emission)
        elif s.scope == key3:
            categories.setdefault(scope3_category(s.name), []).append(s.emission)
    grid_total = _total(grid)
    if grid_total > 0:
        spots.append(("Purchased Grid Electricity", grid_total))
    ranked = sorted(
        ((name, _total(values)) for name, values in categories.items()),
        key=lambda item: item[1],
        reverse=True,
    )
    spots.extend(ranked)
    return sorted(spots, key=lambda item: item[1], reverse=True)[:5]


def scope1_description(sources: Sequence[SourceValue], labels: Labels) -> str:
    active = [
        s
        for s in sources
        if s.scope == "1"
        and not s.is_avoided
        and s.emission_status != NOT_REPORTED
        and s.emission > 0
    ]
    if not active:
        if any(
            s.scope == "1" and not s.is_avoided and s.emission_status != NOT_REPORTED
            for s in sources
        ):
            return labels["scope1NoPositive"]
        return labels["scope1NoSources"]
    fuels: dict[str, list[Decimal]] = {}
    mobile: list[Decimal] = []
    fugitive: list[Decimal] = []
    other: list[Decimal] = []
    for s in active:
        raw = s.name.lower()
        category = scope1_category(s)
        if category == "Fugitive Emissions":
            fugitive.append(s.emission)
        elif category == "Mobile Combustion":
            mobile.append(s.emission)
        elif category == "Direct Emissions":
            other.append(s.emission)
        else:
            fuel = labels["fuelFacility"]
            for words, key in (
                (("diesel",), "fuelDiesel"),
                (("furnace oil", "fuel oil"), "fuelFurnaceOil"),
                (("lpg", "propane"), "fuelLpg"),
                (("cng", "compressed natural gas"), "fuelCng"),
                (("natural gas", "png"), "fuelNaturalGas"),
                (("butane",), "fuelButane"),
                (("petrol", "gasoline"), "fuelPetrol"),
                (("coal", "coke"), "fuelCoal"),
                (("biomass", "briquette", "wood"), "fuelBiomass"),
            ):
                if any(word in raw for word in words):
                    fuel = labels[key]
                    break
            fuels.setdefault(fuel, []).append(s.emission)
    fuel_totals = {fuel: _total(values) for fuel, values in fuels.items()}
    sorted_fuels = [f for f, _ in sorted(fuel_totals.items(), key=lambda i: i[1], reverse=True)]
    stationary = _total(list(fuel_totals.values()))
    components: list[tuple[str, Decimal]] = []
    if stationary > 0:
        components.append(
            (
                format_label(
                    labels["scope1Stationary"],
                    {"fuels": labels["listSeparator"].join(sorted_fuels)},
                ),
                stationary,
            )
        )
    for values, key in (
        (mobile, "scope1Mobile"),
        (fugitive, "scope1Fugitive"),
        (other, "scope1Other"),
    ):
        if _total(values) > 0:
            components.append((labels[key], _total(values)))
    components.sort(key=lambda c: c[1], reverse=True)
    if not components:
        return labels["scope1Fallback"]
    return labels["componentSeparator"].join(text for text, _ in components)


# Result metrics


@dataclass(frozen=True)
class Metric:
    value: Decimal | None
    status: str


def metric_display(value: Decimal | None, status: str | None) -> str:
    if value is None or status == NOT_REPORTED:
        return DASH
    return f"{two_places(value)}{' (partial)' if status == PARTIAL else ''}"


def _cut_partial(text: str, replacement: str = "") -> str:
    return text[: -len(" (partial)")] + replacement if text.endswith(" (partial)") else text


def sum_sources(
    sources: Sequence[SourceValue],
    read: Callable[[SourceValue], Decimal | None],
    is_partial: Callable[[SourceValue], bool] = lambda _: False,
) -> Metric:
    known = [s for s in sources if read(s) is not None]
    if not known:
        return Metric(None, NOT_REPORTED)
    values = [v for v in (read(s) for s in known) if v is not None]
    value = _total(values)
    if len(known) < len(sources) or any(is_partial(s) for s in known):
        status = PARTIAL
    elif value == 0 and all(v == 0 for v in values):
        status = ZERO
    else:
        status = REPORTED
    return Metric(value, status)


@dataclass
class SourceGroup:
    category: str
    subcategory: str
    unit: str
    by_year: dict[int, list[SourceValue]] = field(default_factory=dict)
    activity: dict[int, Metric] = field(default_factory=dict)
    emission: dict[int, Metric] = field(default_factory=dict)


def _emission_of(source: SourceValue) -> Decimal | None:
    return None if source.emission_status == NOT_REPORTED else source.emission


def _activity_of(source: SourceValue) -> Decimal | None:
    return source.activity_value


def source_groups(
    scope: str, years: Sequence[YearReport], key3: str, localize: Callable[[str], str]
) -> list[SourceGroup]:
    """Sources by category, subcategory (Scope 1) and unit, with each year's activity and
    emission; groups with no reported emission are left out; known categories first."""
    groups: dict[str, SourceGroup] = {}
    for year in years:
        for source in year.sources:
            if scope == "avoided":
                if not (source.is_avoided or source.question_code == "Q19"):
                    continue
            elif source.is_avoided or source.scope != (key3 if scope == "3" else scope):
                continue
            stripped = re.sub(
                rf"^Scope{_S}*\d(?:{_S}*\(GHG Protocol\))?{_S}*-{_S}*",
                "",
                source.name,
                count=1,
                flags=re.IGNORECASE,
            )
            name = normalize_source_label(stripped.split(" - ")[0])
            if scope == "1":
                raw_category = scope1_category(source)
            elif scope == "3":
                raw_category = scope3_category(source.name)
            elif scope == "2" and name == "Purchased Grid Electricity":
                raw_category = "Purchased Electricity (Location Based)"
            else:
                raw_category = name
            category = localize(raw_category)
            subcategory = normalize_source_label(source.name) if scope == "1" else ""
            unit = (source.activity_label or "").strip() or DASH
            key = json.dumps([category, subcategory, unit], ensure_ascii=False)
            group = groups.setdefault(key, SourceGroup(category, subcategory, unit))
            group.by_year.setdefault(year.start_year, []).append(source)
    for group in groups.values():
        for year in years:
            rows = group.by_year.get(year.start_year, [])
            group.activity[year.start_year] = sum_sources(rows, _activity_of)
            group.emission[year.start_year] = sum_sources(
                rows, _emission_of, lambda s: s.emission_status == PARTIAL
            )
    reported = [g for g in groups.values() if any(m.value is not None for m in g.emission.values())]
    known = [
        localize(c)
        for c in (SCOPE1_ORDER if scope == "1" else SCOPE3_ORDER if scope == "3" else ())
    ]
    categories = list(dict.fromkeys(g.category for g in reported))

    def rank(category: str) -> int:
        return (
            known.index(category) if category in known else len(known) + categories.index(category)
        )

    return sorted(reported, key=lambda g: rank(g.category))


# The document


@dataclass
class Builder:
    theme: Theme
    blocks: list[Element] = field(default_factory=list)
    bookmark_id: int = 0
    table_number: int = 0

    # Text

    def runs(
        self, text: str, *, size: int = 18, color: str | None = None, bold: bool = False
    ) -> list[Element]:
        return ooxml.text_runs(text, self.theme.font, size, color or self.theme.text, bold=bold)

    def heading(self, text: str, anchor: str, *, level: int, page_break: bool = False) -> Element:
        self.bookmark_id += 1
        run = ooxml.run(
            text, self.theme.font, 28 if level == 1 else 24, self.theme.heading, bold=True
        )
        return ooxml.paragraph(
            ooxml.bookmark(self.bookmark_id, anchor, [run]),
            style=f"Heading{level}",
            keep_next=True,
            widow_control=True,
            page_break_before=page_break,
            spacing=Spacing(240, 120, 240),
        )

    def para(
        self,
        text: str,
        *,
        after: int = 120,
        color: str | None = None,
        align: str = "both",
        keep_next: bool = False,
    ) -> Element:
        return ooxml.paragraph(
            self.runs(text, color=color),
            align=align,
            widow_control=True,
            keep_next=keep_next,
            spacing=Spacing(None, after, 288),
        )

    def narrative(self, text: str | Sequence[str]) -> list[Element]:
        paragraphs = re.split(r"\n\n+", text) if isinstance(text, str) else list(text)
        return [self.para(p.strip()) for p in paragraphs if p.strip()]

    def bullet(self, text: str, bold_prefix: str | None = None) -> Element:
        theme = self.theme
        return ooxml.paragraph(
            [
                ooxml.run("•\t", theme.font, 18, theme.heading, bold=True),
                *(self.runs(bold_prefix, bold=True) if bold_prefix else []),
                *self.runs(text),
            ],
            align="both",
            spacing=Spacing(None, 60, 276),
            indent=(360, 240),
            tabs=[("left", 360, None)],
        )

    def caption(self, text: str) -> Element:
        return ooxml.paragraph(
            self.runs(text, bold=True, color=self.theme.heading),
            align="left",
            keep_next=True,
            spacing=Spacing(None, 60, 264),
        )

    def table_caption(self, labels: Labels, text: str) -> Element:
        self.table_number += 1
        return self.caption(
            format_label(labels["tableCaption"], {"n": self.table_number, "text": text})
        )

    def separator(self) -> Element:
        return ooxml.paragraph(
            [ooxml.run("", self.theme.font, 2, self.theme.text)],
            spacing=Spacing(0, 0, 120, "exact"),
        )

    # Tables

    def header_cell(
        self, text: str, pct: float, align: str = "center", *, results: bool = False
    ) -> Element:
        theme = self.theme
        pad = 100 if results else 120
        return ooxml.cell(
            [
                ooxml.paragraph(
                    self.runs(text, bold=True, color=theme.heading),
                    align=align,
                    keep_next=results,
                    spacing=Spacing(0, 0, 264),
                )
            ],
            _round(CONTENT_WIDTH * pct / 100),
            bottom=Edge("single", 12, theme.heading),
            margins=(90, pad, 90, pad),
            valign="bottom",
        )

    def body_cell(
        self,
        text: str,
        pct: float,
        *,
        align: str = "right",
        total: bool = False,
        results: bool = False,
        partial: bool = False,
        keep_next: bool = False,
        span: int | None = None,
        vmerge: str | None = None,
    ) -> Element:
        theme = self.theme
        color = theme.heading if total else theme.text
        runs = self.runs(text, bold=total, color=color)
        if partial:
            runs.append(ooxml.run("†", theme.font, 18, color, bold=total, vertical="superscript"))
        pad = 100 if results else 120
        edges = (
            {"top": Edge("single", 8, theme.heading), "bottom": Edge("single", 12, theme.heading)}
            if total
            else {"top": NONE, "bottom": Edge("single", 4, theme.rule)}
        )
        return ooxml.cell(
            [
                ooxml.paragraph(
                    runs,
                    align=align,
                    keep_next=results and keep_next,
                    spacing=Spacing(0, 0, 264),
                )
            ],
            _round(CONTENT_WIDTH * pct / 100),
            **edges,
            margins=(85, pad, 85, pad),
            valign="center",
            span=span,
            vmerge=vmerge,
        )

    def table(self, weights: Sequence[float], rows: Sequence[Element]) -> Element:
        return ooxml.table(allocate(weights), rows, CONTENT_WIDTH)

    def tables(self, weights: Sequence[float], rows: Sequence[Element]) -> list[Element]:
        """Long tables are cut every 100 rows, header repeated, with a separating paragraph that
        keeps Word from merging them back."""
        if len(rows) <= 101:
            return [self.table(weights, rows)]
        out: list[Element] = []
        offset = 1
        while offset < len(rows):
            end = len(rows) if len(rows) - offset <= 101 else offset + 100
            if out:
                out.append(
                    ooxml.paragraph(
                        [ooxml.run("", self.theme.font, 2, self.theme.text)],
                        spacing=Spacing(0, 0, 1),
                    )
                )
            out.append(self.table(weights, [deepcopy(rows[0]), *rows[offset:end]]))
            offset = end
        return out

    def callout(self, text: str, title: str | None = None) -> Element:
        theme = self.theme
        lines = text.split("\n")
        children = [
            *(
                [
                    ooxml.paragraph(
                        self.runs(title, bold=True, color=theme.heading),
                        keep_next=True,
                        spacing=Spacing(None, 60, 264),
                    )
                ]
                if title
                else []
            ),
            *(
                self.para(line, after=0 if i == len(lines) - 1 else 60)
                for i, line in enumerate(lines)
            ),
        ]
        cell = ooxml.cell(
            children,
            CONTENT_WIDTH,
            left=Edge("single", 24, theme.heading),
            margins=(40, 180, 40, 0),
        )
        return self.table([1], [ooxml.row([cell])])


def heading_anchor(text: str) -> str:
    return ("ghg_" + re.sub(r"^_|_$", "", re.sub(r"[^a-z0-9]+", "_", text.lower())))[:40]


def sign_date(locale: str, now: datetime | None = None) -> str:
    at = (now or timezone.now()).astimezone(KOLKATA)
    return DATE_FORMATS.get(locale, DATE_FORMATS["en"]).format(
        d=at.day, dd=f"{at.day:02d}", m=at.month, mm=f"{at.month:02d}", y=at.year
    )


def render(
    data: PresentationData,
    evidence: Evidence,
    narrative: NarrativeResult,
    cover: Cover,
    locale: str,
    *,
    now: datetime | None = None,
) -> bytes:
    """The .docx bytes. Raises TableTooWide when a results table cannot fit."""
    theme = theme_for(cover.palette, locale)
    b = Builder(theme)
    content = narrative.content
    labels = narrative.labels
    comparisons = scope_comparisons(evidence, labels)

    def scope_name(n: str) -> str:
        return format_label(labels["scopeName"], {"n": n})

    def localize(name: str) -> str:
        return category_label(labels, name)

    def heading(key: str, prefix: str = "") -> tuple[str, str]:
        # Anchors come from the English text so they stay valid ASCII in every language.
        return prefix + labels[key], heading_anchor(prefix + LABELS_EN[key])

    h = {
        "toc": heading("tocHeading"),
        "executiveSummary": heading("executiveSummaryHeading"),
        "introduction": heading("introductionHeading", "1. "),
        "purposeObjectives": heading("purposeObjectivesHeading", "2. "),
        "purpose": heading("purposeHeading", "2.1 "),
        "objectives": heading("objectivesHeading", "2.2 "),
        "boundaryLocations": heading("boundaryLocationsHeading", "3. "),
        "boundary": heading("boundaryHeading", "3.1 "),
        "facilities": heading("facilitiesHeading", "3.2 "),
        "standardsMethodology": heading("standardsMethodologyHeading", "4. "),
        "standards": heading("standardsHeading", "4.1 "),
        "scopesCovered": heading("scopesCoveredHeading", "4.2 "),
        "methodology": heading("methodologyHeading", "4.3 "),
        "results": heading("resultsHeading", "5. "),
        "scope1": heading("scope1Title", "5.1 "),
        "scope2": heading("scope2Title", "5.2 "),
        "scope3": heading("scope3Title", "5.3 "),
        "conclusion": heading("conclusionHeading", "6. "),
        "reviewMechanism": heading("reviewMechanismHeading"),
    }

    def h1(key: str, page_break: bool = False) -> Element:
        return b.heading(*h[key], level=1, page_break=page_break)

    def h2(key: str) -> Element:
        return b.heading(*h[key], level=2)

    org = data.organization
    org_name = org.name.strip() or "The Organization"
    key3 = PROTOCOL_SCOPE if org.scope3_selection == "ghg_protocol" else "3"
    years = list(data.years)
    base, latest = years[0], years[-1]
    has_solar = any(
        y.avoided_emission > 0 or any(s.is_avoided or s.question_code == "Q19" for s in y.sources)
        for y in years
    )
    by_year = {y.start_year: y for y in evidence.years}
    latest_ev = by_year.get(latest.start_year)
    consecutive = all(
        i == 0 or y.start_year == years[i - 1].start_year + 1 for i, y in enumerate(years)
    )
    year_span = (
        format_label(labels["yearSpan"], {"first": base.label, "last": latest.label})
        if len(years) > 1 and consecutive
        else ", ".join(y.label for y in years)
    )

    # Contents
    toc_groups = [
        ["executiveSummary"],
        ["introduction"],
        ["purposeObjectives", "purpose", "objectives"],
        ["boundaryLocations", "boundary", "facilities"],
        ["standardsMethodology", "standards", "scopesCovered", "methodology"],
        ["results", "scope1", "scope2", "scope3"],
        ["conclusion", "reviewMechanism"],
    ]
    toc: list[Element] = [h1("toc")]
    for main, *subs in toc_groups:
        for key, is_main in [(main, True), *((s, False) for s in subs)]:
            text, anchor = h[key]
            toc.append(
                ooxml.paragraph(
                    [
                        ooxml.internal_link(
                            anchor,
                            [
                                ooxml.run(
                                    text,
                                    theme.font,
                                    18,
                                    theme.heading if is_main else theme.text,
                                    bold=is_main,
                                )
                            ],
                        )
                    ],
                    keep_next=is_main,
                    spacing=Spacing(160 if is_main else 0, 80 if is_main else 60, 264),
                    indent=None if is_main else (360, 0),
                )
            )

    # Executive summary
    def latest_value(display: str | None, status: str | None) -> str:
        if status == NOT_REPORTED or display is None:
            return labels["notSeparatelyReported"]
        if status == ZERO:
            return format_label(labels["valueReportedZero"], {"value": display})
        if status == PARTIAL:
            return format_label(labels["valuePartialSourceData"], {"value": display})
        return f"{display} {TCO2E}"

    latest_solar = any(
        s.is_avoided or s.question_code == "Q19" or "solar" in s.name.lower()
        for s in latest.sources
    )
    hotspot_texts = [f"{name} ({two_places(value)} {TCO2E})" for name, value in hotspots(data)]
    partial_periods = [f"{y.label} ({y.period_label})" for y in years if not y.is_complete]
    partial_coverage = (
        format_label(labels["partialCoverage"], {"periods": "; ".join(partial_periods)})
        if partial_periods
        else labels["noPartialCoverage"]
    )
    site_count = len(data.sites)
    site_coverage = (
        labels["siteCoverageNone"]
        if not site_count
        else labels["siteCoverageOne"]
        if site_count == 1
        else format_label(labels["siteCoverageMany"], {"count": site_count})
    )
    latest_period = f"{latest.label} ({latest.period_label})"
    latest_scope = {s: (latest_ev.scope(s) if latest_ev else None) for s in ("1", "2", "3")}
    amounts = "; ".join(
        f"{scope_name(s)}: "
        + latest_value(
            getattr(latest_scope[s], "display", None),
            getattr(latest_scope[s], "status", None),
        )
        for s in ("1", "2", "3")
    )
    gross_text = latest_value(
        latest_ev.gross_display if latest_ev else None,
        latest_ev.gross_status if latest_ev else None,
    )
    summary_metrics = format_label(
        labels["summaryMetrics"],
        {
            "period": latest_period,
            "gross": gross_text,
            "amounts": amounts,
            "coverage": year_span,
            "siteCoverage": site_coverage,
            "partialCoverage": partial_coverage,
        },
    )
    hotspot_text = (
        format_label(
            labels["hotspots"], {"year": latest.label, "hotspots": "; ".join(hotspot_texts)}
        )
        if hotspot_texts
        else format_label(labels["noHotspots"], {"year": latest.label})
    )
    avoided_missing = latest_ev is not None and latest_ev.avoided_status == NOT_REPORTED
    avoided_value = latest_value(
        latest_ev.avoided_display if latest_ev else None,
        latest_ev.avoided_status if latest_ev else None,
    )
    avoided_text = (
        (labels["avoidedSolarNotReported"] if latest_solar else labels["avoidedNotReported"])
        if avoided_missing
        else format_label(labels["avoidedValue"], {"value": avoided_value})
    )
    sources_and_avoided = format_label(
        labels["sourcesAndAvoided"], {"hotspots": hotspot_text, "avoided": avoided_text}
    )
    partial_comparison = any(
        not y.is_complete or any(s.status in (PARTIAL, NOT_REPORTED) for s in y.scopes)
        for y in evidence.years
    )
    comparison_context = (
        labels["comparisonSinglePeriod"]
        if len(years) < 2
        else labels["comparisonPartialData"]
        if partial_comparison
        else format_label(
            labels["comparisonEndpointsNote"], {"first": base.label, "last": latest.label}
        )
    )
    conclusion_avoided = (
        (
            labels["conclusionAvoidedSolarNotReported"]
            if latest_solar
            else labels["conclusionAvoidedNotReported"]
        )
        if avoided_missing
        else format_label(labels["conclusionAvoidedValue"], {"value": avoided_value})
    )
    interpretation = format_label(
        labels["conclusionInterpretation"],
        {"context": comparison_context, "avoided": conclusion_avoided},
    )

    def card_value(value: Decimal | None, status: str | None) -> str:
        return _cut_partial(metric_display(value, status), labels["partialSuffix"])

    cards = [
        (
            labels["cardGross"],
            card_value(
                latest_ev.gross_value if latest_ev else None,
                latest_ev.gross_status if latest_ev else None,
            ),
            format_label(labels["cardSubtitleYear"], {"year": latest.label}),
        )
    ]
    for s in ("1", "2", "3"):
        metric = latest_scope[s]
        if (
            metric is not None
            and metric.value is not None
            and metric.status not in (NOT_REPORTED, PARTIAL)
            and latest_ev is not None
            and latest_ev.gross_status not in (NOT_REPORTED, PARTIAL)
            and latest_ev.gross_value is not None
            and latest_ev.gross_value > 0
        ):
            with localcontext(EXACT) as ctx:
                ctx.prec = 60
                ratio = metric.value / latest_ev.gross_value * 100
            share = format_label(
                labels["cardShareOfTotal"],
                {"percent": format_report_number(ratio, max_decimals=1, min_decimals=1)},
            )
        else:
            share = labels["cardShareUnavailable"]
        cards.append(
            (
                scope_name(s).upper(),
                card_value(metric.value if metric else None, metric.status if metric else None),
                format_label(labels["cardSubtitleShare"], {"share": share}),
            )
        )
    columns = (
        2
        if any(js_length(v) * 12 * 0.6 + 6 > (CONTENT_WIDTH / 4 - 200) / 20 for _, v, _ in cards)
        else 4
    )
    card_widths = allocate([1] * columns)
    card_rows = []
    for offset in range(0, len(cards), columns):
        cells = []
        for index, (title, value, subtitle) in enumerate(cards[offset : offset + columns]):
            cells.append(
                ooxml.cell(
                    [
                        ooxml.paragraph(
                            [ooxml.run(title, theme.font, 18, theme.muted, bold=True)],
                            align="center",
                            spacing=Spacing(None, 30, 264),
                        ),
                        ooxml.paragraph(
                            [ooxml.run(value, theme.font, 24, theme.heading, bold=True)],
                            align="center",
                            spacing=Spacing(None, 30, 264),
                        ),
                        ooxml.paragraph(
                            b.runs(subtitle, color=theme.muted),
                            align="center",
                            spacing=Spacing(None, 0, 264),
                        ),
                    ],
                    card_widths[index],
                    top=Edge("single", 4, theme.rule)
                    if offset
                    else Edge("single", 12, theme.heading),
                    bottom=Edge("single", 4, theme.rule),
                    left=Edge("single", 4, theme.rule) if index else NONE,
                    margins=(120, 100, 120, 100),
                )
            )
        card_rows.append(ooxml.row(cells, cant_split=True))

    executive = [
        h1("executiveSummary", True),
        *b.narrative(content.executive_summary),
        b.table([1] * columns, card_rows),
        b.separator(),
        b.para(summary_metrics),
        b.para(sources_and_avoided),
    ]

    # 1 and 2
    intro = [
        h1("introduction", True),
        *b.narrative(content.introduction),
        h1("purposeObjectives"),
        h2("purpose"),
        b.para(format_label(labels["purposeText"], {"org": org_name})),
        h2("objectives"),
        b.para(format_label(labels["objectivesIntro"], {"org": org_name})),
        *(
            b.bullet(labels[k])
            for k in (
                "objectiveQuantify",
                "objectiveTrack",
                "objectiveIdentify",
                "objectiveSupport",
            )
        ),
    ]

    # 3
    facility_rows = [
        ooxml.row(
            [
                b.header_cell(labels["facilitiesUnitHeader"], 40, "left"),
                b.header_cell(labels["facilitiesAddressHeader"], 60, "left"),
            ],
            header=True,
        ),
        ooxml.row(
            [
                b.body_cell(labels["registeredOffice"], 40, align="left"),
                b.body_cell(org.address or labels["corporateAddressFallback"], 60, align="left"),
            ]
        ),
        *(
            ooxml.row(
                [
                    b.body_cell(site.name, 40, align="left"),
                    b.body_cell(
                        site.address or labels["facilityAddressFallback"], 60, align="left"
                    ),
                ]
            )
            for site in data.sites
        ),
    ]
    boundary = [
        h1("boundaryLocations", True),
        h2("boundary"),
        b.para(format_label(labels["boundaryText"], {"org": org_name})),
        b.para(labels["boundaryTableIntro"]),
        h2("facilities"),
        b.table_caption(labels, labels["facilitiesCaption"]),
        *b.tables([40, 60], facility_rows),
    ]

    # 4
    all_sources = [s for y in years for s in y.sources]
    scope1_text = scope1_description(all_sources, labels)
    scope2_text = labels["scope2DescriptionSolar"] if has_solar else labels["scope2Description"]
    scope3_totals: dict[str, list[Decimal]] = {}
    for y in years:
        for source in y.sources:
            if (
                source.scope == key3
                and not source.is_avoided
                and source.emission_status != NOT_REPORTED
                and source.emission > 0
            ):
                scope3_totals.setdefault(scope3_category(source.name), []).append(source.emission)
    ranked3 = sorted(
        ((name, _total(values)) for name, values in scope3_totals.items()),
        key=lambda item: item[1],
        reverse=True,
    )
    scope3_text = (
        labels["listSeparator"].join(localize(name) for name, _ in ranked3)
        if ranked3
        else labels["scope3DefaultCategories"]
    )
    definition_pct = [w * 100 / CONTENT_WIDTH for w in allocate([22, 78])]
    definition_rows = [
        ooxml.row(
            [
                b.header_cell(labels["scopeTableScopeHeader"], definition_pct[0], "left"),
                b.header_cell(labels["scopeTableCoverageHeader"], definition_pct[1], "left"),
            ],
            header=True,
            cant_split=True,
        ),
        *(
            ooxml.row(
                [
                    b.body_cell(label, definition_pct[0], align="left"),
                    b.body_cell(text, definition_pct[1], align="both"),
                ]
            )
            for label, text in (
                (
                    labels["scope1Title"],
                    format_label(labels["scopeRowDirect"], {"description": scope1_text}),
                ),
                (
                    labels["scope2Title"],
                    format_label(labels["scopeRowIndirect"], {"description": scope2_text}),
                ),
                (
                    labels["scope3Title"],
                    format_label(labels["scopeRowValueChain"], {"description": scope3_text}),
                ),
            )
        ),
    ]
    standards = [
        h1("standardsMethodology", True),
        h2("standards"),
        b.para(labels["standardsIntro"]),
        b.bullet(labels["standardCorporate"], "GHG Protocol Corporate Standard: "),
        b.bullet(labels["standardScope3"], "GHG Protocol Scope 3 Standard: "),
        b.bullet(labels["standardIso"], "ISO 14064-1:2018: "),
        h2("scopesCovered"),
        b.table_caption(labels, labels["scopesCoveredCaption"]),
        b.table([22, 78], definition_rows),
        h2("methodology"),
        b.para(labels["methodologyIntro"]),
        b.callout(
            f"{labels['equationText']}\n{labels['emissionFactorsText']}", labels["equationTitle"]
        ),
    ]

    # 5
    def summary_values(year: YearReport) -> list[Metric]:
        ev = by_year[year.start_year]
        return [
            *(Metric(ev.scope(s).value, ev.scope(s).status) for s in ("1", "2", "3")),
            Metric(ev.gross_value, ev.gross_status),
        ]

    def scope_metric(scope: str, ev: WordYear) -> Metric:
        if scope == "avoided":
            return Metric(ev.avoided_value, ev.avoided_status)
        return Metric(ev.scope(scope).value, ev.scope(scope).status)

    scopes = ("1", "2", "3", "avoided")
    scope_metrics = {
        scope: {y.start_year: scope_metric(scope, by_year[y.start_year]) for y in years}
        for scope in scopes
    }
    groups = {scope: source_groups(scope, years, key3, localize) for scope in scopes}

    def shown(metric: Metric) -> str:
        return _cut_partial(metric_display(metric.value, metric.status))

    def measured(metric: Metric) -> str:
        return _cut_partial(metric_display(metric.value, metric.status), "†")

    label_columns: dict[str, tuple[list[int], int, int, list[int]]] = {}
    for scope in scopes:
        scope_groups = groups[scope]

        def words(
            header: str,
            read: Callable[[SourceGroup], str],
            scope_groups: Sequence[SourceGroup] = scope_groups,
        ) -> list[str]:
            return [
                w for text in [header, *(read(g) for g in scope_groups)] for w in text.split(" ")
            ]

        unit = column_width([TCO2E, *(g.unit for g in scope_groups)])
        floors = [column_width(words(labels["headerCategory"], lambda g: g.category))]
        if scope == "1":
            floors.append(column_width(words(labels["headerSubcategory"], lambda g: g.subcategory)))
        label_columns[scope] = (
            results_widths(
                years,
                [
                    *(measured(m) for m in scope_metrics[scope].values()),
                    *(
                        measured(m)
                        for g in scope_groups
                        for m in (*g.activity.values(), *g.emission.values())
                    ),
                ],
                unit + sum(floors),
            ),
            unit,
            column_width(words(TCO2E, lambda g: g.unit)),
            floors,
        )
    summary_widths = results_widths(years, [measured(m) for y in years for m in summary_values(y)])
    widths = [w * 100 / CONTENT_WIDTH for w in summary_widths]
    partial_years = [y for y in years if not y.is_complete]

    def legend(statuses: Sequence[str]) -> list[Element]:
        notes = [
            *([labels["legendNotReported"]] if NOT_REPORTED in statuses else []),
            *([labels["legendReportedZero"]] if ZERO in statuses else []),
            *([labels["legendPartial"]] if PARTIAL in statuses else []),
            *(
                format_label(labels["legendPartialYear"], {"period": y.period_label})
                for y in partial_years
            ),
        ]
        if not notes:
            return [b.separator()]
        return [b.para(f"{'; '.join(notes)}.", align="left", color=theme.muted, after=120)]

    def results_header(
        headers: Sequence[str], label_pct: Sequence[float], year_pct: Sequence[float]
    ) -> Element:
        return ooxml.row(
            [
                *(
                    b.header_cell(
                        text,
                        label_pct[i],
                        "center" if text == labels["headerUnit"] else "left",
                        results=True,
                    )
                    for i, text in enumerate(headers)
                ),
                *(
                    b.header_cell(year_header(y), year_pct[i + 1], "right", results=True)
                    for i, y in enumerate(years)
                ),
            ],
            header=True,
            cant_split=True,
        )

    summary_rows = [results_header([labels["scopeTableScopeHeader"]], [widths[0]], widths)]
    for index, label in enumerate(
        [scope_name("1"), scope_name("2"), scope_name("3"), labels["totalGhgEmissions"]]
    ):
        cells = [
            b.body_cell(
                label, widths[0], align="left", results=True, total=index == 3, keep_next=index >= 2
            )
        ]
        for i, y in enumerate(years):
            figure = summary_values(y)[index]
            cells.append(
                b.body_cell(
                    shown(figure),
                    widths[i + 1],
                    results=True,
                    partial=figure.status == PARTIAL,
                    total=index == 3,
                    keep_next=index >= 2,
                )
            )
        summary_rows.append(ooxml.row(cells, cant_split=True))

    def category_statuses(scope: str) -> list[str]:
        return [
            *(
                m.status
                for g in groups[scope]
                for m in (*g.activity.values(), *g.emission.values())
            ),
            *(m.status for m in scope_metrics[scope].values()),
        ]

    def source_table(scope: str, caption: str) -> list[Element]:
        scope_groups = groups[scope]
        table_widths, unit, unit_floor, floors = label_columns[scope]
        year_pct = [w * 100 / CONTENT_WIDTH for w in table_widths]
        floor_total = sum(floors)
        spare = table_widths[0] - unit - floor_total
        minimums = [*floors, unit_floor]
        shortfall = sum(minimums) - table_widths[0]
        widest = minimums.index(max(minimums))
        # Short of room, the unit wraps at its spaces first; after that only the column holding
        # the longest word gives way, so short words elsewhere stay whole.
        if spare >= 0:
            text_widths = [f + math.floor((spare * f) / floor_total) for f in floors]
        elif shortfall <= 0:
            text_widths = list(floors)
        elif minimums[widest] - shortfall >= 700:
            text_widths = [w - shortfall if i == widest else w for i, w in enumerate(minimums)][:-1]
        else:
            text_widths = allocate(minimums, table_widths[0])[:-1]
        label_widths = [*text_widths, table_widths[0] - sum(text_widths)]
        label_pct = [w * 100 / CONTENT_WIDTH for w in label_widths]
        text_columns = len(label_widths) - 1
        rows = [
            results_header(
                [
                    labels["headerCategory"],
                    *([labels["headerSubcategory"]] if scope == "1" else []),
                    labels["headerUnit"],
                ],
                label_pct,
                year_pct,
            )
        ]
        for index, group in enumerate(scope_groups):
            starts = index == 0 or group.category != scope_groups[index - 1].category
            last = index == len(scope_groups) - 1
            for emission in (False, True):
                keep = not emission or last
                restarts = starts and not emission
                cells = [
                    b.body_cell(
                        group.category if restarts else "",
                        label_pct[0],
                        align="left",
                        results=True,
                        keep_next=keep,
                        vmerge="restart" if restarts else "continue",
                    )
                ]
                if scope == "1":
                    cells.append(
                        b.body_cell(
                            "" if emission else group.subcategory,
                            label_pct[1],
                            align="left",
                            results=True,
                            keep_next=keep,
                            vmerge="continue" if emission else "restart",
                        )
                    )
                cells.append(
                    b.body_cell(
                        TCO2E if emission else group.unit,
                        label_pct[text_columns],
                        align="center",
                        results=True,
                        keep_next=keep,
                    )
                )
                for i, y in enumerate(years):
                    metric = (group.emission if emission else group.activity)[y.start_year]
                    cells.append(
                        b.body_cell(
                            shown(metric),
                            year_pct[i + 1],
                            results=True,
                            partial=metric.status == PARTIAL,
                            keep_next=keep,
                        )
                    )
                rows.append(ooxml.row(cells, cant_split=True))
        total_cells = [
            b.body_cell(
                labels["totalAvoidedEmissions"]
                if scope == "avoided"
                else format_label(labels["totalScopeEmissions"], {"n": scope}),
                sum(label_pct[:text_columns]),
                align="left",
                results=True,
                span=text_columns,
                total=True,
                keep_next=True,
            ),
            b.body_cell(
                TCO2E,
                label_pct[text_columns],
                align="center",
                results=True,
                total=True,
                keep_next=True,
            ),
        ]
        for i, y in enumerate(years):
            metric = scope_metrics[scope][y.start_year]
            total_cells.append(
                b.body_cell(
                    shown(metric),
                    year_pct[i + 1],
                    results=True,
                    total=True,
                    partial=metric.status == PARTIAL,
                    keep_next=True,
                )
            )
        rows.append(ooxml.row(total_cells, cant_split=True))
        return [
            *(
                [b.para(labels["noCategoryEmissions"], align="left", keep_next=True)]
                if not scope_groups
                else []
            ),
            b.table_caption(labels, caption),
            ooxml.table(allocate([*label_widths, *table_widths[1:]]), rows, CONTENT_WIDTH),
            *legend(category_statuses(scope)),
        ]

    chart_paragraph = ooxml.paragraph(spacing=Spacing(0, 120), align="center")
    results = [
        h1("results", True),
        b.para(labels["resultsIntro"], keep_next=True),
        b.table_caption(labels, labels["summaryCaption"]),
        ooxml.table(allocate(summary_widths), summary_rows, CONTENT_WIDTH),
        *legend([m.status for y in years for m in summary_values(y)]),
        b.caption(labels["figureCaption"]),
        chart_paragraph,
        h2("scope1"),
        *source_table("1", format_label(labels["scopeCategoryCaption"], {"n": "1"})),
        *b.narrative(content.scope1),
        b.para(comparisons["1"]),
        h2("scope2"),
        b.para(labels["scope2Intro"], keep_next=True),
        *source_table("2", format_label(labels["scopeCategoryCaption"], {"n": "2"})),
        *b.narrative(content.scope2),
        b.callout(labels["scope2NoteText"], labels["scope2NoteTitle"]),
        b.separator(),
        *(
            [
                *source_table("avoided", labels["avoidedCaption"]),
                b.callout(labels["solarNoteText"], labels["solarNoteTitle"]),
                b.separator(),
            ]
            if has_solar
            else []
        ),
        b.para(comparisons["2"]),
        h2("scope3"),
        b.para(labels["scope3Intro"], keep_next=True),
        *source_table("3", format_label(labels["scopeCategoryCaption"], {"n": "3"})),
        *(
            [b.callout(labels["scope3NotCalculatedNote"]), b.separator()]
            if NOT_REPORTED in category_statuses("3")
            else []
        ),
        *b.narrative(content.scope3),
        b.para(comparisons["3"]),
    ]

    # 6
    signatures = [
        (labels["signApprovedBy"], False),
        (labels["signDesignation"], False),
        (format_label(labels["signDate"], {"date": sign_date(locale, now)}), True),
        (labels["signStamp"], False),
    ]
    conclusion = [
        h1("conclusion", True),
        *b.narrative(content.conclusion),
        b.para(
            format_label(
                labels["conclusionSummary"],
                {"period": latest_period, "gross": gross_text, "amounts": amounts},
            )
        ),
        b.para(interpretation),
        h2("reviewMechanism"),
        b.para(labels["reviewMechanismText"]),
        *(
            # Right-aligned labels end where a leader tab draws the signature line, so every line
            # has the same length and survives font substitution.
            ooxml.paragraph(
                [
                    ooxml.run(
                        f"\t{label}" if is_date else f"\t{label} \t", theme.font, 18, theme.text
                    )
                ],
                spacing=Spacing(360 if index else 600, 0, 264),
                keep_next=index < len(signatures) - 1,
                tabs=(
                    [("right", CONTENT_WIDTH, None)]
                    if is_date
                    else [
                        ("right", CONTENT_WIDTH - 2300, None),
                        ("right", CONTENT_WIDTH, "underscore"),
                    ]
                ),
            )
            for index, (label, is_date) in enumerate(signatures)
        ),
    ]

    document = new_document()
    _styles(document, theme)
    body = document.element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)
    cover_section = document.sections[0]
    _page(cover_section)
    cover_paragraph = ooxml.paragraph(spacing=Spacing(0, 0))
    _append(document, [cover_paragraph])
    _cover_image(
        document,
        cover_paragraph,
        cover.image,
        name=format_label(labels["coverAltName"], {"org": org_name}),
        title=format_label(labels["coverAltTitle"], {"years": year_span}),
        description=format_label(
            labels["coverAltDescription"], {"org": org_name, "years": year_span}
        ),
    )
    section = document.add_section(WD_SECTION_START.NEW_PAGE)
    # python-docx ends the cover section in a new empty paragraph; the break goes on the cover's
    # own paragraph instead, so the cover page holds the picture only.
    holder = cover_paragraph.getnext()
    if holder is None:
        raise ValueError("The cover section break is missing.")
    ooxml.find(cover_paragraph, qn("w:pPr")).append(
        ooxml.find(holder, f"{qn('w:pPr')}/{qn('w:sectPr')}")
    )
    body.remove(holder)
    _page(section)
    _append(document, [*toc, *executive, *intro, *boundary, *standards, *results, *conclusion])
    section.header.is_linked_to_previous = False
    header = section.header._element
    for child in list(header):
        header.remove(child)
    header.append(
        ooxml.paragraph(
            [
                ooxml.run(
                    f"{org_name}\t{format_label(labels['headerTitle'], {'years': year_span})}",
                    theme.font,
                    18,
                    theme.muted,
                )
            ],
            spacing=Spacing(0, 100),
            tabs=[("right", CONTENT_WIDTH, None)],
        )
    )
    section.footer.is_linked_to_previous = False
    footer = section.footer._element
    for child in list(footer):
        footer.remove(child)
    footer.append(
        ooxml.paragraph(
            ooxml.page_field(theme.font, 18, theme.muted), align="right", spacing=Spacing(60, 0)
        )
    )
    ooxml.find(section._sectPr, qn("w:pgMar")).addnext(ooxml.page_borders(theme.header_fill))

    scope2_color = theme.header_fill if theme.accent == theme.heading else theme.accent
    chart.embed(
        document,
        chart_paragraph,
        [year_header(y) for y in years],
        [
            chart.Series(
                scope_name(s),
                tuple(
                    None
                    if summary_values(y)[i].status == NOT_REPORTED
                    else summary_values(y)[i].value
                    for y in years
                ),
            )
            for i, s in enumerate(("1", "2", "3"))
        ],
        chart.ChartStyle(
            width_twips=CONTENT_WIDTH,
            height_twips=4500,
            title=labels["chartTitle"],
            description=labels["chartAlt"],
            font=FONT,
            script_fonts=SCRIPT_FONTS.get(locale),
            # The mid shade keeps all three scopes in the brand hue, told apart by lightness.
            colors=(theme.heading, scope2_color, mix(theme.heading, scope2_color)),
            text=theme.text,
            rule=theme.rule,
        ),
    )
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def _append(document: Document, blocks: Sequence[Element]) -> None:
    body = document.element.body
    end = ooxml.find(body, qn("w:sectPr"))
    for block in blocks:
        end.addprevious(block)


def _page(section: Section) -> None:
    section.page_width = Twips(PAGE_WIDTH)
    section.page_height = Twips(PAGE_HEIGHT)
    section.top_margin = Twips(1134)
    section.bottom_margin = Twips(1134)
    # Equal sides keep text centred inside the page border; the sum keeps CONTENT_WIDTH.
    section.left_margin = Twips(992)
    section.right_margin = Twips(993)
    section.header_distance = Twips(709)
    section.footer_distance = Twips(709)


def _styles(document: Document, theme: Theme) -> None:
    """Document defaults, Normal and the two heading styles in the report's font and colours."""
    styles = document.styles.element
    defaults = ooxml.find(styles, qn("w:docDefaults"))
    rpr_default = defaults.find(qn("w:rPrDefault"))
    if rpr_default is not None:
        defaults.remove(rpr_default)
    rpr_default = ooxml.el("w:rPrDefault")
    rpr_default.append(ooxml.run_properties(theme.font, 18, theme.text))
    defaults.insert(0, rpr_default)
    for style_id, size, bold, color in (
        ("Normal", 18, False, theme.text),
        ("Heading1", 28, True, theme.heading),
        ("Heading2", 24, True, theme.heading),
    ):
        style = styles.find(f"{qn('w:style')}[@{qn('w:styleId')}='{style_id}']")
        if style is None:
            continue
        old = style.find(qn("w:rPr"))
        if old is not None:
            style.remove(old)
        style.append(ooxml.run_properties(theme.font, size, color, bold=bold))
        if style_id != "Normal":
            ppr = style.find(qn("w:pPr"))
            if ppr is not None:
                style.remove(ppr)
            ppr = ooxml.find(
                ooxml.paragraph(keep_next=True, spacing=Spacing(240, 120, 240)), qn("w:pPr")
            )
            ooxml.find(style, qn("w:rPr")).addprevious(ppr)
    settings = document.settings.element
    # No field update prompt on opening (today's `updateFields: false`).
    for old in settings.findall(qn("w:updateFields")):
        settings.remove(old)


def _cover_image(
    document: Document,
    paragraph: Element,
    image: bytes,
    *,
    name: str,
    title: str,
    description: str,
) -> None:
    """The cover as a full-page picture behind the text, anchored to the page corner."""
    part = document.part
    relationship, _ = part.get_or_add_image(io.BytesIO(image))
    drawing_id = part.next_id
    cx, cy = PAGE_WIDTH * EMU_PER_TWIP, PAGE_HEIGHT * EMU_PER_TWIP
    anchor = parse_xml(
        '<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:drawing>'
        '<wp:anchor xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"'
        ' distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="0" behindDoc="1"'
        ' locked="1" layoutInCell="1" allowOverlap="1">'
        '<wp:simplePos x="0" y="0"/>'
        '<wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH>'
        '<wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV>'
        f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
        f'<wp:docPr id="{drawing_id}" name="" descr="" title=""/>'
        "<wp:cNvGraphicFramePr>"
        '<a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
        ' noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:nvPicPr><pic:cNvPr id="{drawing_id}" name="cover.png"/><pic:cNvPicPr/></pic:nvPicPr>'
        '<pic:blipFill><a:blip xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
        f'relationships" r:embed="{relationship}"/><a:stretch><a:fillRect/></a:stretch>'
        "</pic:blipFill>"
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        "</pic:pic></a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>"
    )
    doc_pr = ooxml.find(
        anchor, ".//{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}docPr"
    )
    doc_pr.set("name", name)
    doc_pr.set("descr", description)
    doc_pr.set("title", title)
    paragraph.append(anchor)
