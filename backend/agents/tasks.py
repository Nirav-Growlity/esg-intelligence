"""Procrastinate tasks of the agents app."""

from datetime import datetime

import structlog
from django.db import close_old_connections, transaction
from django.db.models.functions import Now
from procrastinate.contrib.django import app

from agents.models import ActionStatus, PendingAction
from agents.operations import expire
from tenancy.scope import Scope, scoped

log = structlog.get_logger(__name__)


def expire_actions(now: datetime | None = None) -> int:
    """Marks proposals nobody decided in time, each with its audit row as confirm-time expiry
    writes. Confirm checks the time itself, so this only tidies the queue."""
    expired = 0
    with transaction.atomic(), scoped(Scope(kind="platform", actor_kind="system")):
        orgs = set(
            PendingAction.objects.filter(
                status=ActionStatus.PENDING, expires_at__lte=now or Now()
            ).values_list("org_id", flat=True)
        )
    for org_id in orgs:
        with transaction.atomic(), scoped(Scope(kind="org", org_id=org_id, actor_kind="system")):
            due = PendingAction.objects.filter(
                org_id=org_id, status=ActionStatus.PENDING, expires_at__lte=now or Now()
            ).select_for_update(skip_locked=True)
            for action in due:
                expire(action)
                expired += 1
    return expired


@app.periodic(cron="15 * * * *")
@app.task(name="agents.expire_actions", queue="agents", queueing_lock="agent-expiry")
def expire_pending_actions(timestamp: int) -> None:
    """Hourly at quarter past."""
    close_old_connections()
    try:
        log.info("agent_actions_expired", count=expire_actions())
    finally:
        close_old_connections()
