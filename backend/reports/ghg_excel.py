"""The GHG report workbook (`reports.md`, "GHG report Excel"; export-excel/route.tsx:400-1170),
written with XlsxWriter (ADR 0020).

One sheet named by the site label: title band, site subtitle, organization details, emissions
summary, then per scope a banner and per question a grey header, its total, a header row and
zebra rows; GHG Protocol categories get one sub-table per methodology. Numbers are written as
numbers without a number format, as today. Cells are written as strings or numbers explicitly,
so client text starting with "=" stays text. No rows are frozen: today's `views: [{ySplit: 10}]`
has no state, which ExcelJS writes as a plain view (export-excel/route.tsx:429).
"""

import io
import re
from collections.abc import Sequence
from decimal import Decimal
from typing import Any, Final

import xlsxwriter
from xlsxwriter.format import Format
from xlsxwriter.worksheet import Worksheet

from reports.columns import Column, columns, is_protocol_form, row, text
from reports.ghg_report import (
    UNIT,
    GhgReport,
    excel_details,
    excel_header,
    excel_scope_heading,
    excel_scope_label,
    excel_text,
    label,
    question_name,
)
from reports.numbers import DASH, format_report_number, parse
from reports.summary import QuestionBlock, ReportEntry
from reports.sums import excel_question_total

CONTENT_TYPE: Final = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
HEADER_COLUMNS: Final = 5

BRAND_BLUE: Final = "#4186F3"
BRAND_BLUE_DARK: Final = "#2F66C2"
TEXT_DARK: Final = "#26334D"
TEXT_MEDIUM: Final = "#4D5E80"
TEXT_LIGHT: Final = "#7D8FB3"
WHITE: Final = "#FFFFFF"
GRAY_98: Final = "#F7F8FA"
GRAY_96: Final = "#F2F3F5"
GRAY_95: Final = "#EDEFF2"
BORDER_LIGHT: Final = "#E5E7EB"
BORDER_MEDIUM: Final = "#DADEE6"


class NoData(LookupError):
    """Nothing left after the Scope 3 choice: today's 404."""


def sheet_name(label: str) -> str:
    """28 characters then "...". Excel refuses `[]:*?/\\` in a sheet name, which crashed today's
    export; they become "-"."""
    name = label if len(label) <= 28 else f"{label[:28]}..."
    name = re.sub(r"[\[\]:*?/\\]", "-", name).strip("'")
    return name or "GHG Report"


def file_name(report: GhgReport) -> str:
    """`ghg-report-<year>[-<siteId>].xlsx`; the site part keeps only id characters."""
    site = re.sub(r"[^A-Za-z0-9,-]", "", report.site_param or "")
    return f"ghg-report-{report.entry_year}{f'-{site}' if site else ''}.xlsx"


def column_width(header: str) -> int:
    """`getColumnWidth` (export-excel/route.tsx:131-156)."""
    lower = header.lower()
    if "site name" in lower:
        return 24
    if any(
        k in lower
        for k in ("name of country", "mode of travel", "type of vehicle", "supporting document")
    ):
        return 26
    if "remarks" in lower or "address" in lower:
        return 32
    if any(k in lower for k in ("number of", "travelled", "generation", "distance")):
        return 18
    return 14


def methodology_label(methodology: str) -> str:
    """`m.replace(/_/g, " ").replace(/\\b\\w/g, upper)`."""
    return re.sub(r"\b\w", lambda m: m.group().upper(), methodology.replace("_", " "), flags=re.A)


def _number(value: Decimal) -> float:
    return float(value)


