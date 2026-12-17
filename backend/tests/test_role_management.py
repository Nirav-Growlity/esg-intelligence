"""Platform users and their access (permissions.md, "Platform users (role management)")."""

import re
from collections.abc import Callable
from typing import Any

import pytest
from django.core import mail
from django.test import Client
from pytest_django import DjangoCaptureOnCommitCallbacks

from accounts.models import AccountStatus, User
from accounts.staff import DEFAULT_GRANTS, STAFF_PERMISSIONS
from audit.models import AuditLog
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_user

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
USERS = "/api/v1/accounts/platform_users"
SEARCH = "/api/v1/accounts/staff_search"
CREATE = "/api/v1/roles/create_user"
ADD = "/api/v1/roles/add_staff"
RENAME = "/api/v1/roles/rename"
REMOVE = "/api/v1/roles/remove"
ACCESS = "/api/v1/roles/set_permissions"
MANAGER_GRANTS = ["role_management.view", "role_management.manage"]


def super_admin(**fields: Any) -> User:
    fields.setdefault("name", "Sam Super")
    return make_user(None, role="", platform_role="super_admin", **fields)


def admin(*grants: str, **fields: Any) -> User:
    return make_user(None, role="", platform_role="admin", staff_permissions=list(grants), **fields)


def admin_user(*grants: str, **fields: Any) -> User:
    return make_user(
        None, role="", platform_role="admin_user", staff_permissions=list(grants), **fields
    )


def reload(user: User) -> User:
    with scoped(Scope(kind="platform")):
        return User.objects.get(pk=user.pk)


def platform(model: Any = AuditLog, **filters: Any) -> list[Any]:
    with scoped(Scope(kind="platform")):
        return list(model.objects.filter(**filters))


@pytest.fixture
def sa(signed_in: SignIn) -> Client:
    return signed_in(super_admin())


# --- List and search ---


def test_list_is_ordered_by_name_and_hides_super_admins_from_others(
    signed_in: SignIn,
) -> None:
    super_admin(name="Zed Super")
    admin("dashboard.view", name="Bea Admin")
    admin_user(name="Al User", is_active=False)
    admin_user(name="Gone User", is_deleted=True)
    make_user(make_org(), name="Client Person")
    viewer = admin_user("role_management.view", name="Cy Viewer")

    rows = signed_in(viewer).get(USERS).json()

    assert [row["name"] for row in rows] == ["Al User", "Bea Admin", "Cy Viewer"]
    assert rows[1]["permissions"] == ["dashboard.view"]


def test_super_admin_rows_show_every_key(sa: Client) -> None:
    rows = sa.get(USERS).json()

    assert [row["role"] for row in rows] == ["super_admin"]
    assert rows[0]["permissions"] == list(STAFF_PERMISSIONS)


def test_list_needs_role_management_view(signed_in: SignIn) -> None:
    assert signed_in(admin("dashboard.view")).get(USERS).status_code == 403
    assert signed_in(make_user(make_org(), role="org_admin")).get(USERS).status_code == 403


def test_staff_search_finds_growlity_people_without_a_role(signed_in: SignIn) -> None:
    org = make_org()
    found = make_user(org, name="Gita Staff", email="gita@growlity.example")
    make_user(org, name="Gone", email="gone@growlity.example", is_deleted=True)
    make_user(org, name="Off", email="off@growlity.example", is_active=False)
    make_user(org, name="Outsider", email="out@acme.example")
    admin_user(name="Has Role", email="role@growlity.example")
    client = signed_in(admin(*MANAGER_GRANTS))

    rows = client.get(SEARCH).json()
    by_q = client.get(SEARCH, {"q": "gita"}).json()

    assert [row["id"] for row in rows] == [str(found.id)]
    assert [row["name"] for row in by_q] == ["Gita Staff"]


def test_staff_search_needs_manage(signed_in: SignIn) -> None:
    client = signed_in(admin("role_management.view"))

    assert client.get(SEARCH).status_code == 403


# --- Create ---


