"""Site reads (sites.md, "Screens"). Writes are operations (sites/operations.py)."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils import timezone
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import ClientRole, User
from accounts.principal import Principal
from agents.auth import agent_or_session
from core.problems import Problem
from core.schema import Schema
from ghg.site_summary import SCOPE_TOTALS, entry_page, site_summaries
from orgs.models import Organization
from orgs.operations import may_edit_own_org
from sites.access import SiteGate, reachable_sites, reaches_all_sites, site_gate
from sites.limits import live_count, over_limit, site_limit
from sites.models import Site, SiteStatus
from tenancy.scope import current, scoped

router = Router(tags=["sites"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {401: Problem, 403: Problem, 404: Problem, 422: Problem}


def _principal(request: HttpRequest) -> Principal:
    return request.auth  # type: ignore[attr-defined,no-any-return]


class SiteRow(Schema):
    id: UUID
    site_code: str
    name: str
    address: str
    landmark: str
    country: str
    state: str
    city: str
    zip_code: str
    type: str
    about: str
    status: str
    created_at: datetime


class ScopeProgress(Schema):
    answered: int
    total: int


class SiteListRow(SiteRow):
    # Per scope key ("1", "2", "3", "3-ghg") for the month asked: questions with an approved row
    # (skips count) against the scope's questions, and the approved emission sum (GetSites.tsx).
    completion: dict[str, ScopeProgress]
    emission: dict[str, Decimal]


class EntryPageOut(Schema):
    """Where someone other than the org admin with exactly one site lands instead of the list
    (sites/page.tsx). `question_code` None: no GHG scope is enabled (/feature-unavailable)."""

    site_id: UUID
    question_code: str | None
    methodology: str | None


class SitesOut(Schema):
    items: list[SiteListRow]
    month: int
    year: int
    entry_page: EntryPageOut | None
    # Live sites only: locked and deleted ones don't count against the limit.
    live_count: int
    site_limit: int | None
    # Create, edit and delete (the org admin, or anyone while the org has none).
    can_edit: bool


def _rows(sites: QuerySet[Site]) -> list[SiteRow]:
    return [SiteRow.model_validate(s, from_attributes=True) for s in sites.order_by("created_at")]


@router.get(
    "/list",
    response={200: SitesOut, **ERRORS},
    operation_id="sites_list",
    auth=agent_or_session(),
)
def site_list(
    request: HttpRequest,
    include_locked: bool = False,
    month: Annotated[int | None, Query(ge=1, le=12)] = None,
    year: Annotated[int | None, Query(ge=1, le=32767)] = None,
) -> SitesOut:
    """The caller's own sites: every site of the org for the org admin (locked ones too when
    asked, as in settings), the assigned live sites for everyone else (sites.md, "/sites"),
    with each site's GHG progress for the month (this month when not given)."""
    user = _principal(request).user
    if user.org_id is None:
        raise HttpError(404, "Organization not found.")
    org = Organization.objects.get(pk=user.org_id)
    if reaches_all_sites(user):
        states = [SiteStatus.LIVE, SiteStatus.LOCKED] if include_locked else [SiteStatus.LIVE]
        sites = Site.objects.filter(org_id=org.pk, status__in=states)
    else:
        sites = reachable_sites(user)
    today = timezone.localdate()
    month, year = month or today.month, year or today.year
    rows = _rows(sites)
    summaries = site_summaries(org, [r.id for r in rows], month, year)
    page = None
    if len(rows) == 1 and user.role != ClientRole.ORG_ADMIN:
        target = entry_page(org)
        page = EntryPageOut(
            site_id=rows[0].id,
            question_code=target.question_code if target else None,
            methodology=target.methodology if target else None,
        )
    return SitesOut(
        items=[
            SiteListRow(
                **r.model_dump(),
                completion={
                    key: ScopeProgress(answered=summaries[r.id].answered[key], total=total)
                    for key, total in SCOPE_TOTALS.items()
                },
                emission=summaries[r.id].emission,
            )
            for r in rows
        ],
        month=month,
        year=year,
        entry_page=page,
        live_count=live_count(org.pk),
        site_limit=site_limit(org),
        can_edit=may_edit_own_org(user),
    )


class OrgSitesOut(Schema):
    org_id: UUID
    org_code: str
    company_name: str
    items: list[SiteRow]
    live_count: int
    site_limit: int | None


@router.get("/org/{org_id}", response={200: OrgSitesOut, **ERRORS}, operation_id="sites_of_org")
def sites_of_org(request: HttpRequest, org_id: UUID) -> OrgSitesOut:
    """Staff: an org's live and locked sites (organizations.md, "Organization sites")."""
    _principal(request).require_staff("organizations.view")
    with scoped(current().platform()):
        org = Organization.objects.filter(pk=org_id, is_deleted=False).first()
        if org is None:
            raise HttpError(404, "Organization not found.")
        sites = Site.objects.filter(org_id=org.pk, status__in=[SiteStatus.LIVE, SiteStatus.LOCKED])
        return OrgSitesOut(
            org_id=org.pk,
            org_code=org.org_code,
            company_name=org.company_name,
            items=_rows(sites),
            live_count=live_count(org.pk),
            site_limit=site_limit(org),
        )


class FacilityAreaOut(Schema):
    facility_area_sqm: Decimal | None


@router.get(
    "/{site_id}/facility_area",
    response={200: FacilityAreaOut, **ERRORS},
    operation_id="sites_facility_area",
)
def facility_area(request: HttpRequest, site_id: UUID) -> FacilityAreaOut:
    """Any user who reaches the live site (sites.md, "Read facility area")."""
    site = reachable_sites(_principal(request).user).filter(pk=site_id).first()
    if site is None:
        raise HttpError(404, "Site not found")
    return FacilityAreaOut(facility_area_sqm=site.facility_area_sqm)


class Contact(Schema):
    name: str
    email: str


class AccessOut(Schema):
    gate: SiteGate
    # The org is over its site limit (the "Portal Locked" text), not only the user's sites.
    lock_pending: bool
    # The first active org admin, for the dead-end pages; None when the org has none.
    org_admin: Contact | None


@router.get("/access", response={200: AccessOut, **ERRORS}, operation_id="sites_access")
def access(request: HttpRequest) -> AccessOut:
    """What /no-assign, /site-locked and /lock-sites show (sites.md, accounts.md)."""
    principal = _principal(request)
    user = principal.user
    org = Organization.objects.filter(pk=user.org_id).first() if user.org_id else None
    admin = (
        User.objects.filter(
            org_id=org.pk, role=ClientRole.ORG_ADMIN, is_deleted=False, is_active=True
        )
        .order_by("created_at")
        .first()
        if org
        else None
    )
    return AccessOut(
        gate=site_gate(principal),
        lock_pending=org is not None and over_limit(org),
        org_admin=Contact(name=admin.name, email=admin.email) if admin else None,
    )
