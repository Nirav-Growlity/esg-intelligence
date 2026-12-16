"""The sites rows of the permission matrix, over HTTP (sites.md, "Actors and permissions";
auth-and-permissions.md, the sites row)."""

from collections.abc import Callable
from typing import Any

import pytest
from django.test import Client

from accounts.models import User
from orgs.models import Organization
from sites.models import Site, SiteStatus
from tenancy.scope import Scope, scoped
from tests.approvals_requests_factories import change_request, client_for, decide_change, staff
from tests.conftest import post_json
from tests.factories import assign_sites, make_org, make_site, make_user, org_scope
from tests.test_orgs_permissions import ACTORS

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
Write = Callable[[Organization, User], tuple[str, dict[str, Any]]]


def _limit(org: Organization, limit: int | None) -> None:
    with scoped(org_scope(org)):
        Organization.objects.filter(pk=org.pk).update(site_limit=limit)


def _create(org: Organization, user: User) -> tuple[str, dict[str, Any]]:
    return "/api/v1/sites/create", {
        "orgId": str(org.id),
        "siteCode": "PUNE01",
        "siteName": "Pune Plant",
        "address": "Plot 4, MIDC Chakan, Pune",
        "landmark": "Toll plaza",
        "country": "IN",
        "state": "IN-MH",
        "city": "Pune",
        "zipCode": "410501",
        "type": "Factory",
    }


def _update(org: Organization, user: User) -> tuple[str, dict[str, Any]]:
    site = make_site(org)
    _, body = _create(org, user)
    return "/api/v1/sites/update", {**body, "id": str(site.id), "siteName": "Renamed"}


def _delete(org: Organization, user: User) -> tuple[str, dict[str, Any]]:
    site = make_site(org)
    return "/api/v1/sites/delete", {"siteId": str(site.id), "orgId": str(org.id)}


def _lock(org: Organization, user: User) -> tuple[str, dict[str, Any]]:
    # Three live sites over a limit of two: locking one is exactly what the org admin must do.
    _limit(org, 2)
    site, _, _ = make_site(org), make_site(org), make_site(org)
    return "/api/v1/sites/lock", {"siteIds": [str(site.id)], "orgId": str(org.id)}


def _unlock(org: Organization, user: User) -> tuple[str, dict[str, Any]]:
    site = make_site(org, status="locked")
    return "/api/v1/sites/unlock", {"siteId": str(site.id), "orgId": str(org.id)}


def _area(org: Organization, user: User) -> tuple[str, dict[str, Any]]:
    site = make_site(org)
    if user.org_id == org.pk and user.role != "org_admin":
        assign_sites(user, site)
    return "/api/v1/sites/set_facility_area", {"id": str(site.id), "facilityAreaSqm": "120.5"}


WRITES: dict[str, Write] = {
    "create": _create,
    "update": _update,
    "delete": _delete,
    "lock": _lock,
    "unlock": _unlock,
    "area": _area,
}

MATRIX: list[tuple[str, str, int]] = [
    ("super_admin", "create", 200),
    ("super_admin", "update", 200),
    ("super_admin", "delete", 200),
    ("super_admin", "lock", 200),
    ("super_admin", "unlock", 200),
    # Staff have no org of their own, so no site they reach.
    ("super_admin", "area", 404),
    ("admin", "delete", 403),
    ("admin", "area", 404),
    ("admin_user", "create", 403),
    ("admin_user", "delete", 403),
    ("org_admin", "create", 200),
    ("org_admin", "update", 200),
    ("org_admin", "delete", 200),
    # The org admin's lock ignores the org id in the body and locks in their own org.
    ("org_admin", "lock", 200),
    ("org_admin", "unlock", 403),
    ("org_admin", "area", 200),
    # The org has an org admin, so owners and managers don't manage its sites.
    ("owner", "create", 403),
    ("owner", "update", 403),
    ("owner", "delete", 403),
    ("owner", "lock", 403),
    ("owner", "unlock", 403),
    ("owner", "area", 200),
    ("manager", "create", 403),
    ("manager", "update", 403),
    ("manager", "delete", 403),
    ("manager", "lock", 403),
    ("manager", "unlock", 403),
    ("manager", "area", 200),
    ("user", "create", 403),
    ("user", "delete", 403),
    ("user", "area", 200),
    # Login as acts as the client; a Super Admin impersonator may write.
    ("login_as", "create", 200),
    ("login_as", "update", 200),
    ("login_as", "delete", 200),
    ("login_as", "lock", 200),
    ("login_as", "unlock", 403),
    ("login_as", "area", 200),
]
HELD = [
    ("admin", "create"),
    ("admin", "update"),
    ("admin", "lock"),
    ("admin", "unlock"),
    ("admin_user", "update"),
    ("admin_user", "lock"),
    ("admin_user", "unlock"),
]


