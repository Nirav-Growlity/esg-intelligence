"""Report reads, mounted at /api/v1/reports (`reports.md`, Operations).

Reports save nothing a user owns: files go to temporary storage and jobs to their status files,
so these are reads, not operations. Each area has its own router in `routes/`.
"""

from typing import Any

from django.http import HttpRequest
from ninja import Router

from accounts.http_auth import SessionAuth
from core.problems import Problem
from reports import access, jobs
from reports.routes import client_ready, dashboard, ghg
from reports.schemas import JobStatus

router = Router(tags=["reports"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {400: Problem, 401: Problem, 403: Problem, 404: Problem, 422: Problem}

router.add_router("/ghg", ghg.router)
router.add_router("/client-ready", client_ready.router)
router.add_router("/dashboard", dashboard.router)


@router.get("/jobs/{job_id}", response={200: JobStatus, **ERRORS}, operation_id="reports_job")
def job_status(request: HttpRequest, job_id: str) -> JobStatus:
    """A report job's status, for the user who started it."""
    return JobStatus(**jobs.read(access.caller(request), job_id))
