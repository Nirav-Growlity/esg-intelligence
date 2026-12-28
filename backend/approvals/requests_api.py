"""Reads for staff change requests and edit-access requests (approvals.md, "Admin change
requests", "Admin access requests", "Pending counts"). Writes are operations in
approvals/operations/changes.py and access.py."""

from datetime import datetime
from typing import Annotated, Any, Final, Literal
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db.models import Case, CharField, F, Q, QuerySet, Value, When
from django.db.models.functions import Now
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.principal import Principal
from approvals.holds import CREATE_FIELDS, FIELDS, waiting_target_ids
from approvals.models import WAITING, AccessRequest, AccessStatus, ChangeRequest
from approvals.operations.access import CONTEXT_SWITCH, FORBIDDEN, active
from approvals.operations.changes import STALE_APPLY, stale
from core.problems import Problem
from core.schema import Schema
from orgs import logo
from tenancy.scope import current, scoped

router = Router(tags=["approvals"], by_alias=True, auth=SessionAuth())

LIMIT: Final = 200
PROBLEMS: Final = {code: Problem for code in (400, 401, 403, 404)}
# Narrows a list to one organization, for its page in the admin panel (ADR 0039).
OrgFilter = Annotated[UUID | None, Query(alias="orgId")]


def _principal(request: HttpRequest) -> Principal:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    return principal


def _super_admin(request: HttpRequest) -> None:
    _principal(request).require_super_admin(FORBIDDEN)


# Change requests.


class ChangeRow(Schema):
    id: UUID
    change_type: str
    target_type: str
    target_id: UUID | None
    org_id: UUID | None
    org_name: str | None
    summary: str
    # A migrated request stuck `applying` for over 10 minutes reads as pending again.
    status: str
    last_error: str
    decision_note: str
    created_at: datetime
    decided_at: datetime | None
    requester_id: UUID
    requester_name: str
    requester_role: str
    decider_name: str | None


class ChangesOut(Schema):
    requests: list[ChangeRow]


class ChangeDetail(ChangeRow):
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    # A held logo and a held removal (ChangeRequests.ts getChangeRequestDetail).
    logo_url: str | None
    removes_logo: bool


def _changes() -> QuerySet[Any, Any]:
    is_stale = stale()
    return ChangeRequest.objects.annotate(
        shown_status=Case(
            When(is_stale, then=Value("pending")),
            default=F("status"),
            output_field=CharField(),
        ),
        shown_error=Case(
            When(is_stale, then=Value(STALE_APPLY)),
            default=F("last_error"),
            output_field=CharField(),
        ),
    ).values(
        "id",
        "change_type",
        "target_type",
        "target_id",
        "org_id",
        "summary",
        "decision_note",
        "created_at",
        "decided_at",
        "requester_id",
        "payload",
        "before",
        "file",
        "shown_status",
        "shown_error",
        org_name=F("org__company_name"),
        requester_name=F("requester__name"),
        requester_role=F("requester__platform_role"),
        decider_name=F("decided_by__name"),
    )


def _row(values: dict[str, Any]) -> dict[str, Any]:
    return {**values, "status": values["shown_status"], "last_error": values["shown_error"]}


def _pick(values: dict[str, Any], fields: tuple[str, ...]) -> dict[str, Any]:
    return {field: values[field] for field in fields if field in values}


def _detail(values: dict[str, Any]) -> dict[str, Any]:
    """Before and after for the review panel (ChangeRequests.ts getChangeRequestDetail)."""
    change_type = values["change_type"]
    payload = values["payload"] or {}
    before = values["before"]
    is_delete = change_type.endswith(".delete")
    after: dict[str, Any] | None = None
    if values["target_type"] and not is_delete:
        after = {k: v for k, v in payload.items() if k not in ("id", "remove_company_image")}
    elif not is_delete:
        after = _pick(payload, CREATE_FIELDS.get(change_type, ()))
    if is_delete and before is not None:
        before = _pick(before, FIELDS.get(values["target_type"], ()))
    file = values["file"]
    return {
        **_row(values),
        "before": before,
        "after": after,
        "logo_url": f"/api/v1/approvals/changes/{values['id']}/logo" if file else None,
        "removes_logo": payload.get("remove_company_image") in (True, "true"),
    }


@router.get("/changes", response={200: ChangesOut, **PROBLEMS}, operation_id="approvals_changes")
def changes(request: HttpRequest, view: str = "pending", org_id: OrgFilter = None) -> Any:
    _super_admin(request)
    if view not in ("pending", "history"):
        raise HttpError(400, "Invalid view")
    waiting = Q(status__in=WAITING)
    with scoped(current().platform()):
        rows = _changes().filter(waiting if view == "pending" else ~waiting)
        if org_id is not None:
            rows = rows.filter(org_id=org_id)
        found = list(rows.order_by("-created_at", "-id")[:LIMIT])
    return ChangesOut(requests=[ChangeRow(**_row(values)) for values in found])


class WaitingOut(Schema):
    target_ids: list[UUID]


