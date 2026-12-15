"""What the factor operations share: the grant checks, the draft lock and the audit row."""

from typing import Any
from uuid import UUID

from django.utils import timezone

from audit.writer import record
from factors.models import FactorYearSet, YearSetStatus
from factors.publication import FIRST_YEAR
from operations.core import Context, OperationError
from tenancy.scope import current, scoped

MODULE = "emission_factors"
MANAGE = "emission_factors.manage"
APPROVE = "emission_factors.approve"


def require(ctx: Context, grant: str) -> None:
    ctx.signed_in().require_staff(grant)


def actor_id(ctx: Context) -> str:
    return str(ctx.signed_in().user.pk)


def check_year(year: int) -> None:
    # Today's year list: 2015 to the current year (GetEmissionFactorValues.ts:103-110).
    if not FIRST_YEAR <= year <= timezone.now().year:
        raise OperationError(
            422, "invalid_year", f"Choose a year from {FIRST_YEAR} to {timezone.now().year}."
        )


def lock_draft(draft_id: UUID) -> FactorYearSet:
    """Every draft operation holds the row, so an approval can't race an edit or an import
    and publish rows nobody reviewed."""
    draft = FactorYearSet.objects.select_for_update().filter(pk=draft_id).first()
    if draft is None or draft.status != YearSetStatus.DRAFT:
        raise OperationError(404, "not_found", "Draft not found")
    return draft


def add_contributor(draft: FactorYearSet, ctx: Context) -> None:
    """A change after approval sends the draft back for review."""
    who = actor_id(ctx)
    if who not in draft.contributors:
        draft.contributors = [*draft.contributors, who]
    draft.approved_by = None
    draft.approved_at = None
    draft.save(update_fields=["contributors", "approved_by", "approved_at"])


def label(year_set: FactorYearSet) -> str:
    return f"{year_set.question_code} {year_set.year} revision {year_set.revision}"


def audit(
    *,
    action: str,
    object_type: str,
    object_id: UUID | None,
    summary: str,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    ques_code: str = "",
) -> None:
    # Factors belong to no org: the row is written in platform scope with no org, also when
    # the request itself ran in another scope (factors.md, "Audit records written").
    with scoped(current().platform()):
        record(
            action=action,
            module=MODULE,
            object_type=object_type,
            object_id=object_id,
            summary=summary,
            before=before,
            after=after,
            ques_code=ques_code,
        )
