"""Who may call each account, user and role-management endpoint (permissions.md, "Who may do
what"; accounts.md, "Actors and permissions").

A = allowed, D = denied (403), H = held for Super Admin approval today, which arrives in M6;
until then it is refused, so those rows are expected failures. Writes run as dry runs (the
check is the same and nothing is saved), except the name change, which login as refuses only
when saving.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest
from django.test import Client

from accounts.models import AccountStatus, User
from accounts.staff import DEFAULT_GRANTS
from orgs.models import Organization
from tests.conftest import post_json
from tests.factories import make_org, make_user

pytestmark = pytest.mark.django_db

CALLERS = (
    "super_admin",
    "admin",
    "admin_user",
    "org_admin",
    "owner",
    "manager",
    "login_as_by_admin",
    "login_as_by_super_admin",
)

# Columns follow CALLERS. Admin and Admin User hold their default grants.
MATRIX = {
    "users.create": "A H D D D D D D",
    "users.update": "A H D D D D D D",
    "users.delete": "A D D D D D D D",
    "accounts.resend_invite": "A H D D D D D D",
    "GET users": "A A A D D D D D",
    "GET org_users": "D D D A A D A A",
    "GET platform_users": "A D D D D D D D",
    "GET staff_search": "A D D D D D D D",
    "roles.create_user": "A D D D D D D D",
    "roles.set_permissions": "A D D D D D D D",
    "GET login_as_target": "A A A D D D D D",
    "accounts.start_login_as": "A A A D D D D D",
    "accounts.change_name": "A A A A A A D A",
}


@dataclass
class World:
    org: Organization
    org_admin: User
    manager: User
    invited: User
    admin_user: User


def staff(role: str) -> User:
    grants = list(DEFAULT_GRANTS.get(role, ()))
    return make_user(None, role="", platform_role=role, staff_permissions=grants)


def caller_client(name: str, world: World, signed_in: Callable[..., Client]) -> Client:
    if name in ("super_admin", "admin", "admin_user"):
        return signed_in(staff(name))
    if name == "org_admin":
        return signed_in(world.org_admin)
    if name in ("owner", "manager"):
        return signed_in(make_user(world.org, role=name))
    impersonator = staff("admin" if name == "login_as_by_admin" else "super_admin")
    return signed_in(world.org_admin, as_staff=impersonator)


def call(action: str, client: Client, world: World) -> Any:
    org = str(world.org.id)
    if action.startswith("GET "):
        path = action.removeprefix("GET ")
        params = {"orgId": org} if path == "login_as_target" else {}
        return client.get(f"/api/v1/accounts/{path}", params)
    bodies: dict[str, dict[str, Any]] = {
        "users.create": {
            "orgId": org,
            "name": "Nina New",
            "email": "nina@acme.example",
            "mobile": "9876543210",
            "designation": "Analyst",
            "role": "manager",
        },
        "users.update": {"id": str(world.manager.id), "isActive": True, "role": "owner"},
        "users.delete": {"id": str(world.manager.id)},
        "accounts.resend_invite": {"id": str(world.invited.id)},
        "roles.create_user": {
            "name": "Ada New",
            "email": "ada@growlity.example",
            "roleKey": "admin_user",
        },
        "roles.set_permissions": {"userId": str(world.admin_user.id), "permissions": []},
        "accounts.start_login_as": {"orgId": org},
        "accounts.change_name": {"name": "Renamed Person"},
    }
    module, name = action.split(".")
    # Login as is read-only for saves only; a preview passes, so this one really saves.
    query = "" if action == "accounts.change_name" else "?dryRun=true"
    return post_json(client, f"/api/v1/{module}/{name}{query}", bodies[action])


def cases() -> list[Any]:
    params = []
    for action, row in MATRIX.items():
        for caller, expected in zip(CALLERS, row.split(), strict=True):
            marks = (
                [pytest.mark.xfail(reason="M6: held for Super Admin approval", strict=True)]
                if expected == "H"
                else []
            )
            params.append(
                pytest.param(action, caller, expected, marks=marks, id=f"{action}-{caller}")
            )
    return params


@pytest.mark.parametrize(("action", "caller", "expected"), cases())
def test_matrix(signed_in: Callable[..., Client], action: str, caller: str, expected: str) -> None:
    org = make_org()
    world = World(
        org=org,
        org_admin=make_user(org, role="org_admin"),
        manager=make_user(org, role="manager"),
        invited=make_user(org, role="manager", password=None, status=AccountStatus.INVITED),
        admin_user=staff("admin_user"),
    )
    client = caller_client(caller, world, signed_in)

    response = call(action, client, world)

    if expected == "D":
        assert response.status_code == 403, response.content
    else:
        # Allowed now (A), or once M6 holds the change for approval (H, 202).
        assert response.status_code in (200, 202), response.content