def test_super_admin_creates_an_admin_user_with_chosen_access(
    sa: Client, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    grants = list(DEFAULT_GRANTS["admin_user"])

    with django_capture_on_commit_callbacks(execute=True):
        response = post_json(
            sa,
            CREATE,
            {
                "name": " Ada New ",
                "email": " Ada@Growlity.example ",
                "roleKey": "admin_user",
                "permissions": [*grants, "users.view", "not.a.key"],
            },
        )

    assert response.status_code == 200
    [user] = platform(User, email="ada@growlity.example")
    assert response.json()["result"] == {
        "userId": str(user.id),
        "roleKey": "admin_user",
        "mailSent": True,
    }
    assert user.name == "Ada New"
    assert user.org_id is None
    assert user.platform_role == "admin_user"
    assert user.status == AccountStatus.INVITED
    assert user.staff_permissions == grants
    assert re.search(r"/invitation/\S+", str(mail.outbox[0].body))
    [entry] = platform(action="insert")
    assert entry.module == "platform_users"
    assert entry.org_id is None
    assert entry.summary == "Added platform user Ada New"


def test_others_create_without_access(signed_in: SignIn) -> None:
    client = signed_in(admin(*MANAGER_GRANTS))

    post_json(
        client,
        CREATE,
        {
            "name": "Ada",
            "email": "ada@growlity.example",
            "roleKey": "admin_user",
            "permissions": ["users.view"],
        },
    )

    assert platform(User, email="ada@growlity.example")[0].staff_permissions == []


@pytest.mark.parametrize(
    "body",
    [
        {"name": " ", "email": "a@growlity.example", "roleKey": "admin_user"},
        {"name": "Ada", "email": "not-an-email", "roleKey": "admin_user"},
        {"name": "Ada", "email": "a@growlity.example", "roleKey": "admin"},
    ],
)
def test_create_refuses_anything_but_an_admin_user(sa: Client, body: dict[str, Any]) -> None:
    response = post_json(sa, CREATE, body)

    assert response.status_code == 400
    assert response.json()["detail"] == "This form can create Admin User platform accounts only"


def test_create_refuses_a_used_email(sa: Client) -> None:
    make_user(make_org(), email="ada@growlity.example", is_deleted=True)

    response = post_json(
        sa, CREATE, {"name": "Ada", "email": "ada@growlity.example", "roleKey": "admin_user"}
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Existing platform users are read-only; use a new email"


# --- Give existing staff access ---


def test_add_staff_gives_admin_user_access_and_mails(
    sa: Client, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    org = make_org()
    person = make_user(org, email="gita@growlity.example", name="Gita Staff")

    with django_capture_on_commit_callbacks(execute=True):
        response = post_json(
            sa,
            ADD,
            {"userId": str(person.id), "roleKey": "admin_user", "permissions": ["users.view"]},
        )

    assert response.status_code == 200
    saved = reload(person)
    assert saved.platform_role == "admin_user"
    assert saved.staff_permissions == ["users.view"]
    assert saved.org_id == org.id
    assert saved.check_password("Sup3r-secret!")
    [sent] = mail.outbox
    assert sent.subject == "Admin Access Granted"
    assert "Your password has not changed." in sent.body
    assert platform(action="insert")[0].summary == "Added platform user Gita Staff"


@pytest.mark.parametrize(
    ("make_person", "role_key", "status", "message"),
    [
        (
            lambda: make_user(make_org(), email="g@growlity.example"),
            "admin",
            400,
            "Pick a Growlity staff member to add as Admin User",
        ),
        (
            lambda: make_user(make_org(), email="out@acme.example"),
            "admin_user",
            404,
            "Growlity staff member not found",
        ),
        (
            lambda: make_user(make_org(), email="g@growlity.example", is_active=False),
            "admin_user",
            404,
            "Growlity staff member not found",
        ),
        (
            lambda: admin_user(email="g@growlity.example"),
            "admin_user",
            409,
            "This person already has a Growlity role",
        ),
    ],
)
def test_add_staff_rules(
    sa: Client, make_person: Callable[[], User], role_key: str, status: int, message: str
) -> None:
    person = make_person()

    response = post_json(sa, ADD, {"userId": str(person.id), "roleKey": role_key})

    assert response.status_code == status
    assert response.json()["detail"] == message


# --- Rename and remove ---


def test_rename_an_admin_user(sa: Client) -> None:
    person = admin_user(name="Old Name")

    response = post_json(sa, RENAME, {"userId": str(person.id), "name": "  New Name "})

    assert response.status_code == 200
    assert reload(person).name == "New Name"
    [entry] = platform(action="update")
    assert entry.summary == "Updated platform user New Name"


def test_rename_rules(sa: Client) -> None:
    other_admin = admin()

    blank = post_json(sa, RENAME, {"userId": str(admin_user().id), "name": "  "})
    read_only = post_json(sa, RENAME, {"userId": str(other_admin.id), "name": "New"})

    assert blank.status_code == 400
    assert blank.json()["detail"] == "A valid name is required"
    assert read_only.status_code == 404
    assert read_only.json()["detail"] == "Only platform Admin User accounts can be edited"


def test_removing_a_staff_only_admin_user_deletes_the_account(sa: Client) -> None:
    person = admin_user(email="bye@growlity.example", name="Bye User")

    response = post_json(sa, REMOVE, {"userId": str(person.id)})

    assert response.json()["result"] == {"outcome": "deleted"}
    saved = reload(person)
    assert saved.is_deleted
    assert not saved.is_active
    assert saved.platform_role == ""
    assert re.fullmatch(r"[A-Za-z0-9]{5}bye@growlity\.example", saved.email)
    assert platform(action="delete")[0].summary == "Removed platform user Bye User"


def test_removing_an_admin_user_with_an_org_keeps_their_login(sa: Client) -> None:
    org = make_org()
    person = make_user(
        org, platform_role="admin_user", staff_permissions=["users.view"], email="k@growlity.ex"
    )

    response = post_json(sa, REMOVE, {"userId": str(person.id)})

    assert response.json()["result"] == {"outcome": "access_removed"}
    saved = reload(person)
    assert (saved.platform_role, saved.staff_permissions, saved.is_deleted) == ("", [], False)
    assert saved.email == "k@growlity.ex"


def test_only_admin_users_can_be_removed(sa: Client) -> None:
    response = post_json(sa, REMOVE, {"userId": str(admin().id)})

    assert response.status_code == 404
    assert response.json()["detail"] == "Only platform Admin User accounts can be deleted"


# --- Access ---


def test_super_admin_replaces_access_and_the_change_is_audited(signed_in: SignIn) -> None:
    editor = super_admin()
    person = admin("dashboard.view", "users.view", name="Bea Admin")
    client = signed_in(editor)

    response = post_json(
        client,
        ACCESS,
        {"userId": str(person.id), "permissions": ["users.view", "audit_logs.view", "users.view"]},
    )

    assert response.status_code == 200
    assert response.json()["result"]["permissions"] == ["users.view", "audit_logs.view"]
    saved = reload(person)
    assert saved.staff_permissions == ["users.view", "audit_logs.view"]
    assert saved.staff_permissions_updated_by == editor.id
    [entry] = platform(module="roles")
    assert entry.action == "update"
    assert entry.org_id is None
    assert entry.summary == "Granted audit_logs.view · removed dashboard.view for Bea Admin"
    assert entry.old_data == {"dashboard.view": True, "users.view": True}
    assert entry.new_data == {"users.view": True, "audit_logs.view": True}


def test_new_access_applies_on_the_next_request(signed_in: SignIn) -> None:
    person = admin("dashboard.view")
    person_client = Client(enforce_csrf_checks=True)
    with scoped(Scope(kind="auth")):
        person_client.force_login(person)
    sa_client = signed_in(super_admin())
    assert person_client.get(USERS).status_code == 403

    post_json(
        sa_client, ACCESS, {"userId": str(person.id), "permissions": ["role_management.view"]}
    )

    assert person_client.get(USERS).status_code == 200


def test_only_super_admin_changes_access(signed_in: SignIn) -> None:
    client = signed_in(admin(*MANAGER_GRANTS))

    response = post_json(
        client, ACCESS, {"userId": str(admin_user().id), "permissions": ["users.view"]}
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Only Super Admin can change a person's access"


@pytest.mark.parametrize("permissions", [["users.view", "made.up"], "users.view", None, [1]])
def test_access_must_be_a_list_of_known_keys(sa: Client, permissions: Any) -> None:
    response = post_json(sa, ACCESS, {"userId": str(admin().id), "permissions": permissions})

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid permission list"


@pytest.mark.parametrize(
    "make_target",
    [super_admin, lambda: make_user(make_org()), lambda: admin(is_deleted=True)],
    ids=["super_admin", "client_user", "deleted_admin"],
)
def test_only_admin_and_admin_user_access_is_editable(
    sa: Client, make_target: Callable[[], User]
) -> None:
    response = post_json(sa, ACCESS, {"userId": str(make_target().id), "permissions": []})

    assert response.status_code == 404
    assert response.json()["detail"] == "Only Admin and Admin User access can be edited"
