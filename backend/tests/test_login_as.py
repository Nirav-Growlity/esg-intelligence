"""Login as (accounts.md, "Start "login as"", "Stop "login as""; audit.md O3)."""

import time
from collections.abc import Callable
from typing import Any

import pytest
from django.test import Client

from accounts.sessions import LOGIN_AS_LIFETIME, SIGNED_IN_UNTIL
from audit.models import AuditLog, LoginLog
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_user

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
TARGET = "/api/v1/accounts/login_as_target"
START = "/api/v1/accounts/start_login_as"
STOP = "/api/v1/accounts/stop_login_as"
REFUSED = "You are not allowed to log in as this user"
NO_ADMIN = (
    "No active Org Admin found for this organization. Please assign or activate an Org Admin first."
)


def super_admin(**fields: Any) -> Any:
    return make_user(None, role="", platform_role="super_admin", name="Sam Super", **fields)


def admin_with(*grants: str) -> Any:
    return make_user(None, role="", platform_role="admin", staff_permissions=list(grants))


def client_org(email: str = "olga@acme.example") -> tuple[Organization, Any]:
    org = make_org(company_name="Acme Steel")
    make_user(org, role="org_admin", name="Inactive Admin", is_active=False)
    make_user(org, role="org_admin", name="Deleted Admin", is_deleted=True)
    first = make_user(org, role="org_admin", name="Olga Admin", email=email)
    make_user(org, role="org_admin", name="Later Admin")
    make_user(org, role="manager", name="Mona Manager")
    return org, first


def audit(**filters: Any) -> list[AuditLog]:
    with scoped(Scope(kind="platform")):
        return list(AuditLog.objects.filter(**filters))


def whoami(client: Client) -> Any:
    return client.get("/api/v1/accounts/session").json()


# --- Lookup ---


def test_lookup_gives_the_first_active_org_admin(signed_in: SignIn) -> None:
    org, first = client_org()
    client = signed_in(super_admin())

    response = client.get(TARGET, {"orgId": str(org.id)})

    assert response.status_code == 200
    assert response.json()["target"] == {
        "id": str(first.id),
        "name": "Olga Admin",
        "email": "olga@acme.example",
    }


def test_lookup_without_an_org_admin_gives_none(signed_in: SignIn) -> None:
    org = make_org()
    make_user(org, role="manager")
    client = signed_in(super_admin())

    assert client.get(TARGET, {"orgId": str(org.id)}).json() == {"target": None}


def test_lookup_of_a_deleted_or_unknown_org_is_not_found(signed_in: SignIn) -> None:
    gone = make_org(is_deleted=True)
    client = signed_in(super_admin())

    deleted = client.get(TARGET, {"orgId": str(gone.id)})
    unknown = client.get(TARGET, {"orgId": "01900000-0000-7000-8000-000000000000"})

    assert deleted.status_code == 404
    assert deleted.json()["detail"] == "Organization not found"
    assert unknown.status_code == 404


@pytest.mark.parametrize(
    "caller",
    [
        lambda: admin_with("organizations.view"),
        lambda: make_user(make_org(), role="org_admin"),
    ],
    ids=["staff_without_context_switch", "client_user"],
)
def test_lookup_needs_context_switch(signed_in: SignIn, caller: Callable[[], Any]) -> None:
    org, _ = client_org()
    client = signed_in(caller())

    assert client.get(TARGET, {"orgId": str(org.id)}).status_code == 403


# --- Start ---


def test_start_switches_the_session_to_the_org_admin(signed_in: SignIn) -> None:
    org, first = client_org()
    staff = super_admin(email="sam@growlity.example")
    client = signed_in(staff)
    before = client.cookies["sessionid"].value

    response = post_json(client, START, {"orgId": str(org.id)})

    assert response.status_code == 200
    assert client.cookies["sessionid"].value != before
    me = whoami(client)
    assert me["user"]["id"] == str(first.id)
    assert me["staff"] is None
    assert me["impersonation"] == {"byName": "Sam Super", "byEmail": "sam@growlity.example"}
    until = client.session[SIGNED_IN_UNTIL]
    assert abs(until - (time.time() + LOGIN_AS_LIFETIME.total_seconds())) < 60


def test_start_is_audited_as_the_staff_member_in_the_client_org(signed_in: SignIn) -> None:
    org, first = client_org()
    staff = super_admin()
    client = signed_in(staff)

    post_json(client, START, {"orgId": str(org.id)})

    [entry] = audit(action="impersonate_start")
    assert entry.module == "auth"
    assert entry.object_type == "users"
    assert entry.object_id == first.id
    assert entry.org_id == org.id
    assert entry.actor_id == staff.id
    assert entry.impersonated_by is None
    assert entry.summary == 'Started "login as" Olga Admin (Acme Steel)'
    assert entry.new_data == {
        "target_name": "Olga Admin",
        "target_email": "olga@acme.example",
        "target_role": "org_admin",
    }


