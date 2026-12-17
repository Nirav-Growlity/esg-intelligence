"""Deciding staff change requests (approvals.md, "Admin change requests";
ChangeRequests.ts:335-455, change-requests/[id]/decision/route.ts).

Approve runs the request's one operation (approvals.holds.CHANGE_TYPES) as the Super Admin,
with that operation's own permission check, in a savepoint inside the decision's transaction.
Today an approve claims the request as `applying`, runs the save in other transactions, then
marks it; a cut-off approve could leave it stuck. Here it is one transaction (AGENTS.md
exception 2): the save and the decision commit together, or the save rolls back and the
request goes back to pending with the reason.
"""

from collections.abc import Callable
from datetime import timedelta
from typing import Any, Final, Literal, NoReturn
from uuid import UUID

import structlog
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Now
from django.utils import timezone
from ninja.errors import ValidationError as NinjaValidationError
from pydantic import ValidationError as PydanticValidationError

from approvals.holds import (
    CHANGE_TYPES,
    STATE_CHANGES,
    changed_since,
    current_values,
    discard_held_file,
    full_form,
    held_file,
)
from approvals.models import ChangeRequest, ChangeStatus
from audit.writer import record
from core.schema import Schema
from operations.core import Context, Operation, OperationError, run_operation
from operations.registry import OperationClass, register, registered_operations
from orgs import logo as logo_files
from tenancy.scope import current, scoped

log = structlog.get_logger(__name__)

ONLY_SUPER_ADMIN: Final = "Only Super Admin can approve or reject changes"
REASON_REQUIRED: Final = "A reason is required to reject"
NOTE_TOO_LONG: Final = "Too big: expected string to have <=1000 characters"
APPLY_FAILED: Final = "The change could not be applied"
CHANGED: Final = "This record changed after the request. Reject it and ask for a new one."
# A migrated request left `applying` this long was cut off mid-approve (ChangeRequests.ts:17).
STALE_AFTER: Final = timedelta(minutes=10)
STALE_APPLY: Final = "The last approve did not finish. Check the record before approving again."
ALREADY_DECIDED = OperationError(409, "already_decided", "This request was already decided")
NOTE_LIMIT: Final = 1000


def decidable() -> Q:
    return Q(status=ChangeStatus.PENDING) | Q(
        status=ChangeStatus.APPLYING, updated_at__lt=Now() - STALE_AFTER
    )


def stale() -> Q:
    return Q(status=ChangeStatus.APPLYING, updated_at__lt=Now() - STALE_AFTER)


def checked_note(note: str | None, *, required: bool, required_message: str) -> str | None:
    """Trimmed, at most 1000 characters; required to reject (the route's zod schema)."""
    text = (note or "").strip()
    if required and not text:
        raise OperationError(
            400,
            "reason_required",
            required_message,
            errors=[{"field": "note", "message": required_message}],
        )
    if len(text) > NOTE_LIMIT:
        raise OperationError(
            400,
            "note_too_long",
            NOTE_TOO_LONG,
            errors=[{"field": "note", "message": NOTE_TOO_LONG}],
        )
    return text or None


class DecideChangeIn(Schema):
    id: UUID
    decision: Literal["approve", "reject"]
    note: str | None = None


class ChangeDecision(Schema):
    id: UUID
    status: str
    # False when the applied change saved but its mail could not be sent; today's approval
    # answers with the replayed route's own "…but failed to send…" message.
    mail_sent: bool | None = None


def _operation(name: str) -> OperationClass:
    return next(op for op in registered_operations() if op.name == name)


def _failure(error: Exception) -> str:
    """The applied operation's own message, as today's replay returns the route's."""
    if isinstance(error, OperationError):
        return error.detail
    if isinstance(error, PermissionDenied):
        return str(error) or APPLY_FAILED
    if isinstance(error, NinjaValidationError) and error.errors:
        return str(error.errors[0].get("msg") or APPLY_FAILED)
    if isinstance(error, PydanticValidationError) and error.errors():
        return str(error.errors()[0].get("msg") or APPLY_FAILED)
    log.exception("change_request_apply_failed")
    return APPLY_FAILED


