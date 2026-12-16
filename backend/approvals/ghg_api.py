"""The org admin's GHG approval reads, mounted at /api/v1/approvals: the queue
(approvals/ghg-emissions/route.ts:207-333) and the pending-review summary
(PendingReviewSummary.ts:37-61). Decisions are the `approvals.decide_ghg` operation.

Both read live rows of live sites the caller reaches, Q and C rows alike (ADR 0019). The
queue's history fields are built on the screen from `info` and the form definition, as the
entry grid does.
"""

import math
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Final
from uuid import UUID

from django.db.models import Count
from django.http import HttpRequest
from django.utils import timezone
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import ClientRole, User
from accounts.principal import Principal
from approvals.maker_checker import object_type
from core.problems import Problem
from core.schema import Schema
from ghg import entry_rules as rules
from ghg.calc import jsnum
from ghg.models import ApprovalStatus, Entry
from orgs.models import Organization
from sites.access import reachable_sites

router = Router(tags=["approvals"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {400: Problem, 401: Problem, 403: Problem, 404: Problem}
STATUSES: Final = ("all", "review", "approved", "rejected")
FIRST_YEAR: Final = 2015


def _org_admin(request: HttpRequest) -> tuple[User, Organization]:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    org = Organization.objects.filter(pk=user.org_id).first() if user.org_id else None
    if org is None or user.role != ClientRole.ORG_ADMIN:
        raise HttpError(403, "Unauthorized")
    return user, org


# The queue


class QueueItem(Schema):
    # Today's table name for the row's family (ADR 0019); the decision accepts it back.
    source_table: str
    id: UUID
    site_id: UUID
    site_name: str
    month: int
    year: int
    scope: str
    question_code: str
    emission: Decimal | None
    # The stored payload as the entry grid gets it.
    info: dict[str, Any]
    methodology: str | None
    has_file: bool
    created_at: datetime
    updated_by: UUID | None
    approval_status: str
    approval_comment: str | None
    approved_by: UUID | None
    approved_at: datetime | None
    can_approve: bool
    can_reject: bool


class StatusCounts(Schema):
    review: int
    approved: int
    rejected: int


class GhgQueueOut(Schema):
    items: list[QueueItem]
    counts: StatusCounts


def _year(raw: str | None) -> int:
    """Number(year) in 2015..this year, else this year (route.ts:217-220)."""
    this_year = timezone.localdate().year
    value = jsnum.number(raw) if raw is not None else 0.0
    if math.isfinite(value) and value == int(value) and FIRST_YEAR <= value <= this_year:
        return int(value)
    return this_year


def _month(raw: str | None) -> int | None:
    if raw is None:
        return None
    value = jsnum.number(raw)
    if not math.isfinite(value) or value != int(value) or not 1 <= value <= 12:
        raise HttpError(400, "Invalid month selected.")
    return int(value)


@router.get("/ghg", response={200: GhgQueueOut, **ERRORS}, operation_id="approvals_ghg_queue")
def ghg_queue(
    request: HttpRequest,
    year: str | None = None,
    month: str | None = None,
    status: str = "all",
    site_id: Annotated[str | None, Query(alias="siteId")] = None,
) -> GhgQueueOut:
    """One year's GHG rows for review, newest month first. Counts ignore the status filter."""
    user, org = _org_admin(request)
    if not org.maker_checker_enabled:
        raise HttpError(403, "Maker-Checker is not enabled for this organization.")
    y = _year(year)
    m = _month(month)
    if status not in STATUSES:
        raise HttpError(400, "Invalid approval status selected.")
    sites = reachable_sites(user)
    if site_id:
        site_pk = rules.as_uuid(site_id)
        if site_pk is None:
            raise HttpError(400, "Invalid site selected.")
        sites = sites.filter(pk=site_pk)
        if not sites.exists():
            raise HttpError(404, "Site not found.")
    rows = Entry.objects.live().filter(org_id=org.pk, site__in=sites, year=y)
    if m is not None:
        rows = rows.filter(month=m)
    counted = dict(
        rows.values("approval_status").annotate(n=Count("pk")).values_list("approval_status", "n")
    )
    shown = rows.filter(
        approval_status__in=STATUSES[1:] if status == "all" else (status,)
    ).select_related("site")
    items = sorted(
        shown.order_by("-created_at", "-pk"),
        key=lambda e: (-e.month, e.site.name.casefold(), e.scope, e.question_code),
    )
    return GhgQueueOut(
        items=[_item(e) for e in items],
        counts=StatusCounts(
            review=counted.get(ApprovalStatus.REVIEW, 0),
            approved=counted.get(ApprovalStatus.APPROVED, 0),
            rejected=counted.get(ApprovalStatus.REJECTED, 0),
        ),
    )


def _item(e: Entry) -> QueueItem:
    info = e.info if isinstance(e.info, dict) else {}
    decidable = e.approval_status in (ApprovalStatus.REVIEW, ApprovalStatus.REJECTED)
    methodology = info.get("methodology")
    return QueueItem(
        source_table=object_type(e.question_code),
        id=e.pk,
        site_id=e.site_id,
        site_name=e.site.name,
        month=e.month,
        year=e.year,
        scope=e.scope,
        question_code=e.question_code,
        emission=e.emission,
        info=rules.wire(info),
        methodology=methodology if isinstance(methodology, str) else None,
        has_file=bool(e.file_key),
        created_at=e.created_at,
        updated_by=e.updated_by,
        approval_status=e.approval_status,
        approval_comment=e.approval_comment,
        approved_by=e.approved_by,
        approved_at=e.approved_at,
        can_approve=decidable,
        can_reject=decidable,
    )


# The pending-review summary


class PendingReviewRow(Schema):
    site_id: UUID
    site_name: str
    year: int
    month: int
    total: int


class PendingReviewOut(Schema):
    # False while maker-checker is off: nothing waits for review.
    enabled: bool
    rows: list[PendingReviewRow]
    # Every GHG row in review the caller reaches, whatever the month: the Sites page badge.
    total: int


@router.get(
    "/ghg/pending-review",
    response={200: PendingReviewOut, **ERRORS},
    operation_id="approvals_ghg_pending_review",
)
def ghg_pending_review(request: HttpRequest) -> PendingReviewOut:
    """Rows in review per site and month, newest month first, then by site name."""
    user, org = _org_admin(request)
    if not org.maker_checker_enabled:
        return PendingReviewOut(enabled=False, rows=[], total=0)
    grouped = (
        Entry.objects.live()
        .filter(
            org_id=org.pk, site__in=reachable_sites(user), approval_status=ApprovalStatus.REVIEW
        )
        .values("site_id", "site__name", "year", "month")
        .annotate(n=Count("pk"))
    )
    rows = sorted(
        (
            PendingReviewRow(
                site_id=g["site_id"],
                site_name=g["site__name"],
                year=g["year"],
                month=g["month"],
                total=g["n"],
            )
            for g in grouped
        ),
        key=lambda r: (-r.year, -r.month, r.site_name.casefold()),
    )
    return PendingReviewOut(enabled=True, rows=rows, total=sum(r.total for r in rows))
