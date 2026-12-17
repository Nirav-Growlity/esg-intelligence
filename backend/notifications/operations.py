"""Marking read and clearing, in both inboxes (notifications.md; ADR 0024 point 4: audited like
every save, kept off the organization's Audit Logs by audit.visibility)."""

from typing import Final
from uuid import UUID

from django.utils import timezone

from audit.writer import record
from core.schema import Schema
from notifications.inbox import NOT_FOUND, NotificationOut, admin_rows, out, user_rows
from operations.core import Context, Operation, OperationError
from operations.registry import register
from tenancy.scope import current, scoped

MODULE: Final = "notifications"


class NotificationRef(Schema):
    id: UUID


class Cleared(Schema):
    count: int


class Nothing(Schema):
    pass


def _not_found() -> OperationError:
    return OperationError(404, "not_found", NOT_FOUND)


@register
class MarkRead(Operation[NotificationRef, NotificationOut]):
    """Keeps the first read time (notificationRepository.ts:197-211)."""

    name = "notifications.mark_read"
    input = NotificationRef
    output = NotificationOut

    def authorize(self, ctx: Context, data: NotificationRef) -> None:
        user_rows(ctx.signed_in())

    def execute(self, ctx: Context, data: NotificationRef) -> NotificationOut:
        row = user_rows(ctx.signed_in()).select_for_update().filter(pk=data.id).first()
        if row is None:
            raise _not_found()
        before = row.read_at
        if row.read_at is None:
            row.read_at = timezone.now()
            row.save(update_fields=["read_at"])
        record(
            action="read",
            module=MODULE,
            object_type="notifications",
            object_id=row.pk,
            summary="Read a notification",
            before={"read_at": before},
            after={"read_at": row.read_at},
        )
        return out(row)


@register
class Clear(Operation[Nothing, Cleared]):
    """Deletes every row of the caller in their org, read or not
    (notificationRepository.ts:219)."""

    name = "notifications.clear"
    input = Nothing
    output = Cleared

    def authorize(self, ctx: Context, data: Nothing) -> None:
        user_rows(ctx.signed_in())

    def execute(self, ctx: Context, data: Nothing) -> Cleared:
        count, _ = user_rows(ctx.signed_in()).delete()
        record(
            action="delete",
            module=MODULE,
            object_type="notifications",
            summary=f"Cleared {count} notifications",
            before={"count": count},
        )
        return Cleared(count=count)


@register
class AdminMarkRead(Operation[NotificationRef, NotificationOut]):
    """Sets the read time again, as today (AdminNotifications.ts:110-115)."""

    name = "notifications.admin_mark_read"
    input = NotificationRef
    output = NotificationOut

    def authorize(self, ctx: Context, data: NotificationRef) -> None:
        with scoped(current().platform()):
            admin_rows(ctx.signed_in())

    def execute(self, ctx: Context, data: NotificationRef) -> NotificationOut:
        with scoped(current().platform()):
            row = admin_rows(ctx.signed_in()).select_for_update().filter(pk=data.id).first()
            if row is None:
                raise _not_found()
            before = row.read_at
            row.read_at = timezone.now()
            row.save(update_fields=["read_at"])
            record(
                action="read",
                module="admin",
                object_type="notifications",
                object_id=row.pk,
                summary="Read an admin notification",
                before={"read_at": before},
                after={"read_at": row.read_at},
            )
            return out(row)


@register
class AdminClear(Operation[Nothing, Cleared]):
    """Deletes the caller's Super Admin rows only (admin/notifications/route.ts:39-48)."""

    name = "notifications.admin_clear"
    input = Nothing
    output = Cleared

    def authorize(self, ctx: Context, data: Nothing) -> None:
        with scoped(current().platform()):
            admin_rows(ctx.signed_in())

    def execute(self, ctx: Context, data: Nothing) -> Cleared:
        with scoped(current().platform()):
            count, _ = admin_rows(ctx.signed_in()).delete()
            record(
                action="delete",
                module="admin",
                object_type="notifications",
                summary=f"Cleared {count} admin notifications",
                before={"count": count},
            )
        return Cleared(count=count)
