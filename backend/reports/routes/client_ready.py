"""`/api/v1/reports/client-ready` (`reports.md`, "GHG client-ready options" and "generate").

- Both need the `reports.ghg_client_ready` feature; the report covers the caller's live sites.
- The deck (pptx) and the PDF deck are built in the request and handed out as a signed link, as
  today, drawn after the request's transaction commits (`after_commit`); the Word report runs as
  a job the browser polls (ADR 0020).
- A request today's schema would refuse gets 400 with the schema's first message, in today's
  field order (route.ts:38-60, :85).
"""

import re
import time
import uuid
from typing import Annotated, Any, Final

import structlog
from django.http import HttpRequest
from ninja import Query, Router, Status
from ninja.errors import HttpError
from pydantic import ConfigDict, WithJsonSchema

from core.problems import Problem
from core.schema import Schema
from reports import access, client_ready, deck_pdf, deck_pptx, jobs, storage
from reports.after_commit import AfterCommit
from reports.client_ready import ClientReadyError
from reports.schemas import DownloadLink, JobStarted

router = Router(tags=["reports"], by_alias=True)

ERRORS: dict[int, Any] = {400: Problem, 401: Problem, 403: Problem, 404: Problem, 422: Problem}
DOCX_KIND: Final = "client_ready_docx"
FORMATS: Final = ("pptx", "pdf", "docx")
SELECTIONS: Final = ("defra", "ghg_protocol")
LOCALE: Final = re.compile(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})?")
UNABLE: Final = "Unable to generate the GHG summary report."
log = structlog.get_logger(__name__)


class FinancialYearOut(Schema):
    start_year: int
    label: str
    period_label: str
    is_complete: bool


class OptionsOut(Schema):
    financial_years: list[FinancialYearOut]
    scope3_selection: str


class GenerateIn(Schema):
    """Checked by hand after parsing, so a refusal carries today's message and status."""

    model_config = ConfigDict(json_schema_extra={"required": ["siteIds", "financialYears"]})

    site_ids: Annotated[
        Any,
        WithJsonSchema(
            {
                "anyOf": [
                    {"type": "array", "items": {"type": "string", "format": "uuid"}, "minItems": 1},
                    {"type": "null"},
                ]
            }
        ),
    ] = None  # null: every accessible site
    format: Annotated[Any, WithJsonSchema({"type": "string", "enum": list(FORMATS)})] = "pptx"
    financial_years: Annotated[
        Any,
        WithJsonSchema(
            {"type": "array", "items": {"type": "integer"}, "minItems": 1, "maxItems": 4}
        ),
    ] = None
    scope3_selection: Annotated[
        Any, WithJsonSchema({"type": "string", "enum": list(SELECTIONS)})
    ] = None
    # The Word report's language; the deck and the PDF deck are English.
    locale: Annotated[Any, WithJsonSchema({"type": "string"})] = None


