"""Client users managed by staff (permissions.md, "Client users", "Org users" list)."""

import re
from collections.abc import Callable
from typing import Any

import pytest
from django.core import mail
from django.test import Client
from pytest_django import DjangoCaptureOnCommitCallbacks

from accounts.models import AccountStatus, OneTimeLink, User
from audit.models import AuditLog
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_user

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
CREATE = "/api/v1/users/create"
UPDATE = "/api/v1/users/update"
DELETE = "/api/v1/users/delete"
RESEND = "/api/v1/accounts/resend_invite"
LIST = "/api/v1/accounts/users"
ORG_LIST = "/api/v1/accounts/org_users"


def super_admin() -> Any:
    return make_user(None, role="", platform_role="super_admin", name="Sam Super")


def new_user(org: Organization, **fields: Any) -> dict[str, Any]:
    return {
        "orgId": str(org.id),
        "name": "Nina New",
        "email": "Nina@Acme.example",
        "mobile": "9876543210",
        "designation": "Analyst",
        "role": "manager",
        **fields,
    }


def platform(model: Any = User, **filters: Any) -> list[Any]:
    with scoped(Scope(kind="platform")):
        return list(model.objects.filter(**filters))


def reload(user: User) -> User:
    with scoped(Scope(kind="platform")):
        return User.objects.get(pk=user.pk)


@pytest.fixture
def staff(signed_in: SignIn) -> Client:
    return signed_in(super_admin())


# --- Create ---


def test_create_invites_the_user_and_audits(
    staff: Client, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    org = make_org()

    with django_capture_on_commit_callbacks(execute=True):
        response = post_json(staff, CREATE, new_user(org))

    assert response.status_code == 200
    [user] = platform(email="nina@acme.example")
    assert response.json()["result"] == {"id": str(user.id), "mailSent": True}
    assert user.org_id == org.id
    assert user.role == "manager"
    assert user.status == AccountStatus.INVITED
    assert user.is_active
    assert not user.has_usable_password()
    assert platform(OneTimeLink, user_id=user.id)
    [sent] = mail.outbox
    assert sent.to == ["nina@acme.example"]
    assert re.search(r"/invitation/\S+", str(sent.body))
    [entry] = platform(AuditLog, action="create")
    assert entry.module == "org_users"
    assert entry.org_id == org.id
    assert entry.summary == "Added user Nina New (Manager)"


def test_create_refuses_an_email_in_use_even_by_a_deleted_user(staff: Client) -> None:
    org = make_org()
    make_user(org, email="nina@acme.example", is_deleted=True)

    response = post_json(staff, CREATE, new_user(org))

    assert response.status_code == 409
    assert response.json()["detail"] == "A user with this email address already exists."


def test_create_allows_one_org_admin(staff: Client) -> None:
    org = make_org()
    make_user(org, role="org_admin")

    response = post_json(staff, CREATE, new_user(org, role="org_admin"))

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "An organization admin already exists for this organization."
    )


@pytest.mark.parametrize(
    ("org_fields", "existing", "allowed"),
    [
        ({"subscription": "basic"}, 4, True),
        ({"subscription": "basic"}, 5, False),
        ({"subscription": "pro"}, 10, False),
        ({"subscription": "premium"}, 19, True),
        ({"subscription": "enterprise"}, 25, True),
        ({"subscription": "basic", "user_limit": 2}, 2, False),
        ({"subscription": "basic", "user_limit": 0}, 8, True),
    ],
)
def test_create_respects_the_user_limit(
    staff: Client, org_fields: dict[str, Any], existing: int, allowed: bool
) -> None:
    org = make_org(**org_fields)
    for _ in range(existing):
        make_user(org)
    make_user(org, is_deleted=True)

    response = post_json(staff, CREATE, new_user(org))

    assert response.status_code == (200 if allowed else 400)
    if not allowed:
        assert response.json()["detail"] == "Please upgrade to add more."


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("name", "ab", "Name must be at least 3 characters."),
        ("email", "nope", "Please enter a valid email address."),
        ("mobile", "12345", "Mobile number must contain at least 10 digits."),
        ("designation", "x" * 26, "Designation cannot exceed the maximum allowed length."),
        ("role", "", "Role is required."),
        ("role", "admin", "Invalid role specified."),
        ("role", "user", "Invalid role specified."),
    ],
)
def test_create_field_rules(staff: Client, field: str, value: str, message: str) -> None:
    response = post_json(staff, CREATE, new_user(make_org(), **{field: value}))

    assert response.status_code == 422
    assert response.json()["errors"] == [{"field": field, "message": message}]


def test_create_in_a_deleted_org_is_not_found(staff: Client) -> None:
    response = post_json(staff, CREATE, new_user(make_org(is_deleted=True)))

    assert response.status_code == 404


# --- Update ---


def test_update_changes_status_and_role(staff: Client) -> None:
    org = make_org()
    user = make_user(org, role="manager")

    response = post_json(staff, UPDATE, {"id": str(user.id), "isActive": False, "role": "owner"})

    assert response.status_code == 200
    saved = reload(user)
    assert (saved.role, saved.is_active) == ("owner", False)
    [entry] = platform(AuditLog, action="update")
    assert entry.org_id == org.id
    assert entry.old_data == {"role": "manager", "is_active": True}
    assert entry.new_data == {"role": "owner", "is_active": False}


