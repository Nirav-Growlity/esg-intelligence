"""The dashboard PDF (ADR 0022; dashboard.md "Reports and exports", O5 and O6).

Today a headless browser opens the live screen with the caller's cookies (S22). Here the server
builds the dashboard's data with the dashboard API itself, for the requesting user's sites and
feature keys, embeds it in the print bundle's page (`frontend/print`, built by
`bun run build:print`) and Gotenberg prints that page without network access: one page 1440 px
wide and as tall as the content, every chart year shown, as today's print mode.
"""

from pathlib import Path
from typing import Annotated, Any, Final, Literal

from django.conf import settings
from django.utils.html import json_script
from ninja.errors import HttpError
from pydantic import Field

from core.schema import Schema
from dashboard import api as dashboard_api
from ghg import entry_rules as rules
from reports import gotenberg, jobs
from reports.access import DASHBOARD_FEATURES
from reports.jobs import Built, JobContext, JobFailure

KIND: Final = "dashboard_pdf"
# The GHG clean route has no category or type and sends no download name (dashboard.md O5).
FILE_NAME: Final = "dashboard-report.pdf"
# Width and margins as today (route.ts:87-109); `singlePage` makes the page as tall as the
# content, so the height here is only Gotenberg's starting size.
PAGE: Final = gotenberg.Page("1440px", "1080px", "20px", "30px", "20px", "20px")
DATA_ID: Final = "report-data"

Year = Annotated[int, Field(ge=1900, le=2100)]
Month = Annotated[int, Field(ge=1, le=12)]


class DashboardPdfIn(Schema):
    """The dashboard's own filters (its URL query), never a URL: the target is fixed."""

    site: str = dashboard_api.ALL_SITES
    # Absent: read from the months, as the screen's URL does (CY 1-12, FY 4-3, else Timeframe).
    year_type: Literal["CY", "FY", "TIMEFRAME"] | None = None
    from_year: Year
    from_month: Month
    to_year: Year
    to_month: Month
    baseline_year: Year | None = None
    scope3_view: Literal["defra", "ghg_protocol"] | None = None
    scope1_view_mode: Literal["total", "breakdown", "Q1", "Q2", "Q3"] = "total"
    scope2_view_mode: Literal["total", "breakdown", "Q4", "Q5", "Q19"] = "total"


def year_type(params: DashboardPdfIn) -> str:
    if params.year_type is not None:
        return params.year_type
    same_year = params.from_year == params.to_year
    if same_year and (params.from_month, params.to_month) == (1, 12):
        return "CY"
    if params.to_year == params.from_year + 1 and (params.from_month, params.to_month) == (4, 3):
        return "FY"
    return "TIMEFRAME"


def report_data(user: Any, org: Any, params: DashboardPdfIn) -> dict[str, Any]:
    """What the print page draws: the dashboard API's own answer for this user, plus the
    filters the screen held. Raises HttpError as the API does (features, site)."""
    kind = year_type(params)
    # A Timeframe never compares (dashboard.md O5: baselineYear only when not CUSTOM).
    baseline = params.baseline_year if kind != "TIMEFRAME" else None
    # The API's own build, so the figures cannot drift from the screen's.
    dashboard = dashboard_api.build(
        user,
        org,
        params.site,
        params.from_year,
        params.from_month,
        params.to_year,
        params.to_month,
        baseline,
    )
    window = dashboard.current.window
    site_name = next((s.name for s in dashboard.sites if str(s.id) == params.site), None)
    return {
        "dashboard": dashboard.model_dump(mode="json", by_alias=True),
        "site": params.site,
        "siteName": site_name,
        "filters": {
            "yearType": kind,
            "fromYear": window.from_year,
            "fromMonth": window.from_month,
            "toYear": window.to_year,
            "toMonth": window.to_month,
            "baselineYear": baseline,
            # As the screen's Filters: only an explicit GHG Protocol overrides the org's choice.
            "emissionType": "ghg_protocol" if params.scope3_view == "ghg_protocol" else None,
            "scope1": params.scope1_view_mode,
            "scope2": params.scope2_view_mode,
        },
    }


def print_dir() -> Path:
    default = Path(settings.BASE_DIR).parent / "frontend" / "dist-print"
    return Path(getattr(settings, "REPORT_PRINT_DIR", None) or default)


def print_files() -> tuple[str, dict[str, bytes]]:
    """The built print page and the files beside it (Vite inlines scripts and styles)."""
    folder = print_dir()
    index = folder / "index.html"
    if not index.is_file():
        raise JobFailure(
            "The dashboard print files are missing. Build them with `bun run build:print`."
        )
    assets = {
        path.name: path.read_bytes()
        for path in sorted(folder.iterdir())
        if path.is_file() and path.name != "index.html"
    }
    return index.read_text(encoding="utf-8"), assets


def page_html(index_html: str, data: dict[str, Any]) -> str:
    """The data as `<script type="application/json">` before the last `</body>` (the inlined
    bundle comes earlier and may hold that text), with `<`, `>` and `&` escaped, so text from
    the client (site names) can never close the tag."""
    page, marker, rest = index_html.rpartition("</body>")
    if not marker:
        raise JobFailure("The dashboard print page is malformed.")
    return f"{page}{json_script(data, DATA_ID)}{marker}{rest}"


@jobs.builder(KIND)
def build(ctx: JobContext) -> Built:
    params = DashboardPdfIn.model_validate(ctx.params)
    with ctx.scope() as (user, org):
        # Sites and keys again at build time: an assignment or a feature may have changed.
        if not all(rules.feature_on(org, key) for key in DASHBOARD_FEATURES):
            raise JobFailure("Feature unavailable")
        try:
            data = report_data(user, org, params)
        except HttpError as error:
            raise JobFailure(str(error)) from error
    ctx.stage("render", 50)
    index_html, assets = print_files()
    pdf = gotenberg.html_to_pdf(
        page_html(index_html, data),
        page=PAGE,
        assets=assets,
        single_page=True,
        wait_for_ready=True,
    )
    return Built(pdf, FILE_NAME, "application/pdf")
