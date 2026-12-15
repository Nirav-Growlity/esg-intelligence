"""Draft, edit, approve, publish and discard a year set (ADR 0013)."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from pydantic import Field

from core.schema import Schema
from factors.models import (
    DatasetStatus,
    Factor,
    FactorDataset,
    FactorImport,
    FactorUnit,
    FactorYearSet,
    ValidityKind,
    YearSetStatus,
)
from factors.operations.common import (
    APPROVE,
    MANAGE,
    actor_id,
    add_contributor,
    audit,
    check_year,
    label,
    lock_draft,
    require,
)
from factors.publication import copy_set, draft_datasets, next_revision, plain, published_set
from ghg.forms import load_form
from operations.core import Context, Operation, OperationError
from operations.registry import register

MethodName = Literal["defra", "ghgp"]


def start(
    ctx: Context, method: str, question_code: str, year: int, multiplier: Decimal | None
) -> tuple[FactorYearSet, FactorYearSet, int]:
    """Opens a draft copied from the set in effect. Shared with the workbook import, which
    starts drafts for mapped questions that have none open."""
    if FactorYearSet.objects.filter(
        method=method, question_code=question_code, year=year, status=YearSetStatus.DRAFT
    ).exists():
        raise OperationError(
            409, "draft_open", f"A draft of {question_code} {year} is already open."
        )
    if load_form(method, question_code, year) is None:
        raise OperationError(404, "not_found", "Question not found")
    base = published_set(method, question_code, year)
    if base is None:
        raise OperationError(
            404, "not_found", f"No published set of {question_code} to start from."
        )
    who = actor_id(ctx)
    # The one-draft and revision constraints settle a race with another start or an import.
    try:
        with transaction.atomic():
            draft = FactorYearSet.objects.create(
                method=method,
                question_code=question_code,
                year=year,
                revision=next_revision(method, question_code, year),
                status=YearSetStatus.DRAFT,
                created_by=ctx.signed_in().user.pk,
                base_set=base,
                contributors=[who],
            )
    except IntegrityError as exc:
        raise OperationError(
            409, "draft_open", f"A draft of {question_code} {year} is already open."
        ) from exc
    copied = copy_set(base, draft, multiplier)
    return draft, base, copied


class StartDraftIn(Schema):
    method: MethodName
    question_code: str = Field(min_length=1, max_length=10)
    year: int
    # NaN and infinities are refused by the schema; today NaN silently turned factors null.
    multiplier: Decimal | None = None


class StartDraftOut(Schema):
    # None for a dry run: the row was rolled back.
    id: UUID | None
    revision: int
    base_year: int
    base_revision: int
    copied: int


@register
class StartDraft(Operation[StartDraftIn, StartDraftOut]):
    name = "factors.start_draft"
    input = StartDraftIn
    output = StartDraftOut

    def authorize(self, ctx: Context, data: StartDraftIn) -> None:
        require(ctx, MANAGE)

    def execute(self, ctx: Context, data: StartDraftIn) -> StartDraftOut:
        check_year(data.year)
        code = data.question_code.upper()
        draft, base, copied = start(ctx, data.method, code, data.year, data.multiplier)
        multiplier = data.multiplier if data.multiplier is not None else Decimal(1)
        audit(
            action="create",
            object_type="factor_year_set",
            object_id=draft.pk,
            summary=f"Started a draft of {label(draft)} from {base.year}"
            + (f" (multiplier: {multiplier}x)" if multiplier != 1 else ""),
            after={
                "method": draft.method,
                "year": draft.year,
                "revision": draft.revision,
                "baseSet": base.pk,
                "multiplier": multiplier,
                "copied": copied,
            },
            ques_code=code,
        )
        return StartDraftOut(
            id=None if ctx.dry_run else draft.pk,
            revision=draft.revision,
            base_year=base.year,
            base_revision=base.revision,
            copied=copied,
        )


class FactorChange(Schema):
    context_key: str
    unit_key: str
    source_key: str
    factor: Decimal | None = None
    name: str | None = None


class EditDraftIn(Schema):
    draft_id: UUID
    changes: list[FactorChange] = Field(min_length=1)


class EditDraftOut(Schema):
    changed: int


def _show(value: Decimal | None) -> str:
    return "—" if value is None else format(value, "f")


def _edit_dataset(draft: FactorYearSet, template: FactorDataset) -> FactorDataset:
    if draft.edit_dataset_id is not None:
        dataset = FactorDataset.objects.get(pk=draft.edit_dataset_id)
        return dataset
    dataset = FactorDataset.objects.create(
        publisher=template.publisher,
        edition=str(draft.year),
        version=f"edits in revision {draft.revision}",
        validity_kind=ValidityKind.CALENDAR_YEAR,
        status=DatasetStatus.DRAFT,
        created_by=draft.created_by,
        notes=f"Values staff typed into the draft of {label(draft)}.",
    )
    draft.edit_dataset = dataset
    draft.save(update_fields=["edit_dataset"])
    return dataset


@register
class EditDraft(Operation[EditDraftIn, EditDraftOut]):
    """Changes factor values and source names in a draft; a change after approval sends it
    back for review."""

    name = "factors.edit_draft"
    input = EditDraftIn
    output = EditDraftOut

    def authorize(self, ctx: Context, data: EditDraftIn) -> None:
        require(ctx, MANAGE)

    def execute(self, ctx: Context, data: EditDraftIn) -> EditDraftOut:
        draft = lock_draft(data.draft_id)
        lines: list[str] = []
        before: dict[str, dict[str, object]] = {}
        after: dict[str, dict[str, object]] = {}
        for change in data.changes:
            if change.factor is None and change.name is None:
                raise OperationError(422, "invalid", "Give a factor or a source name to change.")
            name = change.name.strip() if change.name is not None else None
            if name is not None and not name:
                raise OperationError(422, "invalid", "Source name cannot be empty")
            unit = FactorUnit.objects.filter(
                year_set=draft, context_key=change.context_key, unit_key=change.unit_key
            ).first()
            row = (
                Factor.objects.select_related("dataset")
                .filter(unit=unit, source_key=change.source_key)
                .first()
                if unit
                else None
            )
            if unit is None or row is None:
                raise OperationError(404, "not_found", "Factor not found")
            key = f"{change.context_key}/{change.unit_key}/{change.source_key}"
            fields: list[str] = []
            if change.factor is not None and change.factor != row.factor:
                lines.append(
                    f"{unit.label} {row.name} {_show(row.factor)} → {_show(change.factor)}"
                )
                before.setdefault(key, {})["factor"] = row.factor
                after.setdefault(key, {})["factor"] = plain(change.factor)
                row.factor = plain(change.factor)
                row.dataset = _edit_dataset(draft, row.dataset)
                fields += ["factor", "dataset"]
            if name is not None and name != row.name:
                lines.append(f"{unit.label} source {row.name} → {name}")
                before.setdefault(key, {})["name"] = row.name
                after.setdefault(key, {})["name"] = name
                row.name = name
                fields.append("name")
            if fields:
                row.save(update_fields=fields)
        if not lines:
            # Every save writes an audit row; a save that changes nothing is refused instead.
            raise OperationError(422, "no_change", "Nothing to change.")
        add_contributor(draft, ctx)
        # Today's change summary: the first three, then " and N more" (factors.md, Operation 3).
        shown = "; ".join(lines[:3]) + (f" and {len(lines) - 3} more" if len(lines) > 3 else "")
        audit(
            action="update",
            object_type="factor_year_set",
            object_id=draft.pk,
            summary=f"Changed {label(draft)} · {shown}",
            before=before,
            after=after,
            ques_code=draft.question_code,
        )
        return EditDraftOut(changed=len(after))


class DraftIn(Schema):
    draft_id: UUID


class DraftOut(Schema):
    id: UUID
    status: str


def _refuse_maker(ctx: Context, draft: FactorYearSet, doing: str) -> None:
    # Super Admin included: one person alone never publishes a set (ADR 0013).
    if actor_id(ctx) in draft.contributors:
        raise PermissionDenied(f"You worked on this draft, so someone else must {doing} it.")


@register
class ApproveDraft(Operation[DraftIn, DraftOut]):
    name = "factors.approve"
    input = DraftIn
    output = DraftOut

    def authorize(self, ctx: Context, data: DraftIn) -> None:
        require(ctx, APPROVE)

    def execute(self, ctx: Context, data: DraftIn) -> DraftOut:
        draft = lock_draft(data.draft_id)
        _refuse_maker(ctx, draft, "approve")
        if draft.approved_by is not None:
            raise OperationError(409, "already_approved", "This draft is already approved.")
        draft.approved_by = ctx.signed_in().user.pk
        draft.approved_at = timezone.now()
        draft.save(update_fields=["approved_by", "approved_at"])
        audit(
            action="approve",
            object_type="factor_year_set",
            object_id=draft.pk,
            summary=f"Approved the draft of {label(draft)}",
            before={"approvedBy": None, "approvedAt": None},
            after={"approvedBy": draft.approved_by, "approvedAt": draft.approved_at},
            ques_code=draft.question_code,
        )
        return DraftOut(id=draft.pk, status="approved")


@register
class PublishDraft(Operation[DraftIn, DraftOut]):
    """Makes the draft the published set of its year in one transaction; the previous
    revision is superseded. Saved entries keep the factor they stored."""

    name = "factors.publish"
    input = DraftIn
    output = DraftOut

    def authorize(self, ctx: Context, data: DraftIn) -> None:
        require(ctx, APPROVE)

    def execute(self, ctx: Context, data: DraftIn) -> DraftOut:
        draft = lock_draft(data.draft_id)
        _refuse_maker(ctx, draft, "publish")
        if draft.approved_by is None:
            raise OperationError(409, "not_approved", "Approve the draft before publishing.")
        current = (
            FactorYearSet.objects.select_for_update()
            .filter(
                method=draft.method,
                question_code=draft.question_code,
                year=draft.year,
                status=YearSetStatus.PUBLISHED,
            )
            .first()
        )
        # A draft of a new year starts from an earlier year's set; it goes stale when its own
        # year gains a published set meanwhile, as a correction draft does when another
        # revision replaced its base.
        base = (
            # Locked, so a correction of the base published at the same moment is seen.
            FactorYearSet.objects.select_for_update()
            .filter(pk=draft.base_set_id)
            .only("status")
            .first()
            if draft.base_set_id
            else None
        )
        # A new year's draft also goes stale when the earlier set it copied was corrected.
        base_replaced = base is not None and base.status != YearSetStatus.PUBLISHED
        if (current is not None and current.pk != draft.base_set_id) or base_replaced:
            raise OperationError(
                409,
                "stale_draft",
                f"A newer set of {draft.question_code} was published after this draft "
                "started. Start a new draft.",
            )
        now = timezone.now()
        if current is not None:
            current.status = YearSetStatus.SUPERSEDED
            current.save(update_fields=["status"])
        draft.status = YearSetStatus.PUBLISHED
        draft.published_by = ctx.signed_in().user.pk
        draft.published_at = now
        draft.save(update_fields=["status", "published_by", "published_at"])
        FactorDataset.objects.filter(pk__in=draft_datasets(draft)).update(
            status=DatasetStatus.PUBLISHED,
            approved_by=draft.approved_by,
            approved_at=draft.approved_at,
        )
        audit(
            action="publish",
            object_type="factor_year_set",
            object_id=draft.pk,
            summary=f"Published {label(draft)}"
            + (f", replacing revision {current.revision}" if current is not None else ""),
            before={
                "status": YearSetStatus.DRAFT,
                "publishedSet": current.pk if current else None,
            },
            after={
                "status": YearSetStatus.PUBLISHED,
                "approvedBy": draft.approved_by,
                "superseded": current.pk if current else None,
            },
            ques_code=draft.question_code,
        )
        return DraftOut(id=draft.pk, status=YearSetStatus.PUBLISHED)


@register
class DiscardDraft(Operation[DraftIn, DraftOut]):
    name = "factors.discard"
    input = DraftIn
    output = DraftOut

    def authorize(self, ctx: Context, data: DraftIn) -> None:
        require(ctx, MANAGE)

    def execute(self, ctx: Context, data: DraftIn) -> DraftOut:
        draft = lock_draft(data.draft_id)
        datasets = draft_datasets(draft)
        summary = f"Discarded the draft of {label(draft)}"
        draft_id, code = draft.pk, draft.question_code
        before = {
            "method": draft.method,
            "year": draft.year,
            "revision": draft.revision,
            "baseSet": draft.base_set_id,
            "contributors": draft.contributors,
            "approvedBy": draft.approved_by,
        }
        draft.delete()
        # Only the draft's own datasets; one another set still uses stays.
        still_used = (
            set(Factor.objects.filter(dataset_id__in=datasets).values_list("dataset_id", flat=True))
            | set(
                FactorImport.objects.filter(dataset_id__in=datasets).values_list(
                    "dataset_id", flat=True
                )
            )
            | set(
                FactorYearSet.objects.filter(edit_dataset_id__in=datasets).values_list(
                    "edit_dataset_id", flat=True
                )
            )
        )
        FactorDataset.objects.filter(Q(pk__in=datasets) & ~Q(pk__in=still_used)).delete()
        audit(
            action="delete",
            object_type="factor_year_set",
            object_id=draft_id,
            summary=summary,
            before=before,
            ques_code=code,
        )
        return DraftOut(id=draft_id, status="discarded")
