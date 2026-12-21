"""The client-ready deck as PowerPoint (`reports.md`, "GHG client-ready PPTX"; today's
generate-ghg-client-ready-pptx.ts): 16:9, 13.33 x 7.5 in, native charts, fixed English text and
Growlity branding (ADR 0022 keeps both, and the 2026 copyright).

Content slides carry the organization name in capitals top left, the Growlity logo top right, the
footer and the slide number that today's slide masters draw; here each slide draws them itself.
"""

import io
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any, Final, cast

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.presentation import Presentation as PresentationType
from pptx.slide import Slide
from pptx.util import Emu, Inches, Pt

from reports import client_ready as cr
from reports.client_ready import PresentationData, SourceValue, YearReport
from reports.numbers import change, format_report_number, share, two_places
from reports.summary import PROTOCOL_SCOPE

CONTENT_TYPE: Final = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
LOGO: Final = Path(__file__).parent / "assets" / "growlity-logo.png"

NAVY: Final = "173682"
NAVY_BLUE: Final = "004EB1"
PURPLE_NAVY: Final = "1800AD"
RED: Final = "D53236"
RED_LIGHT: Final = "FDF2F2"
RED_BORDER: Final = "FCA5A5"
GREEN: Final = "3EAC5C"
GREEN_LIGHT: Final = "ECFDF5"
GREEN_BORDER: Final = "A7F3D0"
WHITE: Final = "FFFFFF"
MUTED: Final = "F8FAFC"
BORDER: Final = "E2E8F0"
LINE: Final = "DCE4E1"
BLACK: Final = "000000"
CHARCOAL: Final = "151515"
GRAY: Final = "667085"
GRAY_LIGHT: Final = "94A3B8"
YELLOW: Final = "FFFF00"

WIDTH: Final = 13.333
HEIGHT: Final = 7.5
FONT: Final = "Poppins"
LEGAL: Final = "Cambria"
FOOTER: Final = (
    "Reference used for study: ISO 14064 & Green House Gas Protocol  |  Growlity Carbon Accounting"
)
DIVIDER_FOOTER: Final = "ISO 14064 & GHG Protocol Corporate Accounting Standard"
NOTES: Final = "\n".join(
    (
        "[Reference Standards]",
        "- ISO 14064-1: Specification with guidance at the organization level for quantification "
        "and reporting of greenhouse gas emissions and removals",
        "- GHG Protocol: Corporate Accounting and Reporting Standard & Corporate Value Chain "
        "(Scope 3) Standard",
        "- Prepared by Growlity Carbon Accounting Engine",
    )
)
UNIT: Final = "TCO₂Eq"
_ALIGN: Final = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}
_ANCHOR: Final = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}


def _rgb(hex_color: str) -> RGBColor:
    color: RGBColor = cast(Any, RGBColor).from_string(hex_color)
    return color


def _el(tag: str, parent: Any = None, **attrs: str) -> Any:
    """An OOXML element, appended to `parent` when given."""
    element = OxmlElement(tag)
    for name, value in attrs.items():
        element.set(name, value)
    if parent is not None:
        parent.append(element)
    return element


def _solid(fill: Any, hex_color: str) -> None:
    fill.solid()
    fill.fore_color.rgb = _rgb(hex_color)


def _notes(slide: Slide) -> None:
    frame = slide.notes_slide.notes_text_frame
    if frame is not None:
        frame.text = NOTES


def _drop_style(shape: Any) -> None:
    """Autoshapes carry the theme's line, fill and shadow style; today's shapes have none."""
    style = shape._element.find(qn("p:style"))
    if style is not None:
        shape._element.remove(style)


def text(
    slide: Slide,
    value: str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    size: float = 11,
    bold: bool = False,
    color: str = CHARCOAL,
    align: str = "l",
    valign: str = "m",
    font: str = FONT,
    fit: bool = False,
    line_spacing: float | None = None,
) -> None:
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = Emu(0)
    frame.vertical_anchor = _ANCHOR[valign]
    if fit:
        frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    for index, line in enumerate(value.split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = _ALIGN[align]
        if line_spacing is not None:
            paragraph.line_spacing = Pt(line_spacing)
        run = paragraph.add_run()
        run.text = line
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.name = font
        run.font.color.rgb = _rgb(color)


def rect(
    slide: Slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: str,
    line: str | None = None,
    *,
    line_width: float = 1,
    dashed: bool = False,
    shape: MSO_SHAPE = MSO_SHAPE.RECTANGLE,
) -> None:
    box = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    _drop_style(box)
    _solid(box.fill, fill)
    if line is None:
        box.line.fill.background()
    else:
        box.line.color.rgb = _rgb(line)
        box.line.width = Pt(line_width)
        if dashed:
            box.line.dash_style = MSO_LINE.DASH


def hline(slide: Slide, x: float, y: float, w: float, color: str = LINE) -> None:
    connector = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x), Inches(y), Inches(x + w), Inches(y)
    )
    _drop_style(connector)
    connector.line.color.rgb = _rgb(color)
    connector.line.width = Pt(1)


