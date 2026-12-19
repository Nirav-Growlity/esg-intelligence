"""Who is calling: resolved once per API request, with the live checks that end a session.

Today a status endpoint the client polls ends a session whose user, org or subscription is
gone (auth-and-permissions.md, "Check continuing access"). Here every API request runs the
same checks, so a stale session can't act between polls.
"""

from dataclasses import dataclass, replace
from typing import Literal
from uuid import UUID

import structlog
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.db.models.functions import Now
from django.http import HttpRequest
from django.utils import timezone

from accounts.adapter import client_ip
from accounts.models import AccountStatus, PlatformRole, User
from accounts.staff import grants_of, holds_staff_context
from approvals.models import AccessRequest, AccessStatus
from orgs.models import Organization
from tenancy.scope import Scope, activate, current, scoped

# Session keys set by login as (accounts.operations).
IMPERSONATOR_ID = "impersonator_id"

EndReason = Literal["no_session", "user_deleted", "org_deleted", "expired"]
END_DETAIL: dict[EndReason, str] = {
    "no_session": "Not signed in.",
    "user_deleted": "Your account is no longer active.",
    "org_deleted": "Your organization is no longer available.",
    "expired": "Your subscription has expired.",
}


class SessionEnded(Exception):
    def __init__(self, reason: EndReason) -> None:
        super().__init__(END_DETAIL[reason])
        self.reason = reason


@dataclass(frozen=True)
class StaffContext:
    role: str
    grants: frozenset[str]

    @property
    def is_super_admin(self) -> bool:
        return self.role == PlatformRole.SUPER_ADMIN


@dataclass(frozen=True)
class Principal:
    user: User
    # None while logged in as a client: an impersonated session acts as the client only.
    staff: StaffContext | None
    impersonator_id: UUID | None = None
    impersonator_is_super_admin: bool = False
    # An approved edit-access request for this org that had not expired when the request came
    # in (approvals.md, "Admin access requests").
    impersonator_has_grant: bool = False
    # Set when an outside agent calls with an OAuth token for this person (agents.auth): the
    # client it acts through and the scopes the person granted it.
    agent_client_id: str | None = None
    agent_scopes: frozenset[str] = frozenset()

    @property
    def is_agent(self) -> bool:
        return self.agent_client_id is not None

    @property
    def is_impersonating(self) -> bool:
        return self.impersonator_id is not None

    @property
    def impersonator_may_write(self) -> bool:
        return self.impersonator_is_super_admin or self.impersonator_has_grant

    def require_staff(self, grant: str) -> StaffContext:
        if self.staff is None or grant not in self.staff.grants:
            raise PermissionDenied("You do not have access to this action.")
        return self.staff

    def require_super_admin(self, detail: str = "Only Super Admin can do this.") -> StaffContext:
        if self.staff is None or not self.staff.is_super_admin:
            raise PermissionDenied(detail)
        return self.staff


def staff_context(user: User | None) -> StaffContext | None:
    if user is None or not holds_staff_context(user):
        return None
    return StaffContext(role=user.platform_role, grants=grants_of(user))


def client_details(request: HttpRequest) -> tuple[str | None, str | None]:
    return client_ip(request), request.headers.get("user-agent") or None


def request_id() -> str | None:
    value = structlog.contextvars.get_contextvars().get("request_id")
    return str(value) if value else None


def _end(request: HttpRequest, reason: EndReason) -> SessionEnded:
    # flush, not logout(): this is the server ending a session, not the person signing out.
    request.session.flush()
    request.user = AnonymousUser()
    return SessionEnded(reason)


def resolve(request: HttpRequest) -> Principal:
    """Loads the session's user under the auth scope, then runs the live checks."""
    ip, agent = client_details(request)
    activate(Scope(kind="auth", request_id=request_id(), ip_address=ip, user_agent=agent))
    user = request.user
    if not isinstance(user, User):
        raise SessionEnded("no_session")
    impersonator_raw = request.session.get(IMPERSONATOR_ID)
    impersonating = impersonator_raw is not None
    # Login as exempts inactive users, deleted orgs and expired subscriptions; a deleted user
    # or a missing org still ends it.
    ended = live_check(user, impersonating=impersonating)
    if ended is not None:
        raise _end(request, ended)

    if not impersonating:
        return Principal(user=user, staff=staff_context(user))
    impersonator_id = UUID(str(impersonator_raw))
    staff = staff_context(User.objects.filter(pk=impersonator_id).first())
    # The staff member must still be allowed to log in as a client, not just have been.
    if staff is None or "organizations.context_switch" not in staff.grants:
        raise _end(request, "no_session")
    return Principal(
        user=user,
        staff=None,
        impersonator_id=impersonator_id,
        impersonator_is_super_admin=staff.is_super_admin,
        impersonator_has_grant=not staff.is_super_admin
        and _has_edit_grant(impersonator_id, user.org_id),
    )


def live_check(user: User, *, impersonating: bool = False) -> EndReason | None:
    """Why this person may no longer act, or None. Runs in the auth scope."""
    if user.is_deleted:
        return "user_deleted"
    if not impersonating and (not user.is_active or user.status != AccountStatus.ACTIVE):
        return "user_deleted"
    if user.org_id is not None:
        org = Organization.objects.filter(pk=user.org_id).first()
        if org is None:
            return "org_deleted"
        if not impersonating and org.is_deleted:
            return "org_deleted"
        if not impersonating and timezone.now() > org.expiry_date:
            return "expired"
    return None


def _has_edit_grant(staff_id: UUID, org_id: UUID | None) -> bool:
    """Checked on every request against the database clock, so a revoked or expired grant
    makes the session read-only on its next write without ending it (OrgAccessRequests.ts:42)."""
    if org_id is None:
        return False
    # The auth scope reads only the staff member's own requests (approvals RLS).
    with scoped(replace(current(), user_id=staff_id)):
        return AccessRequest.objects.filter(
            requester_id=staff_id,
            org_id=org_id,
            status=AccessStatus.APPROVED,
            expires_at__gt=Now(),
        ).exists()


def scope_for(principal: Principal, request: HttpRequest) -> Scope:
    """The request's base scope: the user's own org, or none for staff-only accounts."""
    user = principal.user
    ip, agent = client_details(request)
    role = user.role if principal.is_impersonating else (user.platform_role or user.role)
    return Scope(
        kind="org" if user.org_id else "none",
        org_id=user.org_id,
        user_id=user.pk,
        actor_kind="agent" if principal.is_agent else "user",
        impersonator_id=principal.impersonator_id,
        agent_client_id=principal.agent_client_id,
        request_id=request_id(),
        actor_role=role or "unknown",
        actor_name=user.name or None,
        actor_email=user.email,
        ip_address=ip,
        user_agent=agent,
    )
