"""Account reads. Writes are operations (accounts/operations/)."""

import math
from datetime import datetime
from typing import Annotated, Any, Final
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponse
from ninja import Query, Router
from ninja.errors import HttpError
from pydantic import WithJsonSchema

from accounts.http_auth import PublicAuth, SessionAuth
from accounts.models import ClientRole, PlatformRole, User
from accounts.operations.invitation import invited_user
from accounts.operations.login_as import CONTEXT_SWITCH, first_org_admin, live_org
from accounts.operations.roles import EDITABLE_ACCESS, STAFF_EMAIL_MARK
from accounts.operations.users import user_limit
from accounts.principal import Principal
from accounts.staff import STAFF_PERMISSIONS, grants_of
from assistant import access as assistant
from core.locale import COOKIES, SUPPORTED_LOCALES
from core.problems import Problem
from core.schema import Schema
from orgs.models import Organization
from sites.access import SiteGate, site_gate
from sites.models import SiteAssignment, SiteStatus
from tenancy.scope import current, scoped

router = Router(tags=["accounts"], by_alias=True, auth=SessionAuth())


class SessionUser(Schema):
    id: UUID
    name: str
    email: str
    mobile: str
    designation: str
    role: str
    platform_role: str


class SessionOrg(Schema):
    id: UUID
    org_code: str
    company_name: str
    subscription: str
    measurement_year: str
    scope_3_selection: str
    maker_checker_enabled: bool
    expiry_date: datetime
    # Outside agents may act for this org's people (agents.AgentAccess).
    agents_enabled: bool = False
    # People may send bills and spreadsheets to the built-in document reader (ADRs 0037, 0040).
    documents_enabled: bool = False
    # This person may open the assistant (ADR 0038).
    assistant_enabled: bool = False


class SessionStaff(Schema):
    role: str
    grants: list[str]


class Impersonation(Schema):
    by_name: str
    by_email: str


class SessionOut(Schema):
    user: SessionUser
    org: SessionOrg | None
    staff: SessionStaff | None
    impersonation: Impersonation | None
    # Where an org page sends this person first (sites.access.site_gate).
    site_gate: SiteGate


def _agent_switches(org_id: UUID) -> dict[str, bool]:
    from agents.auth import agents_enabled
    from agents.builtin import DOCUMENTS_CLIENT
    from documents import model

    return {
        "agents_enabled": agents_enabled(org_id),
        "documents_enabled": model.available() and agents_enabled(org_id, DOCUMENTS_CLIENT),
    }


@router.get("/session", response=SessionOut, operation_id="accounts_session")
def session(request: HttpRequest) -> SessionOut:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    org = Organization.objects.filter(pk=user.org_id).first() if user.org_id else None
    impersonation = None
    if principal.impersonator_id is not None:
        # The banner names the staff member, whose row only staff scope can read.
        with scoped(current().platform()):
            staff_user = User.objects.get(pk=principal.impersonator_id)
        impersonation = Impersonation(by_name=staff_user.name, by_email=staff_user.email)
    return SessionOut(
        user=SessionUser.model_validate(user, from_attributes=True),
        org=SessionOrg.model_validate(
            {
                **SessionOrg.model_validate(org, from_attributes=True).model_dump(),
                **_agent_switches(org.pk),
                "assistant_enabled": assistant.may_use(principal, org),
            }
        )
        if org
        else None,
        staff=SessionStaff(role=principal.staff.role, grants=sorted(principal.staff.grants))
        if principal.staff
        else None,
        impersonation=impersonation,
        site_gate=site_gate(principal),
    )


class InvitationIn(Schema):
    token: str


class InvitationOut(Schema):
    valid: bool


# POST so the token stays out of URLs and access logs.
@router.post(
    "/check_invitation",
    response=InvitationOut,
    auth=PublicAuth(),
    operation_id="accounts_check_invitation",
)
def check_invitation(request: HttpRequest, payload: InvitationIn) -> InvitationOut:
    with scoped(current().for_auth()):
        return InvitationOut(valid=invited_user(payload.token) is not None)


class LocaleIn(Schema):
    # Any JSON value: only a string naming a locale is accepted, anything else is today's 400.
    locale: Annotated[Any, WithJsonSchema({"type": "string"})] = None


class LocaleOut(Schema):
    locale: str


