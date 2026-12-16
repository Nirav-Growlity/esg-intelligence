"""The maker-checker switch and its data effects (approvals.md "Maker-checker switch";
maker-checker/setting.ts:16-183), and the audit row of a GHG decision.

A locked site keeps its rows exactly as they were while the switch flips; unlocking it catches
it up (ghg.operations.catch_up_unlocked_site). Deleted sites took their entries with them.
"""

from typing import Any, Final
from uuid import UUID

from django.db.models import QuerySet
from django.utils import timezone

from audit.writer import record
from ghg import entry_rules as rules
from ghg.models import ApprovalStatus, Entry
from ghg.operations import CHILD_DETAIL, _audit, _audited, _question_name
from operations.core import OperationError
from orgs.models import Organization
from sites.models import Site, SiteStatus

OFF_DETAIL: Final = "Rejected, removed when approvals were turned off"
ON_DETAIL: Final = "Approved when approvals were turned on"
ENTRIES: Final = "entries"
PROTOCOL_ENTRIES: Final = "ghg_protocol_entries"
# ESG data arrives after the first release; today's message still names it.
ESG_IN_REVIEW: Final = 0


def object_type(question_code: str) -> str:
    """C rows share `ghg_entry` but keep today's table name in audit rows (ADR 0019)."""
    return PROTOCOL_ENTRIES if question_code.upper().startswith("C") else ENTRIES


def audit_entry(
    action: str,
    entry: Entry,
    site: Site,
    *,
    module: str,
    verb: str,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    source: str = "web",
    detail: str = "",
) -> None:
    """ghg.operations._audit under another module: a decision is audited as module
    `approvals` (decision/route.ts:135), the switch's writes as module ghg."""
    if source == "system":
        verb = f"Auto-{verb.lower()}"
    parts = [
        f"{verb} {_question_name(entry.question_code)}",
        site.name,
        rules.period_label(entry.month, entry.year),
        detail,
    ]
    record(
        action=action,
        module=module,
        object_type=object_type(entry.question_code),
        object_id=entry.pk,
        summary=" · ".join(p for p in parts if p),
        before=_audited(before),
        after=_audited(after),
        site_id=site.pk,
        ques_code=entry.question_code,
        period_start=rules.period_start(entry.month, entry.year),
        source=source,
    )


def _governed(org: Organization) -> QuerySet[Entry]:
    """Undeleted rows outside locked sites (setting.ts `notLocked`)."""
    return Entry.objects.filter(org_id=org.pk, deleted_at__isnull=True).exclude(
        site__status=SiteStatus.LOCKED
    )


def _sites(org: Organization, entries: list[Entry]) -> dict[UUID, Site]:
    return {
        s.pk: s for s in Site.objects.filter(org_id=org.pk, pk__in={e.site_id for e in entries})
    }


def _family_order(entries: list[Entry]) -> list[Entry]:
    # Today's switch handles the entries table before the GHG Protocol table.
    return sorted(entries, key=lambda e: object_type(e.question_code) == PROTOCOL_ENTRIES)


def count_in_review(org: Organization) -> int:
    """GHG rows (Q and C) waiting for review, locked sites left out (assertNothingInReview)."""
    return _governed(org).filter(approval_status=ApprovalStatus.REVIEW).count()


def in_review_message(ghg: int, esg: int = ESG_IN_REVIEW) -> str:
    return (
        f"Maker-Checker cannot be turned off while {ghg + esg} entries are waiting for review"
        f" (GHG: {ghg}, ESG: {esg}). Approve or reject them first."
    )


def approve_all(org: Organization) -> int:
    """Turning approvals on (setting.ts approveAll): every row not yet approved becomes approved
    with approver, time and comment cleared, as nobody decided it. Returns the rows changed."""
    waiting = _family_order(
        list(
            _governed(org)
            .select_for_update(of=("self",))
            .exclude(approval_status=ApprovalStatus.APPROVED)
            .order_by("created_at", "pk")
        )
    )
    if not waiting:
        return 0
    Entry.objects.filter(org_id=org.pk, pk__in=[e.pk for e in waiting]).update(
        approval_status=ApprovalStatus.APPROVED,
        approved_by=None,
        approved_at=None,
        approval_comment=None,
    )
    # Today's bulk approval writes no audit row; every write here does (AGENTS.md, "Audit"),
    # under an action the revision history doesn't list, as today's history never showed it.
    sites = _sites(org, waiting)
    for e in waiting:
        _audit(
            "maker_checker_enabled_approve",
            e,
            sites[e.site_id],
            verb="Approved",
            before={"approval_status": e.approval_status},
            after={"approval_status": ApprovalStatus.APPROVED.value},
            source="system",
            detail=ON_DETAIL,
        )
    return len(waiting)


