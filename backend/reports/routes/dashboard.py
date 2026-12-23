"""The dashboard PDF: `POST /api/v1/reports/dashboard/pdf` (dashboard.md O5, ADR 0022).

The body is the dashboard's own filters; the job prints the GHG dashboard for them. The status
is polled at `GET /api/v1/reports/jobs/{job_id}` (O6), by the requester only (S28).
"""

from typing import Any

from django.http import HttpRequest
from ninja import Router, Status

from core.problems import Problem
from dashboard.api import ALL_SITES
from dashboard.periods import resolve_site
from reports import access, jobs
from reports.dashboard_pdf import KIND, DashboardPdfIn
from reports.schemas import JobStarted

router = Router(by_alias=True)

ERRORS: dict[int, Any] = {400: Problem, 401: Problem, 403: Problem, 404: Problem, 422: Problem}


@router.post("/pdf", response={202: JobStarted, **ERRORS}, operation_id="reports_dashboard_pdf")
def dashboard_pdf(request: HttpRequest, payload: DashboardPdfIn) -> Status[JobStarted]:
    """Starts the PDF of the GHG dashboard for these filters."""
    who = access.caller(request, *access.DASHBOARD_FEATURES)
    access.refuse_read_only(who)
    if payload.site != ALL_SITES:
        # The dashboard's own messages: unknown or locked 404, outside the assignment 403.
        resolve_site(who.user, who.org, payload.site)
    job_id = jobs.start(
        who, KIND, payload.model_dump(mode="json"), features=access.DASHBOARD_FEATURES
    )
    return Status(202, JobStarted(job_id=job_id))
