"""Writing notifications (notifications.md, "Create (producers)"). No endpoint creates one: each
producer inserts its rows inside its own operation, so a failed insert rolls the save back, as
today. Run in platform scope for Super Admin rows (no org) and in the org's scope for a user's."""

import uuid
from collections.abc import Iterable, Mapping
from typing import Any
from uuid import UUID

from accounts.models import PlatformRole, User
from notifications.models import Notification
from operations.core import Context
from tenancy.scope import current, scoped

MESSAGE_LIMIT = 1000


def notify(
    recipients: Iterable[UUID],
    *,
    org_id: UUID | None,
    type: str,
    title: str,
    message: str,
    data: Mapping[str, Any],
    dedupe_key: str | None,
    about_org_id: UUID | None = None,
    ignore_duplicates: bool = False,
) -> None:
    """One row per recipient. `ignore_duplicates` makes a repeated (user, org, key) a no-op
    (today's ON DUPLICATE KEY UPDATE); without it a repeat fails the save, as today."""
    rows = [
        Notification(
            user_id=user_id,
            org_id=org_id,
            about_org_id=about_org_id,
            type=type,
            title=title,
            message=message,
            data=dict(data),
            dedupe_key=dedupe_key,
        )
        for user_id in recipients
    ]
    if rows:
        Notification.objects.bulk_create(rows, ignore_conflicts=ignore_duplicates)


def super_admins() -> list[UUID]:
    """Every active, undeleted Super Admin (ChangeRequests.ts:198-205). Platform scope."""
    return list(
        User.objects.filter(
            platform_role=PlatformRole.SUPER_ADMIN, is_active=True, is_deleted=False
        ).values_list("pk", flat=True)
    )


def _actor(ctx: Context) -> tuple[User, str]:
    """The staff member and today's label: "Admin" for Admin, else "Admin User"."""
    principal = ctx.signed_in()
    label = "Admin" if principal.user.platform_role == PlatformRole.ADMIN else "Admin User"
    return principal.user, label


def tell_super_admins(
    *,
    type: str,
    title: str,
    message: str,
    data: Mapping[str, Any],
    dedupe_key: str,
    about_org_id: UUID | None,
    ignore_duplicates: bool = False,
) -> None:
    with scoped(current().platform()):
        notify(
            super_admins(),
            org_id=None,
            type=type,
            title=title,
            message=message,
            data=data,
            dedupe_key=dedupe_key,
            about_org_id=about_org_id,
            ignore_duplicates=ignore_duplicates,
        )


def change_requested(ctx: Context, request_id: UUID, summary: str, org_id: UUID | None) -> None:
    """ChangeRequests.ts:198-221."""
    user, label = _actor(ctx)
    tell_super_admins(
        type="admin.change.requested",
        title="Approval needed",
        message=f"{user.name or user.email} ({label}): {summary}",
        data={"changeRequestId": str(request_id)},
        dedupe_key=f"admin-change:{request_id}",
        about_org_id=org_id,
    )


def access_requested(ctx: Context, request_id: UUID, org_id: UUID, hours: int, reason: str) -> None:
    """OrgAccessRequests.ts:92-115."""
    user, label = _actor(ctx)
    message = f"{user.name or user.email} ({label}) asked for {hours} h edit access: {reason}"
    tell_super_admins(
        type="admin.org_access.requested",
        title="Edit access requested",
        message=message[:MESSAGE_LIMIT],
        data={"accessRequestId": str(request_id)},
        dedupe_key=f"admin-org-access:{request_id}",
        about_org_id=org_id,
    )


def organization_created(
    ctx: Context, org_id: UUID, company_name: str, changed_fields: list[str]
) -> None:
    """An organization an Admin or Admin User created (OrganizationAudit.ts:64-86, :117-171).
    Their updates and deletes are always held, and approve saves as the Super Admin, so today
    never tells anyone about those."""
    user, label = _actor(ctx)
    request_id = current().request_id or str(uuid.uuid4())
    tell_super_admins(
        type="admin.organization.changed",
        title="Organization changed",
        message=f"{label} created {company_name or 'this organization'}.",
        data={
            "targetType": "organizations",
            "targetId": str(org_id),
            "actorId": str(user.pk),
            "action": "insert",
            "changedFields": changed_fields,
            "requestId": request_id,
        },
        dedupe_key=f"admin-org-change:{request_id}",
        about_org_id=org_id,
        ignore_duplicates=True,
    )