def _call(signed_in: SignIn, actor: str, action: str) -> int:
    org = make_org()
    make_user(org, role="org_admin")
    with scoped(Scope(kind="platform")):
        user, impersonator = ACTORS[actor](org)
    client = signed_in(user, as_staff=impersonator)
    path, body = WRITES[action](org, user)
    return int(post_json(client, path, body).status_code)


@pytest.mark.parametrize(("actor", "action", "status"), MATRIX)
def test_write_matrix(signed_in: SignIn, actor: str, action: str, status: int) -> None:
    assert _call(signed_in, actor, action) == status


# What each held change leaves in the org once a Super Admin approves it.
APPLIED: dict[str, Callable[[Organization], bool]] = {
    "create": lambda org: Site.objects.filter(org=org, site_code="PUNE01").exists(),
    "update": lambda org: Site.objects.filter(org=org, name="Renamed").exists(),
    "lock": lambda org: Site.objects.filter(org=org, status=SiteStatus.LOCKED).exists(),
    "unlock": lambda org: not Site.objects.filter(org=org, status=SiteStatus.LOCKED).exists(),
}


@pytest.mark.parametrize(("actor", "action"), HELD)
def test_staff_changes_wait_then_apply_after_approval(actor: str, action: str) -> None:
    org = make_org()
    make_user(org, role="org_admin")
    user = staff(actor)
    path, body = WRITES[action](org, user)

    held = post_json(client_for(user), path, body)
    with scoped(Scope(kind="platform")):
        applied_before = APPLIED[action](org)
    decided = decide_change(client_for(staff("super_admin")), held.json()["changeRequestId"])

    assert held.status_code == 202, held.content
    assert not applied_before
    assert decided.status_code == 200, decided.content
    assert change_request(held.json()["changeRequestId"]).status == "approved"
    with scoped(Scope(kind="platform")):
        assert APPLIED[action](org)


@pytest.mark.parametrize("role", ["owner", "manager"])
def test_owner_or_manager_manage_sites_while_the_org_has_no_org_admin(
    signed_in: SignIn, role: str
) -> None:
    org = make_org()
    client = signed_in(make_user(org, role=role))
    path, body = _create(org, make_user(org))

    assert post_json(client, path, body).status_code == 200


def test_user_never_manages_sites_even_without_an_org_admin(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="user"))
    path, body = _create(org, make_user(org))

    assert post_json(client, path, body).status_code == 403


def test_an_org_user_cannot_name_another_org(signed_in: SignIn) -> None:
    org, other = make_org(), make_org()
    client = signed_in(make_user(org, role="org_admin"))
    path, body = _create(other, make_user(other))

    assert post_json(client, path, body).status_code == 403


@pytest.mark.parametrize(
    ("actor", "status"),
    [
        ("super_admin", 200),
        ("admin", 200),
        ("admin_user", 200),
        ("org_admin", 403),
        ("owner", 403),
        ("login_as", 403),
    ],
)
def test_staff_org_site_list_matrix(signed_in: SignIn, actor: str, status: int) -> None:
    org = make_org()
    make_user(org, role="org_admin")
    with scoped(Scope(kind="platform")):
        user, impersonator = ACTORS[actor](org)
    client = signed_in(user, as_staff=impersonator)

    assert client.get(f"/api/v1/sites/org/{org.id}").status_code == status
