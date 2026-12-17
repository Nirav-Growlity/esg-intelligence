"""The org admin's users screen (permissions.md, "Org users")."""

from collections.abc import Callable
from typing import Any

import pytest
from django.core import mail
from django.test import Client

from accounts.models import User
from audit.models import AuditLog
from orgs.models import Organization
from sites.models import SiteAssignment
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import assign_sites, make_org, make_site, make_user
from tests.test_orgs_permissions import ACTORS

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
CREATE = "/api/v1/org_users/create"
UPDATE = "/api/v1/org_users/update"
DELETE = "/api/v1/org_users/delete"
LIST = "/api/v1/accounts/org_users"


@pytest.fixture
def org() -> Organization:
    return make_org()


@pytest.fixture
def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


@pytest.fixture
def client(signed_in: SignIn, admin: User) -> Client:
    return signed_in(admin)


def body(org: Organization, **over: Any) -> dict[str, Any]:
    return {
        "name": "Ravi Kumar",
        "email": "Ravi@Plant.example",
        "mobile": "9876543210",
        "designation": "Plant head",
        "role": "manager",
        "siteIds": [str(make_site(org).id)],
        **over,
    }


def platform_user(**filters: Any) -> User:
    with scoped(Scope(kind="platform")):
        return User.objects.get(**filters)


def sites_of(user: User) -> set[Any]:
    with scoped(Scope(kind="platform")):
        return set(SiteAssignment.objects.filter(user=user).values_list("site_id", flat=True))


def errors(response: Any) -> dict[str, str]:
    return {e["field"]: e["message"] for e in response.json()["errors"]}


def test_org_admin_invites_a_manager_with_sites(
    client: Client, org: Organization, django_capture_on_commit_callbacks: Any
) -> None:
    site_a, site_b = make_site(org), make_site(org)

    with django_capture_on_commit_callbacks(execute=True):
        response = post_json(client, CREATE, body(org, siteIds=[str(site_a.id), str(site_b.id)]))

    assert response.status_code == 200
    user = platform_user(email="ravi@plant.example")
    assert (user.org_id, user.role, user.status, user.is_active) == (
        org.pk,
        "manager",
        "invited",
        True,
    )
    assert not user.has_usable_password()
    assert sites_of(user) == {site_a.pk, site_b.pk}
    assert len(mail.outbox) == 1
    with scoped(Scope(kind="platform")):
        row = AuditLog.objects.get(action="create", module="org_users")
    assert row.summary == "Added user Ravi Kumar (Manager)"
    assert row.new_data is not None
    assert row.new_data["site_ids"] == sorted([str(site_a.id), str(site_b.id)])


def test_dry_run_creates_nobody_and_sends_nothing(
    client: Client, org: Organization, django_capture_on_commit_callbacks: Any
) -> None:
    with django_capture_on_commit_callbacks(execute=True):
        response = post_json(client, f"{CREATE}?dryRun=true", body(org))

    assert response.json()["result"] == {"id": None, "mailSent": None}
    assert len(mail.outbox) == 0
    with scoped(Scope(kind="platform")):
        assert not User.objects.filter(email="ravi@plant.example").exists()


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("role", "org_admin", "Invalid role specified."),
        ("role", "user", "Invalid role specified."),
        ("siteIds", [], "At least one site must be assigned to the user."),
        ("name", "", "Required"),
        ("name", "R", "Name is too short!"),
        ("name", "R" * 51, "Name is too long!"),
        ("email", "", "Required"),
        ("email", "not-an-email", "Invalid email"),
        ("mobile", "", "Required"),
        ("mobile", "98765", "Mobile number must be 10 digits"),
        ("mobile", "98765abcde", "Mobile number must be 10 digits"),
        ("designation", "", "Required"),
    ],
)
def test_create_field_rules(
    client: Client, org: Organization, field: str, value: Any, message: str
) -> None:
    response = post_json(client, CREATE, body(org, **{field: value}))

    assert response.status_code == 422
    assert errors(response)[field] == message


def test_an_email_already_used_anywhere_is_refused(client: Client, org: Organization) -> None:
    make_user(make_org(), email="ravi@plant.example")

    response = post_json(client, CREATE, body(org))

    assert (response.status_code, response.json()["detail"]) == (
        409,
        "A user with this email address already exists.",
    )


def test_user_limit(signed_in: SignIn) -> None:
    org = make_org(user_limit=2)
    admin = make_user(org, role="org_admin")
    make_user(org)

    response = post_json(signed_in(admin), CREATE, body(org))

    assert (response.status_code, response.json()["detail"]) == (
        400,
        "Please upgrade to add more.",
    )


@pytest.mark.parametrize("where", ["other_org", "deleted"])
def test_sites_must_belong_to_the_org(client: Client, org: Organization, where: str) -> None:
    site = make_site(make_org()) if where == "other_org" else make_site(org, status="deleted")

    response = post_json(client, CREATE, body(org, siteIds=[str(site.id)]))

    assert (response.status_code, response.json()["detail"]) == (
        422,
        "Select sites of your organization.",
    )


def test_a_locked_site_can_be_assigned(client: Client, org: Organization) -> None:
    site = make_site(org, status="locked")

    assert post_json(client, CREATE, body(org, siteIds=[str(site.id)])).status_code == 200


