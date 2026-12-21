"""Report jobs: long reports run on the Procrastinate worker and the browser polls their status
(ADR 0020; today's job status files, `reports.md` "Data").

A job's status is JSON at `reports/jobs/<id>.json`: `status` processing, completed or error,
`stage`, `progress`, the org, the user who started it, its file and the feature keys it needs.
Only that user reads it, and only while those keys stay enabled (S28; dashboard export, GET).
A failed job keeps a fixed message; the raw error goes to the log only (`reports.md`, KEEP).
"""

import uuid
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

import structlog
from django.db import transaction
from ninja.errors import HttpError

from accounts.models import User
from ghg import entry_rules as rules
from orgs.models import Organization
from reports import storage
from reports.access import Caller
from tenancy.scope import Scope, scoped

log = structlog.get_logger(__name__)

PROCESSING: Final = "processing"
COMPLETED: Final = "completed"
ERROR: Final = "error"
FAILED_MESSAGE: Final = "Unable to generate the report."
# Longer than any build may take: the Word job stops at 295 s, Gotenberg at 200 s; the rest is
# the upload. A build still "processing" after this had its worker die.
BUILD_LIMIT_SECONDS: Final = 360


class JobFailure(Exception):
    """A failure whose message the user may see."""


@dataclass(frozen=True)
class Built:
    body: bytes
    file_name: str
    content_type: str


@dataclass(frozen=True)
class JobContext:
    job_id: str
    org_id: uuid.UUID
    user_id: uuid.UUID
    params: Mapping[str, Any]

    @contextmanager
    def scope(self) -> Iterator[tuple[User, Organization]]:
        """A short transaction in the user's org scope, for database reads."""
        with (
            transaction.atomic(),
            scoped(Scope(kind="org", org_id=self.org_id, user_id=self.user_id, actor_kind="user")),
        ):
            user = User.objects.get(pk=self.user_id)
            org = Organization.objects.get(pk=self.org_id)
            yield user, org

    def stage(self, stage: str, progress: int) -> None:
        _update(self.job_id, stage=stage, progress=progress)


Builder = Callable[[JobContext], Built]
BUILDERS: dict[str, Builder] = {}


def builder(kind: str) -> Callable[[Builder], Builder]:
    def register(fn: Builder) -> Builder:
        BUILDERS[kind] = fn
        return fn

    return register


def _key(job_id: str) -> str:
    return f"reports/jobs/{job_id}.json"


def _update(job_id: str, **fields: Any) -> None:
    status = storage.get_json(_key(job_id)) or {}
    storage.put_json(_key(job_id), {**status, **fields, "updatedAt": _now()})


def _now() -> str:
    return datetime.now(UTC).isoformat()


def start(who: Caller, kind: str, params: Mapping[str, Any], features: tuple[str, ...]) -> str:
    # Imported here: tasks import the builders, which import this module.
    from reports.tasks import run_report_job

    job_id = str(uuid.uuid4())
    storage.put_json(
        _key(job_id),
        {
            "status": PROCESSING,
            "stage": "data",
            "progress": 0,
            "kind": kind,
            "orgId": str(who.org.pk),
            "userId": str(who.user.pk),
            "features": list(features),
            "params": dict(params),
            "createdAt": _now(),
        },
    )
    run_report_job.defer(job_id=job_id)
    return job_id


def run(job_id: str) -> None:
    """The worker's side: build, upload, record the result."""
    status = storage.get_json(_key(job_id))
    if status is None or status.get("status") != PROCESSING:
        return
    _update(job_id, startedAt=_now())
    ctx = JobContext(
        job_id=job_id,
        org_id=uuid.UUID(status["orgId"]),
        user_id=uuid.UUID(status["userId"]),
        params=status.get("params", {}),
    )
    try:
        built = BUILDERS[status["kind"]](ctx)
        key = f"reports/jobs/{job_id}/{built.file_name}"
        storage.put(key, built.body, built.content_type)
    except JobFailure as failure:
        _update(job_id, status=ERROR, message=str(failure))
        return
    except Exception:
        log.exception("report_job_failed", job_id=job_id, kind=status.get("kind"))
        _update(job_id, status=ERROR, message=FAILED_MESSAGE)
        return
    _update(job_id, status=COMPLETED, progress=100, fileKey=key, fileName=built.file_name)


def read(who: Caller, job_id: str) -> dict[str, Any]:
    """The status for its own user; anything else is 404 "Job not found" (route.ts:232-244)."""
    try:
        uuid.UUID(job_id)
    except ValueError:
        raise HttpError(404, "Job not found") from None
    status = storage.get_json(_key(job_id))
    if (
        status is None
        or status.get("orgId") != str(who.org.pk)
        or status.get("userId") != str(who.user.pk)
        or not all(rules.feature_on(who.org, key) for key in status.get("features", []))
    ):
        raise HttpError(404, "Job not found")
    if _died(status):
        # Answered, not saved: `run` skips a job that is not processing, so a retry still builds.
        return {
            "status": ERROR,
            "stage": status.get("stage"),
            "progress": status.get("progress", 0),
            "message": FAILED_MESSAGE,
        }
    out: dict[str, Any] = {
        "status": status["status"],
        "stage": status.get("stage"),
        "progress": status.get("progress", 0),
    }
    if status["status"] == COMPLETED:
        url, expires = storage.signed_url(status["fileKey"], status["fileName"])
        out.update(downloadUrl=url, expiresAt=expires.isoformat(), fileName=status["fileName"])
    if status["status"] == ERROR:
        out["message"] = status.get("message") or "Unknown error"
    return out


def _died(status: Mapping[str, Any]) -> bool:
    """A build that started and outlived every limit; a job still queued is never failed by age."""
    started = status.get("startedAt")
    if status.get("status") != PROCESSING or not started:
        return False
    return (
        datetime.now(UTC) - datetime.fromisoformat(started)
    ).total_seconds() > BUILD_LIMIT_SECONDS
