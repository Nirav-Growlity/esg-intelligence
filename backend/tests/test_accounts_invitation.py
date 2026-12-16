"""Accepting an invitation (ADR 0010, "Invitation: users choose their own password")."""

from datetime import timedelta
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from accounts.links import issue
from accounts.models import AccountStatus, OneTimeLink, OneTimeLinkPurpose, User
from audit.models import AuditLog
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_user, org_scope

pytestmark = pytest.mark.django_db

ACCEPT = "/api/v1/accounts/accept_invitation"
CHECK = "/api/v1/accounts/check_invitation"
NEW = "Fresh-Start9"
EXPIRED = "This invitation link has expired or has already been used."


@pytest.fixture
def browser() -> Client:
    client = Client(enforce_csrf_checks=True)
    client.get("/api/v1/csrf")
    return client


def invited(**fields: Any) -> tuple[User, str]:
    org = make_org()
    user = make_user(org, password=None, status=AccountStatus.INVITED, **fields)
    with scoped(org_scope(org)):
        token = issue(user, OneTimeLinkPurpose.INVITE)
    return user, token


def accept(client: Client, token: str, password: str = NEW, confirm: str | None = None) -> Any:
    body = {"token": token, "password": password, "confirmPassword": confirm or password}
    return post_json(client, ACCEPT, body)


def reload(user: User) -> User:
    with scoped(Scope(kind="auth")):
        return User.objects.get(pk=user.pk)


def test_accepting_sets_the_password_and_activates_without_signing_in(browser: Client) -> None:
    user, token = invited()
    with scoped(org_scope(user.org)):  # type: ignore[arg-type]
        issue(user, OneTimeLinkPurpose.RESET)

    response = accept(browser, token)

    assert response.status_code == 200
    saved = reload(user)
    assert saved.status == AccountStatus.ACTIVE
    assert saved.check_password(NEW)
    with scoped(Scope(kind="auth")):
        assert not OneTimeLink.objects.filter(user_id=user.pk).exists()
    assert browser.get("/api/v1/accounts/session").status_code == 401
    with scoped(Scope(kind="platform")):
        entry = AuditLog.objects.get(action="invitation_accepted")
    assert entry.module == "auth"
    assert entry.object_id == user.pk
    assert entry.actor_id == user.pk
    assert entry.org_id == user.org_id


def test_the_acceptance_audit_row_carries_the_request_id(browser: Client) -> None:
    _, token = invited()

    accept(browser, token)

    with scoped(Scope(kind="platform")):
        assert AuditLog.objects.get(action="invitation_accepted").request_id


def test_a_link_works_once(browser: Client) -> None:
    _, token = invited()
    accept(browser, token)

    response = accept(browser, token, "Another-One2")

    assert response.status_code == 400
    assert response.json()["type"].endswith("link_expired")
    assert response.json()["detail"].startswith(EXPIRED)


def test_an_expired_link_is_refused(browser: Client) -> None:
    user, token = invited()
    with scoped(Scope(kind="auth")):
        OneTimeLink.objects.filter(user_id=user.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

    response = accept(browser, token)

    assert response.status_code == 400
    assert reload(user).status == AccountStatus.INVITED


@pytest.mark.parametrize("token", ["", "not-a-real-token"])
def test_an_unknown_link_is_refused(browser: Client, token: str) -> None:
    response = accept(browser, token)

    assert response.status_code == 400
    assert response.json()["type"].endswith("link_expired")


def test_a_reset_link_is_not_an_invitation(browser: Client) -> None:
    user, _ = invited()
    with scoped(org_scope(user.org)):  # type: ignore[arg-type]
        reset = issue(user, OneTimeLinkPurpose.RESET)

    assert accept(browser, reset).status_code == 400


def test_a_deleted_account_cannot_accept(browser: Client) -> None:
    _, token = invited(is_deleted=True)

    assert accept(browser, token).status_code == 400


def test_password_rules_and_confirmation(browser: Client) -> None:
    _, token = invited()

    weak = accept(browser, token, "short")
    mismatch = accept(browser, token, NEW, "Fresh-Start8")

    assert weak.status_code == 422
    assert weak.json()["errors"] == [
        {"field": "password", "message": "Password must be at least 8 characters"}
    ]
    assert mismatch.status_code == 422
    assert mismatch.json()["errors"] == [
        {"field": "confirmPassword", "message": "Passwords do not match."}
    ]


def test_dry_run_saves_nothing(browser: Client) -> None:
    user, token = invited()

    response = post_json(
        browser,
        f"{ACCEPT}?dryRun=true",
        {"token": token, "password": NEW, "confirmPassword": NEW},
    )

    assert response.status_code == 200
    assert reload(user).status == AccountStatus.INVITED
    assert accept(browser, token).status_code == 200


def test_check_tells_whether_a_link_still_works(browser: Client) -> None:
    _, token = invited()

    assert post_json(browser, CHECK, {"token": token}).json() == {"valid": True}
    accept(browser, token)
    assert post_json(browser, CHECK, {"token": token}).json() == {"valid": False}
    assert post_json(browser, CHECK, {"token": "nope"}).json() == {"valid": False}


def test_accepting_needs_the_csrf_token() -> None:
    _, token = invited()
    client = Client(enforce_csrf_checks=True)

    response = client.post(
        ACCEPT,
        {"token": token, "password": NEW, "confirmPassword": NEW},
        content_type="application/json",
    )

    assert response.status_code == 403
