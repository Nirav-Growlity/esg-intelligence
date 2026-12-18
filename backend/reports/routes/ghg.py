"""The GHG report: page preview, PDF and Excel (`reports.md`, "GHG report PDF" and "GHG report
Excel"), under /api/v1/reports/ghg.

- `GET /preview` (reports.ghg.preview): the report page's figures and tables.
- `POST /pdf` (reports.ghg.download): rendered by Gotenberg, stored under `reports/temp/` and
  handed out as a link signed for 3600 s.
- `GET|POST /xlsx` (reports.ghg.download): the workbook itself, as an attachment.

A read-only "login as" session may not download (readOnlyRoutes.test.ts:11). Errors are
problem+json; a failed render says so without the raw error (today returned the stack: FIX).
"""

import json
import time
import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Final
from urllib.parse import quote

import structlog
from django.http import HttpRequest, HttpResponse
from django.http.request import RawPostDataException
from ninja import Query, Router
from ninja.errors import HttpError
from pydantic import PlainSerializer

from core.locale import request_locale
from core.problems import Problem
from core.schema import Schema
from reports import access, ghg_excel, ghg_pdf, gotenberg, storage
from reports.after_commit import AfterCommit
from reports.columns import text
from reports.ghg_pdf import Table
from reports.ghg_report import (
    GhgReport,
    ReportRequest,
    build,
    cards,
    pdf_details,
    pdf_header,
    scope_label,
)
from reports.schemas import DownloadLink

log = structlog.get_logger(__name__)

router = Router(tags=["reports"], by_alias=True)

ERRORS: dict[int, Any] = {400: Problem, 401: Problem, 403: Problem, 404: Problem, 422: Problem}
RENDER_FAILED: Final = "The report could not be generated."
XLSX_RESPONSE: Final = {
    "responses": {
        200: {
            "description": "The workbook",
            "content": {ghg_excel.CONTENT_TYPE: {"schema": {"type": "string", "format": "binary"}}},
        }
    }
}

# `format(d, "f")`: every digit the engine summed; the page rounds for display.
Amount = Annotated[Decimal, PlainSerializer(lambda d: format(d, "f"), return_type=str)]


class GhgReportIn(Schema):
    """Today's body; `exportedAtIso` and `timeZone` were sent and never read."""

    locale: str | None = None
    site_id: str | None = None
    myear: str | None = None
    start: str | None = None
    end: str | None = None
    exported_at_label: str | None = None
    site_name: str | None = None


class GhgReportDetail(Schema):
    label: str
    value: str


class GhgReportCard(Schema):
    label: str
    value: Amount


class GhgReportColumn(Schema):
    header: str
    is_numeric: bool


class GhgReportTable(Schema):
    # GHG Protocol categories: one table per methodology ("default" when the row has none).
    methodology: str | None
    methodology_label: str | None
    total: Amount | None
    columns: list[GhgReportColumn]
    rows: list[list[str]]


class GhgReportQuestion(Schema):
    code: str
    name: str
    total_label: str
    total: Amount
    is_protocol: bool
    tables: list[GhgReportTable]


class GhgReportScope(Schema):
    scope: str
    heading: str
    label: str
    total: Amount
    questions: list[GhgReportQuestion]


class GhgReportPreview(Schema):
    title: str
    site_label: str
    measurement_year: str
    start: date
    end: date
    reporting_year: str
    reporting_period: str
    scope3_selection: str
    details: list[GhgReportDetail]
    cards: list[GhgReportCard]
    scopes: list[GhgReportScope]


def _report(request: HttpRequest, body: ReportRequest, feature: str) -> GhgReport:
    who = access.caller(request, feature)
    if feature == access.GHG_DOWNLOAD:
        access.refuse_read_only(who)
    # Labels read the request's locale cookie, as today's next-intl config does.
    return build(who, replace(body, ui_locale=request_locale(request)))


def _table(report: GhgReport, table: Table) -> GhgReportTable:
    return GhgReportTable(
        methodology=table.methodology,
        methodology_label=table.methodology_label,
        total=table.total,
        columns=[
            GhgReportColumn(header=pdf_header(report, c.header), is_numeric=c.is_numeric)
            for c in table.columns
        ],
        rows=table.rows,
    )


@router.get(
    "/preview", response={200: GhgReportPreview, **ERRORS}, operation_id="reports_ghg_preview"
)
def preview(
    request: HttpRequest,
    site_id: Annotated[str | None, Query(alias="siteId")] = None,
    myear: str | None = None,
    start: str | None = None,
    end: str | None = None,
    locale: str | None = None,
    site_name: Annotated[str | None, Query(alias="siteName")] = None,
) -> GhgReportPreview:
    """The report page: header, cards and every table, cells as the PDF prints them."""
    report = _report(
        request,
        ReportRequest(
            locale=locale or "en",
            site_id=site_id,
            myear=myear,
            start=start,
            end=end,
            site_name=site_name,
        ),
        access.GHG_PREVIEW,
    )
    return GhgReportPreview(
        title=report.title,
        site_label=report.site_label,
        measurement_year=report.year_type,
        start=report.start,
        end=report.end,
        reporting_year=report.measurement_year_label,
        reporting_period=report.period_label,
        scope3_selection=report.summary.scope3_selection,
        details=[GhgReportDetail(label=d.label, value=d.value) for d in pdf_details(report)],
        cards=[GhgReportCard(label=c.label, value=c.value) for c in cards(report)],
        scopes=[
            GhgReportScope(
                scope=s.scope,
                heading=s.heading,
                label=scope_label(report, s.scope),
                total=s.total,
                questions=[
                    GhgReportQuestion(
                        code=q.code,
                        name=q.name,
                        total_label=q.total_label,
                        total=q.total,
                        is_protocol=q.code.startswith("C") and len(q.code) <= 3,
                        tables=[_table(report, t) for t in q.tables],
                    )
                    for q in s.questions
                ],
            )
            for s in ghg_pdf.scopes(report)
        ],
    )


