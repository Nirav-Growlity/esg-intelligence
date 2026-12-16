"""The organizations rows of the permission matrix, over HTTP (organizations.md, "Actors and
permissions"; auth-and-permissions.md, "Platform staff matrix")."""

from collections.abc import Callable
from typing import Any

import pytest
from django.test import Client

from accounts.models import PlatformRole, User
from accounts.staff import DEFAULT_GRANTS
from ghg.models import Entry
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.approvals_requests_factories import client_for, decide_change, staff
from tests.conftest import post_json
from tests.factories import make_entry, make_org, make_user, org_scope

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]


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
        "country": "IN",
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
    # Complete admin details: a staff save sends them back, and an approve replays it.
    make_user(org, role="org_admin", mobile="9876543210", designation="Chief")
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


@pytest.mark.parametrize(("actor", "action"), HELD)
def test_staff_changes_wait_then_apply_after_approval(actor: str, action: str) -> None:
    org = _org()
    path, body = WRITES[action](org)

    held = post_json(client_for(_staff(actor)(org)[0]), path, body)
    decided = decide_change(client_for(staff("super_admin")), held.json()["changeRequestId"])

    assert held.status_code == 202, held.content
    assert decided.status_code == 200, decided.content
    with scoped(org_scope(org)):
        assert Organization.objects.get(pk=org.pk).company_name == "Renamed Org"


def test_a_held_delete_applies_after_approval() -> None:
    org = _org()
    path, body = WRITES["delete"](org)

    held = post_json(client_for(staff("admin", "organizations.delete")), path, body)
    decided = decide_change(client_for(staff("super_admin")), held.json()["changeRequestId"])

    assert held.status_code == 202, held.content
    assert decided.status_code == 200, decided.content
    with scoped(Scope(kind="platform")):
        assert Organization.objects.get(pk=org.pk).is_deleted


# The maker-checker switch saves its data effects with the org (approvals.maker_checker).


def _switch(org: Organization, enabled: bool) -> Any:
    path, body = WRITES["update"](org)
    body = {**body, "companyName": org.company_name, "makerCheckerEnabled": enabled}
    return post_json(client_for(staff("super_admin")), path, body)


def test_turning_approvals_on_approves_what_waits() -> None:
    org = _org()
    entry = make_entry(org, approval_status="review")

    response = _switch(org, True)

    assert response.status_code == 200, response.content
    with scoped(org_scope(org)):
        assert Entry.objects.get(pk=entry.pk).approval_status == "approved"
        assert Organization.objects.get(pk=org.pk).maker_checker_enabled


def test_approvals_cannot_be_turned_off_while_entries_wait() -> None:
    org = make_org(industry="1010", maker_checker_enabled=True)
    make_user(org, role="org_admin", mobile="9876543210", designation="Chief")
    make_entry(org, approval_status="review")

    response = _switch(org, False)

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Maker-Checker cannot be turned off while 1 entries are waiting for review"
        " (GHG: 1, ESG: 0). Approve or reject them first."
    )
    with scoped(org_scope(org)):
        assert Organization.objects.get(pk=org.pk).maker_checker_enabled


def test_turning_approvals_off_removes_rejected_entries() -> None:
    org = make_org(industry="1010", maker_checker_enabled=True)
    make_user(org, role="org_admin", mobile="9876543210", designation="Chief")
    entry = make_entry(org, approval_status="rejected")

    response = _switch(org, False)

    assert response.status_code == 200, response.content
    with scoped(org_scope(org)):
        assert Entry.objects.get(pk=entry.pk).deleted_at is not None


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
