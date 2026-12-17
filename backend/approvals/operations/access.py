"""Edit-access requests (approvals.md, "Admin access requests"; permissions.md, "Edit-access
requests"; OrgAccessRequests.ts, org-access-requests routes).

Admin and Admin User are read-only while logged in as a client. A Super Admin may grant one of
them edit access to one organization for a few hours; accounts.principal checks the grant on
every request, so a revoked or expired grant turns the next write read-only.
"""

from datetime import timedelta
from typing import Final, Literal
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.db.models.functions import Now
from django.utils import timezone

from accounts.models import User
from accounts.principal import Principal
from approvals.models import ACCESS_HOURS, AccessRequest, AccessStatus
from approvals.operations.changes import NOTE_LIMIT, NOTE_TOO_LONG, checked_note
from audit.writer import record
from core.schema import Schema
from notifications import producers
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.models import Organization
from tenancy.scope import current, scoped

CONTEXT_SWITCH: Final = "organizations.context_switch"
FORBIDDEN: Final = "Forbidden"
REASON_TOO_SHORT: Final = "Reason must be at least 10 characters"
BAD_DURATION: Final = "Pick a valid duration"
ONLY_SUPER_ADMIN: Final = "Only Super Admin can decide access requests"
REASON_REQUIRED: Final = "A reason is required to reject"
ALREADY_OPEN = OperationError(
    409,
    "access_already_open",
    "You already have a pending request or active access for this organization.",
)
ALREADY_DECIDED = OperationError(409, "already_decided", "This request was already decided")
NOT_CANCELLABLE = OperationError(
    409, "not_cancellable", "Only your own pending requests can be cancelled"
)


def active() -> Q:
    """Approved and not yet expired by the database clock; "expired" is never stored."""
    return Q(status=AccessStatus.APPROVED, expires_at__gt=Now())


def requester(ctx: Context) -> Principal:
    """Staff who may log in as a client; everyone else gets the gate's "Forbidden"."""
    principal = ctx.signed_in()
    if principal.staff is None or CONTEXT_SWITCH not in principal.staff.grants:
        raise PermissionDenied(FORBIDDEN)
    return principal


def _field_error(type_: str, field: str, message: str) -> OperationError:
    return OperationError(400, type_, message, errors=[{"field": field, "message": message}])


def _duration(hours: int | None) -> int:
    if hours is None or hours not in ACCESS_HOURS:
        raise _field_error("invalid_duration", "hours", BAD_DURATION)
    return hours


class RequestAccessIn(Schema):
    org_id: UUID
    reason: str
    hours: int


class RequestedAccess(Schema):
    # None for a dry run: the request it would store was rolled back.
    id: UUID | None


@register
class RequestAccess(Operation[RequestAccessIn, RequestedAccess]):
    name = "approvals.request_access"
    input = RequestAccessIn
    output = RequestedAccess
    success_status = 201

    def authorize(self, ctx: Context, data: RequestAccessIn) -> None:
        principal = requester(ctx)
        if principal.staff is not None and principal.staff.is_super_admin:
            raise OperationError(400, "full_access", "Super Admin already has full access")
        reason = data.reason.strip()
        if len(reason) < 10:
            raise _field_error("reason_too_short", "reason", REASON_TOO_SHORT)
        if len(reason) > NOTE_LIMIT:
            raise _field_error("reason_too_long", "reason", NOTE_TOO_LONG)
        _duration(data.hours)
        self.reason = reason

    def execute(self, ctx: Context, data: RequestAccessIn) -> RequestedAccess:
        me = ctx.signed_in().user.pk
        with scoped(current().platform()):
            org = Organization.objects.filter(pk=data.org_id, is_deleted=False).first()
            if org is None:
                # The route answers every refusal of this step with 409 (route.ts:55).
                raise OperationError(409, "not_found", "Organization not found")
            open_ = (
                AccessRequest.objects.select_for_update()
                .filter(Q(status=AccessStatus.PENDING) | active(), requester_id=me, org_id=org.pk)
                .first()
            )
            if open_ is not None:
                raise ALREADY_OPEN
            try:
                # A second send at the same moment loses on the one-pending index.
                with transaction.atomic():
                    request = AccessRequest.objects.create(
                        requester_id=me,
                        org_id=org.pk,
                        reason=self.reason,
                        requested_hours=data.hours,
                    )
            except IntegrityError:
                raise ALREADY_OPEN from None
            # An admin-console event, kept off the organization's own log.
            record(
                action="org_access_request",
                module="admin",
                object_type="admin_org_access_requests",
                object_id=request.pk,
                summary=f"Asked for {data.hours} h edit access to {org.company_name}",
                after={"org_id": str(org.pk), "hours": data.hours, "reason": self.reason},
            )
            producers.access_requested(ctx, request.pk, org.pk, data.hours, self.reason)
        return RequestedAccess(id=None if ctx.dry_run else request.pk)