def _received(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int | float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object"


def _year_problem(value: Any) -> str | None:
    """Zod's first message for one year: a number, an integer, 2021 or later, not future."""
    if isinstance(value, bool) or not isinstance(value, int | float) or value != value:
        return "Financial year must be a valid year number."
    if value in (float("inf"), float("-inf")):
        return "Financial year must be a valid year number."
    if isinstance(value, float) and not value.is_integer():
        return "Financial year must be an integer."
    if value < client_ready.MIN_START_YEAR:
        return "Financial years prior to FY 2021-22 (start year 2021) are not supported."
    if value > client_ready.current_fy_start():
        return "Future financial years are not supported."
    return None


def _site_ids(value: Any) -> list[uuid.UUID] | None:
    if value is None:
        return None
    if not isinstance(value, list):
        raise HttpError(400, f"Invalid input: expected array, received {_received(value)}")
    if not value:
        raise HttpError(400, "Select at least one site.")
    ids = []
    for item in value:
        try:
            ids.append(uuid.UUID(item) if isinstance(item, str) else uuid.UUID(int=-1))
        except ValueError:
            raise HttpError(400, "Invalid site selection.") from None
    return ids


def parse(body: GenerateIn) -> tuple[list[uuid.UUID] | None, str, list[int], str | None]:
    """(site ids or None, format, sorted distinct years, Scope 3 choice) or 400."""
    if "site_ids" not in body.model_fields_set:
        raise HttpError(400, "Invalid input: expected array, received undefined")
    sites = _site_ids(body.site_ids)
    if body.format not in FORMATS:
        raise HttpError(400, 'Invalid option: expected one of "pptx"|"pdf"|"docx"')
    years = body.financial_years
    if not isinstance(years, list):
        received = "undefined" if years is None else _received(years)
        raise HttpError(400, f"Invalid input: expected array, received {received}")
    for value in years:
        problem = _year_problem(value)
        if problem:
            raise HttpError(400, problem)
    if not years:
        raise HttpError(400, "Select at least one financial year.")
    if len(years) > client_ready.MAX_FINANCIAL_YEARS:
        raise HttpError(400, "You can select at most 4 financial years.")
    selection = body.scope3_selection
    if "scope3_selection" in body.model_fields_set and selection not in SELECTIONS:
        raise HttpError(400, 'Invalid option: expected one of "defra"|"ghg_protocol"')
    return sites, body.format, sorted({int(y) for y in years}), selection


def _refusal(error: ClientReadyError) -> HttpError:
    return HttpError(error.status, error.message)


def _locale(value: Any) -> str:
    return value if isinstance(value, str) and LOCALE.fullmatch(value) else "en"


@router.get(
    "/options",
    response={200: OptionsOut, **ERRORS},
    operation_id="reports_client_ready_options",
)
def options(
    request: HttpRequest,
    site_ids: Annotated[str | None, Query(alias="siteIds")] = None,
) -> OptionsOut:
    """The financial years with reportable data for the sites (all reachable when none)."""
    who = access.caller(request, access.CLIENT_READY)
    requested: list[uuid.UUID] | None = None
    if site_ids is not None and site_ids.strip():
        try:
            requested = [uuid.UUID(part.strip()) for part in site_ids.split(",")]
        except ValueError:
            raise HttpError(400, "Invalid site selection.") from None
    try:
        sites = client_ready.resolve_sites(who.org, access.reachable_ids(who), requested)
    except ClientReadyError as error:
        raise _refusal(error) from None
    years = client_ready.financial_year_options(who.org, [s.id for s in sites])
    return OptionsOut(
        financial_years=[
            FinancialYearOut(
                start_year=y.start_year,
                label=y.label,
                period_label=y.period_label,
                is_complete=y.is_complete,
            )
            for y in years
        ],
        scope3_selection=who.org.scope_3_selection or "both",
    )


@router.post(
    "/generate",
    response={200: DownloadLink, 202: JobStarted, **ERRORS},
    operation_id="reports_client_ready_generate",
)
def generate(request: HttpRequest, body: GenerateIn) -> Any:
    """The deck or the PDF deck as a signed link; the Word report as a job to poll."""
    who = access.caller(request, access.CLIENT_READY)
    requested, kind, years, selection = parse(body)
    label = client_ready.generated_at_label()
    try:
        sites = client_ready.resolve_sites(who.org, access.reachable_ids(who), requested)
        if kind == "docx":
            # The job checks the years again when it builds; refusing here keeps today's
            # synchronous 400 for a year without data.
            available = client_ready.financial_year_options(who.org, [s.id for s in sites])
            if any(y not in {o.start_year for o in available} for y in years):
                raise ClientReadyError(
                    400, "One or more selected financial years have no reportable data."
                )
            job_id = jobs.start(
                who,
                DOCX_KIND,
                {
                    "siteIds": [str(s.id) for s in sites],
                    "financialYears": years,
                    "scope3Selection": selection,
                    "locale": _locale(body.locale),
                    "generatedAtLabel": label,
                },
                features=(access.CLIENT_READY,),
            )
            return Status(202, JobStarted(job_id=job_id))
        data = client_ready.build(who.org, sites, years, selection, label)
    except ClientReadyError as error:
        raise _refusal(error) from None
    org_id = who.org.pk
    name = client_ready.file_name(who.org.company_name, years, kind)

    def finish() -> DownloadLink:
        try:
            if kind == "pdf":
                body_bytes, content_type = deck_pdf.render(data), deck_pdf.CONTENT_TYPE
            else:
                body_bytes, content_type = deck_pptx.render(data), deck_pptx.CONTENT_TYPE
            if not body_bytes:
                raise RuntimeError(f"Generated {kind.upper()} document was empty.")
        except Exception:
            # Today's 500 message; the cause goes to the log only.
            log.exception("client_ready_render_failed", format=kind)
            raise HttpError(500, UNABLE) from None
        # Today's key shape plus a random part: two decks in the same millisecond must not share
        # a file.
        key = f"reports/temp/{org_id}/{int(time.time() * 1000)}-{uuid.uuid4().hex}-{name}"
        storage.put(key, body_bytes, content_type)
        url, expires = storage.signed_url(key, name)
        return DownloadLink(download_url=url, expires_at=expires, file_name=name)

    # The deck is drawn, printed and uploaded once the transaction has committed.
    return AfterCommit(request, finish)