def delete_rejected(org: Organization, actor_user_id: UUID | None) -> int:
    """Turning approvals off (setting.ts deleteRejectedData): rejected rows are soft-deleted, and
    so is every Q17 whose Q4 was rejected, since it is derived from it. Returns the rows deleted."""
    rejected = _family_order(
        list(
            _governed(org)
            .select_for_update(of=("self",))
            .filter(approval_status=ApprovalStatus.REJECTED)
            .order_by("created_at", "pk")
        )
    )
    # Today's child lookup has no site condition: a Q17 always sits on its Q4's site.
    children = (
        list(
            Entry.objects.filter(org_id=org.pk, deleted_at__isnull=True)
            .select_for_update()
            .exclude(approval_status=ApprovalStatus.REJECTED)
            .filter(parent_id__in=[e.pk for e in rejected])
            .order_by("created_at", "pk")
        )
        if rejected
        else []
    )
    gone = rejected + children
    if not gone:
        return 0
    now = timezone.now()
    Entry.objects.filter(org_id=org.pk, pk__in=[e.pk for e in gone]).update(
        deleted_at=now, deleted_by=actor_user_id, updated_at=now
    )
    sites = _sites(org, gone)
    # Today's order: the entries table, the Q17 children, then the GHG Protocol table.
    defra = [e for e in rejected if object_type(e.question_code) == ENTRIES]
    protocol = [e for e in rejected if object_type(e.question_code) == PROTOCOL_ENTRIES]
    for e, detail, source in [
        *((e, OFF_DETAIL, "web") for e in defra),
        *((e, CHILD_DETAIL, "system") for e in children),
        *((e, OFF_DETAIL, "web") for e in protocol),
    ]:
        _audit(
            "maker_checker_disabled_delete",
            e,
            sites[e.site_id],
            verb="Deleted",
            before=e.info,
            source=source,
            detail=detail,
        )
    return len(gone)


def set_maker_checker(org: Organization, enabled: bool, actor_user_id: UUID | None) -> bool:
    """Saves the org's maker-checker flag with its data effects (saveMakerCheckerEnabled).

    Contract:
    - Call inside an operation's execute (its transaction) and in the org's scope
      (`scoped(current().acting_in(org.pk))`), so the writes, their audit rows and the caller's
      own org update commit or roll back together, and a dry run saves none of them.
    - Locks the org row, then compares `enabled` with the stored flag, not with `org`:
      - on to off: while any GHG row outside a locked site is in review, raises
        `OperationError(409, "maker_checker_in_review", "Maker-Checker cannot be turned off while
        {n} entries are waiting for review (GHG: {g}, ESG: {e}). Approve or reject them
        first.")` and changes nothing; otherwise soft-deletes rejected rows (and the Q17s of
        rejected Q4s) with `deleted_by = actor_user_id`, auditing each as
        `maker_checker_disabled_delete`.
      - off to on: approves every row not yet approved outside locked sites, clearing approver,
        time and comment, auditing each as `maker_checker_enabled_approve`.
      - unchanged (an org create, a save without the flag): nothing.
    - Writes the flag to the row and to `org.maker_checker_enabled`, so a later save of `org`
      by the caller keeps it. Leaves `updated_at` alone; the caller's org audit row records the
      flag change itself.
    - The "Add an org admin before turning on Maker-Checker" check is the caller's, before this.
    - Returns True when the flag changed.
    """
    stored = (
        Organization.objects.select_for_update()
        .filter(pk=org.pk)
        .values_list("maker_checker_enabled", flat=True)
        .first()
    )
    was_enabled = bool(stored)
    if was_enabled and not enabled:
        waiting = count_in_review(org)
        if waiting:
            raise OperationError(409, "maker_checker_in_review", in_review_message(waiting))
        delete_rejected(org, actor_user_id)
    elif enabled and not was_enabled:
        approve_all(org)
    Organization.objects.filter(pk=org.pk).update(maker_checker_enabled=enabled)
    org.maker_checker_enabled = enabled
    return was_enabled != enabled