def _cell_borders(cell: Any, color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    # tcPr wants lnL, lnR, lnT, lnB before the cell fill.
    for tag in ("a:lnB", "a:lnT", "a:lnR", "a:lnL"):
        line = tc_pr.makeelement(qn(tag), {"w": "12700"})
        _el("a:srgbClr", _el("a:solidFill", line), val=color)
        tc_pr.insert(0, line)


BOLD: Final[dict[str, Any]] = {"bold": True}


def table(
    slide: Slide,
    rows: Sequence[Sequence[tuple[str, dict[str, Any]]]],
    x: float,
    y: float,
    col_widths: Sequence[float],
    *,
    row_height: float,
    size: float,
) -> None:
    frame = slide.shapes.add_table(
        len(rows),
        len(col_widths),
        Inches(x),
        Inches(y),
        Inches(sum(col_widths)),
        Inches(row_height * len(rows)),
    )
    grid = frame.table
    grid.first_row = False
    grid.horz_banding = False
    for index, width in enumerate(col_widths):
        grid.columns[index].width = Inches(width)
    for r, row in enumerate(rows):
        grid.rows[r].height = Inches(row_height)
        for c, (value, opts) in enumerate(row):
            cell = grid.cell(r, c)
            _solid(cell.fill, opts.get("fill", WHITE))
            cell.margin_left = cell.margin_right = Inches(0.05)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            paragraph = cell.text_frame.paragraphs[0]
            paragraph.alignment = _ALIGN[opts.get("align", "l")]
            run = paragraph.add_run()
            run.text = value
            run.font.size = Pt(size)
            run.font.name = FONT
            run.font.bold = opts.get("bold", False)
            run.font.color.rgb = _rgb(opts.get("color", CHARCOAL))
            _cell_borders(cell, LINE)


def chart(
    slide: Slide,
    labels: Sequence[str],
    series: Sequence[tuple[str, Sequence[Decimal]]],
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    colors: Sequence[str],
    number_format: str = "#,##0.00",
    horizontal: bool = False,
    legend: bool = False,
    category_size: float = 9,
    value_size: float = 9,
) -> None:
    """A native bar chart: values labelled outside the bar, value axis titled TCO2Eq. One series
    with several colors colors each bar."""
    data: Any = cast(Any, CategoryChartData)()
    data.categories = list(labels)
    for name, values in series:
        # Chart parts hold doubles; the shown labels are formatted by PowerPoint.
        data.add_series(name, [float(v) for v in values])
    kind = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    shapes: Any = slide.shapes
    frame = shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), data)
    plot_chart = frame.chart
    plot_chart.has_title = False
    plot_chart.font.name = FONT
    plot_chart.has_legend = legend
    if legend:
        plot_chart.legend.position = XL_LEGEND_POSITION.TOP
        plot_chart.legend.include_in_layout = False
        plot_chart.legend.font.size = Pt(9)
    plot = plot_chart.plots[0]
    plot.vary_by_categories = False
    plot.has_data_labels = True
    labels_ = plot.data_labels
    labels_.number_format = number_format
    labels_.number_format_is_linked = False
    labels_.position = XL_LABEL_POSITION.OUTSIDE_END
    labels_.show_value = True
    labels_.font.size = Pt(8)
    value_axis = plot_chart.value_axis
    value_axis.has_major_gridlines = True
    value_axis.has_title = True
    value_axis.axis_title.text_frame.text = "TCO2Eq"
    value_axis.tick_labels.font.size = Pt(value_size)
    plot_chart.category_axis.tick_labels.font.size = Pt(category_size)
    for index, item in enumerate(plot.series):
        _solid(item.format.fill, colors[index % len(colors)])
    if len(series) == 1 and len(colors) > 1:
        for index, point_color in enumerate(colors[: len(labels)]):
            point = plot.series[0].points[index]
            _solid(point.format.fill, point_color)


def _slide_number(slide: Slide, number: int) -> None:
    box = slide.shapes.add_textbox(Inches(12.0), Inches(7.1), Inches(0.7), Inches(0.25))
    frame = box.text_frame
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = Emu(0)
    paragraph = frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.RIGHT
    field = _el("a:fld", paragraph._p, id="{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}", type="slidenum")
    props = _el("a:rPr", field, lang="en-US", sz="800", b="1")
    _el("a:srgbClr", _el("a:solidFill", props), val=GRAY)
    _el("a:latin", props, typeface=FONT)
    _el("a:t", field).text = str(number)


