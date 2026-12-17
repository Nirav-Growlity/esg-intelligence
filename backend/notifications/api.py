"""Inbox reads (notifications.md, "List (user inbox)", "List, mark read, clear (admin inbox)").
Marking read and clearing are operations (notifications/operations.py, ADR 0024)."""

from typing import Any, Final
from uuid import UUID

from django.http import HttpRequest
from ninja import Router

from accounts.http_auth import SessionAuth
from accounts.principal import Principal
from approvals.requests_api import PendingCounts, counts
from core.problems import Problem
from core.schema import Schema
from notifications.inbox import (
    NotificationOut,
    admin_limit_of,
    admin_rows,
    limit_of,
    out,
    page,
    user_rows,
)
from orgs.models import Organization
from tenancy.scope import current, scoped

router = Router(tags=["notifications"], by_alias=True, auth=SessionAuth())

PROBLEMS: Final = {code: Problem for code in (400, 401, 403)}


def _principal(request: HttpRequest) -> Principal:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    return principal


class InboxPage(Schema):
    items: list[NotificationOut]
    unread_count: int
    next_cursor: str | None


class AdminNotificationOut(NotificationOut):
    organization_name: str | None


class AdminInboxPage(Schema):
    items: list[AdminNotificationOut]
    unread_count: int
    next_cursor: str | None
    pending_approvals: PendingCounts


@router.get("/inbox", response={200: InboxPage, **PROBLEMS}, operation_id="notifications_inbox")
def inbox(request: HttpRequest, limit: str | None = None, cursor: str | None = None) -> Any:
    rows = user_rows(_principal(request))
    found, next_cursor = page(rows, limit_of(limit), cursor)
    return InboxPage(
        items=[out(row) for row in found],
        unread_count=rows.filter(read_at__isnull=True).count(),
        next_cursor=next_cursor,
    )


@router.get(
    "/admin", response={200: AdminInboxPage, **PROBLEMS}, operation_id="notifications_admin"
)
def admin_inbox(request: HttpRequest, limit: str | None = None, cursor: str | None = None) -> Any:
    principal = _principal(request)
    with scoped(current().platform()):
        rows = admin_rows(principal)
        found, next_cursor = page(rows, admin_limit_of(limit), cursor)
        names: dict[UUID, str] = dict(
            Organization.objects.filter(
                pk__in={row.about_org_id for row in found if row.about_org_id}
            ).values_list("pk", "company_name")
        )
        return AdminInboxPage(
            items=[
                AdminNotificationOut(
                    **out(row).model_dump(),
                    organization_name=names.get(row.about_org_id) if row.about_org_id else None,
                )
                for row in found
            ],
            unread_count=rows.filter(read_at__isnull=True).count(),
            next_cursor=next_cursor,
            pending_approvals=counts(),
        )