# The staff lists that mark records with a waiting change, and the grant each list needs.
WAITING_LIST_GRANT: Final = {
    "organizations": "organizations.view",
    "sites": "organizations.view",
    "users": "users.view",
}


@router.get(
    "/changes/waiting",
    response={200: WaitingOut, **PROBLEMS},
    operation_id="approvals_waiting_changes",
)
def waiting(
    request: HttpRequest,
    target_type: Annotated[Literal["organizations", "sites", "users"], Query(alias="targetType")],
) -> Any:
    _principal(request).require_staff(WAITING_LIST_GRANT[target_type])
    with scoped(current().platform()):
        return WaitingOut(target_ids=waiting_target_ids(target_type))


@router.get(
    "/changes/{change_id}",
    response={200: ChangeDetail, **PROBLEMS},
    operation_id="approvals_change",
)
def change(request: HttpRequest, change_id: UUID) -> Any:
    _super_admin(request)
    with scoped(current().platform()):
        values = _changes().filter(pk=change_id).first()
    if values is None:
        raise HttpError(404, "Change request not found")
    return ChangeDetail(**_detail(values))


@router.get(
    "/changes/{change_id}/logo",
    response={302: None, **PROBLEMS},
    operation_id="approvals_change_logo",
)
def change_logo(request: HttpRequest, change_id: UUID) -> HttpResponse:
    """The held logo, signed for an hour, for the Super Admin deciding the request."""
    _super_admin(request)
    with scoped(current().platform()):
        found = ChangeRequest.objects.filter(pk=change_id).values_list("file", flat=True).first()
    key = found.get("key") if isinstance(found, dict) else None
    url = logo.link(str(key), inline=False) if key else None
    if url is None:
        raise HttpError(404, "Logo not found.")
    return HttpResponseRedirect(url)


# Edit-access requests.


class AccessRow(Schema):
    id: UUID
    org_id: UUID
    org_name: str
    reason: str
    requested_hours: int
    granted_hours: int | None
    expires_at: datetime | None
    decision_note: str
    decided_at: datetime | None
    updated_at: datetime
    created_at: datetime
    # The stored status, or "expired" for an approved grant past its end (database clock).
    state: str
    requester_id: UUID
    requester_name: str
    requester_role: str
    decider_name: str | None


class AccessRequestsOut(Schema):
    requests: list[AccessRow]


ACCESS_VIEWS: Final = ("mine", "pending", "active", "history")


@router.get(
    "/access", response={200: AccessRequestsOut, **PROBLEMS}, operation_id="approvals_access"
)
def access(request: HttpRequest, view: str = "mine", org_id: OrgFilter = None) -> Any:
    principal = _principal(request)
    if principal.staff is None or CONTEXT_SWITCH not in principal.staff.grants:
        raise PermissionDenied(FORBIDDEN)
    if view not in ACCESS_VIEWS:
        raise HttpError(400, "Invalid view")
    if view != "mine" and not principal.staff.is_super_admin:
        raise PermissionDenied(FORBIDDEN)
    with scoped(current().platform()):
        rows = AccessRequest.objects.annotate(
            state=Case(
                When(status=AccessStatus.APPROVED, expires_at__lte=Now(), then=Value("expired")),
                default=F("status"),
                output_field=CharField(),
            )
        )
        if view == "mine":
            rows = rows.filter(requester_id=principal.user.pk)
        elif view == "pending":
            rows = rows.filter(status=AccessStatus.PENDING)
        elif view == "active":
            rows = rows.filter(active())
        else:
            rows = rows.exclude(status=AccessStatus.PENDING).exclude(active())
        if org_id is not None:
            rows = rows.filter(org_id=org_id)
        found = list(
            rows.order_by("-created_at", "-id").values(
                "id",
                "org_id",
                "reason",
                "requested_hours",
                "granted_hours",
                "expires_at",
                "decision_note",
                "decided_at",
                "updated_at",
                "created_at",
                "state",
                "requester_id",
                org_name=F("org__company_name"),
                requester_name=F("requester__name"),
                requester_role=F("requester__platform_role"),
                decider_name=F("decided_by__name"),
            )[:LIMIT]
        )
    return AccessRequestsOut(requests=[AccessRow(**values) for values in found])


class PendingCounts(Schema):
    """The Super Admin's nav badge: change requests waiting (pending or applying) and access
    requests pending (ChangeRequests.ts:279, OrgAccessRequests.ts:195)."""

    changes: int
    access: int


@router.get(
    "/pending_counts",
    response={200: PendingCounts, **PROBLEMS},
    operation_id="approvals_pending_counts",
)
def pending_counts(request: HttpRequest) -> Any:
    _super_admin(request)
    with scoped(current().platform()):
        return counts()


def counts() -> PendingCounts:
    """Platform scope; also the admin inbox's `pendingApprovals`."""
    return PendingCounts(
        changes=ChangeRequest.objects.filter(status__in=WAITING).count(),
        access=AccessRequest.objects.filter(status=AccessStatus.PENDING).count(),
    )
