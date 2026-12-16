"""Figure 1 as a native Word chart (ADR 0020; today's ghgWordScopeChart.ts).

python-pptx writes the chart XML and its embedded workbook; this module styles it as today
(title, brand colours, legend at the bottom, "#,##0" value axis) and adds it to the Word package:
a chart part, its embedded workbook, and an inline drawing. A year whose scope is not reported has
no point, so Word draws a gap rather than a zero.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final, cast

from docx.document import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part, XmlPart
from docx.oxml import parse_xml
from docx.oxml.parser import OxmlElement
from pptx.chart.chart import Chart
from pptx.chart.data import CategoryChartData
from pptx.chart.xmlwriter import ChartXmlWriter
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_TICK_MARK
from pptx.oxml import parse_xml as parse_chart_xml

from reports.word.ooxml import Element, find

CHART_CONTENT_TYPE: Final = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
XLSX_CONTENT_TYPE: Final = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
NUMBER_FORMAT: Final = "#,##0.00"
C: Final = "http://schemas.openxmlformats.org/drawingml/2006/chart"
A: Final = "http://schemas.openxmlformats.org/drawingml/2006/main"
R: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP: Final = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
EMU_PER_TWIP: Final = 635


@dataclass(frozen=True)
class Series:
    name: str
    values: tuple[Decimal | None, ...]


@dataclass(frozen=True)
class ChartStyle:
    width_twips: int
    height_twips: int
    title: str
    description: str
    font: str
    # (eastAsia, cs) for Japanese, Chinese and Hindi
    script_fonts: tuple[str, str] | None
    colors: tuple[str, str, str]
    text: str
    rule: str


def _c(tag: str) -> str:
    return f"{{{C}}}{tag}"


def _new(tag: str, **attrs: str) -> Element:
    """A DrawingML element; `tag` is prefixed ("a:latin", "c:spPr")."""
    element = OxmlElement(tag)
    for name, value in attrs.items():
        element.set(name, value)
    return element


def _add(parent: Element, tag: str, **attrs: str) -> Element:
    child = _new(tag, **attrs)
    parent.append(child)
    return child


def _font_props(element: Element, style: ChartStyle, size: int, bold: bool, color: str) -> None:
    element.set("sz", str(size))
    element.set("b", "1" if bold else "0")
    for child in list(element):
        element.remove(child)
    fill = _add(element, "a:solidFill")
    _add(fill, "a:srgbClr", val=color)
    _add(element, "a:latin", typeface=style.font)
    if style.script_fonts:
        _add(element, "a:ea", typeface=style.script_fonts[0])
        _add(element, "a:cs", typeface=style.script_fonts[1])


def _title(chart: Chart, style: ChartStyle) -> None:
    chart.has_title = True
    paragraph = chart.chart_title.text_frame.paragraphs[0]
    p = paragraph._p
    for child in list(p):
        p.remove(child)
    ppr = _add(p, "a:pPr")
    _font_props(_add(ppr, "a:defRPr"), style, 1000, True, style.colors[0])
    # Poppins has no "₂", so the subscript is a lowered "2" in the same font, as in the text.
    for index, part in enumerate(style.title.split("₂")):
        pieces = [("2", True)] if index else []
        pieces += [(part, False)] if part else []
        for text, lowered in pieces:
            run = _add(p, "a:r")
            rpr = _add(run, "a:rPr", lang="en-US")
            _font_props(rpr, style, 1000, True, style.colors[0])
            if lowered:
                rpr.set("baseline", "-25000")
            _add(run, "a:t").text = text


def chart_space(
    categories: Sequence[str], series: Sequence[Series], style: ChartStyle
) -> tuple[Element, bytes]:
    """The styled `c:chartSpace` and the workbook it embeds."""
    data: Any = cast(Any, CategoryChartData)(number_format=NUMBER_FORMAT)
    data.categories = list(categories)
    for s in series:
        # Drawing coordinates only; the figures shown in the report are formatted from Decimal.
        data.add_series(s.name, [None if v is None else float(v) for v in s.values])
    xml: str = cast(Any, ChartXmlWriter)(XL_CHART_TYPE.COLUMN_CLUSTERED, data).xml
    space = parse_chart_xml(xml.encode("utf-8"))
    chart: Chart = cast(Any, Chart)(space, None)
    _title(chart, style)
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    plot = chart.plots[0]
    plot.gap_width = 150
    plot.vary_by_categories = False
    for item, color in zip(plot.series, style.colors, strict=True):
        item.format.fill.solid()
        item.format.fill.fore_color.rgb = cast(Any, RGBColor).from_string(color)
        item.invert_if_negative = False
    rule: RGBColor = cast(Any, RGBColor).from_string(style.rule)
    category = chart.category_axis
    category.major_tick_mark = XL_TICK_MARK.NONE
    category.format.line.color.rgb = rule
    category.format.line.width = 9525
    category.tick_labels.number_format = "General"
    category.tick_labels.number_format_is_linked = False
    value = chart.value_axis
    value.major_tick_mark = XL_TICK_MARK.NONE
    value.has_major_gridlines = True
    value.major_gridlines.format.line.color.rgb = rule
    value.major_gridlines.format.line.width = 9525
    value.format.line.fill.background()
    value.tick_labels.number_format = "#,##0"
    value.tick_labels.number_format_is_linked = False
    _finish(space, style)
    return space, data.xlsx_blob


def _finish(space: Element, style: ChartStyle) -> None:
    rounded = _new("c:roundedCorners", val="0")
    find(space, _c("date1904")).addnext(rounded)
    chart = find(space, _c("chart"))
    find(chart, _c("dispBlanksAs")).addprevious(_new("c:plotVisOnly", val="1"))
    # Text properties for the whole chart, and no fill or outline around it.
    for old in space.findall(_c("txPr")) + space.findall(_c("spPr")):
        space.remove(old)
    sp = _new("c:spPr")
    _add(sp, "a:noFill")
    _add(_add(sp, "a:ln"), "a:noFill")
    tx = _new("c:txPr")
    _add(tx, "a:bodyPr")
    _add(tx, "a:lstStyle")
    p = _add(tx, "a:p")
    _font_props(
        _add(_add(p, "a:pPr"), "a:defRPr"),
        style,
        900,
        False,
        style.text,
    )
    _add(p, "a:endParaRPr", lang="en-US")
    chart.addnext(sp)
    sp.addnext(tx)


def embed(
    document: Document,
    paragraph: Element,
    categories: Sequence[str],
    series: Sequence[Series],
    style: ChartStyle,
) -> None:
    """Adds the chart to the package and draws it inline in `paragraph` (a `w:p`)."""
    part = document.part
    package = part.package
    space, workbook = chart_space(categories, series, style)
    index = 1
    names = {str(p.partname) for p in package.iter_parts()}
    while f"/word/charts/chart{index}.xml" in names:
        index += 1
    chart_part = XmlPart(
        PackURI(f"/word/charts/chart{index}.xml"), CHART_CONTENT_TYPE, cast(Any, space), package
    )
    xlsx_part = Part(
        PackURI(f"/word/embeddings/Microsoft_Excel_Worksheet{index}.xlsx"),
        XLSX_CONTENT_TYPE,
        workbook,
        package,
    )
    xlsx_id = chart_part.relate_to(xlsx_part, RT.PACKAGE)
    external = _add(space, "c:externalData")
    external.set(f"{{{R}}}id", xlsx_id)
    _add(external, "c:autoUpdate", val="0")
    chart_id = part.relate_to(chart_part, RT.CHART)
    drawing_id = part.next_id
    inline = parse_xml(
        f'<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:drawing>"
        f'<wp:inline xmlns:wp="{WP}" distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{style.width_twips * EMU_PER_TWIP}" '
        f'cy="{style.height_twips * EMU_PER_TWIP}"/>'
        f'<wp:effectExtent l="0" t="0" r="0" b="0"/>'
        f'<wp:docPr id="{drawing_id}" name="Chart {drawing_id}" descr=""/>'
        f"<wp:cNvGraphicFramePr/>"
        f'<a:graphic xmlns:a="{A}"><a:graphicData uri="{C}">'
        f'<c:chart xmlns:c="{C}" xmlns:r="{R}" r:id="{chart_id}"/>'
        f"</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"
    )
    find(inline, f".//{{{WP}}}docPr").set("descr", style.description)
    paragraph.append(inline)
