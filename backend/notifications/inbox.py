"""What both inboxes share: the page, the keyset cursor and the caller checks
(notifications.md, "List (user inbox)" and "List, mark read, clear (admin inbox)")."""

import base64
import binascii
import json
import math
import re
from datetime import UTC, datetime
from typing import Any, Final
from uuid import UUID

from django.db.models import Q, QuerySet
from ninja.errors import HttpError

from accounts.principal import Principal
from core.schema import Schema
from notifications.models import ADMIN_TYPES, Notification
from operations.core import OperationError

DEFAULT_LIMIT: Final = 20
MAX_LIMIT: Final = 50
BAD_CURSOR: Final = "Invalid notification cursor"
NOT_FOUND: Final = "Notification not found"
UNAUTHORIZED: Final = "Unauthorized"
FORBIDDEN: Final = "Forbidden"
# Today's admin inbox also asks for this grant, which every Super Admin holds.
ADMIN_GRANT: Final = "role_management.view"


class NotificationOut(Schema):
    id: UUID
    type: str
    title: str
    message: str
    data: dict[str, Any]
    read_at: datetime | None
    created_at: datetime


def out(row: Notification) -> NotificationOut:
    return NotificationOut(
        id=row.pk,
        type=row.type,
        title=row.title,
        message=row.message,
        data=row.data,
        read_at=row.read_at,
        created_at=row.created_at,
    )


JS_DECIMAL: Final = re.compile(r"[+-]?(Infinity|(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?)")


def _js_number(text: str) -> float:
    """JavaScript's Number(text) for a query value; nan where it gives NaN."""
    text = text.strip()
    if not text:
        return 0.0
    if JS_DECIMAL.fullmatch(text):
        return float(text)
    try:
        return float(int(text, 0)) if text[:2].lower() in ("0x", "0o", "0b") else math.nan
    except ValueError:
        return math.nan


def _clamp(wanted: float) -> int:
    return math.floor(max(1.0, min(float(MAX_LIMIT), wanted)))


def limit_of(value: str | None) -> int:
    """Today's user route (route.ts:11-15): 20 when not a finite number, else floored into 1-50."""
    wanted = _js_number(value or str(DEFAULT_LIMIT))
    return _clamp(wanted) if math.isfinite(wanted) else DEFAULT_LIMIT


def admin_limit_of(value: str | None) -> int:
    """Today's admin route (admin/notifications/route.ts:19, AdminNotifications.ts:44):
    0 and NaN are 20, Infinity is 50."""
    wanted = _js_number(value or str(DEFAULT_LIMIT))
    return _clamp(wanted if wanted and not math.isnan(wanted) else DEFAULT_LIMIT)


def encode_cursor(row: Notification) -> str:
    raw = json.dumps({"createdAt": row.created_at.isoformat(), "id": str(row.pk)})
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def _decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        values = json.loads(base64.urlsafe_b64decode(padded))
        created_at = datetime.fromisoformat(values["createdAt"])
        # The database compares in UTC; a date at the edge of the calendar has no UTC value.
        created_at.astimezone(UTC)
        return created_at, UUID(values["id"])
    except (
        binascii.Error,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        UnicodeDecodeError,
        OverflowError,
    ):
        raise HttpError(400, BAD_CURSOR) from None


def page(
    rows: QuerySet[Notification], size: int, cursor: str | None
) -> tuple[list[Notification], str | None]:
    """Newest first by (created_at, id); one extra row tells whether another page follows."""
    if cursor:
        created_at, pk = _decode_cursor(cursor)
        rows = rows.filter(Q(created_at__lt=created_at) | Q(created_at=created_at, pk__lt=pk))
    found = list(rows.order_by("-created_at", "-id")[: size + 1])
    more = len(found) > size
    found = found[:size]
    return found, encode_cursor(found[-1]) if more and found else None


def user_rows(principal: Principal) -> QuerySet[Notification]:
    """The caller's own rows in their org; anyone without an org is 401 (route.ts:19)."""
    org_id = principal.user.org_id
    if org_id is None:
        raise OperationError(401, "unauthorized", UNAUTHORIZED)
    return Notification.objects.filter(user_id=principal.user.pk, org_id=org_id)


def admin_rows(principal: Principal) -> QuerySet[Notification]:
    """The caller's Super Admin rows (AdminNotifications.ts:60-61). Run in platform scope."""
    staff = principal.staff
    if staff is None or not staff.is_super_admin or ADMIN_GRANT not in staff.grants:
        raise OperationError(403, "forbidden", FORBIDDEN)
    return Notification.objects.filter(
        user_id=principal.user.pk, org__isnull=True, type__in=ADMIN_TYPES
    )
