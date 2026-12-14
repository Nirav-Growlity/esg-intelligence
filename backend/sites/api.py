"""Site reads (sites.md, "Screens"). Writes are operations (sites/operations.py)."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import QuerySet
from django.http import HttpRequest
from ninja import Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import ClientRole, User
from accounts.principal import Principal
from core.problems import Problem
from core.schema import Schema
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


class SitesOut(Schema):
    items: list[SiteRow]
    # Live sites only: locked and deleted ones don't count against the limit.
    live_count: int
    site_limit: int | None
    # Create, edit and delete (the org admin, or anyone while the org has none).
    can_edit: bool


def _rows(sites: QuerySet[Site]) -> list[SiteRow]:
    return [SiteRow.model_validate(s, from_attributes=True) for s in sites.order_by("created_at")]


@router.get("/list", response={200: SitesOut, **ERRORS}, operation_id="sites_list")
def site_list(request: HttpRequest, include_locked: bool = False) -> SitesOut:
    """The caller's own sites: every site of the org for the org admin (locked ones too when
    asked, as in settings), the assigned live sites for everyone else (sites.md, "/sites")."""
    user = _principal(request).user
    if user.org_id is None:
        raise HttpError(404, "Organization not found.")
    org = Organization.objects.get(pk=user.org_id)
    if reaches_all_sites(user):
        states = [SiteStatus.LIVE, SiteStatus.LOCKED] if include_locked else [SiteStatus.LIVE]
        sites = Site.objects.filter(org_id=org.pk, status__in=states)
    else:
        sites = reachable_sites(user)
    return SitesOut(
        items=_rows(sites),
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
