"""The GHG report PDF (`reports.md`, "GHG report PDF (A2 landscape)"): today's PDFKit layout
(generate-pdfkit-report.ts) as HTML printed by Gotenberg on A2 landscape.

Header, "Scope Emission" cards, then one block per scope (a new page for each after the first):
per question its name and total, GHG Protocol categories split by methodology, and the table.
The footer repeats on every page. Today's header logo is Growlity's fixed image, not the
organization's, and is skipped when the file is missing; this report has none yet. Text is
autoescaped: site and organization names come from clients.
Noto Sans when the renderer has it (Gotenberg's image ships the Noto family), else Helvetica.
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.template.loader import render_to_string

from reports import gotenberg
from reports.columns import Column, columns, row, text
from reports.ghg_report import (
    STANDARDS,
    UNIT,
    GhgReport,
    cards,
    is_avoided,
    label,
    pdf_details,
    pdf_header,
    question_name,
    scope_heading,
    standard_methodology_label,
)
from reports.numbers import format_report_number
from reports.summary import QuestionBlock, ReportEntry, is_protocol_code
from reports.sums import pdf_entry_sum, pdf_question_total


@dataclass(frozen=True)
class Table:
    columns: list[Column]
    rows: list[list[str]]
    methodology: str | None = None
    methodology_label: str | None = None
    total: Decimal | None = None


@dataclass(frozen=True)
class Question:
    code: str
    name: str
    total_label: str
    total: Decimal
    tables: list[Table]


@dataclass(frozen=True)
class Scope:
    scope: str
    heading: str
    total: Decimal
    questions: list[Question]


def _question(report: GhgReport, block: QuestionBlock) -> Question:
    code = block.code
    config = report.configs.get(code)
    entries = list(block.entries)
    tables: list[Table] = []
    if is_protocol_code(code):
        groups: dict[str, list[ReportEntry]] = {}
        for entry in entries:
            groups.setdefault(entry.info.get("methodology") or "default", []).append(entry)
        for methodology, group in groups.items():
            asked = None if methodology == "default" else methodology
            tables.append(
                Table(
                    columns=columns(code, config, asked, group),
                    rows=[[text(c) for c in row(e, config, asked, group)] for e in group],
                    methodology=methodology,
                    methodology_label=standard_methodology_label(methodology, config),
                    total=pdf_entry_sum(group),
                )
            )
    else:
        tables.append(
            Table(
                columns=columns(code, config),
                rows=[[text(c) for c in row(e, config)] for e in entries],
            )
        )
    return Question(
        code=code,
        name=question_name(code, report.locale),
        total_label=label(
            report, "totalAvoidedEmissions" if is_avoided(code) else "totalGhgEmissions"
        ),
        total=pdf_question_total(report.summary, code, entries),
        tables=tables,
    )


def scopes(report: GhgReport) -> list[Scope]:
    totals = {t.scope: t.total for t in report.summary.scope_totals}
    return [
        Scope(
            scope=block.scope,
            heading=scope_heading(report, block.scope),
            total=totals.get(block.scope, Decimal(0)),
            questions=[_question(report, q) for q in block.questions],
        )
        for block in report.summary.scopes
    ]


def html(report: GhgReport) -> tuple[str, str]:
    """The page and its footer."""
    methodology, total = label(report, "methodology"), label(report, "total")
    blocks = [
        {
            "heading": s.heading,
            "questions": [
                {
                    "name": q.name,
                    "total": f"{q.total_label}: {format_report_number(q.total)} {UNIT}",
                    "tables": [
                        {
                            "methodology": (
                                f"{methodology}: {t.methodology_label}" if t.methodology else None
                            ),
                            "total": (
                                f"{total}: {format_report_number(t.total)} {UNIT}"
                                if t.methodology
                                else None
                            ),
                            "headers": [pdf_header(report, c.header).upper() for c in t.columns],
                            "rows": t.rows,
                        }
                        for t in q.tables
                    ],
                }
                for q in s.questions
            ],
        }
        for s in scopes(report)
    ]
    page = render_to_string(
        "reports/ghg_report.html",
        {
            "title": report.title,
            "standards": STANDARDS,
            "scope_emission": label(report, "scopeEmission"),
            "details": pdf_details(report),
            "cards": [
                {"label": c.label, "value": format_report_number(c.value), "unit": UNIT}
                for c in cards(report)
            ],
            "scopes": blocks,
        },
    )
    footer = render_to_string("reports/ghg_footer.html", {"year": date.today().year})
    return page, footer


def render(report: GhgReport) -> bytes:
    return print_pdf(*html(report))


def print_pdf(page: str, footer: str) -> bytes:
    """Gotenberg only, no database: the route calls it after its transaction."""
    return gotenberg.html_to_pdf(page, page=gotenberg.A2_LANDSCAPE, footer_html=footer)


def file_name(report: GhgReport) -> str:
    """`GHG-Report-<site label, runs of non-alphanumerics as "-">.pdf`."""
    return f"GHG-Report-{re.sub(r'[^a-zA-Z0-9]+', '-', report.site_label)}.pdf"
