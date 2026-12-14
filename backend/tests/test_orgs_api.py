"""Organization reads (organizations.md, "Screens"; permissions.md, "Feature flags")."""

from collections.abc import Callable
from typing import Any

import pytest
from django.test import Client

from accounts.models import User
from orgs import features
from orgs.models import FeatureAccess
from tenancy.scope import scoped
from tests.factories import make_org, make_user, org_scope

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
LIST = "/api/v1/orgs/list"


def super_admin() -> User:
    return make_user(None, role="", platform_role="super_admin")


def viewer(*grants: str) -> User:
    return make_user(None, role="", platform_role="admin_user", staff_permissions=list(grants))


def codes(response: Any) -> list[str]:
    return [row["orgCode"] for row in response.json()["items"]]


# Staff list


def test_list_is_newest_first_with_user_counts(signed_in: SignIn) -> None:
    older = make_org(org_code="OLDER1")
    newer = make_org(org_code="NEWER1")
    make_user(older)
    make_user(older)
    make_user(older, is_deleted=True)
    make_org(org_code="GONE01", is_deleted=True)
    client = signed_in(viewer("organizations.view"))

    response = client.get(LIST)

    assert response.status_code == 200
    body = response.json()
    assert codes(response) == ["NEWER1", "OLDER1"]
    assert body["total"] == 2
    rows = {row["orgCode"]: row for row in body["items"]}
    assert rows["OLDER1"]["usersCount"] == 2
    assert rows["OLDER1"]["sitesCount"] == 0
    assert rows["NEWER1"]["id"] == str(newer.id)


def test_list_shows_the_org_admin_contact(signed_in: SignIn) -> None:
    org = make_org(org_code="ADMIN1")
    make_user(org, role="org_admin", name="Asha Rao", email="asha@x.example", mobile="9876543210")
    client = signed_in(viewer("organizations.view"))

    row = client.get(LIST).json()["items"][0]

    assert (row["adminName"], row["adminEmail"], row["adminMobile"]) == (
        "Asha Rao",
        "asha@x.example",
        "9876543210",
    )


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("plan=basic", ["BASIC1"]),
        ("country=KE", ["KENYA1"]),
        ("search=nairobi", ["KENYA1"]),
        ("search=kenya", ["KENYA1"]),
        ("search=basic1", ["BASIC1"]),
        ("search=calendar", ["KENYA1"]),
        ("search=premium", ["KENYA1"]),
        ("search=widgets", ["BASIC1"]),
    ],
)
def test_list_filters(signed_in: SignIn, query: str, expected: list[str]) -> None:
    make_org(org_code="BASIC1", subscription="basic", about="Widgets")
    make_org(
        org_code="KENYA1",
        country="KE",
        city="Nairobi",
        subscription="premium",
        measurement_year="Calendar Year",
    )
    client = signed_in(viewer("organizations.view"))

    assert codes(client.get(f"{LIST}?{query}")) == expected


def test_list_pages_by_25_or_all(signed_in: SignIn) -> None:
    for n in range(27):
        make_org(org_code=f"PAGE{n:02d}")
    client = signed_in(viewer("organizations.view"))

    first = client.get(LIST).json()
    second = client.get(f"{LIST}?page=2").json()
    everything = client.get(f"{LIST}?pageSize=all").json()

    assert (len(first["items"]), len(second["items"]), first["total"]) == (25, 2, 27)
    assert len(everything["items"]) == 27


def test_list_needs_the_view_grant(signed_in: SignIn) -> None:
    client = signed_in(viewer("dashboard.view"))

    response = client.get(LIST)

    assert response.status_code == 403


def test_client_users_cannot_list_orgs(signed_in: SignIn) -> None:
    client = signed_in(make_user(make_org(), role="org_admin"))

    assert client.get(LIST).status_code == 403


# Detail


def test_member_reads_own_org(signed_in: SignIn) -> None:
    org = make_org(company_name="Green Works")
    client = signed_in(make_user(org, role="user"))

    response = client.get(f"/api/v1/orgs/{org.id}")

    assert response.status_code == 200
    assert response.json()["companyName"] == "Green Works"


@pytest.mark.parametrize(
    ("role", "has_org_admin", "can_edit"),
    [
        ("org_admin", True, True),
        ("owner", True, False),
        ("manager", True, False),
        ("owner", False, True),
        ("manager", False, True),
        ("user", False, False),
    ],
)
def test_detail_says_whether_the_member_can_edit_it(
    signed_in: SignIn, role: str, has_org_admin: bool, can_edit: bool
) -> None:
    org = make_org()
    if has_org_admin and role != "org_admin":
        make_user(org, role="org_admin")
    client = signed_in(make_user(org, role=role))

    assert client.get(f"/api/v1/orgs/{org.id}").json()["canEdit"] is can_edit


def test_detail_is_not_editable_while_logged_in_as(signed_in: SignIn) -> None:
    org = make_org()
    client = signed_in(make_user(org, role="org_admin"), as_staff=super_admin())

    assert client.get(f"/api/v1/orgs/{org.id}").json()["canEdit"] is False


def test_member_cannot_read_another_org(signed_in: SignIn) -> None:
    org, other = make_org(), make_org()
    client = signed_in(make_user(org, role="org_admin"))

    response = client.get(f"/api/v1/orgs/{other.id}")

    assert response.status_code == 404


