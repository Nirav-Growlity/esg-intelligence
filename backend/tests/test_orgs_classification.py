"""Sector, sub-sector and industry (organizations.md, "Sector classification")."""

from collections.abc import Callable
from typing import Any

import pytest
from django.test import Client

from orgs import classification
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.conftest import post_form
from tests.factories import make_org, make_user
from tests.test_orgs_operations import CREATE, UPDATE, create_body, errors, update_body

SignIn = Callable[..., Client]
CHEMICALS = {
    "sector": "Manufacturing",
    "sub_sector": "Manufacture of chemicals and chemical products",
    "industry": "Manufacture of basic chemicals",
}


def reload(org: Organization) -> Organization:
    with scoped(Scope(kind="platform")):
        return Organization.objects.get(pk=org.pk)


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        (("Manufacturing", "Manufacture of food products"), ("C", "10")),
        (("  manufacturing ", ""), ("C", None)),
        (("C", "10"), ("C", "10")),
        (("3", "10"), ("C", "11")),
        # An older name lands on its section; an older sub-sector on the division it sits in.
        (("food_and_beverage", "Distilling, rectifying and blending of spirits"), ("C", "11")),
        (("manufacturing_heavy", "2029_other_chemical"), ("C", None)),
        (("ict", ""), ("J", None)),
        # An industry sent as the sub-sector lands on the division above it, as today.
        (("Manufacturing", "Manufacture of basic chemicals"), ("C", "20")),
        # An industry of another section is no sub-sector of this one.
        (("Construction", "Manufacture of basic chemicals"), ("F", None)),
        (("accommodation", ""), (None, None)),
        (("", ""), (None, None)),
    ],
)
def test_older_values_resolve_to_the_isic_list(
    stored: tuple[str, str], expected: tuple[str | None, str | None]
) -> None:
    found = classification.resolve(*stored)
    codes = (
        found.sector.code if found.sector else None,
        found.sub_sector.code if found.sub_sector else None,
    )
    assert codes == expected


def test_following_isic_needs_all_three_by_name_and_nested() -> None:
    sector, sub_sector, industry = CHEMICALS.values()
    assert classification.follows_isic(sector, sub_sector, industry)
    assert not classification.follows_isic("C", sub_sector, industry)
    assert not classification.follows_isic(sector, sub_sector, "")
    assert not classification.follows_isic(sector, "Manufacture of food products", industry)


@pytest.mark.django_db
def test_the_form_list_offers_the_isic_sections_only(signed_in: SignIn) -> None:
    client = signed_in(make_user(make_org()))
    rows = client.get("/api/v1/orgs/classifications").json()
    assert len([row for row in rows if not row["legacy"]]) == 22
    # The older sectors no section replaces, for the organizations still on them.
    assert {row["name"]: len(row["subSectors"]) for row in rows if row["legacy"]} == {
        "Wholesale, Services, Professionals": 0,
        "Finance, Legal, Consulting": 0,
        "Primary materials": 19,
        "Non-classified": 0,
    }
    manufacturing = next(row for row in rows if row["name"] == "Manufacturing")
    chemicals = next(s for s in manufacturing["subSectors"] if s["name"] == CHEMICALS["sub_sector"])
    assert CHEMICALS["industry"] in {i["name"] for i in chemicals["industries"]}
    names = [i["name"] for i in chemicals["industries"]]
    assert len(names) == len(set(names))


@pytest.mark.django_db
def test_the_form_list_needs_a_session(client: Client) -> None:
    assert client.get("/api/v1/orgs/classifications").status_code == 401


@pytest.mark.django_db
def test_a_save_stores_the_listed_names(signed_in: SignIn) -> None:
    client = signed_in(make_user(None, role="", platform_role="super_admin"))
    response = post_form(client, CREATE, create_body(sector="manufacturing", subSector="20"))
    assert response.status_code == 200
    with scoped(Scope(kind="platform")):
        org = Organization.objects.get(org_code="GRW001")
    assert (org.sector, org.sub_sector) == ("Manufacturing", CHEMICALS["sub_sector"])


