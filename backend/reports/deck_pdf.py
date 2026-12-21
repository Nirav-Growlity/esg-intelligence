"""The client-ready report as a PDF slide deck (`reports.md`, "GHG client-ready PDF"; today's
generate-ghg-client-ready-pdf.ts): HTML slides of 1920 x 1080 px printed by Gotenberg (ADR 0022),
in the deck's order, English only, from the same presentation data as the PowerPoint.

Charts are drawn by ECharts with the SVG renderer, from the frontend's own copy
(`frontend/node_modules/echarts/dist/echarts.min.js`), so screen and print use one pinned
version. Every file travels in the request; chart data is embedded with `json_script`, and the
template escapes all client text. The page sets `window.reportReady` once its charts are drawn.
"""

from collections.abc import Sequence
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any, Final

from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import json_script

from reports import client_ready as cr
from reports import gotenberg
from reports.client_ready import PresentationData, SourceValue
from reports.deck_pptx import (
    ABOUT_SCOPES,
    AVOIDED_TEXT,
    COPYRIGHT,
    DISCLAIMER,
    LOGO,
    OFFICES,
    PILLARS,
    activity_text,
    baseline_badge,
    boundary_lines,
    divider_titles,
    share_badge,
    trajectory_lines,
    year_source,
)
from reports.numbers import format_report_number, share, two_places

CONTENT_TYPE: Final = "application/pdf"
ASSETS: Final = Path(__file__).parent / "assets"
# Today prints at most 60 slides in one pass and merges the rest (generate-...-pdf.ts:2278).
CHUNK: Final = 60
NAVY: Final = "#173682"
NAVY_BLUE: Final = "#004EB1"
PURPLE_NAVY: Final = "#1800AD"
GREEN: Final = "#3EAC5C"
UNIT: Final = "TCO₂Eq"
METHODOLOGY: Final = (
    (
        "Accounting Standard",
        "Quantified in accordance with ISO 14064-1:2018 and GHG Protocol Corporate Accounting "
        "Standard.",
    ),
    (
        "Emission Factors",
        "Calculated using verified emission factors from UK DEFRA / BEIS, CEA India (CO2 "
        "Baseline Database), and IPCC AR5/AR6 assessments.",
    ),
    (
        "Recalculation Policy",
        "Inventories are subject to recalculation if significant structural changes, methodology "
        "adjustments, or data errors exceed 5% cumulative impact.",
    ),
    (
        "Audit & Third-Party Assurance",
        "Activity data and carbon accounting ledgers are structured for independent third-party "
        "assurance readiness.",
    ),
)


class EchartsMissing(RuntimeError):
    """The frontend's ECharts build is not where the renderer reads it."""


def echarts_path() -> Path:
    return (
        Path(settings.BASE_DIR).parent
        / "frontend"
        / "node_modules"
        / "echarts"
        / "dist"
        / ("echarts.min.js")
    )


@cache
def _echarts() -> bytes:
    path = echarts_path()
    if not path.is_file():
        raise EchartsMissing(
            f"ECharts not found at {path}: run `bun install` in frontend/ (the production image "
            "copies it from the frontend build)."
        )
    return path.read_bytes()


def _numbers(values: Sequence[Decimal]) -> list[str]:
    # Exact digits as text; the page turns them into bar lengths only.
    return [f"{v:f}" for v in values]


def _short(label: str) -> str:
    """The horizontal charts' labels: over 20 characters show 18 and "..."."""
    return f"{label[:18]}..." if len(label) > 20 else label


def _bars(
    labels: Sequence[str],
    values: Sequence[Decimal],
    colors: Sequence[str],
    *,
    horizontal: bool = False,
    width: int,
    height: int,
) -> dict[str, Any]:
    return {
        "type": "hbar" if horizontal else "bar",
        "width": width,
        "height": height,
        "labels": [_short(label) for label in labels] if horizontal else list(labels),
        "values": _numbers(values),
        "valueLabels": [two_places(v) for v in values],
        "colors": list(colors),
    }


def _trend_chart(data: PresentationData) -> dict[str, Any]:
    figures = [cr.scope_figures(data, y) for y in data.years]
    names = ("Scope 1 (Direct)", "Scope 2 (Energy)", "Scope 3 (Value Chain)")
    colors = (NAVY, NAVY_BLUE, PURPLE_NAVY)
    return {
        "type": "grouped",
        "width": 740,
        "height": 440,
        "labels": [y.label for y in data.years],
        "series": [
            {
                "name": name,
                "color": color,
                "values": _numbers([f[index] for f in figures]),
                # Bars at 0 carry no label, others up to 1 place.
                "valueLabels": [
                    format_report_number(f[index], max_decimals=1, min_decimals=0)
                    if f[index] > 0
                    else ""
                    for f in figures
                ],
            }
            for index, (name, color) in enumerate(zip(names, colors, strict=True))
        ],
    }