LOCALE_MAX_AGE: Final = 60 * 60 * 24 * 365


# Today's POST /api/user/locale (translations.md, "Set locale"): any visitor, nothing saved.
@router.post(
    "/locale",
    response={200: LocaleOut, 400: Problem, 403: Problem},
    auth=PublicAuth(),
    operation_id="accounts_set_locale",
)
def set_locale(request: HttpRequest, response: HttpResponse, payload: LocaleIn) -> LocaleOut:
    raw = payload.locale
    locale = raw.strip().lower() if isinstance(raw, str) else None
    if locale not in SUPPORTED_LOCALES:
        raise HttpError(400, "Invalid locale provided.")
    for name in COOKIES:
        # Not httpOnly: the frontend reads it to pick its messages.
        response.set_cookie(
            name, locale, max_age=LOCALE_MAX_AGE, path="/", samesite="Lax", httponly=False
        )
    return LocaleOut(locale=locale)


class LoginAsTarget(Schema):
    id: UUID
    name: str
    email: str


class LoginAsTargetOut(Schema):
    target: LoginAsTarget | None


@router.get("/login_as_target", response=LoginAsTargetOut, operation_id="accounts_login_as_target")
def login_as_target(
    request: HttpRequest, org_id: Annotated[UUID, Query(alias="orgId")]
) -> LoginAsTargetOut:
    """Who "login as" would act as in this organization (accounts.md, step 1)."""
    principal: Principal = request.auth  # type: ignore[attr-defined]
    principal.require_staff(CONTEXT_SWITCH)
    with scoped(current().platform()):
        target = first_org_admin(live_org(org_id))
    return LoginAsTargetOut(
        target=LoginAsTarget.model_validate(target, from_attributes=True) if target else None
    )


class Page(Schema):
    page: int
    page_size: int
    total: int
    total_pages: int


class UserRow(Schema):
    id: UUID
    name: str
    email: str
    mobile: str
    designation: str
    role: str
    is_active: bool
    status: str
    org_id: UUID | None
    org_code: str
    company_name: str
    created_at: datetime


class UsersOut(Page):
    items: list[UserRow]


def _paged(queryset: QuerySet[User], page: int, page_size: str) -> tuple[list[User], int, int, int]:
    """page_size is a number or "all" (default 25), as the user lists take it today."""
    total = queryset.count()
    if page_size == "all":
        return list(queryset), 1, max(total, 1), 1
    size = max(int(page_size) if page_size.isdigit() else 25, 1)
    page = max(page, 1)
    rows = list(queryset[(page - 1) * size : page * size])
    return rows, page, size, max(math.ceil(total / size), 1)


def _user_rows(users: list[User]) -> list[UserRow]:
    return [
        UserRow(
            id=user.pk,
            name=user.name,
            email=user.email,
            mobile=user.mobile,
            designation=user.designation,
            role=user.role,
            is_active=user.is_active,
            status=user.status,
            org_id=user.org_id,
            org_code=user.org.org_code if user.org else "",
            company_name=user.org.company_name if user.org else "",
            created_at=user.created_at,
        )
        for user in users
    ]


@router.get("/users", response=UsersOut, operation_id="accounts_users")
def users(
    request: HttpRequest,
    org_id: Annotated[UUID | None, Query(alias="orgId")] = None,
    search: str = "",
    page: int = 1,
    page_size: Annotated[str, Query(alias="pageSize")] = "25",
) -> UsersOut:
    """Client users of every org for staff (permissions.md, /admin/user); staff-only accounts
    are listed under role management instead."""
    principal: Principal = request.auth  # type: ignore[attr-defined]
    principal.require_staff("users.view")
    with scoped(current().platform()):
        queryset = (
            User.objects.filter(is_deleted=False, org__isnull=False)
            .select_related("org")
            .order_by("-created_at")
        )
        if org_id is not None:
            queryset = queryset.filter(org_id=org_id)
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(email__icontains=search)
                | Q(org__company_name__icontains=search)
                | Q(org__org_code__icontains=search)
            )
        rows, page, size, pages = _paged(queryset, page, page_size)
        total = queryset.count()
    return UsersOut(
        items=_user_rows(rows), page=page, page_size=size, total=total, total_pages=pages
    )


ORG_USER_LIST_ROLES = (ClientRole.ORG_ADMIN, ClientRole.OWNER)


