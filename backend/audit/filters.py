"""Query-string filters of the audit screens (audit.md O3 inputs, steps 2 to 4)."""

import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from django.db.models import Q, QuerySet
from pydantic import BeforeValidator, Field, StringConstraints, model_validator

from audit.models import AuditRecord
from audit.visibility import Screen
from core.schema import Schema

# Audit days are Indian days, whatever the viewer's zone (audit.md edge case 17).
IST = timezone(timedelta(hours=5, minutes=30))
_PLAIN_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Characters that were search operators in the old full-text search.
_OPERATORS = re.compile(r"[+\-<>()~*\"@]")


def _moment(day_time: time) -> Any:
    def parse(value: Any) -> Any:
        if not isinstance(value, str):
            return value
        text = value.strip()
        if _PLAIN_DATE.match(text):
            return datetime.combine(date.fromisoformat(text), day_time, tzinfo=IST)
        try:
            moment = datetime.fromisoformat(text)
        except ValueError:
            raise ValueError("Use a date or a date and time with an offset") from None
        if moment.tzinfo is None:
            raise ValueError("Use a date or a date and time with an offset")
        return moment

    return BeforeValidator(parse)


Start = Annotated[datetime, _moment(time(0, 0, 0))]
End = Annotated[datetime, _moment(time(23, 59, 59))]
Item = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Items = Annotated[list[Item], Field(default_factory=list, max_length=50)]


class TimeRange(Schema):
    from_: Start | None = Field(None, alias="from")
    to: End | None = None
    module: Items

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.from_ and self.to and self.from_ > self.to:
            raise ValueError("from must be before to")
        return self


class OptionFilters(TimeRange):
    object_type: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = ""
    # Platform screens only; the org screen's org is always the viewer's.
    org_id: UUID | None = None
    platform_only: bool = False


class LogFilters(OptionFilters):
    page: int = Field(1, ge=1, le=100_000)
    limit: int = Field(20, ge=1, le=100)
    action: Items
    source: Items
    ques_code: Items
    site_id: list[UUID] = Field(default_factory=list, max_length=50)
    actor_id: list[Literal["me"] | UUID] = Field(default_factory=list, max_length=50)
    object_id: UUID | None = None
    period_from: date | None = None
    period_to: date | None = None
    changed_field: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = ""
    q: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    request_id: Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)] = ""


def in_scope[M: AuditRecord](rows: QuerySet[M], screen: Screen, f: OptionFilters) -> QuerySet[M]:
    if not screen.platform:
        return rows
    if f.platform_only:
        return rows.filter(org_id__isnull=True)
    return rows.filter(org_id=f.org_id) if f.org_id else rows


def in_range[M: AuditRecord](rows: QuerySet[M], f: TimeRange) -> QuerySet[M]:
    if f.from_:
        rows = rows.filter(action_at__gte=f.from_)
    if f.to:
        rows = rows.filter(action_at__lte=f.to)
    return rows


def by_module[M: AuditRecord](rows: QuerySet[M], f: TimeRange) -> QuerySet[M]:
    return rows.filter(module__in=f.module) if f.module else rows


def by_actor[M: AuditRecord](
    rows: QuerySet[M], screen: Screen, actor_ids: list[UUID]
) -> QuerySet[M]:
    # On Admin Logs a staff member is also the one behind a login as.
    if screen.kind == "admin":
        return rows.filter(Q(actor_id__in=actor_ids) | Q(impersonated_by__in=actor_ids))
    return rows.filter(actor_id__in=actor_ids)


def search[M: AuditRecord](rows: QuerySet[M], q: str) -> QuerySet[M]:
    # A record id finds that record (ids are UUIDs here, where today they are digits).
    try:
        return rows.filter(object_id=UUID(q))
    except ValueError:
        pass
    for word in _OPERATORS.sub(" ", q).split():
        if len(word) >= 3:
            # Word-prefix match, as the old full-text search did.
            prefix = r"\m" + re.escape(word)
            rows = rows.filter(Q(summary__iregex=prefix) | Q(actor_name__iregex=prefix))
        else:
            rows = rows.filter(summary__icontains=word)
    return rows


def apply[M: AuditRecord](rows: QuerySet[M], screen: Screen, f: LogFilters) -> QuerySet[M]:
    rows = by_module(in_range(in_scope(rows, screen, f), f), f)
    exact: dict[str, Any] = {
        "action__in": f.action,
        "source__in": f.source,
        "ques_code__in": f.ques_code,
        "site_id__in": f.site_id,
        "object_type": f.object_type,
        "object_id": f.object_id,
        "period_start__gte": f.period_from,
        "period_start__lte": f.period_to,
        "request_id": f.request_id,
    }
    rows = rows.filter(**{k: v for k, v in exact.items() if v not in (None, "", [])})
    if f.actor_id:
        actor_ids = [a if isinstance(a, UUID) else screen.viewer_id for a in f.actor_id]
        rows = by_actor(rows, screen, actor_ids)
    if f.changed_field:
        rows = rows.filter(changed_fields__contains=[f.changed_field])
    if f.q:
        rows = search(rows, f.q)
    return rows
