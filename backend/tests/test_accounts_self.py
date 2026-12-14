"""Own name and password (accounts.md, "Change own name", "Change password")."""

from collections.abc import Callable

import pytest
from django.test import Client

from accounts.models import User
from audit.models import AuditLog
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import PASSWORD, make_org, make_user, org_scope

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
NAME = "/api/v1/accounts/change_name"
PASSWORD_URL = "/api/v1/accounts/change_password"
NEW = "Fresh-Start9"


def errors(response: object) -> list[str]:
    return [e["message"] for e in response.json()["errors"]]  # type: ignore[attr-defined]


def test_change_name_updates_own_row_and_audits(signed_in: SignIn) -> None:
    org = make_org()
    user = make_user(org, name="Old Name")
    client = signed_in(user)

    response = post_json(client, NAME, {"name": "New Name"})

    assert response.status_code == 200
    with scoped(org_scope(org)):
        assert User.objects.get(pk=user.pk).name == "New Name"
        entry = AuditLog.objects.get(action="update")
    assert entry.module == "org_users"
    assert entry.summary == "Changed own name to New Name"
    assert entry.old_data == {"name": "Old Name"}
    assert entry.new_data == {"name": "New Name"}


def test_staff_name_change_is_a_platform_users_entry(signed_in: SignIn) -> None:
    staff = make_user(None, role="", platform_role="admin")
    client = signed_in(staff)

    post_json(client, NAME, {"name": "Ravi Staff"})

    with scoped(Scope(kind="platform")):
        assert AuditLog.objects.get(action="update").module == "platform_users"


@pytest.mark.parametrize(
    ("name", "message"),
    [("", "Name is required"), ("ab", "Name is too short!"), ("x" * 51, "Name is too long!")],
)
def test_change_name_rules(signed_in: SignIn, name: str, message: str) -> None:
    client = signed_in(make_user(make_org()))

    response = post_json(client, NAME, {"name": name})

    assert response.status_code == 422
    assert errors(response) == [message]


def test_change_password_keeps_this_session_and_ends_the_others(signed_in: SignIn) -> None:
    user = make_user(make_org())
    elsewhere = Client(enforce_csrf_checks=True)
    with scoped(Scope(kind="auth")):
        elsewhere.force_login(user)
    client = signed_in(user)

    response = post_json(client, PASSWORD_URL, {"currentPassword": PASSWORD, "newPassword": NEW})

    assert response.status_code == 200
    assert client.get("/api/v1/accounts/session").status_code == 200
    assert elsewhere.get("/api/v1/accounts/session").status_code == 401
    with scoped(Scope(kind="auth")):
        assert User.objects.get(pk=user.pk).check_password(NEW)


def test_change_password_is_audited_without_password_data(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(make_user(org))

    post_json(client, PASSWORD_URL, {"currentPassword": PASSWORD, "newPassword": NEW})

    with scoped(org_scope(org)):
        entry = AuditLog.objects.get(action="password_change")
    assert entry.module == "auth"
    assert entry.summary == "Changed own password"
    assert entry.new_data == {"by_admin": False}


def test_wrong_current_password_is_refused(signed_in: SignIn) -> None:
    user = make_user(make_org())
    client = signed_in(user)

    response = post_json(
        client, PASSWORD_URL, {"currentPassword": "Not-it-123!", "newPassword": NEW}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The current password you entered is incorrect."
    with scoped(Scope(kind="auth")):
        assert User.objects.get(pk=user.pk).check_password(PASSWORD)


@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("Short1!", "Password must be at least 8 characters"),
        ("nocapital1!", "Password must contain at least one uppercase letter"),
        ("NoDigits!!", "Password must contain at least one number"),
        ("NoSpecial12", "Password must contain at least one special character"),
    ],
)
def test_new_password_rules(signed_in: SignIn, password: str, message: str) -> None:
    client = signed_in(make_user(make_org()))

    response = post_json(
        client, PASSWORD_URL, {"currentPassword": PASSWORD, "newPassword": password}
    )

    assert response.status_code == 422
    assert message in errors(response)


def test_preview_of_a_password_change_changes_nothing(signed_in: SignIn) -> None:
    user = make_user(make_org())
    client = signed_in(user)

    post_json(
        client, f"{PASSWORD_URL}?dryRun=true", {"currentPassword": PASSWORD, "newPassword": NEW}
    )

    with scoped(Scope(kind="auth")):
        assert User.objects.get(pk=user.pk).check_password(PASSWORD)
    assert client.get("/api/v1/accounts/session").status_code == 200


def test_login_as_cannot_change_the_client_password(signed_in: SignIn) -> None:
    staff = make_user(
        None, role="", platform_role="admin", staff_permissions=["organizations.context_switch"]
    )
    client = signed_in(make_user(make_org()), as_staff=staff)

    response = post_json(client, PASSWORD_URL, {"currentPassword": PASSWORD, "newPassword": NEW})

    assert response.json()["type"] == "impersonation_read_only"
