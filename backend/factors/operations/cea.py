"""India CEA financial-year rows (factors.md, Operations 9 to 11). They take effect at once,
as today, with the spec's FIX validations (edge cases 12 to 15, ADR 0013)."""

import calendar
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import IntegrityError, transaction
from pydantic import Field

from core.schema import Schema
from factors.lookup import CEA_CONTEXT, CEA_ROWS_QUESTION, CEA_UNIT
from factors.models import DatasetStatus, DatedFactor, FactorDataset, Publisher, ValidityKind
from factors.operations.common import MANAGE, audit, require
from operations.core import Context, Operation, OperationError
from operations.registry import register

# What today's CEA screen sends for every row (CEAFactorsSection.tsx:91-105).
SOURCE_NAME = "CEA - Central Electricity Authority"
SOURCE_CODE = "cea"
COUNTRY = CEA_CONTEXT


class CeaRowIn(Schema):
    period_key: str = Field(max_length=50)
    factor: Decimal
    from_month: int
    from_year: int
    to_month: int | None = None
    to_year: int | None = None
    notes: str = ""


class CeaOut(Schema):
    # None for a dry run of a create: the row was rolled back.
    id: UUID | None


# Past any month a row can name (years stop at 9999).
OPEN_END = 10_000 * 12


def _month_ordinal(year: int, month: int) -> int:
    return year * 12 + month - 1


def _validate(values: dict[str, Any], *, end_given: bool = True) -> None:
    if not str(values["period_key"]).strip():
        raise OperationError(422, "invalid", "Period key and factor value are required")
    if values["factor"] < 0:
        raise OperationError(422, "invalid", "Factor value must be zero or more")
    for month in (values["from_month"], values["to_month"]):
        if month is not None and not 1 <= month <= 12:
            raise OperationError(422, "invalid", "Month must be between 1 and 12")
    if not 1900 <= values["from_year"] <= 9999 or (
        values["to_year"] is not None and not 1900 <= values["to_year"] <= 9999
    ):
        raise OperationError(422, "invalid", "Year must be between 1900 and 9999")
    # Checked whenever the end is set, so a legacy row with an end year and no end month can
    # still have its factor or notes corrected.
    if end_given and (values["to_month"] is None) != (values["to_year"] is None):
        raise OperationError(422, "invalid", "Give both the end month and the end year, or neither")
    if (
        values["to_year"] is not None
        and values["to_month"] is not None
        and _month_ordinal(values["to_year"], values["to_month"])
        < _month_ordinal(values["from_year"], values["from_month"])
    ):
        raise OperationError(
            422, "invalid", "Validity end date must be after or equal to start date"
        )


def _window(
    from_year: int, from_month: int, to_year: int | None, to_month: int | None
) -> tuple[int, int]:
    start = _month_ordinal(from_year, from_month)
    if to_year is None:
        return start, OPEN_END
    # A legacy row with an end year and no end month ends before that year (the constraint's
    # window, migration 0002).
    # The constraint clamps such an end to the start (GREATEST in migration 0002): an empty
    # window, which overlaps nothing.
    if to_month is None:
        return start, max(start - 1, _month_ordinal(to_year, 1) - 1)
    return start, _month_ordinal(to_year, to_month)


def _refuse_clashes(values: dict[str, Any], exclude: UUID | None) -> None:
    others = DatedFactor.objects.filter(
        question_code=CEA_ROWS_QUESTION, context_key=COUNTRY, active=True
    )
    if exclude is not None:
        others = others.exclude(pk=exclude)
    period = str(values["period_key"]).strip()
    if any(o.period_key == period for o in others):
        raise OperationError(409, "duplicate_period", f"A CEA factor for {period} already exists.")
    start, end = _window(
        values["from_year"], values["from_month"], values["to_year"], values["to_month"]
    )
    for other in others:
        other_start, other_end = _window(
            other.from_year, other.from_month, other.to_year, other.to_month
        )
        if other_end < other_start or end < start:
            continue
        if start <= other_end and other_start <= end:
            raise OperationError(
                409, "overlapping_period", f"This validity period overlaps {other.period_key}."
            )


def _save(row: DatedFactor) -> None:
    # The database constraints are the last word on overlaps and duplicates; a savepoint keeps
    # the transaction usable to answer with a clear message.
    try:
        with transaction.atomic():
            row.save()
    except IntegrityError as exc:
        raise OperationError(
            409, "overlapping_period", "This validity period overlaps another CEA factor."
        ) from exc


