"""Shared report responses, camelCase on the wire."""

from datetime import datetime

from core.schema import Schema


class DownloadLink(Schema):
    """A signed link valid 3600 s, as today (`{downloadUrl, expiresAt}`)."""

    download_url: str
    expires_at: datetime
    file_name: str


class JobStarted(Schema):
    job_id: str


class JobStatus(Schema):
    status: str
    stage: str | None = None
    progress: int = 0
    download_url: str | None = None
    expires_at: datetime | None = None
    file_name: str | None = None
    message: str | None = None
