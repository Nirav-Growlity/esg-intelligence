"""Archived years in the audit screens (audit.md, "Archive cutoff and paging";
`queryAuditLogs.ts:316-350`).

The viewed org is the org screen's own, or on a platform screen the picked org or the
platform-only pick; with neither, no archive is read. The cutoff is the end of the viewed org's
newest archived year: live rows before it are skipped everywhere, so rows a stopped run left
behind never show twice. Archived rows are read only for a range that starts before the cutoff
and spans at most 366 days, and only from years that overlap it.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Final, Literal
from uuid import UUID

from django.db.models import Exists, OuterRef, Q, QuerySet
from django.utils import timezone

from audit import years
from audit.filters import TimeRange
from audit.models import ArchivedAuditLog, AuditArchive, AuditRecord
from audit.visibility import Screen
from core.schema import Schema

MAX_RANGE: Final = timedelta(days=366)
Notice = Literal["org", "range"]


class ArchiveYear(Schema):
    id: UUID
    label: str
    start_year: int


class ArchiveState(Schema):
    years: list[ArchiveYear]
    # Labels of the years whose rows this page reads.
    showing: list[str]
    notice: Notice | None


@dataclass
class Plan:
    archives: list[AuditArchive] = field(default_factory=list)
    reading: list[AuditArchive] = field(default_factory=list)
    notice: Notice | None = None

    @property
    def cutoff(self) -> datetime | None:
        return self.archives[0].window_end if self.archives else None

    def state(self) -> ArchiveState:
        return ArchiveState(
            years=[
                ArchiveYear(id=a.pk, label=a.label, start_year=a.fy_start) for a in self.archives
            ],
            showing=[a.label for a in self.reading],
            notice=self.notice,
        )


def _viewed(screen: Screen, f: TimeRange) -> tuple[bool, UUID | None]:
    if not screen.platform:
        return True, screen.org_id
    # The person panel's filters pick no org, so on a platform screen it reads no archive.
    org_id: UUID | None = getattr(f, "org_id", None)
    if org_id:
        return True, org_id
    if getattr(f, "platform_only", False):
        return True, None
    return False, None


def plan(screen: Screen, f: TimeRange) -> Plan:
    picked, org = _viewed(screen, f)
    if not picked:
        hot = years.start_of(years.hot_start(timezone.now()))
        older = f.from_ is not None and f.from_ < hot
        return Plan(notice="org" if older and AuditArchive.objects.exists() else None)
    archives = list(AuditArchive.objects.filter(org_id=org).order_by("-fy_start"))
    out = Plan(archives=archives)
    cutoff = out.cutoff
    if cutoff is None or f.from_ is None or f.from_ >= cutoff:
        return out
    to = f.to or timezone.now()
    if to - f.from_ > MAX_RANGE:
        out.notice = "range"
        return out
    out.reading = [a for a in archives if a.window_end > f.from_ and a.window_start <= to]
    return out


def after_cutoff[M: AuditRecord](rows: QuerySet[M]) -> QuerySet[M]:
    """Live rows past their own org's newest archived year. Measured per row's org, so a list
    with no org picked hides the same leftovers as the org's own list and the detail view."""
    held = AuditArchive.objects.filter(window_end__gt=OuterRef("action_at"))
    return rows.exclude(Exists(held.filter(org_id=OuterRef("org_id")))).exclude(
        Q(org_id__isnull=True) & Exists(held.filter(org_id__isnull=True))
    )


def reading(rows: QuerySet[ArchivedAuditLog], plan: Plan) -> QuerySet[ArchivedAuditLog]:
    """`rows` are archived rows already narrowed by the screen's rules and filters."""
    return rows.filter(archive__in=plan.reading) if plan.reading else rows.none()
