"""Organization reads. Writes are operations (orgs/operations.py).

Staff reads run in platform scope, entered only after the permission check.
"""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db.models import Count, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from ninja import File, Query, Router, UploadedFile
from ninja.errors import HttpError

from accounts.http_auth import SessionAuth
from accounts.models import ClientRole, User
from accounts.principal import Principal
from core.problems import Problem, problem_response
from core.schema import Schema
from geo import catalog as geo
from operations.http import UploadAuth
from orgs import classification, features, logo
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
    logo_url: str | None


def _own_logo(org: Organization) -> str | None:
    key = org.company_image
    return key if key and logo.in_image_folder(key, org.org_code) else None


def logo_url(org: Organization) -> str | None:
    key = _own_logo(org)
    return f"/api/v1/orgs/{org.id}/logo?v={logo.version(key)}" if key else None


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
        items = [
            OrgRow.model_validate(
                {
                    **{
                        name: getattr(org, name)
                        for name in OrgRow.model_fields
                        if name != "logo_url"
                    },
                    "logo_url": logo_url(org),
                }
            )
            for org in orgs
        ]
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


class IndustryOption(Schema):
    code: str
    name: str


class SubSectorOption(Schema):
    name: str
    industries: list[IndustryOption]


class SectorOption(Schema):
    name: str
    # Shown for the organizations that have it, never offered.
    legacy: bool
    sub_sectors: list[SubSectorOption]


@router.get("/classifications", response=list[SectorOption], operation_id="orgs_classifications")
def classifications(request: HttpRequest) -> list[classification.Sector]:
    """The ISIC sections with their sub-sectors and industries, and the older sectors still in use.
    English names, as they are saved."""
    return classification.form_sectors()


class ClassificationOut(Schema):
    """The stored values by their listed names, or as stored when none matches."""

    sector: str
    sub_sector: str
    industry: str
    # Set for the organization's own users once all three follow the ISIC list.
    locked: bool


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
    classification: ClassificationOut
    about: str
    subscription: str
    site_limit: int | None
    user_limit: int | None
    expiry_date: datetime
    measurement_year: str
    scope_3_selection: str
    maker_checker_enabled: bool
    can_edit: bool
    logo_url: str | None
    # Only an org admin replaces their own logo (api/organization/logo/route.ts:23).
    can_replace_logo: bool


@router.get("/{uuid:org_id}", response={200: OrgDetail, **ERRORS}, operation_id="orgs_detail")
def org_detail(request: HttpRequest, org_id: UUID) -> OrgDetail:
    """Staff with `organizations.view` read any org; everyone else only their own."""
    principal = _principal(request)
    org = _readable_org(request, org_id)
    # The profile form's own rule; staff edit from the admin panel instead.
    can_edit = (
        principal.staff is None
        and not principal.is_impersonating
        and principal.user.org_id == org.id
        and may_edit_own_org(principal.user)
    )
    derived = ("classification", "can_edit", "logo_url", "can_replace_logo")
    fields = {name: getattr(org, name) for name in OrgDetail.model_fields if name not in derived}
    can_replace_logo = (
        not principal.is_impersonating
        and principal.user.org_id == org.id
        and principal.user.role == ClientRole.ORG_ADMIN
    )
    listed = classification.resolve(org.sector, org.sub_sector)
    return OrgDetail(
        **fields,
        classification=ClassificationOut(
            sector=listed.sector.name if listed.sector else org.sector,
            sub_sector=listed.sub_sector.name if listed.sub_sector else org.sub_sector,
            industry=classification.industry_name(listed.sub_sector, org.industry),
            locked=principal.staff is None
            and classification.follows_isic(org.sector, org.sub_sector, org.industry),
        ),
        can_edit=can_edit,
        logo_url=logo_url(org),
        can_replace_logo=can_replace_logo,
    )


def _readable_org(request: HttpRequest, org_id: UUID) -> Organization:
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
    return org


@router.get(
    "/{uuid:org_id}/logo",
    response={302: None, **ERRORS},
    operation_id="orgs_logo",
)
def org_logo(request: HttpRequest, org_id: UUID) -> HttpResponse:
    """A redirect to the logo, signed for an hour. Today's image route takes any key and checks
    no session (security-findings S25); this one names an org the caller may read."""
    org = _readable_org(request, org_id)
    key = _own_logo(org)
    url = logo.link(key) if key else None
    if url is None:
        raise HttpError(404, "Logo not found.")
    response = HttpResponseRedirect(url)
    response["Cache-Control"] = f"private, max-age={logo.LINK_SECONDS - 300}"
    return response


class LogoCheck(Schema):
    width: int
    height: int
    usable_width: int
    usable_height: int


ADMIN_REQUIRED = "Administrator access required"


@router.post(
    "/check_logo",
    auth=UploadAuth(logo.MAX_BYTES),
    response={200: LogoCheck, 400: Problem, 401: Problem, 403: Problem, 413: Problem},
    operation_id="orgs_check_logo",
)
def check_logo(
    request: HttpRequest, response: HttpResponse, file: File[UploadedFile]
) -> HttpResponse | LogoCheck:
    """Checks a logo before a save; stores nothing (organization/validate-logo/route.ts)."""
    principal = _principal(request)
    if principal.staff is None and principal.user.role != ClientRole.ORG_ADMIN:
        raise PermissionDenied(ADMIN_REQUIRED)
    content = file.read(logo.MAX_BYTES + 1)
    try:
        checked = logo.check(file.name or "", file.content_type or "", content)
    except logo.LogoRejected as issue:
        refused = problem_response(
            400,
            type_=issue.code,
            detail=issue.message,
            errors=[{"field": "logo", "message": issue.message}],
        )
        refused["Cache-Control"] = "no-store"
        return refused
    response["Cache-Control"] = "no-store"
    return LogoCheck(
        width=checked.width,
        height=checked.height,
        usable_width=checked.usable_width,
        usable_height=checked.usable_height,
    )
