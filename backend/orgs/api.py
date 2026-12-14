"""Organization reads. Writes are operations (orgs/operations.py).

Staff reads run in platform scope, entered only after the permission check.
"""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db.models import Count, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce
from django.http import HttpRequest
from ninja import Query, Router
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import ClientRole, User
from accounts.principal import Principal
from core.problems import Problem
from core.schema import Schema
from geo import catalog as geo
from orgs import features
from orgs.models import Organization
from orgs.operations import may_edit_own_org
from sites.models import Site, SiteStatus
from tenancy.scope import current, scoped

router = Router(tags=["orgs"], by_alias=True, auth=SessionAuth())

ERRORS: dict[int, Any] = {401: Problem, 403: Problem, 404: Problem, 422: Problem}
PAGE_SIZE = 25
SEARCHED = (
    "org_code",
    "company_name",
    "address",
    "city",
    "state",
    "country",
    "about",
    "measurement_year",
    "subscription",
)
PlanFilter = Literal["", "basic", "pro", "premium", "enterprise", "custom"]


def _principal(request: HttpRequest) -> Principal:
    return request.auth  # type: ignore[attr-defined,no-any-return]


def _not_found() -> HttpError:
    return HttpError(404, "Organization not found.")


class ListFilters(Schema):
    plan: PlanFilter = ""
    country: str = ""
    search: str = ""
    page: int = 1
    # A number of rows, or "all".
    page_size: Literal["25", "all"] = "25"


class OrgRow(Schema):
    id: UUID
    org_code: str
    company_name: str
    address: str
    city: str
    state: str
    country: str
    about: str
    expiry_date: datetime
    measurement_year: str
    subscription: str
    site_limit: int | None
    user_limit: int | None
    users_count: int
    sites_count: int
    admin_name: str | None
    admin_email: str | None
    admin_mobile: str | None


class OrgPage(Schema):
    items: list[OrgRow]
    total: int


def _listed(filters: ListFilters) -> QuerySet[Organization]:
    org_admin = User.objects.filter(
        org_id=OuterRef("pk"), role=ClientRole.ORG_ADMIN, is_deleted=False
    ).order_by("created_at")
    users = (
        User.objects.filter(org_id=OuterRef("pk"), is_deleted=False)
        .order_by()
        .values("org_id")
        .annotate(n=Count("pk"))
        .values("n")
    )
    # Live sites only, so locked sites are not counted (organizations.md, admin list).
    sites = (
        Site.objects.filter(org_id=OuterRef("pk"), status=SiteStatus.LIVE)
        .order_by()
        .values("org_id")
        .annotate(n=Count("pk"))
        .values("n")
    )
    orgs = Organization.objects.filter(is_deleted=False).annotate(
        users_count=Coalesce(Subquery(users), 0),
        sites_count=Coalesce(Subquery(sites), 0),
        admin_name=Subquery(org_admin.values("name")[:1]),
        admin_email=Subquery(org_admin.values("email")[:1]),
        admin_mobile=Subquery(org_admin.values("mobile")[:1]),
    )
    if filters.plan:
        orgs = orgs.filter(subscription=filters.plan)
    if filters.country:
        orgs = orgs.filter(country=filters.country)
    if filters.search:
        matches = Q()
        for field in SEARCHED:
            matches |= Q(**{f"{field}__icontains": filters.search})
        # Countries are stored as codes (ADR 0012); the search still finds them by name.
        matches |= Q(country__in=geo.codes_named(filters.search))
        orgs = orgs.filter(matches)
    return orgs.order_by("-created_at", "-id")


@router.get("/list", response={200: OrgPage, **ERRORS}, operation_id="orgs_list")
def org_list(request: HttpRequest, filters: Query[ListFilters]) -> OrgPage:
    _principal(request).require_staff("organizations.view")
    with scoped(current().platform()):
        orgs = _listed(filters)
        total = orgs.count()
        if filters.page_size != "all":
            start = (max(filters.page, 1) - 1) * PAGE_SIZE
            orgs = orgs[start : start + PAGE_SIZE]
        items = [OrgRow.model_validate(org, from_attributes=True) for org in orgs]
    return OrgPage(items=items, total=total)


class FeatureStates(Schema):
    states: dict[str, str]


@router.get("/features", response={200: FeatureStates, **ERRORS}, operation_id="orgs_features")
def own_features(request: HttpRequest) -> FeatureStates:
    """The signed-in person's effective state of every feature, after the role filter."""
    user = _principal(request).user
    if user.org_id is None:
        raise PermissionDenied("Invalid organization context.")
    org = Organization.objects.get(pk=user.org_id)
    states = features.for_role(features.org_states(org), user.role)
    return FeatureStates(
        states={key: features.effective_state(states, key) for key in features.KEYS}
    )


class CatalogNode(Schema):
    key: str
    label: str
    children: list[CatalogNode]


class FeatureMatrix(Schema):
    catalog: list[CatalogNode]
    states: dict[str, str]


class MatrixQuery(Schema):
    org: UUID | None = None
    plan: PlanFilter = ""
    scope3: Literal["", "defra", "ghg_protocol", "both"] = ""


@router.get(
    "/feature-matrix", response={200: FeatureMatrix, **ERRORS}, operation_id="orgs_feature_matrix"
)
def feature_matrix(request: HttpRequest, query: Query[MatrixQuery]) -> FeatureMatrix:
    """The staff matrix editor: the saved states of an org, or a plan's preset for a new one."""
    staff = _principal(request).staff
    # Only the create and edit forms show it (permissions.md, "Read feature catalog").
    if staff is None or not {"organizations.create", "organizations.update"} & set(staff.grants):
        raise PermissionDenied("You do not have access to this action.")
    with scoped(current().platform()):
        org = None
        if query.org is not None:
            org = Organization.objects.filter(pk=query.org, is_deleted=False).first()
            if org is None:
                raise _not_found()
        plan = query.plan or (org.subscription if org else "")
        scope3 = query.scope3 or (org.scope_3_selection if org else "both")
        states = features.editable_states(org, plan, scope3)
    catalog = [CatalogNode.model_validate(node) for node in features.catalog_tree()]
    return FeatureMatrix(catalog=catalog, states=states)


class OrgDetail(Schema):
    id: UUID
    org_code: str
    company_name: str
    address: str
    country: str
    state: str
    city: str
    zip_code: str
    website: str
    sector: str
    sub_sector: str
    industry: str
    employee: str
    about: str
    subscription: str
    site_limit: int | None
    user_limit: int | None
    expiry_date: datetime
    measurement_year: str
    scope_3_selection: str
    maker_checker_enabled: bool
    can_edit: bool


@router.get("/{uuid:org_id}", response={200: OrgDetail, **ERRORS}, operation_id="orgs_detail")
def org_detail(request: HttpRequest, org_id: UUID) -> OrgDetail:
    """Staff with `organizations.view` read any org; everyone else only their own."""
    principal = _principal(request)
    scope = current()
    if principal.user.org_id != org_id:
        if principal.staff is None:
            raise _not_found()
        principal.require_staff("organizations.view")
        scope = scope.platform()
    with scoped(scope):
        org = Organization.objects.filter(pk=org_id, is_deleted=False).first()
        if org is None:
            raise _not_found()
        # The profile form's own rule; staff edit from the admin panel instead.
        can_edit = (
            principal.staff is None
            and not principal.is_impersonating
            and principal.user.org_id == org.id
            and may_edit_own_org(principal.user)
        )
    fields = {name: getattr(org, name) for name in OrgDetail.model_fields if name != "can_edit"}
    return OrgDetail(**fields, can_edit=can_edit)