class _Writer:
    def __init__(
        self, book: xlsxwriter.Workbook, sheet: Worksheet, width: int, report: GhgReport
    ) -> None:
        self.book = book
        self.report = report
        self.sheet = sheet
        self.width = width
        self.row = 0
        self.widths: dict[int, int] = {}
        self._formats: dict[tuple[tuple[str, Any], ...], Format] = {}

    def fmt(self, **props: Any) -> Format:
        key = tuple(sorted(props.items()))
        if key not in self._formats:
            self._formats[key] = self.book.add_format(props)
        return self._formats[key]

    def band(self, value: str, cols: int, height: float | None, **props: Any) -> None:
        if height is not None:
            self.sheet.set_row(self.row, height)
        self.sheet.merge_range(self.row, 0, self.row, cols - 1, value, self.fmt(**props))
        self.row += 1

    def text(self, col: int, value: str, fmt: Format) -> None:
        self.sheet.write_string(self.row, col, value, fmt)

    def widen(self, col: int, width: int) -> None:
        if self.widths.get(col, 0) < width:
            self.widths[col] = width

    def header_row(self, cols: Sequence[Column]) -> None:
        self.sheet.set_row(self.row, 24)
        fmt = self.fmt(
            bold=True,
            font_size=9,
            font_color=WHITE,
            bg_color=BRAND_BLUE,
            align="center",
            valign="vcenter",
            text_wrap=True,
            border=1,
            border_color=BORDER_MEDIUM,
        )
        for index, column in enumerate(cols):
            self.text(index, excel_header(self.report, column.header), fmt)
            self.widen(index, column_width(column.header))
        self.row += 1

    def data_rows(self, cols: Sequence[Column], cells: Sequence[Sequence[Any]]) -> None:
        for index, values in enumerate(cells):
            fmt = self.fmt(
                font_size=9,
                font_color=TEXT_DARK,
                bg_color=WHITE if index % 2 == 0 else GRAY_98,
                align="left",
                valign="vcenter",
                text_wrap=True,
                border=1,
                border_color=BORDER_LIGHT,
            )
            self.sheet.set_row(self.row, 20)
            for col, value in enumerate(values):
                meta = cols[col] if col < len(cols) else None
                if meta is not None and meta.is_numeric:
                    number = parse(text(value))
                    if number is None:
                        self.text(col, DASH, fmt)
                    else:
                        self.sheet.write_number(self.row, col, _number(number), fmt)
                else:
                    self.text(col, text(value), fmt)
            self.row += 1


def _max_columns(report: GhgReport) -> int:
    """The widest question's table, at least 4 (export-excel/route.tsx:406-411)."""
    widest = 4
    for block in report.summary.scopes:
        for q in block.questions:
            widest = max(widest, len(columns(q.code, report.configs.get(q.code))))
    return widest


def _question(w: _Writer, report: GhgReport, block: QuestionBlock) -> None:
    code = block.code
    config = report.configs.get(code)
    entries = list(block.entries)
    protocol = is_protocol_form(code, config)
    w.band(
        question_name(code, report.locale),
        w.width,
        24,
        bold=True,
        font_size=10,
        font_color=TEXT_DARK,
        bg_color=GRAY_95,
        align="left",
        valign="vcenter",
        indent=1,
        left=2,
        left_color=BRAND_BLUE,
    )
    total = excel_question_total(entries)
    total_label = excel_text(report, "Total Category Emissions" if protocol else "Total Emissions")
    w.band(
        f"{total_label}: {format_report_number(total)} TCO₂e",
        w.width,
        None,
        bold=True,
        font_size=9,
        font_color=TEXT_MEDIUM,
        align="left",
        valign="vcenter",
        indent=1,
    )
    if not protocol:
        cols = columns(code, config)
        w.header_row(cols)
        w.data_rows(cols, [row(e, config, raw=True) for e in entries])
        w.row += 2
        return

    groups: dict[str, list[ReportEntry]] = {}
    for entry in entries:
        groups.setdefault(entry.info.get("methodology") or "Unknown Methodology", []).append(entry)
    for methodology, group in groups.items():
        w.band(
            f"{excel_text(report, 'Methodology')}: {methodology_label(methodology)}",
            w.width,
            20,
            bold=True,
            font_size=9,
            font_color=BRAND_BLUE_DARK,
            bg_color=WHITE,
            align="left",
            valign="vcenter",
            indent=2,
        )
        cols = columns(code, config, methodology, group)
        w.header_row(cols)
        w.data_rows(cols, [row(e, config, methodology, group, raw=True) for e in group])
        w.row += 1
    w.row += 1


