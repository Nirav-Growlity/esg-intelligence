"""Procrastinate tasks of the reports app (ADR 0020)."""

from datetime import timedelta

import structlog
from django.db import close_old_connections
from procrastinate.contrib.django import app

from reports import builders as _builders  # noqa: F401 (registers the job builders)
from reports import jobs, storage

log = structlog.get_logger(__name__)


@app.task(name="reports.run_report_job", queue="reports")
def run_report_job(job_id: str) -> None:
    # Sync tasks run on reused worker threads with no request cycle to close their connection.
    close_old_connections()
    try:
        jobs.run(job_id)
    finally:
        close_old_connections()


@app.periodic(cron="0 0 * * *")
@app.task(name="reports.clean_up_report_files", queue="reports", queueing_lock="report-cleanup")
def clean_up_report_files(timestamp: int) -> None:
    """Daily at 00:00: report objects older than 24 hours go (`reports.md`, "Cleanup")."""
    removed = storage.delete_older_than(timedelta(hours=24))
    log.info("report_files_removed", count=removed)