def _last_day(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def _snapshot(row: DatedFactor) -> dict[str, Any]:
    return {
        "periodKey": row.period_key,
        "factor": row.factor,
        "fromMonth": row.from_month,
        "fromYear": row.from_year,
        "toMonth": row.to_month,
        "toYear": row.to_year,
        "notes": row.notes,
        "active": row.active,
    }


def _load(row_id: UUID) -> DatedFactor:
    row = (
        DatedFactor.objects.select_for_update()
        .filter(pk=row_id, question_code=CEA_ROWS_QUESTION, context_key=COUNTRY, active=True)
        .first()
    )
    if row is None:
        raise OperationError(404, "not_found", "CEA factor not found")
    return row


@register
class CreateCea(Operation[CeaRowIn, CeaOut]):
    name = "factors.cea_create"
    input = CeaRowIn
    output = CeaOut

    def authorize(self, ctx: Context, data: CeaRowIn) -> None:
        require(ctx, MANAGE)

    def execute(self, ctx: Context, data: CeaRowIn) -> CeaOut:
        values = data.model_dump()
        _validate(values)
        _refuse_clashes(values, None)
        period = data.period_key.strip()
        dataset = FactorDataset.objects.create(
            publisher=Publisher.CEA,
            edition=period,
            validity_kind=ValidityKind.FINANCIAL_YEAR,
            valid_from=date(data.from_year, data.from_month, 1),
            valid_to=_last_day(data.to_year, data.to_month)
            if data.to_year is not None and data.to_month is not None
            else None,
            status=DatasetStatus.PUBLISHED,
            created_by=ctx.signed_in().user.pk,
        )
        row = DatedFactor(
            dataset=dataset,
            question_code=CEA_ROWS_QUESTION,
            context_key=COUNTRY,
            unit_key=CEA_UNIT,
            period_key=period,
            factor=data.factor,
            source_name=SOURCE_NAME,
            source_code=SOURCE_CODE,
            from_year=data.from_year,
            from_month=data.from_month,
            to_year=data.to_year,
            to_month=data.to_month,
            notes=data.notes.strip(),
        )
        _save(row)
        audit(
            action="create",
            object_type="exceptional_emission_factors",
            object_id=row.pk,
            summary=f"Added {COUNTRY} {CEA_ROWS_QUESTION} factor {format(data.factor, 'f')} "
            f"{CEA_UNIT} for {period}",
            after=_snapshot(row),
            ques_code=CEA_ROWS_QUESTION,
        )
        return CeaOut(id=None if ctx.dry_run else row.pk)


class CeaUpdateIn(Schema):
    id: UUID
    period_key: str | None = Field(default=None, max_length=50)
    factor: Decimal | None = None
    from_month: int | None = None
    from_year: int | None = None
    # An explicit null opens the window; a missing key leaves it as it is.
    to_month: int | None = None
    to_year: int | None = None
    notes: str | None = None


FIELDS = ("period_key", "factor", "from_month", "from_year", "to_month", "to_year", "notes")


@register
class UpdateCea(Operation[CeaUpdateIn, CeaOut]):
    name = "factors.cea_update"
    input = CeaUpdateIn
    output = CeaOut

    def authorize(self, ctx: Context, data: CeaUpdateIn) -> None:
        require(ctx, MANAGE)

    def execute(self, ctx: Context, data: CeaUpdateIn) -> CeaOut:
        row = _load(data.id)
        values = {name: getattr(row, name) for name in FIELDS}
        for name in data.model_fields_set & set(FIELDS):
            given = getattr(data, name)
            if given is None and name not in ("to_month", "to_year"):
                raise OperationError(422, "invalid", "Period key and factor value are required")
            values[name] = given.strip() if isinstance(given, str) else given
        # Today's update skipped these checks (edge cases 14 and 15); they run on every save.
        _validate(values, end_given=bool({"to_month", "to_year"} & data.model_fields_set))
        _refuse_clashes(values, row.pk)
        before = _snapshot(row)
        old_factor = row.factor
        for name, value in values.items():
            setattr(row, name, value)
        _save(row)
        dataset = row.dataset
        dataset.edition = row.period_key
        dataset.valid_from = date(row.from_year, row.from_month, 1)
        dataset.valid_to = (
            _last_day(row.to_year, row.to_month)
            if row.to_year is not None and row.to_month is not None
            else None
        )
        dataset.save(update_fields=["edition", "valid_from", "valid_to"])
        after = _snapshot(row)
        summary = f"Updated {COUNTRY} {CEA_ROWS_QUESTION} factor for {row.period_key}"
        if row.factor != old_factor:
            summary += f" · {format(old_factor, 'f')} → {format(row.factor, 'f')}"
        audit(
            action="update",
            object_type="exceptional_emission_factors",
            object_id=row.pk,
            summary=summary,
            before={k: v for k, v in before.items() if after[k] != v},
            after={k: v for k, v in after.items() if before[k] != v},
            ques_code=CEA_ROWS_QUESTION,
        )
        return CeaOut(id=row.pk)


class CeaIdIn(Schema):
    id: UUID


@register
class DeactivateCea(Operation[CeaIdIn, CeaOut]):
    name = "factors.cea_deactivate"
    input = CeaIdIn
    output = CeaOut

    def authorize(self, ctx: Context, data: CeaIdIn) -> None:
        require(ctx, MANAGE)

    def execute(self, ctx: Context, data: CeaIdIn) -> CeaOut:
        row = _load(data.id)
        before = _snapshot(row)
        row.active = False
        row.save(update_fields=["active", "updated_at"])
        audit(
            action="delete",
            object_type="exceptional_emission_factors",
            object_id=row.pk,
            summary=f"Removed {COUNTRY} {CEA_ROWS_QUESTION} factor {format(row.factor, 'f')} "
            f"for {row.period_key}",
            before=before,
            ques_code=CEA_ROWS_QUESTION,
        )
        return CeaOut(id=row.pk)