class AccessRef(Schema):
    id: UUID


class AccessDecision(Schema):
    id: UUID
    status: str


@register
class CancelAccess(Operation[AccessRef, AccessDecision]):
    name = "approvals.cancel_access"
    input = AccessRef
    output = AccessDecision

    def authorize(self, ctx: Context, data: AccessRef) -> None:
        requester(ctx)

    def execute(self, ctx: Context, data: AccessRef) -> AccessDecision:
        with scoped(current().platform()):
            request = (
                AccessRequest.objects.select_for_update()
                .filter(
                    pk=data.id, requester_id=ctx.signed_in().user.pk, status=AccessStatus.PENDING
                )
                .first()
            )
            if request is None:
                raise NOT_CANCELLABLE
            request.status = AccessStatus.CANCELLED
            request.save(update_fields=["status", "updated_at"])
            record(
                action="org_access_cancel",
                module="admin",
                object_type="admin_org_access_requests",
                object_id=request.pk,
                summary="Cancelled an edit access request",
                after={"org_id": str(request.org_id)},
            )
        return AccessDecision(id=request.pk, status=request.status)


class DecideAccessIn(Schema):
    id: UUID
    decision: Literal["approve", "reject", "revoke"]
    hours: int | None = None
    note: str | None = None


@register
class DecideAccess(Operation[DecideAccessIn, AccessDecision]):
    """Approve (the hours may differ from the request), reject with a reason, or end an active
    grant early. Approve sets `expires_at` from the database clock."""

    name = "approvals.decide_access"
    input = DecideAccessIn
    output = AccessDecision

    def authorize(self, ctx: Context, data: DecideAccessIn) -> None:
        # Checked here, not only by the screen (decision/route.ts:29).
        ctx.signed_in().require_super_admin(ONLY_SUPER_ADMIN)
        self.hours = _duration(data.hours) if data.decision == "approve" else None
        self.note = checked_note(
            data.note, required=data.decision == "reject", required_message=REASON_REQUIRED
        )

    def execute(self, ctx: Context, data: DecideAccessIn) -> AccessDecision:
        with scoped(current().platform()):
            open_now = active() if data.decision == "revoke" else Q(status=AccessStatus.PENDING)
            request = AccessRequest.objects.select_for_update().filter(open_now, pk=data.id).first()
            if request is None:
                raise ALREADY_DECIDED
            org = Organization.objects.filter(pk=request.org_id).first()
            person = User.objects.filter(pk=request.requester_id).first()
            company = org.company_name if org else ""
            name = person.name if person else ""
            decided = {
                "decided_by_id": ctx.signed_in().user.pk,
                "decided_at": timezone.now(),
                "decision_note": self.note or "",
                "updated_at": timezone.now(),
            }
            rows = AccessRequest.objects.filter(pk=request.pk)
            if data.decision == "approve":
                hours = self.hours or 0
                rows.update(
                    **decided,
                    status=AccessStatus.APPROVED,
                    granted_hours=hours,
                    expires_at=Now() + timedelta(hours=hours),
                )
                summary = f"Gave {name} {hours} h edit access to {company}"
            elif data.decision == "reject":
                rows.update(**decided, status=AccessStatus.REJECTED)
                summary = f"Refused {name} edit access to {company}"
            else:
                rows.update(**decided, status=AccessStatus.REVOKED)
                summary = f"Ended {name}'s edit access to {company}"
            record(
                action=f"org_access_{data.decision}",
                module="admin",
                object_type="admin_org_access_requests",
                object_id=request.pk,
                summary=summary,
                after={"org_id": str(request.org_id), "hours": self.hours, "note": self.note},
            )
            request.refresh_from_db()
        return AccessDecision(id=request.pk, status=request.status)