def test_staff_with_view_read_any_org(signed_in: SignIn) -> None:
    org = make_org(company_name="Green Works")

    assert (
        signed_in(viewer("organizations.view")).get(f"/api/v1/orgs/{org.id}").json()["companyName"]
        == "Green Works"
    )


def test_staff_without_view_cannot_read_an_org(signed_in: SignIn) -> None:
    org = make_org()

    assert signed_in(viewer("dashboard.view")).get(f"/api/v1/orgs/{org.id}").status_code == 403


def test_deleted_org_is_not_found(signed_in: SignIn) -> None:
    org = make_org(is_deleted=True)

    assert signed_in(super_admin()).get(f"/api/v1/orgs/{org.id}").status_code == 404


# Own feature states


def test_org_admin_sees_the_org_matrix(signed_in: SignIn) -> None:
    org = make_org(subscription="enterprise")
    client = signed_in(make_user(org, role="org_admin"))

    states = client.get("/api/v1/orgs/features").json()["states"]

    assert states["decarbonization"] == "enabled"
    assert states["kpi_monitoring"] == "enabled"
    assert states["supplier_assessment.text_translation"] == "hidden"


def test_other_roles_lose_org_admin_features(signed_in: SignIn) -> None:
    org = make_org(subscription="enterprise")
    client = signed_in(make_user(org, role="manager"))

    states = client.get("/api/v1/orgs/features").json()["states"]

    assert states["decarbonization"] == "hidden"
    assert states["decarbonization.targets"] == "hidden"
    assert states["dashboards.social.csr_local"] == "hidden"
    assert states["kpi_monitoring"] == "hidden"
    assert states["ghg.scope1"] == "enabled"


def test_states_are_effective_down_the_tree(signed_in: SignIn) -> None:
    org = make_org(subscription="basic")
    client = signed_in(make_user(org, role="org_admin"))

    states = client.get("/api/v1/orgs/features").json()["states"]

    assert states["esg_data"] == "locked"
    assert states["esg_data.corporate.social"] == "locked"


def test_saved_rows_drive_own_states(signed_in: SignIn) -> None:
    org = make_org(subscription="custom")
    with scoped(org_scope(org)):
        features.save(org, {**dict.fromkeys(features.KEYS, "enabled"), "ghg": "hidden"}, None)
    client = signed_in(make_user(org, role="org_admin"))

    states = client.get("/api/v1/orgs/features").json()["states"]

    assert states["ghg.scope1"] == "hidden"


def test_staff_without_an_org_have_no_own_states(signed_in: SignIn) -> None:
    assert signed_in(super_admin()).get("/api/v1/orgs/features").status_code == 403


# Staff matrix editor


def test_matrix_for_a_new_org_is_the_plan_preset(signed_in: SignIn) -> None:
    client = signed_in(viewer("organizations.create"))

    body = client.get("/api/v1/orgs/feature-matrix?plan=pro&scope3=defra").json()

    assert body["states"] == features.plan_presets("pro", "defra")
    assert [node["key"] for node in body["catalog"]][:2] == ["ghg", "organization_frameworks"]
    assert body["catalog"][0]["label"] == "GHG Emission"


def test_matrix_for_an_org_shows_saved_rows(signed_in: SignIn) -> None:
    org = make_org(subscription="custom")
    saved = {**dict.fromkeys(features.KEYS, "enabled"), "esg_score": "locked"}
    with scoped(org_scope(org)):
        features.save(org, saved, None)
    client = signed_in(viewer("organizations.update"))

    states = client.get(f"/api/v1/orgs/feature-matrix?org={org.id}").json()["states"]

    assert states["esg_score"] == "locked"


def test_matrix_for_another_plan_ignores_saved_rows(signed_in: SignIn) -> None:
    org = make_org(subscription="custom")
    with scoped(org_scope(org)):
        features.save(org, {**dict.fromkeys(features.KEYS, "enabled"), "esg_score": "locked"}, None)
    client = signed_in(viewer("organizations.update"))

    states = client.get(f"/api/v1/orgs/feature-matrix?org={org.id}&plan=basic").json()["states"]

    assert states == features.plan_presets("basic", org.scope_3_selection)


def test_old_partial_matrix_is_filled(signed_in: SignIn) -> None:
    org = make_org(subscription="enterprise")
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key="esg_score", state="locked")
    client = signed_in(viewer("organizations.update"))

    states = client.get(f"/api/v1/orgs/feature-matrix?org={org.id}").json()["states"]

    assert set(states) == set(features.KEYS)
    assert states["esg_score"] == "locked"
    assert states["organization_frameworks.gri"] == "enabled"
    assert states["ghg"] == "enabled"


@pytest.mark.parametrize(
    ("grants", "status"),
    [
        (("organizations.create",), 200),
        (("organizations.update",), 200),
        (("organizations.view",), 403),
        (("organizations.view", "organizations.delete"), 403),
    ],
)
def test_matrix_needs_the_create_or_update_grant(
    signed_in: SignIn, grants: tuple[str, ...], status: int
) -> None:
    client = signed_in(viewer(*grants))

    assert client.get("/api/v1/orgs/feature-matrix?plan=pro").status_code == status


def test_matrix_is_closed_to_clients(signed_in: SignIn) -> None:
    client = signed_in(make_user(make_org(), role="org_admin"))

    assert client.get("/api/v1/orgs/feature-matrix?plan=pro").status_code == 403