def test_update_changes_status_and_sites(client: Client, org: Organization) -> None:
    user = make_user(org, role="owner")
    old, new = make_site(org), make_site(org)
    assign_sites(user, old)

    response = post_json(
        client, UPDATE, {"id": str(user.id), "isActive": False, "siteIds": [str(new.id)]}
    )

    assert response.status_code == 200
    saved = platform_user(pk=user.pk)
    assert (saved.is_active, saved.role) == (False, "owner")
    assert sites_of(user) == {new.pk}
    with scoped(Scope(kind="platform")):
        row = AuditLog.objects.get(action="update", module="org_users")
    assert set(row.changed_fields or []) == {"is_active", "site_ids"}


def test_update_without_sites_keeps_them(client: Client, org: Organization) -> None:
    user, site = make_user(org), make_site(org)
    assign_sites(user, site)

    post_json(client, UPDATE, {"id": str(user.id), "isActive": True})

    assert sites_of(user) == {site.pk}


def test_update_with_no_sites_is_refused(client: Client, org: Organization) -> None:
    user = make_user(org)

    response = post_json(client, UPDATE, {"id": str(user.id), "isActive": True, "siteIds": []})

    assert errors(response)["siteIds"] == "At least one site must be assigned to the user."


def test_update_needs_a_real_status(client: Client, org: Organization) -> None:
    user = make_user(org)

    response = post_json(client, UPDATE, {"id": str(user.id), "isActive": "maybe"})

    assert response.status_code == 422


def test_the_org_admin_is_not_edited_here(client: Client, admin: User) -> None:
    response = post_json(client, UPDATE, {"id": str(admin.id), "isActive": False})

    assert (response.status_code, response.json()["detail"]) == (
        403,
        "Organization Admin details cannot be modified here.",
    )


def test_a_user_of_another_org_is_not_found(client: Client) -> None:
    stranger = make_user(make_org())

    for path, payload in (
        (UPDATE, {"id": str(stranger.id), "isActive": False}),
        (DELETE, {"id": str(stranger.id)}),
    ):
        response = post_json(client, path, payload)
        assert (response.status_code, response.json()["detail"]) == (404, "User not found.")


def test_delete_frees_the_email(client: Client, org: Organization) -> None:
    user = make_user(org, email="gone@plant.example", name="Gone")

    response = post_json(client, DELETE, {"id": str(user.id)})

    assert response.status_code == 200
    saved = platform_user(pk=user.pk)
    assert (saved.is_deleted, saved.is_active) == (True, False)
    assert saved.email.endswith("gone@plant.example")
    assert saved.email != "gone@plant.example"
    with scoped(Scope(kind="platform")):
        assert AuditLog.objects.get(action="delete").summary == "Removed user Gone"


def test_the_org_admin_cannot_be_deleted(client: Client, admin: User) -> None:
    response = post_json(client, DELETE, {"id": str(admin.id)})

    assert response.status_code == 409


@pytest.mark.parametrize(
    ("actor", "status"),
    [
        ("org_admin", 200),
        ("owner", 403),
        ("manager", 403),
        ("user", 403),
        # Staff manage client users through the staff screens (users.*).
        ("super_admin", 403),
        ("admin", 403),
        # Login as acts as the org admin; a Super Admin impersonator may write.
        ("login_as", 200),
    ],
)
def test_org_user_matrix(signed_in: SignIn, actor: str, status: int) -> None:
    org = make_org()
    make_user(org, role="org_admin")
    with scoped(Scope(kind="platform")):
        user, impersonator = ACTORS[actor](org)
    client = signed_in(user, as_staff=impersonator)
    target = make_user(org)

    created = post_json(client, CREATE, body(org))
    updated = post_json(client, UPDATE, {"id": str(target.id), "isActive": False})
    deleted = post_json(client, DELETE, {"id": str(target.id)})

    assert {created.status_code, updated.status_code, deleted.status_code} == {status}


def test_list_shows_assigned_sites_and_the_user_limit(signed_in: SignIn) -> None:
    org = make_org(user_limit=7)
    admin = make_user(org, role="org_admin")
    manager, site = make_user(org), make_site(org)
    assign_sites(manager, site)

    page = signed_in(admin).get(LIST).json()

    rows = {row["id"]: row for row in page["items"]}
    assert rows[str(manager.id)]["sites"] == [{"id": str(site.id), "name": site.name}]
    assert rows[str(admin.id)]["sites"] == []
    assert (page["userLimit"], page["usersCount"]) == (7, 2)


def test_list_leaves_out_deleted_sites_so_an_edit_still_saves(
    signed_in: SignIn, org: Organization
) -> None:
    admin = make_user(org, role="org_admin")
    manager, kept, gone = make_user(org), make_site(org), make_site(org, status="deleted")
    assign_sites(manager, kept, gone)
    client = signed_in(admin)

    [row] = [r for r in client.get(LIST).json()["items"] if r["id"] == str(manager.id)]
    site_ids = [site["id"] for site in row["sites"]]
    response = post_json(
        client, UPDATE, {"id": str(manager.id), "isActive": False, "siteIds": site_ids}
    )

    assert site_ids == [str(kept.id)]
    assert response.status_code == 200


def test_an_add_racing_another_for_the_same_email_answers_409(
    signed_in: SignIn, org: Organization, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = make_user(org, role="org_admin")
    make_user(make_org(), email="taken@example.test")
    # The other add commits after this one's check: only the unique index sees it.
    monkeypatch.setattr("accounts.operations.org_users.email_taken", lambda email: False)

    response = post_json(signed_in(admin), CREATE, body(org, email="Taken@example.test"))

    assert response.status_code == 409
    assert response.json()["detail"] == "A user with this email address already exists."
