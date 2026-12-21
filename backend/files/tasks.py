"""Procrastinate tasks of the files app."""

from collections import defaultdict
from datetime import datetime
from uuid import UUID

import structlog
from django.db import close_old_connections, transaction
from procrastinate.contrib.django import app

from files.models import Upload
from files.storage import store
from files.uploads import stale
from tenancy.scope import Scope, scoped

log = structlog.get_logger(__name__)


def discard_stale_uploads(now: datetime | None = None) -> int:
    """Removes uploads nobody claimed within a day, object first, so a storage failure leaves the
    row for the next run. A claim never succeeds after a day, so none can race this."""
    with transaction.atomic(), scoped(Scope(kind="platform", actor_kind="system")):
        rows = [(u.org_id, u.pk, u.key) for u in stale(now)]
    by_org: dict[UUID, list[tuple[UUID, str]]] = defaultdict(list)
    for org_id, pk, key in rows:
        by_org[org_id].append((pk, key))
    for org_id, uploads in by_org.items():
        store().delete([key for _, key in uploads])
        with (
            transaction.atomic(),
            scoped(Scope(kind="org", org_id=org_id, actor_kind="system")),
        ):
            Upload.objects.filter(pk__in=[pk for pk, _ in uploads]).delete()
    return len(rows)


@app.periodic(cron="30 0 * * *")
@app.task(name="files.discard_stale_uploads", queue="files", queueing_lock="upload-cleanup")
def clean_up_uploads(timestamp: int) -> None:
    """Daily at 00:30, after the report cleanup."""
    close_old_connections()
    try:
        log.info("stale_uploads_removed", count=discard_stale_uploads())
    finally:
        close_old_connections()
