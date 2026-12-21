"""The staff landing, mounted at /api/v1/dashboard/staff (navigation.md; A7).

Today's cards, the newest organizations, sites and users, and the login history, for staff with
`dashboard.view`, read across every org in platform scope. The GHG card counts the rows every
org total counts (A9, A10), pooled over the orgs.
"""

import math
import re
from contextlib import suppress
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any, Final
from uuid import UUID

from django.db.models import Q, QuerySet
from django.http import HttpRequest
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import User
from accounts.principal import Principal
from audit.models import LoginLog
from core.problems import Problem
from core.schema import Schema
from dashboard.schemas import Amount
from ghg.totals import engine
from ghg.totals.rows import counted_everywhere, detail_rows_of
from orgs.models import Organization
from sites.models import Site, SiteStatus
from tenancy.scope import current, scoped

router = Router(tags=["dashboard"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {400: Problem, 401: Problem, 403: Problem, 422: Problem}
GRANT: Final = "dashboard.view"
RECENT_ORGS: Final = 5
RECENT: Final = 10
# login-activity/route.ts:8: a real calendar date written YYYY-MM-DD.
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class RecentOrganization(Schema):
    id: UUID
    created_at: datetime
    company_name: str
    about: str
    measurement_year: str
    expiry_date: datetime


class RecentSite(Schema):
    id: UUID
    created_at: datetime
    name: str
    # From the site's org; empty when that org is deleted (GetRecentCreatedDetail.tsx:106-123).
    company_name: str | None
    measurement_year: str | None
    expiry_date: datetime | None


class RecentUser(Schema):
    id: UUID
    created_at: datetime
    company_name: str | None
    name: str
    email: str
    is_active: bool


class StaffDashboard(Schema):
    organizations: int
    sites: int
    users: int
    ghg_defra: Amount
    ghg_protocol: Amount
    recent_organizations: list[RecentOrganization]
    recent_sites: list[RecentSite]
    recent_users: list[RecentUser]


class LoginRow(Schema):
    id: UUID
    created_at: datetime
    user_name: str
    email: str
    user_deleted: bool
    ip_address: str
    browser: str


class LoginActivity(Schema):
    items: list[LoginRow]


class LoginPage(LoginActivity):
    page: int
    page_size: int
    total: int
    total_pages: int


def _allow(request: HttpRequest) -> None:
    principal: Principal = request.auth  # type: ignore[attr-defined]
    principal.require_staff(GRANT)


def _live_org(org: Organization | None) -> Organization | None:
    return org if org is not None and not org.is_deleted else None


@router.get("", response={200: StaffDashboard, **ERRORS}, operation_id="dashboard_staff")
def landing(request: HttpRequest) -> StaffDashboard:
    _allow(request)
    with scoped(current().platform()):
        live_sites = Site.objects.filter(status=SiteStatus.LIVE)
        users = User.objects.filter(is_deleted=False)
        totals = engine.totals(detail_rows_of(counted_everywhere()))
        orgs = Organization.objects.filter(is_deleted=False).order_by("-created_at", "-id")
        sites = live_sites.select_related("org").order_by("-created_at", "-id")[:RECENT]
        # GetRecentCreatedDetail.tsx:138-150: staff accounts without an org stay out of the list.
        clients = users.exclude(Q(platform_role__gt="") & Q(org__isnull=True))
        recent_users = clients.select_related("org").order_by("-created_at", "-id")[:RECENT]
        return StaffDashboard(
            organizations=orgs.count(),
            sites=live_sites.count(),
            users=users.count(),
            ghg_defra=totals.total_defra,
            ghg_protocol=totals.total_protocol,
            recent_organizations=[
                RecentOrganization(
                    id=org.pk,
                    created_at=org.created_at,
                    company_name=org.company_name,
                    about=org.about,
                    measurement_year=org.measurement_year,
                    expiry_date=org.expiry_date,
                )
                for org in orgs[:RECENT_ORGS]
            ],
            recent_sites=[_site(site) for site in sites],
            recent_users=[
                RecentUser(
                    id=user.pk,
                    created_at=user.created_at,
                    company_name=org.company_name if (org := _live_org(user.org)) else None,
                    name=user.name,
                    email=user.email,
                    is_active=user.is_active,
                )
                for user in recent_users
            ],
        )


def _site(site: Site) -> RecentSite:
    org = _live_org(site.org)
    return RecentSite(
        id=site.pk,
        created_at=site.created_at,
        name=site.name,
        company_name=org.company_name if org else None,
        measurement_year=org.measurement_year if org else None,
        expiry_date=org.expiry_date if org else None,
    )


def _logins(start: date | None, end: date | None) -> QuerySet[LoginLog]:
    """UTC days, the last one whole (login-activity/route.ts:12)."""
    rows = LoginLog.objects.select_related("user")
    if start is not None:
        rows = rows.filter(created_at__gte=datetime.combine(start, time.min, UTC))
    if end is not None:
        rows = rows.filter(created_at__lt=datetime.combine(end + timedelta(days=1), time.min, UTC))
    return rows.order_by("-created_at", "-id")


def _login_rows(rows: QuerySet[LoginLog] | list[LoginLog]) -> list[LoginRow]:
    return [
        LoginRow(
            id=row.pk,
            created_at=row.created_at,
            user_name=row.user.name,
            email=row.user.email,
            user_deleted=row.user.is_deleted,
            ip_address=row.ip_address,
            browser=row.browser,
        )
        for row in rows
    ]


@router.get("/logins", response={200: LoginPage, **ERRORS}, operation_id="dashboard_staff_logins")
def logins(
    request: HttpRequest,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 10,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
) -> LoginPage:
    _allow(request)
    if from_ is not None and to is not None and from_ > to:
        # page.tsx:83-87: a reversed range drops both bounds.
        from_ = to = None
    with scoped(current().platform()):
        rows = _logins(from_, to)
        total = rows.count()
        pages = max(math.ceil(total / page_size), 1)
        page = min(page, pages)
        shown = list(rows[(page - 1) * page_size : page * page_size])
        return LoginPage(
            items=_login_rows(shown),
            page=page,
            page_size=page_size,
            total=total,
            total_pages=pages,
        )


def _day(value: str | None, detail: str) -> date | None:
    if value is None:
        return None
    if _DAY.match(value):
        with suppress(ValueError):
            return date.fromisoformat(value)
    raise HttpError(400, detail)


@router.get(
    "/logins/all",
    response={200: LoginActivity, **ERRORS},
    operation_id="dashboard_staff_logins_all",
)
def all_logins(
    request: HttpRequest,
    from_: Annotated[str | None, Query(alias="from")] = None,
    to: str | None = None,
) -> LoginActivity:
    """Every row in the range, for the Excel export (login-activity/route.ts:43-85)."""
    _allow(request)
    start = _day(from_, "Invalid from date")
    end = _day(to, "Invalid to date")
    if start is not None and end is not None and start > end:
        raise HttpError(400, "From date must be before or equal to To date")
    with scoped(current().platform()):
        return LoginActivity(items=_login_rows(_logins(start, end)))
