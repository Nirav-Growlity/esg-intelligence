"""Where a line stands, read from its proposal."""

from typing import Final

from django.utils import timezone

from agents.models import ActionStatus, PendingAction
from documents.models import DocumentLine

# Waits for the person: never proposed, or its proposal expired or was refused at confirm.
OPEN: Final = "open"
READY: Final = "ready"
CONFIRMED: Final = "confirmed"
DISMISSED: Final = "dismissed"


def state_of(line: DocumentLine, action: PendingAction | None) -> str:
    if line.dismissed_at is not None:
        return DISMISSED
    if action is None:
        return OPEN
    if action.status == ActionStatus.CONFIRMED:
        return CONFIRMED
    if action.status == ActionStatus.REJECTED:
        return DISMISSED
    if action.status == ActionStatus.PENDING and action.expires_at > timezone.now():
        return READY
    return OPEN
