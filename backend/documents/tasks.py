"""Procrastinate tasks of the documents app."""

import json
from datetime import datetime, timedelta
from typing import Any, Final
from uuid import UUID

import structlog
from asgiref.sync import async_to_sync
from django.db import close_old_connections, transaction
from django.utils import timezone
from procrastinate.contrib.django import app
from procrastinate.contrib.django.django_connector import DjangoConnector
from procrastinate.jobs import Status
from procrastinate.manager import JobManager

from agents.models import ActionStatus, PendingAction
from audit.writer import record
from documents import reading
from documents.models import Document, DocumentError
from files.storage import store
from ghg.models import Entry
from tenancy.scope import Scope, scoped

log = structlog.get_logger(__name__)

# Documents share the worker with reports. Jobs of one lane run one at a time, so reading never
# holds more than this many of its four slots, and one org's pile stays in one lane.
LANES: Final = 2
KEEP: Final = timedelta(days=30)
# A document that took its worker down this often is not tried again.
MAX_ATTEMPTS: Final = 2


@app.task(name="documents.read", queue="documents")
def read_document(document_id: str, org_id: str, user_id: str) -> None:
    close_old_connections()
    try:
        reading.run(UUID(document_id), UUID(org_id), UUID(user_id))
    finally:
        close_old_connections()


def queue(document: Document) -> None:
    lane = document.org_id.int % LANES
    read_document.configure(lock=f"documents-{lane}").defer(
        document_id=str(document.pk), org_id=str(document.org_id), user_id=str(document.user_id)
    )


def recover_stalled() -> int:
    """A worker that died keeps its job, and the job its lane, until someone lets go of it."""
    # Its own manager over Django's connection: the worker's belongs to the worker's event loop.
    manager = JobManager(DjangoConnector())
    jobs = list(async_to_sync(manager.get_stalled_jobs)(task_name="documents.read"))
    for job in jobs:
        # Counted when an attempt ends, so the one that just died isn't in it yet.
        if job.attempts + 1 < MAX_ATTEMPTS:
            async_to_sync(manager.retry_job)(job)
            continue
        # Django's connection hands the arguments over as JSON text.
        sent: Any = job.task_kwargs
        args = json.loads(sent) if isinstance(sent, str) else sent
        reading.fail(
            UUID(str(args["document_id"])), UUID(str(args["org_id"])), DocumentError.FAILED
        )
        async_to_sync(manager.finish_job)(job, status=Status.FAILED, delete_job=False)
    return len(jobs)


@app.periodic(cron="*/5 * * * *")
@app.task(name="documents.recover_stalled", queue="documents", queueing_lock="document-recovery")
def recover_stalled_documents(timestamp: int) -> None:
    close_old_connections()
    try:
        if count := recover_stalled():
            log.warning("documents_recovered", count=count)
    finally:
        close_old_connections()


def discard_old_documents(now: datetime | None = None) -> int:
    """Removes documents no entry was confirmed from after 30 days, the object first, so a
    storage failure leaves the row for the next run."""
    now = now or timezone.now()
    with transaction.atomic(), scoped(Scope(kind="platform", actor_kind="system")):
        old = list(Document.objects.filter(created_at__lt=now - KEEP).values_list("pk", "org_id"))
    removed = 0
    for pk, org_id in old:
        with (
            transaction.atomic(),
            scoped(Scope(kind="org", org_id=org_id, actor_kind="system")),
        ):
            document = Document.objects.select_for_update().filter(pk=pk).first()
            if document is None or _in_use(document, now):
                continue
            store().delete([document.key])
            record(
                action="delete",
                module="documents",
                object_type="document",
                object_id=document.pk,
                summary=document.file_name,
                before={"fileName": document.file_name, "status": document.status},
            )
            document.delete()
            removed += 1
    return removed


def _in_use(document: Document, now: datetime) -> bool:
    # Proposals first: one confirmed between the two reads is then found as an entry.
    return (
        PendingAction.objects.filter(
            org_id=document.org_id,
            attachment_key=document.key,
            status=ActionStatus.PENDING,
            expires_at__gt=now,
        ).exists()
        or Entry.objects.filter(
            org_id=document.org_id, file_key=document.key, deleted_at__isnull=True
        ).exists()
    )


@app.periodic(cron="45 0 * * *")
@app.task(name="documents.discard_old", queue="documents", queueing_lock="document-cleanup")
def discard_old(timestamp: int) -> None:
    """Daily at 00:45, after the upload cleanup."""
    close_old_connections()
    try:
        log.info("old_documents_removed", count=discard_old_documents())
    finally:
        close_old_connections()
