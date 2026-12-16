"""Operations over HTTP, through the full middleware stack (sessions, CSRF, ATOMIC_REQUESTS)."""

from collections.abc import Callable
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from accounts.staff import STAFF_PERMISSIONS
from audit.models import AuditLog
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_user, org_scope

pytestmark = [pytest.mark.django_db, pytest.mark.urls("tests.op_urls")]

SET = "/api/v1/tests/set_feature"
SignIn = Callable[..., Client]


def test_result_is_camel_case_and_wrapped(signed_in: SignIn) -> None:
    client = signed_in(make_user(make_org(), role="org_admin"))

    response = post_json(client, SET, {"featureKey": "ghg"})

    assert response.status_code == 200
    assert response.json() == {"dryRun": False, "result": {"featureKey": "ghg", "state": "enabled"}}


def test_dry_run_is_a_query_flag(signed_in: SignIn) -> None:
    client = signed_in(make_user(make_org(), role="org_admin"))

    response = post_json(client, f"{SET}?dryRun=true", {"featureKey": "ghg"})

    assert response.json()["dryRun"] is True


def test_missing_csrf_token_is_refused_before_validation(signed_in: SignIn) -> None:
    client = signed_in(make_user(make_org(), role="org_admin"))

    response = client.post(SET, {"not": "valid"}, content_type="application/json")

    assert response.status_code == 403
    assert response["Content-Type"] == "application/problem+json"
    assert response.json()["detail"] == "CSRF check failed."


def test_not_signed_in_is_401(api: Client) -> None:
    api.get("/api/v1/csrf")

    response = post_json(api, SET, {"featureKey": "ghg"})

    assert response.status_code == 401
    assert response.json()["type"] == "session_ended"


def test_invalid_fields_are_422_with_field_errors(signed_in: SignIn) -> None:
    client = signed_in(make_user(make_org(), role="org_admin"))

    response = post_json(client, SET, {"state": "enabled"})

    assert response.status_code == 422
    assert response.json()["errors"] == [{"field": "featureKey", "message": "Field required"}]


def test_wrong_method_is_a_405_problem(signed_in: SignIn) -> None:
    client = signed_in(make_user(make_org(), role="org_admin"))

    response = client.get(SET)

    assert response.status_code == 405
    assert response["Content-Type"] == "application/problem+json"


def test_refusal_and_crash_become_problems(signed_in: SignIn) -> None:
    client = signed_in(make_user(make_org(), role="org_admin"))

    refused = post_json(client, SET, {"featureKey": "refuse_after_write"})
    crashed = post_json(client, "/api/v1/tests/crashing", {"featureKey": "ghg"})

    assert (refused.status_code, refused.json()["type"]) == (409, "refused")
    assert crashed.status_code == 500
    assert crashed["Content-Type"] == "application/problem+json"


def test_public_operation_needs_no_session_but_needs_csrf(api: Client) -> None:
    api.get("/api/v1/csrf")

    ok = post_json(api, "/api/v1/tests/public_echo", {"featureKey": "hi"})
    no_token = api.post(
        "/api/v1/tests/public_echo", {"featureKey": "hi"}, content_type="application/json"
    )

    assert ok.status_code == 200
    assert no_token.status_code == 403


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"user": {"is_deleted": True}}, "user_deleted"),
        ({"user": {"is_active": False}}, "user_deleted"),
        ({"org": {"is_deleted": True}}, "org_deleted"),
        ({"org": {"expiry_date": timezone.now() - timedelta(minutes=1)}}, "expired"),
    ],
)
def test_live_checks_end_the_session(
    signed_in: SignIn, change: dict[str, dict[str, object]], reason: str
) -> None:
    org = make_org()
    user = make_user(org, role="org_admin")
    client = signed_in(user)
    with scoped(org_scope(org)):
        if "user" in change:
            type(user)._base_manager.filter(pk=user.pk).update(**change["user"])
        if "org" in change:
            Organization.objects.filter(pk=org.pk).update(**change["org"])

    first = post_json(client, SET, {"featureKey": "ghg"})
    again = post_json(client, SET, {"featureKey": "ghg"})

    assert first.status_code == 401
    assert first.json()["reason"] == reason
    assert again.json()["reason"] == "no_session"


def test_login_as_writes_are_read_only(signed_in: SignIn) -> None:
    staff = make_user(
        None, role="", platform_role="admin", staff_permissions=["organizations.context_switch"]
    )
    client = signed_in(make_user(make_org(), role="org_admin"), as_staff=staff)

    response = post_json(client, SET, {"featureKey": "ghg"})

    assert response.status_code == 403
    assert response.json()["type"] == "impersonation_read_only"


def test_login_as_ignores_an_inactive_client_or_expired_org(signed_in: SignIn) -> None:
    staff = make_user(None, role="", platform_role="super_admin")
    org = make_org(expiry_date=timezone.now() - timedelta(days=1))
    client = signed_in(make_user(org, role="org_admin", is_active=False), as_staff=staff)

    response = post_json(client, SET, {"featureKey": "ghg"})

    assert response.status_code == 200
    with scoped(org_scope(org)):
        assert AuditLog.objects.get(module="tests").impersonated_by == staff.pk


def test_login_as_ends_when_the_staff_member_loses_the_grant(signed_in: SignIn) -> None:
    staff = make_user(
        None, role="", platform_role="admin", staff_permissions=["organizations.context_switch"]
    )
    client = signed_in(make_user(make_org(), role="org_admin"), as_staff=staff)
    with scoped(Scope(kind="platform")):
        type(staff)._base_manager.filter(pk=staff.pk).update(staff_permissions=[])

    response = post_json(client, f"{SET}?dryRun=true", {"featureKey": "ghg"})

    assert response.status_code == 401


@pytest.mark.urls("config.urls")
def test_session_describes_the_signed_in_person(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin", name="Asha"))

    body = client.get("/api/v1/accounts/session").json()

    assert body["user"]["name"] == "Asha"
    assert body["user"]["role"] == "org_admin"
    assert body["org"]["orgCode"] == org.org_code
    assert body["staff"] is None
    assert body["impersonation"] is None


@pytest.mark.urls("config.urls")
def test_session_names_the_staff_member_during_login_as(signed_in: SignIn) -> None:
    staff = make_user(None, role="", platform_role="super_admin", name="Ravi")
    client = signed_in(make_user(make_org(), role="org_admin"), as_staff=staff)

    body = client.get("/api/v1/accounts/session").json()

    assert body["impersonation"]["byName"] == "Ravi"
    assert body["staff"] is None


@pytest.mark.urls("config.urls")
def test_session_gives_super_admin_every_grant(signed_in: SignIn) -> None:
    client = signed_in(make_user(None, role="", platform_role="super_admin"))

    body = client.get("/api/v1/accounts/session").json()

    assert body["org"] is None
    assert body["staff"]["role"] == "super_admin"
    assert len(body["staff"]["grants"]) == len(STAFF_PERMISSIONS)