class AssignedSite(Schema):
    id: UUID
    name: str


class OrgUserRow(UserRow):
    # The user's live and locked sites, named here because an owner's own site list doesn't
    # hold every site. An org admin reaches every site and has none listed.
    sites: list[AssignedSite]


class OrgUsersOut(Page):
    items: list[OrgUserRow]
    # The org's user limit (None: no limit), for the "n / limit" badge and the create button.
    user_limit: int | None
    users_count: int


@router.get("/org_users", response=OrgUsersOut, operation_id="accounts_org_users")
def org_users(
    request: HttpRequest,
    search: str = "",
    page: int = 1,
    page_size: Annotated[str, Query(alias="pageSize")] = "25",
) -> OrgUsersOut:
    """The caller's own org (permissions.md, "Org users"), inactive users included."""
    principal: Principal = request.auth  # type: ignore[attr-defined]
    user = principal.user
    if user.org_id is None or user.role not in ORG_USER_LIST_ROLES:
        raise PermissionDenied("You do not have access to this action.")
    everyone = User.objects.filter(org_id=user.org_id, is_deleted=False)
    queryset = everyone.select_related("org").order_by("-created_at")
    if search:
        queryset = queryset.filter(Q(name__icontains=search) | Q(email__icontains=search))
    rows, page, size, pages = _paged(queryset, page, page_size)
    sites: dict[UUID, list[AssignedSite]] = {}
    for user_id, site_id, site_name in (
        SiteAssignment.objects.filter(
            user_id__in=[row.pk for row in rows],
            site__status__in=(SiteStatus.LIVE, SiteStatus.LOCKED),
        )
        .order_by("site__name")
        .values_list("user_id", "site_id", "site__name")
    ):
        sites.setdefault(user_id, []).append(AssignedSite(id=site_id, name=site_name))
    org = Organization.objects.get(pk=user.org_id)
    return OrgUsersOut(
        items=[
            OrgUserRow(**row.model_dump(), sites=sites.get(row.id, [])) for row in _user_rows(rows)
        ],
        page=page,
        page_size=size,
        total=queryset.count(),
        total_pages=pages,
        user_limit=user_limit(org) or None,
        users_count=everyone.count(),
    )


class PlatformUserRow(Schema):
    id: UUID
    name: str
    email: str
    org_id: UUID | None
    role: str
    permissions: list[str]
    is_active: bool
    status: str


@router.get(
    "/platform_users", response=list[PlatformUserRow], operation_id="accounts_platform_users"
)
def platform_users(request: HttpRequest) -> list[PlatformUserRow]:
    """Role management's table (permissions.md). Only Super Admin sees Super Admin rows."""
    principal: Principal = request.auth  # type: ignore[attr-defined]
    staff = principal.require_staff("role_management.view")
    roles = PlatformRole.values if staff.is_super_admin else EDITABLE_ACCESS
    with scoped(current().platform()):
        people = list(
            User.objects.filter(is_deleted=False, platform_role__in=roles).order_by("name", "id")
        )
    return [
        PlatformUserRow(
            id=user.pk,
            name=user.name,
            email=user.email,
            org_id=user.org_id,
            role=user.platform_role,
            permissions=[key for key in STAFF_PERMISSIONS if key in grants_of(user)],
            is_active=user.is_active,
            status=user.status,
        )
        for user in people
    ]


class StaffCandidate(Schema):
    id: UUID
    name: str
    email: str


STAFF_SEARCH_LIMIT = 20


@router.get("/staff_search", response=list[StaffCandidate], operation_id="accounts_staff_search")
def staff_search(request: HttpRequest, q: str = "") -> list[StaffCandidate]:
    """Growlity employees with an account but no platform role, to add as Admin User."""
    principal: Principal = request.auth  # type: ignore[attr-defined]
    principal.require_staff("role_management.manage")
    with scoped(current().platform()):
        people = User.objects.filter(
            is_active=True,
            is_deleted=False,
            platform_role="",
            email__icontains=STAFF_EMAIL_MARK,
        )
        if q:
            people = people.filter(Q(name__icontains=q) | Q(email__icontains=q))
        found = list(people.order_by("name", "id")[:STAFF_SEARCH_LIMIT])
    return [StaffCandidate(id=user.pk, name=user.name, email=user.email) for user in found]
