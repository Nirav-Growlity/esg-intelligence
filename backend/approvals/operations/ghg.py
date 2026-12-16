"""The checker's decision on GHG entries (approvals.md "Decide GHG";
approvals/ghg-emissions/decision/route.ts).

Checks run in today's order with today's messages: role, request shape, reason, duplicates;
then, in one transaction, the switch, the rows, their sites and each row's status. A batch is
all-or-nothing. The input is taken raw so that a malformed request gets today's 400 "Invalid
approval decision." after the role check, not a field-level 422 before it.
"""

from typing import Any, Final
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from accounts.models import ClientRole, User
from approvals.maker_checker import ENTRIES, PROTOCOL_ENTRIES, audit_entry, object_type
from core.schema import Schema
from ghg import entry_rules as rules
from ghg.calc import jsnum
from ghg.models import ApprovalStatus, Entry
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.models import Organization
from sites.access import reachable_sites

UNAUTHORIZED: Final = "Unauthorized"
NOT_ENABLED: Final = "Maker-Checker is not enabled for this organization."
MAX_ENTRIES: Final = 50
MAX_REASON: Final = 1000
SOURCE_TABLES: Final = (ENTRIES, PROTOCOL_ENTRIES)
DECIDABLE: Final = (ApprovalStatus.REVIEW.value, ApprovalStatus.REJECTED.value)


def require_org_admin(ctx: Context) -> tuple[User, UUID]:
    """The checker is the org admin of the caller's org (route.ts:36)."""
    user = ctx.signed_in().user
    if user.org_id is None or user.role != ClientRole.ORG_ADMIN:
        raise PermissionDenied(UNAUTHORIZED)
    return user, user.org_id


class DecideGhgIn(Schema):
    # approve | reject
    decision: Any = None
    # 1 to 50 of {entryId, status: review | rejected, sourceTable?: entries | ghg_protocol_entries}
    entries: Any = None
    # Trimmed, at most 1000 characters, required.
    reason: Any = None


class DecideGhgOut(Schema):
    changed: int
    message: str


class _Pick:
    def __init__(self, entry_id: UUID, status: str, source_table: str | None) -> None:
        self.entry_id = entry_id
        self.status = status
        self.source_table = source_table


def _invalid() -> OperationError:
    return OperationError(400, "invalid_decision", "Invalid approval decision.")


def _picks(raw: Any) -> list[_Pick]:
    """decisionSchema.entries (route.ts:14-18); ids are UUIDs now, `sourceTable` optional since
    both families live in one table (ADR 0019)."""
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_ENTRIES:
        raise _invalid()
    picks = []
    for item in raw:
        if not isinstance(item, dict):
            raise _invalid()
        entry_id = rules.as_uuid(item.get("entryId"))
        status = item.get("status")
        source = item.get("sourceTable")
        if entry_id is None or status not in DECIDABLE:
            raise _invalid()
        if source is not None and source not in SOURCE_TABLES:
            raise _invalid()
        picks.append(_Pick(entry_id, status, source))
    return picks


def _reason(raw: Any) -> str:
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise _invalid()
    reason = jsnum.trim(raw)
    # zod counts UTF-16 code units.
    if len(reason.encode("utf-16-le")) // 2 > MAX_REASON:
        raise _invalid()
    return reason


def _stamp(entry: Entry) -> dict[str, Any]:
    return {
        "approval_status": entry.approval_status,
        "approved_by": str(entry.approved_by) if entry.approved_by else None,
        "approved_at": entry.approved_at.isoformat() if entry.approved_at else None,
        "approval_comment": entry.approval_comment,
    }


@register
class DecideGhg(Operation[DecideGhgIn, DecideGhgOut]):
    """Approve or reject up to 50 GHG entries (Q and C rows) in review or rejected."""

    name = "approvals.decide_ghg"
    input = DecideGhgIn
    output = DecideGhgOut

    def authorize(self, ctx: Context, data: DecideGhgIn) -> None:
        require_org_admin(ctx)

    def execute(self, ctx: Context, data: DecideGhgIn) -> DecideGhgOut:
        user, org_id = require_org_admin(ctx)
        decision = data.decision
        if decision not in ("approve", "reject"):
            raise _invalid()
        picks = _picks(data.entries)
        reason = _reason(data.reason)
        if not reason:
            raise OperationError(
                400,
                "reason_required",
                "An approval comment is required."
                if decision == "approve"
                else "A rejection reason is required.",
            )
        seen = {p.entry_id: p for p in picks}
        if len(seen) != len(picks):
            raise OperationError(400, "duplicate_entries", "Duplicate entries were selected.")

        org = Organization.objects.select_for_update().filter(pk=org_id).first()
        if org is None or not org.maker_checker_enabled:
            raise PermissionDenied(NOT_ENABLED)
        targets = list(
            Entry.objects.select_for_update()
            .filter(org_id=org.pk, pk__in=list(seen), deleted_at__isnull=True)
            .order_by("pk")
        )
        # A sourceTable naming the other family finds nothing, as today's per-table lookup did.
        if len(targets) != len(seen) or any(
            seen[t.pk].source_table not in (None, object_type(t.question_code)) for t in targets
        ):
            raise OperationError(404, "not_found", "One or more selected entries were not found.")
        site_ids = {t.site_id for t in targets}
        sites = {s.pk: s for s in reachable_sites(user).filter(pk__in=site_ids)}
        if site_ids - sites.keys():
            raise PermissionDenied("One or more selected entries are outside your site access.")

        status = (
            ApprovalStatus.APPROVED.value
            if decision == "approve"
            else ApprovalStatus.REJECTED.value
        )
        now = timezone.now() if decision == "approve" else None
        approver = user.pk if decision == "approve" else None
        action = "ghg_approval_approved" if decision == "approve" else "ghg_approval_rejected"
        for target in targets:
            if target.approval_status not in DECIDABLE:
                raise OperationError(
                    409, "not_in_review", "This entry is no longer available in the review queue."
                )
            # Rejected entries can be decided again, so a decision made in another tab only
            # shows as a status change.
            if target.approval_status != seen[target.pk].status:
                raise OperationError(
                    409,
                    "already_decided",
                    "This entry was already decided. Reload the queue to see the latest decision.",
                )
            before = _stamp(target)
            Entry.objects.filter(org_id=org.pk, pk=target.pk).update(
                approval_status=status,
                approved_by=approver,
                approved_at=now,
                approval_comment=reason,
            )
            target.approval_status, target.approved_by = status, approver
            target.approved_at, target.approval_comment = now, reason
            audit_entry(
                action,
                target,
                sites[target.site_id],
                module="approvals",
                verb="Approved" if decision == "approve" else "Rejected",
                before=before,
                after={
                    **_stamp(target),
                    "_meta": {
                        "module": "ghg_emissions",
                        "scope": target.scope,
                        "source_table": object_type(target.question_code),
                    },
                },
                detail=reason,
            )
        return DecideGhgOut(
            changed=len(targets),
            message="GHG entries approved." if decision == "approve" else "GHG entries rejected.",
        )


__all__ = ["DecideGhg", "DecideGhgIn", "DecideGhgOut", "require_org_admin"]