def _summary_row(w: _Writer, label: str, value: Decimal, *, strong: bool) -> None:
    w.sheet.set_row(w.row, 22 if strong else 18)
    if strong:
        label_fmt = w.fmt(bold=True, font_size=10, font_color=TEXT_DARK, valign="vcenter")
        value_fmt = w.fmt(
            bold=True, font_size=10, font_color=BRAND_BLUE, align="right", valign="vcenter"
        )
    else:
        label_fmt = w.fmt(font_size=9, font_color=TEXT_MEDIUM, valign="vcenter")
        value_fmt = w.fmt(font_size=9, font_color=TEXT_DARK, align="right", valign="vcenter")
    w.text(0, label, label_fmt)
    w.sheet.write_number(w.row, 1, _number(value), value_fmt)
    w.text(2, UNIT, w.fmt(font_size=9, font_color=TEXT_MEDIUM, valign="vcenter"))
    w.row += 1


def workbook(report: GhgReport) -> bytes:
    if report.summary.is_empty:
        raise NoData("No data available for the selected filters")
    out = io.BytesIO()
    book = xlsxwriter.Workbook(
        out, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
    )
    book.set_properties({"author": "ESGtech"})
    sheet = book.add_worksheet(sheet_name(report.site_label))
    w = _Writer(book, sheet, _max_columns(report), report)

    w.band(
        label(report, "title").upper(),
        HEADER_COLUMNS,
        32,
        bold=True,
        font_size=14,
        font_color=WHITE,
        bg_color=BRAND_BLUE,
        align="left",
        valign="vcenter",
        indent=1,
    )
    w.band(
        report.site_label,
        HEADER_COLUMNS,
        22,
        bold=True,
        font_size=10,
        font_color=TEXT_DARK,
        bg_color=GRAY_96,
        align="left",
        valign="vcenter",
        indent=1,
    )
    w.row += 1

    section = w.fmt(bold=True, font_size=10, font_color=BRAND_BLUE)
    w.text(0, excel_text(report, "ORGANIZATION DETAILS"), section)
    w.row += 1
    for detail in excel_details(report):
        w.sheet.set_row(w.row, 18)
        w.text(0, detail.label, w.fmt(font_size=9, font_color=TEXT_MEDIUM, valign="vcenter"))
        w.text(1, detail.value, w.fmt(font_size=9, font_color=TEXT_DARK, valign="vcenter"))
        w.row += 1
    w.row += 1

    w.text(0, excel_text(report, "EMISSIONS SUMMARY"), section)
    w.row += 1
    data = report.summary
    if data.show_defra_total:
        name = excel_text(report, "Total GHG Emissions (DEFRA)")
        _summary_row(w, name, data.totals.total_defra, strong=True)
    if data.show_protocol_total:
        name = excel_text(report, "Total GHG Emissions (GHG Protocol)")
        _summary_row(w, name, data.totals.total_protocol, strong=True)
    _summary_row(w, excel_text(report, "Avoided Emissions"), data.totals.avoided, strong=False)
    for scope in data.scope_totals:
        name = f"  {excel_scope_label(report, scope.scope)}"
        _summary_row(w, name, scope.total, strong=False)
    w.row += 2

    w.text(0, excel_text(report, "DETAILED EMISSIONS DATA"), section)
    w.row += 2
    for block in report.summary.scopes:
        w.band(
            excel_scope_heading(report, block.scope),
            w.width,
            28,
            bold=True,
            font_size=12,
            font_color=WHITE,
            bg_color=BRAND_BLUE,
            align="left",
            valign="vcenter",
            indent=1,
        )
        for question in block.questions:
            _question(w, report, question)
        w.row += 1

    w.row += 1
    w.band(
        f"{excel_text(report, 'Generated by')} ESGtech  •  {report.generated_at}",
        HEADER_COLUMNS,
        24,
        italic=True,
        font_size=8,
        font_color=TEXT_LIGHT,
        align="left",
        valign="vcenter",
    )

    w.widen(0, 22)
    w.widen(1, 30)
    w.widen(2, 12)
    for col, width in w.widths.items():
        sheet.set_column(col, col, width)
    book.close()
    return out.getvalue()