@pytest.mark.django_db
def test_an_older_sector_is_kept_with_its_own_sub_sectors(signed_in: SignIn) -> None:
    org = make_org(sector="primary_materials", sub_sector="Aquaculture", industry="Fish farming")
    admin = signed_in(make_user(org, role="org_admin"))
    body = update_body(org, sector="Primary materials", subSector="Animal production")
    assert post_form(admin, UPDATE, body).status_code == 200
    saved = reload(org)
    assert (saved.sector, saved.sub_sector) == ("primary_materials", "Animal production")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("body", "field", "message"),
    [
        ({"sector": "accommodation"}, "sector", "Select a supported sector"),
        (
            {"sector": "Construction", "subSector": CHEMICALS["sub_sector"]},
            "subSector",
            "Select a supported sub sector belonging to the selected sector",
        ),
    ],
)
def test_a_value_off_the_list_is_refused(
    signed_in: SignIn, body: dict[str, Any], field: str, message: str
) -> None:
    client = signed_in(make_user(None, role="", platform_role="super_admin"))
    response = post_form(client, CREATE, create_body(**body))
    assert response.status_code == 422
    assert errors(response)[field] == message


@pytest.mark.django_db
def test_an_org_admin_sets_isic_once_and_then_only_staff_change_it(signed_in: SignIn) -> None:
    org = make_org(industry="1010")
    admin = signed_in(make_user(org, role="org_admin"))
    chosen = {
        "sector": CHEMICALS["sector"],
        "subSector": CHEMICALS["sub_sector"],
        "industry": CHEMICALS["industry"],
    }
    assert admin.get(f"/api/v1/orgs/{org.id}").json()["classification"]["locked"] is False
    assert post_form(admin, UPDATE, update_body(org, **chosen)).status_code == 200

    org = reload(org)
    assert admin.get(f"/api/v1/orgs/{org.id}").json()["classification"]["locked"] is True
    refused = post_form(admin, UPDATE, update_body(org, industry="Manufacture of fertilizers"))
    assert refused.status_code == 403
    # The rest of the profile still saves.
    assert post_form(admin, UPDATE, update_body(org, city="Mumbai")).status_code == 200
    assert (reload(org).industry, reload(org).city) == (CHEMICALS["industry"], "Mumbai")

    staff = signed_in(make_user(None, role="", platform_role="super_admin"))
    assert staff.get(f"/api/v1/orgs/{org.id}").json()["classification"]["locked"] is False
    corrected = update_body(
        reload(org), subscription="premium", industry="Manufacture of fertilizers"
    )
    assert post_form(staff, UPDATE, corrected).status_code == 200


@pytest.mark.django_db
def test_detail_shows_an_older_value_by_its_listed_name(signed_in: SignIn) -> None:
    org = make_org(sector="manufacturing_heavy", sub_sector="2029_other_chemical")
    shown = signed_in(make_user(org)).get(f"/api/v1/orgs/{org.id}").json()
    assert shown["sector"] == "manufacturing_heavy"
    assert shown["classification"] == {
        "sector": "Manufacturing",
        "subSector": "2029_other_chemical",
        "industry": "",
        "locked": False,
    }


@pytest.mark.django_db
def test_detail_names_an_unmapped_older_sector_and_an_industry_code(signed_in: SignIn) -> None:
    older = make_org(sector="finance_legal_consulting", sub_sector="")
    shown = signed_in(make_user(older)).get(f"/api/v1/orgs/{older.id}").json()
    assert shown["classification"]["sector"] == "Finance, Legal, Consulting"

    coded = make_org(sector="C", sub_sector="10", industry="1010")
    shown = signed_in(make_user(coded)).get(f"/api/v1/orgs/{coded.id}").json()
    assert shown["classification"]["industry"] == "Processing and preserving of meat"