def _source_cards(data: PresentationData, source: SourceValue) -> list[dict[str, Any]]:
    cards = []
    for year in data.years:
        found = year_source(year, source)
        cards.append(
            {
                "label": year.label,
                "found": found is not None,
                "activity": activity_text(found) if found else "",
                "unit": (found.activity_label or "Units") if found else "",
                "emission": two_places(found.emission) if found else "",
            }
        )
    return cards


def slides(data: PresentationData) -> list[dict[str, Any]]:
    """Every slide's content in order; `frame` is content, divider or none (cover, closing)."""
    out: list[dict[str, Any]] = [
        {
            "kind": "cover",
            "frame": "none",
            "subtitle": [p for p in (data.organization.sector, data.organization.address) if p],
            "periods": [
                (y.label, "12 Months Complete" if y.is_complete else y.period_label)
                for y in data.years
            ],
        },
        {"kind": "intro", "frame": "content"},
        {"kind": "pillars", "frame": "content", "pillars": PILLARS},
    ]
    sites = data.sites
    for start in range(0, len(sites), 4):
        out.append(
            {
                "kind": "locations",
                "frame": "content",
                "continued": start > 0,
                "count": len(sites),
                "sites": [
                    (s.name, cr.site_details(s, " | ") or "Registered facility location")
                    for s in sites[start : start + 4]
                ],
            }
        )
    out.append({"kind": "about", "frame": "content", "scopes": ABOUT_SCOPES})

    latest = data.years[-1]
    total = cr.headline_total(data, latest)
    s1, s2, s3 = cr.scope_figures(data, latest)
    out.append(
        {
            "kind": "summary",
            "frame": "content",
            "kpis": [
                (
                    "Consolidated Footprint",
                    latest.label,
                    two_places(total),
                    NAVY,
                    baseline_badge(data),
                ),
                (
                    "Scope 1 (Direct)",
                    "Combustion & Fugitive",
                    two_places(s1),
                    NAVY,
                    share_badge(s1, total),
                ),
                (
                    "Scope 2 (Energy)",
                    "Purchased Electricity",
                    two_places(s2),
                    NAVY_BLUE,
                    share_badge(s2, total),
                ),
                (
                    "Scope 3 (Value Chain)",
                    "Upstream & Downstream",
                    two_places(s3),
                    PURPLE_NAVY,
                    share_badge(s3, total),
                ),
            ],
            "avoided": two_places(latest.avoided_emission),
            "avoided_text": AVOIDED_TEXT,
            "boundary": [line.split(": ", 1) for line in boundary_lines(data)],
        }
    )

    for scope in cr.ordered_scopes(data):
        title, subtitle = divider_titles(scope)
        out.append({"kind": "divider", "frame": "divider", "title": title, "subtitle": subtitle})
        if scope.startswith("3"):
            names = cr.scope3_categories(data)
            for start in range(0, len(names), 8):
                out.append(
                    {
                        "kind": "categories",
                        "frame": "content",
                        "continued": start > 0,
                        "names": names[start : start + 8],
                    }
                )
        for source in cr.unique_sources(data, scope):
            out.append(
                {
                    "kind": "source",
                    "frame": "content",
                    "title": cr.source_title(source),
                    "name": source.name,
                    "legend": (
                        f"Consumption in {source.activity_label}"
                        if source.activity_label
                        else "Reported Activity Data"
                    ),
                    "cards": _source_cards(data, source),
                }
            )
        totals = [y.scope_total(scope) for y in data.years]
        out.append(
            {
                "kind": "scope_summary",
                "frame": "content",
                "scope": scope,
                "chart": _bars(
                    [y.label for y in data.years],
                    [t or Decimal(0) for t in totals],
                    [GREEN],
                    width=700,
                    height=460,
                ),
                "cards": [
                    (y.label, f"{two_places(t)} {UNIT}" if t is not None else None)
                    for y, t in zip(data.years, totals, strict=True)
                ],
            }
        )
        avoided = [y for y in data.years if y.avoided_emission > 0]
        if scope == "2" and avoided:
            out.append(
                {
                    "kind": "avoided",
                    "frame": "content",
                    "chart": _bars(
                        [y.label for y in avoided],
                        [y.avoided_emission for y in avoided],
                        [GREEN],
                        width=700,
                        height=460,
                    ),
                    "cards": [(y.label, two_places(y.avoided_emission)) for y in avoided],
                }
            )

    for year in data.years:
        scope3 = year.scope_total(cr.selection_scope3(data)) or Decimal(0)
        shown = cr.annual_scope3_sources(year)
        if scope3 <= 0 or not shown:
            continue
        out.append(
            {
                "kind": "annual_scope3",
                "frame": "content",
                "period": year.label,
                "total": two_places(scope3),
                "chart": _bars(
                    [cr.category_of(s) for s in shown],
                    [s.emission for s in shown],
                    [NAVY_BLUE],
                    horizontal=True,
                    width=680,
                    height=360,
                ),
                "rows": [
                    (s.name, activity_text(s, recorded=True), two_places(s.emission)) for s in shown
                ],
            }
        )

    for year in data.years:
        total = cr.headline_total(data, year)
        s1, s2, s3 = cr.scope_figures(data, year)
        out.append(
            {
                "kind": "annual_total",
                "frame": "content",
                "period": year.label + ("" if year.is_complete else f" ({year.period_label})"),
                "chart": _bars(
                    ["Scope 1", "Scope 2", "Scope 3"],
                    [s1, s2, s3],
                    [NAVY, NAVY_BLUE, PURPLE_NAVY],
                    width=700,
                    height=460,
                ),
                "total": two_places(total),
                "year": year.label,
                "cards": [
                    (name, share(value, total), two_places(value), color)
                    for name, value, color in (
                        ("Scope 1 (Direct)", s1, NAVY),
                        ("Scope 2 (Energy)", s2, NAVY_BLUE),
                        ("Scope 3 (Value Chain)", s3, PURPLE_NAVY),
                    )
                ],
            }
        )

    out.append(
        {
            "kind": "trend",
            "frame": "content",
            "chart": _trend_chart(data),
            "rows": [
                (
                    y.label,
                    *(two_places(v) for v in cr.scope_figures(data, y)),
                    two_places(cr.headline_total(data, y)),
                )
                for y in data.years
            ],
            "insights": trajectory_lines(data, UNIT),
        }
    )

    if len(sites) > 1:
        for year in data.years:
            every = [c for c in year.site_contributions if c.emission > 0]
            if not every:
                continue
            top = cr.top_contributions(year, "Other Operating Facilities", always_sorted=True)
            whole = sum((c.emission for c in every), Decimal(0))
            out.append(
                {
                    "kind": "facilities",
                    "frame": "content",
                    "year": year.label,
                    "chart": _bars(
                        [c.site_name for c in top],
                        [c.emission for c in top],
                        [NAVY_BLUE],
                        horizontal=True,
                        width=700,
                        height=440,
                    ),
                    "rows": [
                        (c.site_name, two_places(c.emission), share(c.emission, whole)) for c in top
                    ],
                }
            )

    out.append({"kind": "methodology", "frame": "content", "points": METHODOLOGY})
    out.append(
        {
            "kind": "closing",
            "frame": "none",
            "offices": OFFICES,
            "disclaimer": DISCLAIMER,
            "copyright": COPYRIGHT,
        }
    )
    for index, slide in enumerate(out, start=1):
        slide["number"] = index
        if "chart" in slide:
            slide["chart"]["id"] = f"chart-{index}"
    return out


def html(data: PresentationData, deck: Sequence[dict[str, Any]]) -> str:
    charts = [s["chart"] for s in deck if "chart" in s]
    return render_to_string(
        "reports/deck.html",
        {
            "org_name": data.organization.name,
            "org_upper": data.organization.name.upper(),
            "generated_at": data.generated_at_label,
            "logo": LOGO.is_file(),
            "slides": deck,
            "charts": json_script(charts, "deck-charts"),
        },
    )


def assets() -> dict[str, bytes]:
    files = {
        "deck.css": (ASSETS / "deck.css").read_bytes(),
        "deck.js": (ASSETS / "deck.js").read_bytes(),
        "echarts.min.js": _echarts(),
    }
    if LOGO.is_file():
        files["growlity-logo.png"] = LOGO.read_bytes()
    return files


def render(data: PresentationData) -> bytes:
    deck = slides(data)
    files = assets()
    parts = [
        gotenberg.html_to_pdf(
            html(data, deck[start : start + CHUNK]),
            page=gotenberg.SLIDE,
            assets=files,
            wait_for_ready=True,
        )
        for start in range(0, len(deck), CHUNK)
    ]
    return gotenberg.merge(parts)
