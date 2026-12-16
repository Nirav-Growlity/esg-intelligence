"""Login as (accounts.md, "Start "login as"", "Stop "login as"").

Today the client looks up an org's first active Org Admin and then asks to impersonate that
user id. Here the start takes the organization and picks the same user on the server, so no
other account can be named. The session switches in `after_save`, so a refused or previewed
start leaves the staff member's session as it was.
"""

import time
from dataclasses import replace
from typing import Any
from uuid import UUID

from django.contrib.auth import HASH_SESSION_KEY, SESSION_KEY
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest
from django.middleware.csrf import rotate_token

from accounts.models import ClientRole, User
from accounts.principal import IMPERSONATOR_ID
from accounts.sessions import KEEP_SIGNED_IN, LOGIN_AS_LIFETIME, SIGNED_IN_UNTIL
from audit.writer import record
from core.schema import Schema
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.models import Organization
from tenancy.scope import current, scoped

REFUSED = "You are not allowed to log in as this user"
CONTEXT_SWITCH = "organizations.context_switch"
ORG_NOT_FOUND = OperationError(404, "not_found", "Organization not found")
NO_ORG_ADMIN = OperationError(
    404,
    "no_org_admin",
    "No active Org Admin found for this organization."
    " Please assign or activate an Org Admin first.",
)
NOT_LOGGED_IN_AS = OperationError(409, "not_logged_in_as", "You are not logged in as anyone.")
# The staff member's own session state, put back by stop.
STAFF_SESSION = "login_as_staff_session"
# Django keeps set_expiry's value under this key; saved and restored as stored.
EXPIRY = "_session_expiry"


def live_org(org_id: UUID) -> Organization:
    """Run in platform scope."""
    org = Organization.objects.filter(pk=org_id, is_deleted=False).first()
    if org is None:
        raise ORG_NOT_FOUND
    return org


def first_org_admin(org: Organization) -> User | None:
    """The oldest active, undeleted Org Admin; ids are UUIDv7, so id order is creation order."""
    return (
        User.objects.filter(
            org_id=org.pk, role=ClientRole.ORG_ADMIN, is_active=True, is_deleted=False
        )
        .order_by("id")
        .first()
    )


def _sign_in_as(request: HttpRequest, user: User) -> None:
    """What django.contrib.auth.login does to the session, without its signal: a login-as
    session writes no login log and does not touch last_login."""
    request.session.cycle_key()
    request.session[SESSION_KEY] = str(user.pk)
    request.session[HASH_SESSION_KEY] = user.get_session_auth_hash()
    request.user = user
    rotate_token(request)


class StartIn(Schema):
    org_id: UUID


class Done(Schema):
    ok: bool = True


@register
class StartLoginAs(Operation[StartIn, Done]):
    name = "accounts.start_login_as"
    input = StartIn
    output = Done
    # Refused below with its own message, not the read-only one.
    allowed_while_impersonating = True
    target: User
    staff: User

    def authorize(self, ctx: Context, data: StartIn) -> None:
        principal = ctx.signed_in()
        if principal.is_impersonating or principal.staff is None:
            raise PermissionDenied(REFUSED)
        if CONTEXT_SWITCH not in principal.staff.grants:
            raise PermissionDenied(REFUSED)

    def execute(self, ctx: Context, data: StartIn) -> Done:
        self.staff = ctx.signed_in().user
        with scoped(current().platform()):
            org = live_org(data.org_id)
            target = first_org_admin(org)
        if target is None:
            raise NO_ORG_ADMIN
        self.target = target
        with scoped(current().acting_in(org.pk)):
            record(
                action="impersonate_start",
                module="auth",
                object_type="users",
                object_id=target.pk,
                summary=f'Started "login as" {target.name} ({org.company_name})',
                after={
                    "target_name": target.name,
                    "target_email": target.email,
                    "target_role": target.role,
                },
            )
        return Done()

    def after_save(self, ctx: Context, data: StartIn, result: Done) -> None:
        request = ctx.http_request()
        session = request.session
        saved: dict[str, Any] = {
            "hash": session.get(HASH_SESSION_KEY),
            KEEP_SIGNED_IN: session.get(KEEP_SIGNED_IN),
            SIGNED_IN_UNTIL: session.get(SIGNED_IN_UNTIL),
            EXPIRY: session.get(EXPIRY),
        }
        _sign_in_as(request, self.target)
        session[IMPERSONATOR_ID] = str(self.staff.pk)
        session[STAFF_SESSION] = saved
        # 30 days from the start, whatever the activity (accounts.md). A staff session that was
        # not kept stays a browser-session cookie and ends no later than it would have
        # (ADR 0010), so login as never lengthens it.
        until = time.time() + LOGIN_AS_LIFETIME.total_seconds()
        own_until = saved[SIGNED_IN_UNTIL]
        if own_until is None:
            session.set_expiry(int(LOGIN_AS_LIFETIME.total_seconds()))
        else:
            session.set_expiry(0)
            until = min(until, own_until)
        session[SIGNED_IN_UNTIL] = until


class StopIn(Schema):
    pass


@register
class StopLoginAs(Operation[StopIn, Done]):
    name = "accounts.stop_login_as"
    input = StopIn
    output = Done
    allowed_while_impersonating = True
    staff: User

    def authorize(self, ctx: Context, data: StopIn) -> None:
        if not ctx.signed_in().is_impersonating:
            raise NOT_LOGGED_IN_AS

    def execute(self, ctx: Context, data: StopIn) -> Done:
        principal = ctx.signed_in()
        target = principal.user
        if principal.impersonator_id is None:
            raise NOT_LOGGED_IN_AS
        with scoped(current().platform()):
            self.staff = User.objects.get(pk=principal.impersonator_id)
        staff = self.staff
        # Written as the staff member, in the client org (audit.md O3).
        as_staff = replace(
            current(),
            user_id=staff.pk,
            impersonator_id=None,
            actor_role=staff.platform_role or staff.role or "unknown",
            actor_name=staff.name or None,
            actor_email=staff.email,
        ).acting_in(target.org_id)
        with scoped(as_staff):
            record(
                action="impersonate_stop",
                module="auth",
                object_type="users",
                object_id=target.pk,
                summary=f'Stopped "login as" {target.name}',
            )
        return Done()

    def after_save(self, ctx: Context, data: StopIn, result: Done) -> None:
        request = ctx.http_request()
        session = request.session
        saved: dict[str, Any] = session.get(STAFF_SESSION) or {}
        _sign_in_as(request, self.staff)
        # The hash from the start: a password changed meanwhile still ends this session.
        if saved.get("hash"):
            session[HASH_SESSION_KEY] = saved["hash"]
        for key in (IMPERSONATOR_ID, STAFF_SESSION):
            session.pop(key, None)
        for key in (KEEP_SIGNED_IN, SIGNED_IN_UNTIL, EXPIRY):
            if saved.get(key) is None:
                session.pop(key, None)
            else:
                session[key] = saved[key]