@register
class DecideChange(Operation[DecideChangeIn, ChangeDecision]):
    name = "approvals.decide_change"
    input = DecideChangeIn
    output = ChangeDecision

    def authorize(self, ctx: Context, data: DecideChangeIn) -> None:
        # Checked here, not only by the screen (decision/route.ts:19).
        ctx.signed_in().require_super_admin(ONLY_SUPER_ADMIN)
        self.note = checked_note(
            data.note, required=data.decision == "reject", required_message=REASON_REQUIRED
        )

    def execute(self, ctx: Context, data: DecideChangeIn) -> ChangeDecision:
        with scoped(current().platform()):
            request = (
                ChangeRequest.objects.select_for_update().filter(decidable(), pk=data.id).first()
            )
            if request is None:
                raise ALREADY_DECIDED
            if data.decision == "reject":
                self._decide(ctx, request, ChangeStatus.REJECTED)
                discard_held_file(request)
                record(
                    action="change_reject",
                    module="admin",
                    object_type="admin_change_requests",
                    object_id=request.pk,
                    summary=f"Rejected: {request.summary}",
                    after={"note": self.note},
                )
                return ChangeDecision(id=request.pk, status=request.status)
        applied = self._apply(ctx, request)
        with scoped(current().platform()):
            self._decide(ctx, request, ChangeStatus.APPROVED)
            discard_held_file(request)
            record(
                action="change_approve",
                module="admin",
                object_type="admin_change_requests",
                object_id=request.pk,
                summary=f"Approved: {request.summary}",
                after={"note": self.note} if self.note else None,
            )
        return ChangeDecision(
            id=request.pk, status=request.status, mail_sent=getattr(applied, "mail_sent", None)
        )

    def _decide(self, ctx: Context, request: ChangeRequest, status: ChangeStatus) -> None:
        request.status = status
        request.decided_by_id = ctx.signed_in().user.pk
        request.decided_at = timezone.now()
        request.decision_note = self.note or ""
        fields = ["status", "decided_by", "decided_at", "decision_note", "updated_at"]
        if status == ChangeStatus.APPROVED:
            request.last_error = ""
            fields.append("last_error")
        request.save(update_fields=fields)

    def _apply(self, ctx: Context, request: ChangeRequest) -> Schema:
        kind = CHANGE_TYPES.get(request.change_type)
        if kind is None:
            self._back_to_pending(request, APPLY_FAILED)
        payload: dict[str, Any] = dict(request.payload)
        # A delete replays as sent; every other change on a record checks the record first.
        if kind.target_type and not request.change_type.endswith(".delete"):
            with scoped(current().platform()):
                found = (
                    current_values(kind.target_type, request.target_id)
                    if request.target_id
                    else None
                )
            if found is None or changed_since(request.before or {}, found[1]):
                self._back_to_pending(request, CHANGED)
            elif request.change_type not in STATE_CHANGES:
                payload = full_form(found[1], payload)
        if request.file:
            logo = held_file(request)
            if logo is None:
                self._back_to_pending(request, APPLY_FAILED)
            payload["logo"] = logo
        op_class = _operation(kind.operation)
        try:
            with logo_files.put_failure_handler(_back_to_pending_after_commit(request)):
                applied: Schema = run_operation(
                    op_class(), ctx, op_class.input.model_validate(payload)
                )
                return applied
        # Every failure puts the request back, whatever it was.
        except Exception as error:
            self._back_to_pending(request, _failure(error))

    def _back_to_pending(self, request: ChangeRequest, message: str) -> NoReturn:
        """The failed save was rolled back with its savepoint; the request records why and
        stays decidable. Kept, then answered 409 (operations.core keep_writes)."""
        with scoped(current().platform()):
            request.status = ChangeStatus.PENDING
            request.last_error = message[:500]
            request.save(update_fields=["status", "last_error", "updated_at"])
            record(
                action="change_approve_failed",
                module="admin",
                object_type="admin_change_requests",
                object_id=request.pk,
                summary=f"Approve failed: {request.summary}",
                after={"error": request.last_error},
            )
        raise OperationError(409, "change_not_applied", message, keep_writes=True)


def _back_to_pending_after_commit(request: ChangeRequest) -> Callable[[], None]:
    """An approved logo that could not be stored after commit: the org already went back to its
    previous logo, so the request is decidable again and keeps its held file."""
    scope = current().platform()
    request_id, summary = request.pk, request.summary

    def back() -> None:
        with transaction.atomic(), scoped(scope):
            reopened = ChangeRequest.objects.filter(
                pk=request_id, status=ChangeStatus.APPROVED
            ).update(
                status=ChangeStatus.PENDING,
                last_error=APPLY_FAILED,
                decided_by=None,
                decided_at=None,
                decision_note="",
                updated_at=timezone.now(),
            )
            if reopened:
                record(
                    action="change_approve_failed",
                    module="admin",
                    object_type="admin_change_requests",
                    object_id=request_id,
                    summary=f"Approve failed: {summary}",
                    after={"error": APPLY_FAILED},
                )

    return back