def _request(body: GhgReportIn, locale: str | None = None) -> ReportRequest:
    return ReportRequest(
        locale=locale or body.locale or "en",
        site_id=body.site_id,
        myear=body.myear,
        start=body.start,
        end=body.end,
        exported_at_label=body.exported_at_label,
        site_name=body.site_name,
    )


@router.post("/pdf", response={200: DownloadLink, **ERRORS}, operation_id="reports_ghg_pdf")
def pdf(request: HttpRequest, payload: GhgReportIn, locale: str | None = None) -> AfterCommit:
    """The A2 landscape PDF, as a link signed for 3600 s."""
    report = _report(request, _request(payload, locale), access.GHG_DOWNLOAD)
    page, footer = ghg_pdf.html(report)
    org_id = report.org.pk
    name = ghg_pdf.file_name(report)

    def finish() -> DownloadLink:
        try:
            body = ghg_pdf.print_pdf(page, footer)
        except gotenberg.RenderError:
            log.exception("ghg_report_pdf_failed", org_id=str(org_id))
            raise HttpError(500, RENDER_FAILED) from None
        # Today's key shape plus a random part: two exports in one millisecond must not share
        # a file.
        key = f"reports/temp/report-{org_id}-{int(time.time() * 1000)}-{uuid.uuid4().hex}.pdf"
        storage.put(key, body, "application/pdf")
        url, expires_at = storage.signed_url(key, name)
        return DownloadLink(download_url=url, expires_at=expires_at, file_name=name)

    # Gotenberg and the upload run once the transaction has committed.
    return AfterCommit(request, finish)


def _xlsx(request: HttpRequest, report_request: ReportRequest) -> HttpResponse:
    report = _report(request, report_request, access.GHG_DOWNLOAD)
    try:
        content = ghg_excel.workbook(report)
    except ghg_excel.NoData as no_data:
        raise HttpError(404, str(no_data)) from None
    name = ghg_excel.file_name(report)
    response = HttpResponse(content, content_type=ghg_excel.CONTENT_TYPE)
    response["Content-Disposition"] = (
        f"attachment; filename=\"{name}\"; filename*=UTF-8''{quote(name)}"
    )
    return response


def _picked(query: str | None, body: Any, key: str) -> str | None:
    """`searchParams.get(key) || body?.[key] || null`."""
    if query:
        return query
    value = body.get(key) if isinstance(body, dict) else None
    if value is None or value is False or value == "" or value == 0:
        return None
    return value if isinstance(value, str) else text(value)


def _xlsx_request(query: dict[str, str | None], body: Any) -> ReportRequest:
    return ReportRequest(
        locale=_picked(query["locale"], body, "locale") or "en",
        site_id=_picked(query["siteId"], body, "siteId"),
        myear=_picked(query["myear"], body, "myear"),
        start=_picked(query["start"], body, "start"),
        end=_picked(query["end"], body, "end"),
        exported_at_label=_picked(query["exportedAtLabel"], body, "exportedAtLabel"),
        site_name=_picked(query["siteName"], body, "siteName"),
    )


@router.get("/xlsx", response=ERRORS, operation_id="reports_ghg_xlsx", openapi_extra=XLSX_RESPONSE)
def xlsx(
    request: HttpRequest,
    site_id: Annotated[str | None, Query(alias="siteId")] = None,
    myear: str | None = None,
    start: str | None = None,
    end: str | None = None,
    locale: str | None = None,
    site_name: Annotated[str | None, Query(alias="siteName")] = None,
    exported_at_label: Annotated[str | None, Query(alias="exportedAtLabel")] = None,
) -> HttpResponse:
    """The workbook, filters in the query."""
    query = {
        "siteId": site_id,
        "myear": myear,
        "start": start,
        "end": end,
        "locale": locale,
        "siteName": site_name,
        "exportedAtLabel": exported_at_label,
    }
    return _xlsx(request, _xlsx_request(query, None))


@router.post(
    "/xlsx",
    response=ERRORS,
    operation_id="reports_ghg_xlsx_post",
    openapi_extra={
        **XLSX_RESPONSE,
        "requestBody": {
            "required": False,
            "content": {
                "application/json": {"schema": {"$ref": "#/components/schemas/GhgReportIn"}}
            },
        },
    },
)
def xlsx_post(
    request: HttpRequest,
    site_id: Annotated[str | None, Query(alias="siteId")] = None,
    myear: str | None = None,
    start: str | None = None,
    end: str | None = None,
    locale: str | None = None,
    site_name: Annotated[str | None, Query(alias="siteName")] = None,
    exported_at_label: Annotated[str | None, Query(alias="exportedAtLabel")] = None,
) -> HttpResponse:
    """The workbook, filters in the query, the JSON body or both (the query wins per field).
    Neither is 400, as today (export-excel/route.tsx:178)."""
    try:
        body: Any = json.loads(request.body) if request.body else None
    except ValueError, RawPostDataException:
        # Not JSON, or a form post whose stream is already read: today's `json().catch(null)`.
        body = None
    body_given = body not in (None, False, 0, "")
    if not body_given and not request.META.get("QUERY_STRING"):
        raise HttpError(400, "Invalid request body")
    query = {
        "siteId": site_id,
        "myear": myear,
        "start": start,
        "end": end,
        "locale": locale,
        "siteName": site_name,
        "exportedAtLabel": exported_at_label,
    }
    return _xlsx(request, _xlsx_request(query, body))