def test_start_writes_no_login_log(signed_in: SignIn) -> None:
    org, _ = client_org()
    client = signed_in(super_admin())

    post_json(client, START, {"orgId": str(org.id)})

    with scoped(Scope(kind="platform")):
        assert not LoginLog.objects.exists()


def test_admin_with_context_switch_may_log_in_as(signed_in: SignIn) -> None:
    org, first = client_org()
    client = signed_in(admin_with("organizations.context_switch"))

    assert post_json(client, START, {"orgId": str(org.id)}).status_code == 200
    assert whoami(client)["user"]["id"] == str(first.id)


@pytest.mark.parametrize(
    "caller",
    [
        lambda: admin_with("organizations.view", "users.view"),
        lambda: make_user(make_org(), role="org_admin"),
    ],
    ids=["staff_without_context_switch", "client_user"],
)
def test_start_needs_context_switch(signed_in: SignIn, caller: Callable[[], Any]) -> None:
    org, _ = client_org()
    client = signed_in(caller())

    response = post_json(client, START, {"orgId": str(org.id)})

    assert response.status_code == 403
    assert response.json()["detail"] == REFUSED
    assert audit(action="impersonate_start") == []


def test_cannot_start_from_a_login_as_session(signed_in: SignIn) -> None:
    _, first = client_org()
    other, _ = client_org("other@acme.example")
    client = signed_in(first, as_staff=super_admin())

    response = post_json(client, START, {"orgId": str(other.id)})

    assert response.status_code == 403
    assert response.json()["detail"] == REFUSED


def test_start_without_an_org_admin_is_refused(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(super_admin())

    response = post_json(client, START, {"orgId": str(org.id)})

    assert response.status_code == 404
    assert response.json()["detail"] == NO_ADMIN


def test_dry_run_leaves_the_session_alone(signed_in: SignIn) -> None:
    org, _ = client_org()
    staff = super_admin()
    client = signed_in(staff)
    before = client.cookies["sessionid"].value

    response = post_json(client, f"{START}?dryRun=true", {"orgId": str(org.id)})

    assert response.status_code == 200
    assert client.cookies["sessionid"].value == before
    assert whoami(client)["user"]["id"] == str(staff.id)
    assert audit(action="impersonate_start") == []


# --- Stop ---


def test_stop_returns_to_the_staff_session_and_audits(signed_in: SignIn) -> None:
    org, first = client_org()
    staff = admin_with("organizations.context_switch")
    client = signed_in(staff)
    post_json(client, START, {"orgId": str(org.id)})

    response = post_json(client, STOP, {})

    assert response.status_code == 200
    me = whoami(client)
    assert me["user"]["id"] == str(staff.id)
    assert me["impersonation"] is None
    assert me["staff"]["role"] == "admin"
    [entry] = audit(action="impersonate_stop")
    assert entry.summary == 'Stopped "login as" Olga Admin'
    assert entry.actor_id == staff.id
    assert entry.org_id == org.id
    assert entry.impersonated_by is None
    assert entry.object_id == first.id


def test_stop_restores_the_staff_session_limits(signed_in: SignIn) -> None:
    org, _ = client_org()
    client = signed_in(super_admin())
    session = client.session
    own_until = time.time() + 3600
    session[SIGNED_IN_UNTIL] = own_until
    session.save()
    post_json(client, START, {"orgId": str(org.id)})

    post_json(client, STOP, {})

    assert client.session[SIGNED_IN_UNTIL] == own_until


def test_login_as_from_a_not_kept_session_ends_with_it(signed_in: SignIn) -> None:
    org, _ = client_org()
    client = signed_in(super_admin())
    session = client.session
    session.set_expiry(0)
    own_until = time.time() + 3600
    session[SIGNED_IN_UNTIL] = own_until
    session.save()

    post_json(client, START, {"orgId": str(org.id)})

    # Still a browser-session cookie, ending when the staff member's own session would.
    assert client.cookies["sessionid"]["expires"] == ""
    assert client.session.get_expire_at_browser_close()
    assert client.session[SIGNED_IN_UNTIL] == own_until


def test_stop_outside_login_as_is_refused(signed_in: SignIn) -> None:
    client = signed_in(super_admin())

    response = post_json(client, STOP, {})

    assert response.status_code == 409
    assert audit(action="impersonate_stop") == []
