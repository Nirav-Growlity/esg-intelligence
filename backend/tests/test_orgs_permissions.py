"""The organizations rows of the permission matrix, over HTTP (organizations.md, "Actors and
permissions"; auth-and-permissions.md, "Platform staff matrix")."""

from collections.abc import Callable
from typing import Any

import pytest
from django.test import Client

from accounts.models import PlatformRole, User
from accounts.staff import DEFAULT_GRANTS
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_user

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
M6 = pytest.mark.xfail(reason="M6: held for Super Admin approval", strict=True)


def _staff(role: str) -> Callable[[Organization], tuple[User, User | None]]:
    def build(org: Organization) -> tuple[User, User | None]:
        grants = list(DEFAULT_GRANTS.get(role, ()))
        return make_user(None, role="", platform_role=role, staff_permissions=grants), None

    return build


def _client(role: str) -> Callable[[Organization], tuple[User, User | None]]:
    return lambda org: (make_user(org, role=role), None)


def _impersonated(org: Organization) -> tuple[User, User | None]:
    admin = User.objects.get(org=org, role="org_admin")
    return admin, make_user(None, role="", platform_role="super_admin")


ACTORS: dict[str, Callable[[Organization], tuple[User, User | None]]] = {
    "super_admin": _staff(PlatformRole.SUPER_ADMIN),
    "admin": _staff(PlatformRole.ADMIN),
    "admin_user": _staff(PlatformRole.ADMIN_USER),
    "org_admin": lambda org: (User.objects.get(org=org, role="org_admin"), None),
    "owner": _client("owner"),
    "manager": _client("manager"),
    "user": _client("user"),
    "login_as": _impersonated,
}


def _create(org: Organization) -> tuple[str, dict[str, Any]]:
    return "/api/v1/orgs/create", {
        "orgCode": "NEWORG1",
        "companyName": "New Org",
        "address": "1 Long Street, Pune",
        "country": "India",
        "city": "Pune",
        "zipCode": "411001",
        "website": "https://n.example",
        "sector": "C",
        "subSector": "10",
        "industry": "1010",
        "employee": "1-50",
        "subscription": "pro",
        "expiryDate": "2030-01-01",
        "measurementYear": "Calendar Year",
        "scope3Selection": "both",
        "adminName": "New Admin",
        "adminEmail": "new@n.example",
        "adminMobile": "9876543210",
        "adminDesignation": "CEO",
    }


def _update(org: Organization) -> tuple[str, dict[str, Any]]:
    return "/api/v1/orgs/update", {
        "id": str(org.id),
        "orgCode": org.org_code,
        "companyName": "Renamed Org",
        "address": org.address,
        "country": org.country,
        "city": org.city,
        "zipCode": org.zip_code,
        "website": org.website,
        "sector": org.sector,
        "subSector": org.sub_sector,
        "industry": org.industry,
        "employee": org.employee,
        "expiryDate": org.expiry_date.isoformat(),
        "measurementYear": org.measurement_year,
        "scope3Selection": org.scope_3_selection,
    }


def _delete(org: Organization) -> tuple[str, dict[str, Any]]:
    return "/api/v1/orgs/delete", {"id": str(org.id), "orgCode": org.org_code}


def _measurement(org: Organization) -> tuple[str, dict[str, Any]]:
    return "/api/v1/orgs/change_measurement_year", {"measurementYear": "Calendar Year"}


WRITES = {"create": _create, "update": _update, "delete": _delete, "measurement": _measurement}

# Expected status per actor and action. Staff without an org have no measurement year (403).
MATRIX: list[tuple[str, str, int]] = [
    ("super_admin", "create", 200),
    ("super_admin", "update", 200),
    ("super_admin", "delete", 200),
    ("super_admin", "measurement", 403),
    ("admin", "create", 200),
    ("admin", "delete", 403),
    ("admin", "measurement", 403),
    ("admin_user", "create", 403),
    ("admin_user", "delete", 403),
    ("org_admin", "create", 403),
    ("org_admin", "update", 200),
    ("org_admin", "delete", 403),
    ("org_admin", "measurement", 200),
    # The org has an org admin, so owner and manager can't edit it.
    ("owner", "create", 403),
    ("owner", "update", 403),
    ("owner", "delete", 403),
    ("owner", "measurement", 403),
    ("manager", "update", 403),
    ("manager", "measurement", 403),
    ("user", "create", 403),
    ("user", "update", 403),
    ("user", "delete", 403),
    ("user", "measurement", 403),
    # Login as never edits the org; Super Admin may otherwise act as the client.
    ("login_as", "create", 403),
    ("login_as", "update", 403),
    ("login_as", "delete", 403),
    ("login_as", "measurement", 200),
]
HELD = [("admin", "update"), ("admin_user", "update")]


def _org() -> Organization:
    org = make_org(industry="1010", measurement_year="Financial Year")
    make_user(org, role="org_admin")
    return org


def _call(signed_in: SignIn, actor: str, action: str) -> int:
    org = _org()
    with scoped(Scope(kind="platform")):
        user, impersonator = ACTORS[actor](org)
    client = signed_in(user, as_staff=impersonator)
    path, body = WRITES[action](org)
    return int(post_json(client, path, body).status_code)


@pytest.mark.parametrize(("actor", "action", "status"), MATRIX)
def test_write_matrix(signed_in: SignIn, actor: str, action: str, status: int) -> None:
    assert _call(signed_in, actor, action) == status


@M6
@pytest.mark.parametrize(("actor", "action"), HELD)
def test_staff_changes_apply_after_approval(signed_in: SignIn, actor: str, action: str) -> None:
    assert _call(signed_in, actor, action) == 200


@pytest.mark.parametrize(
    ("actor", "status"),
    [
        ("super_admin", 200),
        ("admin", 200),
        ("admin_user", 200),
        ("org_admin", 403),
        ("owner", 403),
        ("manager", 403),
        ("user", 403),
        ("login_as", 403),
    ],
)
def test_org_list_matrix(signed_in: SignIn, actor: str, status: int) -> None:
    org = _org()
    with scoped(Scope(kind="platform")):
        user, impersonator = ACTORS[actor](org)
    client = signed_in(user, as_staff=impersonator)

    assert client.get("/api/v1/orgs/list").status_code == status