def test_promoting_someone_else_demotes_the_org_admin(staff: Client) -> None:
    org = make_org()
    old = make_user(org, role="org_admin", name="Olga Old")
    new = make_user(org, role="manager", name="Nico New")

    post_json(staff, UPDATE, {"id": str(new.id), "isActive": True, "role": "org_admin"})

    assert reload(new).role == "org_admin"
    assert reload(old).role == "manager"
    summaries = {e.summary for e in platform(AuditLog, action="update")}
    assert summaries == {"Updated user Nico New", "Olga Old handed org admin to Nico New"}


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (
            {"isActive": True, "role": "manager"},
            "This user is the organization's only org admin. Make another user org admin first.",
        ),
        (
            {"isActive": False, "role": "org_admin"},
            "This user is the organization's only org admin. Make another user org admin first.",
        ),
    ],
)
def test_the_org_admin_cannot_step_down_alone(
    staff: Client, body: dict[str, Any], message: str
) -> None:
    admin = make_user(make_org(), role="org_admin")

    response = post_json(staff, UPDATE, {"id": str(admin.id), **body})

    assert response.status_code == 409
    assert response.json()["detail"] == message
    assert reload(admin).role == "org_admin"


def test_an_inactive_user_cannot_become_org_admin(staff: Client) -> None:
    user = make_user(make_org(), role="manager")

    response = post_json(
        staff, UPDATE, {"id": str(user.id), "isActive": False, "role": "org_admin"}
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "An org admin must be active."


def test_update_of_a_deleted_or_staff_only_user_is_not_found(staff: Client) -> None:
    deleted = make_user(make_org(), is_deleted=True)
    staff_only = make_user(None, role="", platform_role="admin")

    for target in (deleted, staff_only):
        response = post_json(
            staff, UPDATE, {"id": str(target.id), "isActive": True, "role": "owner"}
        )
        assert response.status_code == 404
        assert response.json()["detail"] == "User not found."


# --- Delete ---


def test_delete_is_soft_and_frees_the_email(staff: Client) -> None:
    org = make_org()
    user = make_user(org, email="gone@acme.example", name="Gary Gone")

    response = post_json(staff, DELETE, {"id": str(user.id)})

    assert response.status_code == 200
    saved = reload(user)
    assert saved.is_deleted
    assert not saved.is_active
    assert saved.deleted_at is not None
    assert re.fullmatch(r"[A-Za-z0-9]{5}gone@acme\.example", saved.email)
    [entry] = platform(AuditLog, action="delete")
    assert entry.summary == "Removed user Gary Gone"
    assert entry.org_id == org.id


def test_the_org_admin_cannot_be_deleted(staff: Client) -> None:
    admin = make_user(make_org(), role="org_admin")

    response = post_json(staff, DELETE, {"id": str(admin.id)})

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Organization Admin cannot be deleted. Make another user org admin first."
    )


def test_delete_of_an_unknown_user_is_not_found(staff: Client) -> None:
    response = post_json(staff, DELETE, {"id": "01900000-0000-7000-8000-000000000000"})

    assert response.status_code == 404


# --- Resend invite ---


def test_resend_replaces_the_invite_link(
    staff: Client, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    with django_capture_on_commit_callbacks(execute=True):
        post_json(staff, CREATE, new_user(make_org()))
    [user] = platform(email="nina@acme.example")
    [first] = platform(OneTimeLink, user_id=user.id)

    with django_capture_on_commit_callbacks(execute=True):
        response = post_json(staff, RESEND, {"id": str(user.id)})

    assert response.status_code == 200
    [second] = platform(OneTimeLink, user_id=user.id)
    assert second.token_hash != first.token_hash
    assert len(mail.outbox) == 2
    assert platform(AuditLog, action="invite_resent")


def test_resend_only_for_invited_accounts(staff: Client) -> None:
    user = make_user(make_org())

    response = post_json(staff, RESEND, {"id": str(user.id)})

    assert response.status_code == 409
    assert response.json()["detail"] == "This user has already set a password."


# --- Lists ---


def test_staff_list_shows_client_users_newest_first(staff: Client) -> None:
    acme = make_org(company_name="Acme Steel")
    beta = make_org(company_name="Beta Foods")
    first = make_user(acme, name="First Person")
    second = make_user(beta, name="Second Person")
    make_user(acme, is_deleted=True)
    make_user(None, role="", platform_role="admin")

    body = staff.get(LIST).json()

    names = [row["name"] for row in body["items"]]
    assert names == ["Second Person", "First Person"]
    assert body["total"] == 2
    assert body["items"][0]["companyName"] == "Beta Foods"
    assert staff.get(LIST, {"orgId": str(acme.id)}).json()["total"] == 1
    assert staff.get(LIST, {"search": "beta"}).json()["items"][0]["id"] == str(second.id)
    assert staff.get(LIST, {"search": acme.org_code}).json()["items"][0]["id"] == str(first.id)


def test_staff_list_pages(staff: Client) -> None:
    org = make_org()
    for _ in range(3):
        make_user(org)

    paged = staff.get(LIST, {"page": 2, "pageSize": 2}).json()
    everything = staff.get(LIST, {"pageSize": "all"}).json()

    assert (len(paged["items"]), paged["totalPages"], paged["total"]) == (1, 2, 3)
    assert len(everything["items"]) == 3


def test_staff_list_needs_users_view(signed_in: SignIn) -> None:
    client = signed_in(make_user(None, role="", platform_role="admin", staff_permissions=[]))

    assert client.get(LIST).status_code == 403


@pytest.mark.parametrize(
    ("role", "allowed"), [("org_admin", True), ("owner", True), ("manager", False)]
)
def test_org_list_is_for_the_org_admin_and_owner(
    signed_in: SignIn, role: str, allowed: bool
) -> None:
    org = make_org()
    caller = make_user(org, role=role)
    make_user(org, is_active=False)
    make_user(make_org())

    response = signed_in(caller).get(ORG_LIST)

    assert response.status_code == (200 if allowed else 403)
    if allowed:
        assert response.json()["total"] == 2