class Deck:
    def __init__(self, data: PresentationData) -> None:
        self.data = data
        self.prs: PresentationType = Presentation()
        self.prs.slide_width = Inches(WIDTH)
        self.prs.slide_height = Inches(HEIGHT)
        self.prs.core_properties.author = "Growlity Carbon Engine"
        self.prs.core_properties.subject = "Client-Ready GHG Emissions Inventory Report"
        self.prs.core_properties.title = f"GHG Emission Report - {data.organization.name}"
        self.logo = LOGO if LOGO.is_file() else None

    def _blank(self) -> Slide:
        slide: Slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        return slide

    def _number(self) -> int:
        return len(self.prs.slides)

    def content(self, notes: bool = True) -> Slide:
        """A slide on today's CONTENT master: lines, footer, logo, number, organization name."""
        slide = self._blank()
        hline(slide, 0.6, 0.65, WIDTH - 1.2)
        hline(slide, 0.6, 7.05, WIDTH - 1.2)
        text(slide, FOOTER, 0.6, 7.12, 9.0, 0.25, size=8, color=GRAY_LIGHT)
        if self.logo:
            slide.shapes.add_picture(
                str(self.logo), Inches(11.2), Inches(0.16), Inches(1.5), Inches(0.42)
            )
        else:
            text(
                slide, "GROWLITY", 11.1, 0.18, 1.6, 0.35, size=14, bold=True, color=NAVY, align="r"
            )
        _slide_number(slide, self._number())
        self.header(slide)
        if notes:
            _notes(slide)
        return slide

    def header(self, slide: Slide) -> None:
        text(
            slide,
            self.data.organization.name.upper(),
            0.6,
            0.22,
            8.5,
            0.35,
            size=12,
            bold=True,
            color=NAVY,
            fit=True,
        )

    def title(self, slide: Slide, value: str, *, size: float = 26, color: str = BLACK) -> None:
        text(slide, value, 0.8, 0.95, 11.5, 0.55, size=size, bold=True, color=color)

    # 1
    def cover(self) -> None:
        data = self.data
        slide = self._blank()
        if self.logo:
            slide.shapes.add_picture(
                str(self.logo), Inches(10.8), Inches(0.5), Inches(1.9), Inches(0.55)
            )
        org = data.organization
        text(slide, org.name, 0.8, 0.8, 8.5, 0.55, size=26, bold=True, color=NAVY, fit=True)
        subtitle = "  |  ".join(p for p in (org.sector, org.address) if p)
        if subtitle:
            text(slide, subtitle, 0.8, 1.35, 8.5, 0.35, size=11, color=GRAY, fit=True)
        text(slide, "GHG EMISSION REPORT", 0.8, 1.85, 11.5, 1.1, size=42, bold=True, color=NAVY)
        rect(slide, 0.8, 3.1, 3.2, 0.08, NAVY)
        rect(slide, 0.8, 3.5, 6.8, 2.9, MUTED, BORDER)
        rect(slide, 0.8, 3.5, 0.12, 2.9, NAVY)
        text(
            slide,
            "Reporting Financial Periods",
            1.2,
            3.75,
            6.0,
            0.35,
            size=15,
            bold=True,
            color=NAVY_BLUE,
        )
        periods = "\n".join(
            f"• {y.label}" + (" (12 Months Complete)" if y.is_complete else f" ({y.period_label})")
            for y in data.years
        )
        text(
            slide,
            periods,
            1.2,
            4.2,
            6.0,
            2.0,
            size=13,
            bold=True,
            valign="t",
            fit=True,
            line_spacing=22,
        )
        rect(slide, 8.2, 3.5, 4.5, 2.9, MUTED, BORDER)
        rect(slide, 8.2, 3.5, 0.12, 2.9, GREEN)
        text(
            slide,
            "Accounting Framework & Standards",
            8.6,
            3.75,
            3.8,
            0.35,
            size=15,
            bold=True,
            color=GREEN,
        )
        standards = "\n".join(
            f"• {s}"
            for s in (
                "ISO 14064-1:2018 Specification Standard",
                "GHG Protocol Corporate Accounting Standard",
                "Scope 3 Corporate Value Chain Standard",
                "Operational Control Boundary Approach",
                "Third-Party Assurance & Audit Ready",
            )
        )
        text(
            slide,
            standards,
            8.6,
            4.2,
            3.8,
            2.0,
            size=11,
            color=GRAY,
            valign="t",
            fit=True,
            line_spacing=20,
        )
        text(
            slide,
            f"Prepared by Growlity Carbon Accounting  |  Generated {data.generated_at_label}",
            0.8,
            6.8,
            11.5,
            0.3,
            size=9,
            color=GRAY_LIGHT,
        )
        _notes(slide)

    # 2
    def introduction(self) -> None:
        slide = self.content()
        text(
            slide,
            "Introduction of GHG Emissions in Accordance with ISO 14064 and the GHG Protocol",
            1.0,
            1.2,
            11.3,
            1.0,
            size=26,
            bold=True,
            color=NAVY,
            fit=True,
        )
        points = (
            (
                "Organizational Carbon Accounting",
                "Comprehensive accounting of greenhouse gas emissions across all operational "
                "activities, facilities, and supply chain categories.",
                NAVY,
            ),
            (
                "Global Standards Alignment",
                "Quantified in strict accordance with ISO 14064-1 specifications and the "
                "Greenhouse Gas Protocol Corporate Accounting Standards.",
                GREEN,
            ),
            (
                "Data Integrity & Verification",
                "Automated calculations using published DEFRA and GHG Protocol emission factors "
                "ensuring verifiable disclosures.",
                NAVY_BLUE,
            ),
        )
        for index, (title, body, accent) in enumerate(points):
            y = 2.4 + index * 1.45
            rect(slide, 1.0, y, 11.3, 1.25, MUTED, BORDER)
            rect(slide, 1.0, y, 0.1, 1.25, accent)
            text(slide, title, 1.4, y + 0.18, 10.5, 0.35, size=15, bold=True)
            text(slide, body, 1.4, y + 0.55, 10.5, 0.55, size=11, color=GRAY, fit=True)

    # 3
    def pillars(self) -> None:
        slide = self.content()
        text(
            slide,
            "Reference used for study: ISO 14064 & Green House Gas Protocol",
            0.8,
            0.95,
            11.7,
            0.45,
            size=20,
            bold=True,
            color=NAVY,
            fit=True,
        )
        for index, (title, body) in enumerate(PILLARS):
            x = 0.8 + index * 2.95
            rect(slide, x, 1.75, 2.8, 5.0, MUTED, BORDER)
            rect(slide, x + 1.05, 2.1, 0.7, 0.7, NAVY, shape=MSO_SHAPE.OVAL)
            text(
                slide,
                str(index + 1),
                x + 1.05,
                2.1,
                0.7,
                0.7,
                size=18,
                bold=True,
                color=WHITE,
                align="c",
            )
            text(
                slide,
                title,
                x + 0.2,
                3.0,
                2.4,
                0.85,
                size=13,
                bold=True,
                color=PURPLE_NAVY,
                align="c",
                valign="t",
                fit=True,
            )
            hline(slide, x + 0.4, 3.95, 2.0)
            text(
                slide,
                body,
                x + 0.2,
                4.1,
                2.4,
                2.45,
                size=10,
                color=BLACK,
                align="c",
                valign="t",
                fit=True,
            )

    # 4
    def locations(self) -> None:
        sites = self.data.sites
        for start in range(0, len(sites), 4):
            slide = self.content(notes=False)
            title = (
                "Locations Covered & Operational Scope"
                if start == 0
                else ("Locations Covered (Continued)")
            )
            text(slide, title, 0.8, 0.95, 7.5, 0.5, size=24, bold=True, color=BLACK)
            rect(slide, 8.8, 0.95, 3.7, 0.45, MUTED, BORDER)
            text(
                slide,
                f"● {len(sites)} Operational Facilities Included",
                8.8,
                0.95,
                3.7,
                0.45,
                size=11,
                bold=True,
                color=NAVY_BLUE,
                align="c",
            )
            for index, site in enumerate(sites[start : start + 4]):
                y = 1.75 + index * 1.25
                rect(slide, 0.8, y, 11.7, 1.05, NAVY)
                text(
                    slide,
                    site.name,
                    1.1,
                    y + 0.15,
                    11.0,
                    0.35,
                    size=16,
                    bold=True,
                    color=WHITE,
                    fit=True,
                )
                text(
                    slide,
                    cr.site_details(site) or "Registered facility location",
                    1.1,
                    y + 0.52,
                    11.0,
                    0.4,
                    size=11,
                    color=WHITE,
                    fit=True,
                )

    # 5
    def about(self) -> None:
        slide = self.content()
        self.title(slide, "About GHG Emission", size=24, color=PURPLE_NAVY)
        for index, (scope, subtitle, body, fill) in enumerate(ABOUT_SCOPES):
            x = 0.8 + index * 3.95
            rect(slide, x, 1.75, 3.8, 5.0, fill)
            text(slide, scope, x + 0.3, 2.35, 3.2, 0.45, size=22, bold=True, color=WHITE, align="c")
            text(
                slide,
                subtitle,
                x + 0.3,
                2.85,
                3.2,
                0.35,
                size=12,
                bold=True,
                color=WHITE,
                align="c",
            )
            hline(slide, x + 0.6, 3.55, 2.6, WHITE)
            text(
                slide,
                body,
                x + 0.35,
                3.95,
                3.1,
                2.4,
                size=12,
                color=WHITE,
                align="c",
                valign="t",
                fit=True,
            )

    # 6
    def executive_summary(self) -> None:
        data = self.data
        slide = self.content()
        self.title(slide, "Executive Summary | Carbon Inventory Dashboard", size=22, color=NAVY)
        latest = data.years[-1]
        total = cr.headline_total(data, latest)
        s1, s2, s3 = cr.scope_figures(data, latest)
        kpis = (
            ("Consolidated Footprint", latest.label, total, NAVY, baseline_badge(data)),
            ("Scope 1 (Direct)", "Combustion & Fugitive", s1, NAVY, share_badge(s1, total)),
            ("Scope 2 (Energy)", "Purchased Electricity", s2, NAVY_BLUE, share_badge(s2, total)),
            (
                "Scope 3 (Value Chain)",
                "Upstream & Downstream",
                s3,
                PURPLE_NAVY,
                share_badge(s3, total),
            ),
        )
        for index, (title, period, value, accent, badge) in enumerate(kpis):
            x = 0.8 + index * 2.95
            rect(slide, x, 1.55, 2.85, 2.2, MUTED, BORDER)
            rect(slide, x, 1.55, 2.85, 0.08, accent)
            text(slide, title, x + 0.15, 1.7, 2.55, 0.3, size=11.5, bold=True, color=BLACK)
            text(slide, period, x + 0.15, 2.0, 2.55, 0.25, size=9, color=GRAY)
            text(slide, two_places(value), x + 0.15, 2.35, 2.55, 0.65, size=22, bold=True)
            text(slide, UNIT, x + 0.15, 3.0, 2.55, 0.25, size=9.5, bold=True, color=GRAY)
            rect(slide, x + 0.15, 3.3, 2.55, 0.32, WHITE, LINE)
            text(
                slide,
                badge,
                x + 0.15,
                3.33,
                2.55,
                0.26,
                size=8.5,
                bold=True,
                color=NAVY_BLUE,
                align="c",
            )
        rect(slide, 0.8, 3.95, 5.8, 2.75, GREEN_LIGHT, GREEN_BORDER)
        rect(slide, 0.8, 3.95, 0.1, 2.75, GREEN)
        text(
            slide,
            "Clean Energy & Avoided Emissions",
            1.1,
            4.13,
            5.3,
            0.35,
            size=14,
            bold=True,
            color=GREEN,
        )
        text(
            slide,
            f"{two_places(latest.avoided_emission)} {UNIT}",
            1.1,
            4.5,
            5.3,
            0.55,
            size=22,
            bold=True,
        )
        text(slide, AVOIDED_TEXT, 1.1, 5.1, 5.3, 1.4, size=10, color=GRAY, fit=True)
        rect(slide, 6.8, 3.95, 5.8, 2.75, MUTED, BORDER)
        rect(slide, 6.8, 3.95, 0.1, 2.75, NAVY)
        text(
            slide,
            "Inventory Scope & Boundary Governance",
            7.1,
            4.13,
            5.3,
            0.35,
            size=14,
            bold=True,
            color=NAVY,
        )
        text(
            slide,
            "\n".join(f"• {b}" for b in boundary_lines(data)),
            7.1,
            4.55,
            5.3,
            1.95,
            size=10,
            fit=True,
            line_spacing=18,
        )

    # 7
    def divider(self, scope: str) -> None:
        slide = self._blank()
        hline(slide, 0.6, 7.05, WIDTH - 1.2)
        text(slide, DIVIDER_FOOTER, 0.6, 7.12, 8.0, 0.25, size=8, color=GRAY_LIGHT)
        if self.logo:
            slide.shapes.add_picture(
                str(self.logo), Inches(11.2), Inches(0.2), Inches(1.5), Inches(0.42)
            )
        _slide_number(slide, self._number())
        self.header(slide)
        title, subtitle = divider_titles(scope)
        text(slide, title, 0.8, 2.3, 11.5, 1.1, size=54, bold=True, color=BLACK)
        text(slide, subtitle, 0.8, 3.5, 11.5, 0.9, size=34, bold=True, color=NAVY, fit=True)

    # 8
    def scope3_categories(self) -> None:
        names = cr.scope3_categories(self.data)
        for start in range(0, len(names), 8):
            slide = self.content()
            self.title(
                slide,
                "CATEGORIES OF SCOPE 3" if start == 0 else "CATEGORIES OF SCOPE 3 (Continued)",
                color=PURPLE_NAVY,
            )
            for index, name in enumerate(names[start : start + 8]):
                x = 0.8 + (index % 2) * 6.1
                y = 1.8 + (index // 2) * 1.2
                rect(slide, x, y, 5.6, 0.85, MUTED, BORDER)
                rect(slide, x, y, 0.12, 0.85, PURPLE_NAVY)
                text(slide, name, x + 0.35, y + 0.1, 5.05, 0.65, size=13, bold=True, fit=True)

    # 9
    def sources(self, scope: str) -> None:
        data = self.data
        for source in cr.unique_sources(data, scope):
            slide = self.content(notes=False)
            text(
                slide,
                cr.source_title(source),
                0.8,
                0.95,
                11.7,
                0.55,
                size=26,
                bold=True,
                color=BLACK,
                fit=True,
            )
            text(
                slide,
                source.name,
                0.8,
                1.5,
                11.7,
                0.45,
                size=18,
                bold=True,
                color=NAVY_BLUE,
                fit=True,
            )
            legend = (
                f"Consumption in {source.activity_label}"
                if source.activity_label
                else "Reported Activity Data"
            )
            rect(slide, 0.8, 6.35, 3.6, 0.5, MUTED, BORDER)
            text(
                slide,
                "● Multi-Year Activity & Emissions Ledger",
                0.8,
                6.35,
                3.6,
                0.5,
                size=10.5,
                bold=True,
                color=NAVY,
                align="c",
            )
            rect(slide, 4.7, 6.35, 3.8, 0.5, RED_LIGHT, RED_BORDER)
            text(slide, legend, 4.7, 6.35, 3.8, 0.5, size=11, bold=True, color=RED, align="c")
            rect(slide, 8.8, 6.35, 3.7, 0.5, GREEN_LIGHT, GREEN_BORDER)
            text(
                slide,
                "GHG Emission TCO2Eq",
                8.8,
                6.35,
                3.7,
                0.5,
                size=11,
                bold=True,
                color=GREEN,
                align="c",
            )
            count = len(data.years)
            card = min(2.7, (11.7 - (count - 1) * 0.3) / count)
            start = 0.8 + (11.7 - (count * card + (count - 1) * 0.3)) / 2
            for index, year in enumerate(data.years):
                x = start + index * (card + 0.3)
                rect(slide, x, 2.3, card, 3.8, MUTED, BORDER)
                rect(slide, x, 2.3, card, 0.7, NAVY)
                text(
                    slide, year.label, x, 2.3, card, 0.7, size=15, bold=True, color=WHITE, align="c"
                )
                found = year_source(year, source)
                if found is None:
                    rect(slide, x + 0.2, 3.4, card - 0.4, 2.35, MUTED, BORDER, dashed=True)
                    text(
                        slide,
                        "Not Reported / Zero",
                        x + 0.2,
                        4.1,
                        card - 0.4,
                        0.6,
                        size=12,
                        bold=True,
                        color=GRAY_LIGHT,
                        align="c",
                    )
                    continue
                rect(slide, x + 0.2, 3.25, card - 0.4, 1.15, RED_LIGHT, RED_BORDER)
                text(
                    slide,
                    activity_text(found),
                    x + 0.2,
                    3.25,
                    card - 0.4,
                    0.75,
                    size=18,
                    bold=True,
                    color=RED,
                    align="c",
                    fit=True,
                )
                text(
                    slide,
                    found.activity_label or "Units",
                    x + 0.2,
                    4.0,
                    card - 0.4,
                    0.35,
                    size=9.5,
                    color=GRAY,
                    align="c",
                    fit=True,
                )
                rect(slide, x + 0.2, 4.6, card - 0.4, 1.25, GREEN_LIGHT, GREEN_BORDER)
                text(
                    slide,
                    two_places(found.emission),
                    x + 0.2,
                    4.6,
                    card - 0.4,
                    0.75,
                    size=20,
                    bold=True,
                    color=GREEN,
                    align="c",
                    fit=True,
                )
                text(
                    slide,
                    "TCO2Eq",
                    x + 0.2,
                    5.4,
                    card - 0.4,
                    0.35,
                    size=9.5,
                    bold=True,
                    color=GREEN,
                    align="c",
                )

    # 10
    def scope_summary(self, scope: str) -> None:
        slide = self.content(notes=False)
        self.title(slide, f"Summary of scope {scope}")
        text(
            slide, "GHG Emission TCO2Eq", 0.8, 1.5, 11.5, 0.45, size=18, bold=True, color=NAVY_BLUE
        )
        years = self.data.years
        totals = [y.scope_total(scope) for y in years]
        chart(
            slide,
            [y.label for y in years],
            [(f"Scope {scope} Emissions", [t or Decimal(0) for t in totals])],
            0.8,
            2.2,
            5.6,
            4.5,
            colors=[GREEN],
        )
        for index, (year, total) in enumerate(zip(years, totals, strict=True)):
            y = 2.2 + index * 1.12
            rect(slide, 6.8, y, 5.7, 0.95, MUTED, BORDER)
            rect(slide, 6.8, y, 0.1, 0.95, GREEN)
            text(slide, year.label, 7.1, y + 0.25, 2.2, 0.45, size=15, bold=True, color=BLACK)
            shown = f"{two_places(total)} TCO2Eq" if total is not None else "Not reported"
            text(
                slide,
                shown,
                9.2,
                y + 0.2,
                3.1,
                0.55,
                size=17,
                bold=True,
                color=GREEN if total is not None else GRAY_LIGHT,
                align="r",
                fit=True,
            )

    # 11
    def avoided(self) -> None:
        years = [y for y in self.data.years if y.avoided_emission > 0]
        if not years:
            return
        slide = self.content(notes=False)
        self.title(slide, "Generated Renewable Electricity (Avoided Emissions)")
        text(
            slide,
            "Reported separately in accordance with ISO 14064 standards",
            0.8,
            1.5,
            11.5,
            0.45,
            size=16,
            color=GREEN,
        )
        chart(
            slide,
            [y.label for y in years],
            [("Avoided Emissions", [y.avoided_emission for y in years])],
            0.8,
            2.2,
            5.6,
            4.5,
            colors=[GREEN],
        )
        card = min(2.7, 5.6 / len(years))
        for index, year in enumerate(years):
            x = 6.8 + index * (card + 0.2)
            rect(slide, x, 2.2, card, 4.2, GREEN_LIGHT, GREEN_BORDER)
            rect(slide, x, 2.2, card, 0.65, GREEN)
            text(slide, year.label, x, 2.2, card, 0.65, size=14, bold=True, color=WHITE, align="c")
            text(
                slide,
                two_places(year.avoided_emission),
                x + 0.1,
                3.4,
                card - 0.2,
                0.85,
                size=22,
                bold=True,
                color=GREEN,
                align="c",
                fit=True,
            )
            text(
                slide,
                "TCO2Eq Avoided",
                x + 0.1,
                4.3,
                card - 0.2,
                0.35,
                size=11,
                bold=True,
                color=GREEN,
                align="c",
            )
            text(
                slide,
                "Clean solar energy generation",
                x + 0.1,
                4.8,
                card - 0.2,
                0.8,
                size=9.5,
                color=GRAY,
                align="c",
            )

    # 12
    def annual_scope3(self) -> None:
        data = self.data
        for year in data.years:
            total = year.scope_total(cr.selection_scope3(data)) or Decimal(0)
            if total <= 0:
                continue
            slide = self.content(notes=False)
            text(
                slide,
                f"Reporting Period  {year.label}",
                0.8,
                0.85,
                11.5,
                0.35,
                size=16,
                bold=True,
                color=NAVY_BLUE,
            )
            text(slide, "Summary of Scope 3", 0.8, 1.2, 11.5, 0.45, size=24, bold=True, color=BLACK)
            rect(slide, 0.8, 1.7, 11.7, 0.65, GREEN_LIGHT, GREEN_BORDER, line_width=1.5)
            text(
                slide,
                f"Total GHG Emission {two_places(total)} TCO2Eq",
                1.0,
                1.7,
                11.3,
                0.65,
                size=20,
                bold=True,
                color=GREEN,
                align="c",
            )
            shown = cr.annual_scope3_sources(year)
            if not shown:
                continue
            chart(
                slide,
                [cr.category_of(s)[:18] for s in shown],
                [("Scope 3 Categories", [s.emission for s in shown])],
                0.8,
                2.5,
                5.5,
                4.3,
                colors=[NAVY_BLUE],
                horizontal=True,
                category_size=8.5,
                value_size=8.5,
            )
            head: dict[str, Any] = {"bold": True, "fill": NAVY, "color": WHITE}
            rows: list[list[tuple[str, dict[str, Any]]]] = [
                [
                    ("Scope 3 Category", head),
                    ("Activity", head),
                    ("TCO2Eq", {**head, "align": "r"}),
                ],
                *[
                    [
                        (s.name, BOLD),
                        (activity_text(s, recorded=True), {**BOLD, "color": RED}),
                        (two_places(s.emission), {**BOLD, "color": GREEN, "align": "r"}),
                    ]
                    for s in shown
                ],
            ]
            table(slide, rows, 6.5, 2.5, (2.85, 1.8, 1.35), row_height=0.4, size=9)

    # 13
    def annual_totals(self) -> None:
        data = self.data
        for year in data.years:
            slide = self.content(notes=False)
            total = cr.headline_total(data, year)
            s1, s2, s3 = cr.scope_figures(data, year)
            period = year.label + ("" if year.is_complete else f" ({year.period_label})")
            text(
                slide,
                f"Reporting Period  {period}",
                0.8,
                0.95,
                11.5,
                0.45,
                size=18,
                bold=True,
                color=NAVY_BLUE,
            )
            text(
                slide,
                "Total GHG Emission TCO₂Eq",
                0.8,
                1.45,
                11.5,
                0.6,
                size=28,
                bold=True,
                color=BLACK,
            )
            chart(
                slide,
                ["Scope 1", "Scope 2", "Scope 3"],
                [("GHG Scopes", [s1, s2, s3])],
                0.8,
                2.2,
                5.5,
                4.6,
                colors=[NAVY, NAVY_BLUE, PURPLE_NAVY],
                category_size=10,
            )
            rect(slide, 6.6, 2.2, 5.9, 1.25, MUTED, NAVY, line_width=2)
            text(
                slide,
                f"{two_places(total)} {UNIT}",
                6.8,
                2.3,
                5.5,
                0.65,
                size=28,
                bold=True,
                align="c",
            )
            text(
                slide,
                f"Consolidated Footprint ({year.label})",
                6.8,
                2.95,
                5.5,
                0.35,
                size=10,
                color=GRAY,
                align="c",
            )
            cards = (
                ("Scope 1 (Direct)", s1, NAVY),
                ("Scope 2 (Energy)", s2, NAVY_BLUE),
                ("Scope 3 (Value Chain)", s3, PURPLE_NAVY),
            )
            for index, (name, value, accent) in enumerate(cards):
                y = 3.65 + index * 1.05
                rect(slide, 6.6, y, 5.9, 0.92, MUTED, BORDER)
                rect(slide, 6.6, y, 0.1, 0.92, accent)
                text(slide, name, 6.9, y + 0.12, 2.8, 0.35, size=13, bold=True, color=BLACK)
                text(
                    slide,
                    f"{share(value, total)}% of total",
                    6.9,
                    y + 0.48,
                    2.8,
                    0.3,
                    size=9.5,
                    color=GRAY,
                )
                text(
                    slide,
                    f"{two_places(value)} {UNIT}",
                    9.6,
                    y + 0.15,
                    2.7,
                    0.55,
                    size=16,
                    bold=True,
                    align="r",
                    fit=True,
                )

    # 14
    def trend(self) -> None:
        data = self.data
        slide = self.content()
        self.title(
            slide, "Consolidated GHG Emissions Trend | Multi-Year Analysis", size=22, color=NAVY
        )
        text(
            slide,
            "Scope 1, Scope 2, and Scope 3 Comparison Across Financial Years (TCO₂Eq)",
            0.8,
            1.42,
            11.5,
            0.35,
            size=12,
            color=GRAY,
        )
        figures = [cr.scope_figures(data, y) for y in data.years]
        chart(
            slide,
            [y.label for y in data.years],
            [
                ("Scope 1 (Direct)", [f[0] for f in figures]),
                ("Scope 2 (Energy)", [f[1] for f in figures]),
                ("Scope 3 (Value Chain)", [f[2] for f in figures]),
            ],
            0.8,
            1.95,
            6.2,
            4.85,
            colors=[NAVY, NAVY_BLUE, PURPLE_NAVY],
            number_format="#,##0.0",
            legend=True,
            category_size=9.5,
        )
        head: dict[str, Any] = {"bold": True, "fill": NAVY, "color": WHITE}
        right = {**head, "align": "r"}
        rows: list[list[tuple[str, dict[str, Any]]]] = [
            [
                ("Financial Year", head),
                ("Scope 1", right),
                ("Scope 2", right),
                ("Scope 3", right),
                ("Total GHG", right),
            ]
        ]
        for index, (year, (s1, s2, s3)) in enumerate(zip(data.years, figures, strict=True)):
            fill = WHITE if index % 2 == 0 else MUTED
            rows.append(
                [
                    (year.label, {"bold": True, "fill": fill}),
                    (two_places(s1), {"color": NAVY, "fill": fill, "align": "r"}),
                    (two_places(s2), {"color": NAVY_BLUE, "fill": fill, "align": "r"}),
                    (two_places(s3), {"color": PURPLE_NAVY, "fill": fill, "align": "r"}),
                    (
                        two_places(cr.headline_total(data, year)),
                        {"bold": True, "color": GREEN, "fill": fill, "align": "r"},
                    ),
                ]
            )
        table(slide, rows, 7.3, 2.1, (1.2, 1.0, 1.0, 1.0, 1.0), row_height=0.42, size=9.5)
        rect(slide, 7.3, 4.75, 5.2, 2.05, MUTED, BORDER)
        rect(slide, 7.3, 4.75, 0.08, 2.05, NAVY)
        text(
            slide,
            "Multi-Year Trajectory Insights",
            7.55,
            4.88,
            4.8,
            0.3,
            size=12,
            bold=True,
            color=NAVY,
        )
        text(
            slide,
            "\n".join(f"• {line}" for line in trajectory_lines(data, "TCO2Eq")),
            7.55,
            5.22,
            4.8,
            1.45,
            size=9.5,
            fit=True,
            line_spacing=16,
        )

    # 15
    def facility_contribution(self) -> None:
        data = self.data
        if len(data.sites) <= 1:
            return
        for year in data.years:
            slide = self.content(notes=False)
            self.title(slide, f"Facility Contribution - {year.label}")
            shown = cr.top_contributions(year, "Other Facilities")
            if not shown:
                continue
            chart(
                slide,
                [c.site_name for c in shown],
                [("Facility Emissions", [c.emission for c in shown])],
                0.8,
                2.2,
                6.0,
                4.5,
                colors=[NAVY_BLUE],
                horizontal=True,
                category_size=9.5,
            )
            head: dict[str, Any] = {"bold": True, "fill": NAVY, "color": WHITE}
            rows: list[list[tuple[str, dict[str, Any]]]] = [
                [("Operating Facility", head), ("Emissions (TCO2Eq)", {**head, "align": "r"})],
                *[
                    [
                        (c.site_name, BOLD),
                        (two_places(c.emission), {**BOLD, "color": GREEN, "align": "r"}),
                    ]
                    for c in shown
                ],
            ]
            table(slide, rows, 7.2, 2.2, (3.5, 1.8), row_height=0.42, size=10)

    # 16
    def methodology(self) -> None:
        count = len(self.data.sites)
        slide = self.content()
        self.title(slide, "Methodology & Reporting Principles")
        principles = (
            (
                "Consolidation Boundary",
                f"Consolidates {count} operational site{'' if count == 1 else 's'} using the "
                "Operational Control approach.",
            ),
            (
                "Reporting Calendar",
                "Financial years span April through March. Incomplete financial years reflect "
                "reported monthly coverage.",
            ),
            (
                "Standard Conversion Factors",
                "GHG emissions are quantified in metric tonnes of CO2 equivalent (TCO2Eq) "
                "applying published DEFRA and GHG Protocol emission factors.",
            ),
            (
                "Dual Scope 3 Inventories",
                "DEFRA and GHG Protocol Scope 3 inventories remain strictly separated to prevent "
                "double counting.",
            ),
            (
                "Missing Data Handling",
                "Not reported indicators represent unrecorded source activity rather than "
                "recorded zero emissions.",
            ),
        )
        for index, (title, body) in enumerate(principles):
            y = 1.75 + index * 1.0
            rect(slide, 0.8, y, 11.7, 0.85, MUTED, BORDER)
            rect(slide, 0.8, y, 0.1, 0.85, NAVY if index % 2 == 0 else GREEN)
            text(slide, title, 1.1, y + 0.15, 3.2, 0.55, size=13, bold=True, fit=True)
            text(slide, body, 4.4, y + 0.15, 7.9, 0.55, size=10.5, color=GRAY, fit=True)

    # 17
    def closing(self) -> None:
        slide = self._blank()
        background = slide.background.fill
        _solid(background, NAVY)
        for x, (office, phone, address) in zip((0.8, 6.9), OFFICES, strict=True):
            rect(slide, x, 0.8, 5.6, 2.6, "13203E", "23355C")
            rect(slide, x, 0.8, 0.1, 2.6, GREEN)
            left = x + 0.3
            text(slide, office, left, 0.95, 5.1, 0.45, size=20, bold=True, color=WHITE, font=LEGAL)
            text(slide, phone, left, 1.45, 5.1, 0.3, size=13, color=WHITE, font=LEGAL)
            text(
                slide,
                "www.growlity.com  |  contact@growlity.com",
                left,
                1.8,
                5.1,
                0.3,
                size=13,
                bold=True,
                color=YELLOW,
                font=LEGAL,
            )
            text(slide, address, left, 2.15, 5.1, 0.95, size=12, color=WHITE, font=LEGAL, fit=True)
        rect(slide, 0.8, 3.7, 11.7, 3.1, "0E1A38", "23355C")
        text(
            slide,
            DISCLAIMER,
            1.1,
            3.9,
            11.1,
            2.2,
            size=10,
            color=BORDER,
            font=LEGAL,
            valign="t",
            fit=True,
        )
        text(slide, COPYRIGHT, 1.1, 6.2, 11.1, 0.35, size=11, bold=True, color=WHITE, font=LEGAL)

    def build(self) -> bytes:
        self.cover()
        self.introduction()
        self.pillars()
        self.locations()
        self.about()
        self.executive_summary()
        for scope in cr.ordered_scopes(self.data):
            self.divider(scope)
            if scope.startswith("3"):
                self.scope3_categories()
            self.sources(scope)
            self.scope_summary(scope)
            if scope == "2":
                self.avoided()
        self.annual_scope3()
        self.annual_totals()
        self.trend()
        self.facility_contribution()
        self.methodology()
        self.closing()
        out = io.BytesIO()
        self.prs.save(out)
        return out.getvalue()


# Text both decks share (fixed English, ADR 0022)

PILLARS: Final = (
    (
        "Developing Accurate GHG Inventories",
        "We regularly track and record greenhouse gas (GHG) emissions across all aspects of our "
        "operations, ensuring that our documentation covers all relevant sources for accurate "
        "and comprehensive reporting.",
    ),
    (
        "Implementing Emission Reduction Strategies",
        "We identify and implement strategies to reduce greenhouse gas emissions while "
        "continuously monitoring and improving our processes to minimize our GHG footprint.",
    ),
    (
        "Transparent Reporting",
        "We prepare comprehensive reports on our greenhouse gas emissions and reduction "
        "initiatives in compliance with ISO 14064 and GHG Protocol standards.",
    ),
    (
        "Third-Party Verification",
        "We employ independent third-party experts to review and verify our greenhouse gas (GHG) "
        "data, reflecting our dedication to accuracy, transparency, and accountability.",
    ),
)
ABOUT_SCOPES: Final = (
    (
        "SCOPE 1",
        "DIRECT GHG EMISSION",
        "Emissions from organization-owned sources and on-site combustion are crucial for "
        "evaluating and reducing the entity\u2019s GHG footprint for the period.",
        NAVY,
    ),
    (
        "SCOPE 2",
        "INDIRECT GHG EMISSION",
        "Indirect emissions from purchased energy are essential for evaluating and reducing an "
        "organization's environmental impact for the given period.",
        NAVY_BLUE,
    ),
    (
        "SCOPE 3",
        "OTHER INDIRECT GHG EMISSION",
        "Indirect emissions from the entire value chain, encompassing suppliers, customers, "
        "influencing sustainability impact during period.",
        NAVY,
    ),
)
AVOIDED_TEXT: Final = (
    "Avoided emissions quantified from on-site solar photovoltaic generation and renewable power "
    "agreements, reported separately in strict accordance with ISO 14064-1 & GHG Protocol "
    "Corporate Standard guidelines."
)
OFFICES: Final = (
    ("Growlity, Inc. USA", "+ 1 (718) 690 9291", "575 FIFTH AVENUE, NEW YORK, NY 10017, USA"),
    (
        "Growlity Private Limited, India",
        "+ 91 960 131 0999",
        "316, RAJHANS MONTESSA, AIRPORT ROAD, SURAT \u2013 395007. INDIA",
    ),
)
DISCLAIMER: Final = (
    "This publication is prepared by Growlity, an incorporation registered at USA having branch "
    "office in India to provide various coaching and consulting services worldwide. The content "
    "of this publication is designed to provide accurate information regarding the subject "
    "matter covered for consulting services of Growlity. All rights reserved exclusively with "
    "Growlity. No part of this publication may be reproduced, stored in or introduced into "
    "retrieval system, or transmitted, in any form, or by any means (electronic, mechanical, "
    "photocopying, recording or otherwise) without prior written permission of Growlity. Any "
    "person who does any unauthorized act in relation to this Approach may be liable to criminal "
    "prosecution and civil claims for damages."
)
COPYRIGHT: Final = "Copyright 2026© Growlity. All Rights Reserved"


def divider_titles(scope: str) -> tuple[str, str]:
    if scope == "2":
        return "SCOPE 2", "INDIRECT GHG EMISSION"
    if scope.startswith("3"):
        subtitle = (
            "GHG PROTOCOL VALUE CHAIN EMISSIONS"
            if scope == PROTOCOL_SCOPE
            else "OTHER INDIRECT GHG EMISSION"
        )
        return "SCOPE 3", subtitle
    return "SCOPE 1", "DIRECT GHG EMISSION"


def share_badge(part: Decimal, total: Decimal) -> str:
    return f"{share(part, total)}% of Total"


def baseline_badge(data: PresentationData) -> str:
    """`▼/▲ x.x% vs Baseline`, down when the latest total is not above the earliest."""
    if cr.baseline_change(data) is None:
        return "Primary Reporting Year"
    earliest = cr.headline_total(data, data.years[0])
    latest = cr.headline_total(data, data.years[-1])
    arrow = "▼" if latest <= earliest else "▲"
    return f"{arrow} {change(earliest, latest).lstrip('-')}% vs Baseline"


def boundary_lines(data: PresentationData) -> list[str]:
    standard = (
        "Corporate Value Chain"
        if data.organization.scope3_selection == "ghg_protocol"
        else "Standard Accounting"
    )
    labels = ", ".join(y.label for y in data.years)
    return [
        "Operational Boundary: Operational Control approach applied across "
        f"{len(data.sites)} facility location(s).",
        f"Multi-Year Timeline: {len(data.years)} reporting period(s) analyzed ({labels}).",
        f"Methodology & Standards: ISO 14064-1 & GHG Protocol {standard}.",
        "Verification Readiness: Activity-level calculations audited by Growlity Carbon Engine.",
    ]


def _js_number_text(text_: str) -> str:
    """`String(Math.abs(Number("12.0")))` is "12": the rounded change as JavaScript prints it."""
    return f"{Decimal(text_.lstrip('-')).normalize():f}"


def trajectory_lines(data: PresentationData, unit: str) -> list[str]:
    """The trend slide's insights; the deck writes the unit "TCO2Eq", the PDF deck "TCO₂Eq"."""
    earliest, latest = data.years[0], data.years[-1]
    first = cr.headline_total(data, earliest)
    last = cr.headline_total(data, latest)
    lines = [
        f"Baseline ({earliest.label}): {two_places(first)} {unit}",
        f"Current ({latest.label}): {two_places(last)} {unit}",
    ]
    if cr.baseline_change(data) is None:
        lines.append("Single baseline period established.")
    else:
        pct = change(first, last)
        word = "Reduction of " if Decimal(pct) <= 0 else "Increase of "
        lines.append(f"Overall Variation: {word}{_js_number_text(pct)}% from baseline.")
    lines.append(f"Comprehensive data integrity across all {len(data.sites)} operational sites.")
    return lines


def year_source(year: YearReport, source: SourceValue) -> SourceValue | None:
    return next((s for s in year.sources if s.key == source.key), None)


def activity_text(source: SourceValue, *, recorded: bool = False) -> str:
    """The activity with up to 2 places; "Not reported" on a card, "Recorded" in a table."""
    if source.activity_value is None:
        return "Recorded" if recorded else "Not reported"
    value = format_report_number(source.activity_value, max_decimals=2, min_decimals=0)
    return f"{value} {source.activity_label or ''}" if recorded else value


def render(data: PresentationData) -> bytes:
    return Deck(data).build()
