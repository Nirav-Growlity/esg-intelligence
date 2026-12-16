"""Rows and callers for staff change and edit-access request tests."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.db import models
from django.test import Client
from django.utils import timezone

from accounts.models import User
from accounts.principal import IMPERSONATOR_ID
from accounts.staff import DEFAULT_GRANTS
from approvals.models import AccessRequest, AccessStatus, ChangeRequest
from audit.models import AuditLog
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_user

PLATFORM = Scope(kind="platform")


def staff(role: str, *extra: str) -> User:
    """A staff-only account with its role's default grants, plus `extra`."""
    grants = [*DEFAULT_GRANTS.get(role, ()), *extra]
    return make_user(None, role="", platform_role=role, staff_permissions=grants)


def client_for(user: User, *, as_staff: User | None = None) -> Client:
    """A separate CSRF-enforcing client, so two people can act in one test."""
    client = Client(enforce_csrf_checks=True)
    with scoped(Scope(kind="auth")):
        client.force_login(user)
    if as_staff is not None:
        session = client.session
        session[IMPERSONATOR_ID] = str(as_staff.pk)
        session.save()
    client.get("/api/v1/csrf")
    return client


def decide_change(client: Client, change_id: Any, decision: str = "approve", **body: Any) -> Any:
    return post_json(
        client,
        "/api/v1/approvals/decide_change",
        {"id": str(change_id), "decision": decision, **body},
    )


def change_request(change_id: Any) -> ChangeRequest:
    with scoped(PLATFORM):
        return ChangeRequest.objects.get(pk=change_id)


def admin_log(action: str, object_id: Any) -> AuditLog:
    """An admin-console audit row, which has no org."""
    with scoped(PLATFORM):
        return AuditLog.objects.get(action=action, object_id=object_id)


def make_change_request(org: Organization, **fields: Any) -> ChangeRequest:
    requester = fields.pop("requester", None) or staff("admin")
    values: dict[str, Any] = {
        "change_type": "site.insert",
        "org": org,
        "summary": "Add site Pune Plant",
        "payload": {"site_name": "Pune Plant"},
        **fields,
    }
    with scoped(PLATFORM):
        return ChangeRequest.objects.create(requester=requester, **values)


def make_access_request(
    org: Organization, requester: User | None = None, **fields: Any
) -> AccessRequest:
    values: dict[str, Any] = {
        "reason": "Fix the March electricity entries",
        "requested_hours": 2,
        **fields,
    }
    with scoped(PLATFORM):
        return AccessRequest.objects.create(
            requester=requester or staff("admin"), org=org, **values
        )


def grant(org: Organization, requester: User, *, hours: int = 2) -> AccessRequest:
    return make_access_request(
        org,
        requester,
        status=AccessStatus.APPROVED,
        granted_hours=hours,
        expires_at=timezone.now() + timedelta(hours=hours),
    )


def expire(request_id: UUID) -> None:
    with scoped(PLATFORM):
        AccessRequest.objects.filter(pk=request_id).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )


# One row-maker per platform model; the isolation test fails on any platform model missing.
ROW_ON_PLATFORM: dict[str, Callable[[Organization], models.Model]] = {
    "approvals.changerequest": make_change_request,
    "approvals.accessrequest": make_access_request,
}
