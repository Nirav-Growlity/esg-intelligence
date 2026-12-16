"""GHG Protocol C1 to C15 reads (entries.md E1, E9 to E12 for C codes, ADR 0019): the grid by
methodology, the "3-ghg" menu, revisions under `ghg_protocol_entries`, the category metadata
and the factor pick of the validate endpoint. C and Q rows share `ghg_entry`; every read keeps
to one family by code, never by scope."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from django.test import Client

from accounts.models import User
from factors.models import FactorYearSet
from orgs.models import Organization
from sites.models import Site
from tests.conftest import post_json
from tests.factories import make_entry, make_org, make_site, make_user
from tests.protocol_factories import (
    C1_FACTORS,
    C6_FACTORS,
    YEAR,
    c1_average,
    c1_supplier,
    c6_air,
    make_protocol_entry,
    methodology_options,
    publish_protocol,
)
from tests.test_entries_operations import disable, op

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
ENTRIES = "/api/v1/ghg/entries"
QUESTIONS = "/api/v1/ghg/questions"
REVISIONS = "/api/v1/ghg/revisions"
METADATA = "/api/v1/ghg/protocol/metadata"
SLUGS = [
    "purchased-goods-services",
    "capital-goods",
    "fuel-energy-activities",
    "upstream-transportation-distribution",
    "waste-generated-in-operations",
    "business-travel",
    "employee-commuting",
    "upstream-leased-assets",
    "downstream-transportation-distribution",
    "processing-of-sold-products",
    "use-of-sold-products",
    "end-of-life-treatment",
    "downstream-leased-assets",
    "franchises",
    "investments",
]


@pytest.fixture
def org() -> Organization:
    return make_org(maker_checker_enabled=True)


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org)


@pytest.fixture
def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


@pytest.fixture
def client(signed_in: SignIn, admin: User) -> Client:
    return signed_in(admin)


def grid(client: Client, site: Site, code: str, **query: Any) -> Any:
    extra = "".join(f"&{k}={v}" for k, v in query.items())
    url = f"{ENTRIES}?siteId={site.pk}&questionCode={code}&month=1&year={YEAR}{extra}"
    return client.get(url)


def menu(client: Client, site: Site, scope: str) -> Any:
    return client.get(f"{QUESTIONS}?scope={scope}&siteId={site.pk}&year={YEAR}&month=1")


def supplier_info() -> dict[str, Any]:
    return {**c1_supplier(), "emissions": Decimal("0.25")}


# The grid (E1)


def test_the_grid_lists_a_categorys_rows_and_filters_by_methodology(
    client: Client, org: Organization, site: Site
) -> None:
    average = make_protocol_entry(org, site)
    supplier = make_protocol_entry(org, site, info=supplier_info(), emission=Decimal("0.25"))
    make_protocol_entry(org, site, question_code="C2")
    make_entry(org, site, month=1, year=YEAR)

    response = grid(client, site, "C1")
    assert response.status_code == 200, response.content
    assert [i["id"] for i in response.json()["items"]] == [str(supplier.pk), str(average.pk)]
    assert response.json()["items"][1]["emission"] == "0.0025"
    [only] = grid(client, site, "c1", methodology="average_data_method").json()["items"]
    assert only["id"] == str(average.pk)
    assert only["questionCode"] == "C1"
    # A Q code ignores the methodology, as today's grid only filters C categories.
    assert len(grid(client, site, "Q2", methodology="average_data_method").json()["items"]) == 1


def test_the_grid_checks_the_protocol_feature(
    client: Client, org: Organization, site: Site
) -> None:
    disable(org, "ghg.scope3.protocol")
    response = grid(client, site, "C1")
    assert response.status_code == 403
    assert response.json()["detail"] == "Feature unavailable"


def test_another_orgs_c_rows_stay_out_of_the_grid(signed_in: SignIn, site: Site) -> None:
    other = make_org()
    make_protocol_entry(other, make_site(other))
    outsider = signed_in(make_user(other, role="org_admin"))
    assert grid(outsider, site, "C1").status_code == 404


# The menu (E11)


def test_the_ghg_protocol_menu_lists_the_categories_with_filled_markers(
    client: Client, org: Organization, site: Site
) -> None:
    make_protocol_entry(org, site, info=supplier_info(), emission=Decimal("0.25"))
    make_protocol_entry(org, site, question_code="C2", info={"status": "skipped"}, emission=None)
    response = menu(client, site, "3-ghg")
    assert response.status_code == 200, response.content
    body = response.json()
    assert [q["code"] for q in body["questions"]] == [f"C{n}" for n in range(1, 16)]
    assert [q["slug"] for q in body["questions"]] == SLUGS
    # Filled by a row of any methodology; a skip counts as answered only.
    assert [q["code"] for q in body["questions"] if q["filled"]] == ["C1"]
    assert body["progress"] == {"answered": 2, "total": 15}


def test_the_menu_splits_the_families_by_code_not_by_scope(
    client: Client, org: Organization, site: Site
) -> None:
    # A row counts in its code's menu whatever scope it was stored with.
    make_protocol_entry(org, site, scope="3")
    make_entry(org, site, question_code="Q6", scope="3-ghg", month=1, year=YEAR)
    defra = menu(client, site, "3").json()
    protocol = menu(client, site, "3-ghg").json()
    assert defra["progress"]["answered"] == 1
    assert [q["code"] for q in defra["questions"] if q["filled"]] == ["Q6"]
    assert protocol["progress"]["answered"] == 1
    assert [q["code"] for q in protocol["questions"] if q["filled"]] == ["C1"]


def test_the_ghg_protocol_menu_needs_its_feature(
    client: Client, org: Organization, site: Site
) -> None:
    disable(org, "ghg.scope3.protocol")
    assert menu(client, site, "3-ghg").status_code == 403


def test_c_rows_never_mark_a_defra_scope(client: Client, org: Organization, site: Site) -> None:
    make_protocol_entry(org, site)
    for scope in ("1", "2", "3"):
        body = menu(client, site, scope).json()
        assert body["progress"]["answered"] == 0
        assert not any(q["filled"] for q in body["questions"])


# Revisions (E9, E10)


@pytest.fixture
def c1() -> FactorYearSet:
    return publish_protocol("C1", C1_FACTORS)


def created(client: Client, site: Site, payload: dict[str, Any]) -> str:
    body = {
        "siteId": str(site.pk),
        "month": 1,
        "year": YEAR,
        "questionCode": "C1",
        "formPayload": payload,
    }
    response = op(client, "create_entry", body)
    assert response.status_code == 200, response.content
    entry_id: str = response.json()["result"]["entries"][0]["id"]
    return entry_id


def test_an_entrys_revisions_are_found_with_its_c_code(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    entry_id = created(client, site, c1_average())
    response = client.get(f"{ENTRIES}/{entry_id}/revisions?questionCode=C1")
    assert response.status_code == 200, response.content
    [revision] = response.json()["revisions"]
    assert (revision["action"], revision["entryId"]) == ("insert", entry_id)
    # Without a C code the lookup stays with the DEFRA rows, as today's table choice does.
    assert client.get(f"{ENTRIES}/{entry_id}/revisions").status_code == 404
    q_row = make_entry(org, site)
    assert client.get(f"{ENTRIES}/{q_row.pk}/revisions?questionCode=C1").status_code == 404


def test_question_revisions_filter_a_category_by_methodology(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    average = created(client, site, c1_average())
    supplier = created(client, site, c1_supplier())
    base = f"{REVISIONS}?questionCode=C1&month=1&year={YEAR}&siteId={site.pk}"

    every = client.get(base).json()
    assert every["total"] == 2
    assert {r["entryId"] for r in every["revisions"]} == {average, supplier}
    narrowed = client.get(f"{base}&methodology=supplier_specific_method").json()
    assert [r["entryId"] for r in narrowed["revisions"]] == [supplier]
    assert client.get(f"{base}&methodology=hybrid_method").json()["total"] == 0


def test_question_revisions_keep_to_the_family(
    client: Client, org: Organization, site: Site, c1: FactorYearSet
) -> None:
    created(client, site, c1_average())
    q_base = f"{REVISIONS}?questionCode=Q2&month=1&year={YEAR}&siteId={site.pk}"
    assert client.get(q_base).json()["total"] == 0
    disable(org, "ghg.scope3.protocol")
    c_base = f"{REVISIONS}?questionCode=C1&month=1&year={YEAR}&siteId={site.pk}"
    assert client.get(c_base).status_code == 403


# Category metadata (E12)


def test_metadata_lists_the_categories_of_the_year_with_their_methodologies(
    client: Client,
) -> None:
    c1 = publish_protocol("C1", C1_FACTORS)
    methodology_options(c1, ["average_data_method", "spend_based_method"])
    publish_protocol("C6", C6_FACTORS)
    publish_protocol("C6", C6_FACTORS, year=2025)

    response = client.get(METADATA)
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["message"] is None
    assert [c["id"] for c in body["categories"]] == ["C1", "C6"]
    first = body["categories"][0]
    assert first["title"] == "Purchased goods and services"
    assert [m["value"] for m in first["methodologies"]] == [
        "average_data_method",
        "spend_based_method",
    ]
    assert body["categories"][1]["methodologies"] == []
    assert [c["id"] for c in client.get(f"{METADATA}?year=2025").json()["categories"]] == ["C6"]


@pytest.mark.parametrize("year", ["2019", "2027", "abc"])
def test_metadata_for_a_year_without_categories(client: Client, year: str) -> None:
    publish_protocol("C1", C1_FACTORS)
    response = client.get(f"{METADATA}?year={year}")
    assert response.status_code == 200
    assert response.json() == {"categories": [], "message": "No categories found for this year"}


def test_metadata_needs_a_signed_in_user(api: Client) -> None:
    assert api.get(METADATA).status_code == 401


# The validate endpoint's factor pick for C codes


def validate_url(code: str) -> str:
    return f"/api/v1/ghg/forms/ghgp/{code}/validate"


def test_validate_picks_the_factor_of_the_methodologys_unit_field(client: Client) -> None:
    publish_protocol("C6", C6_FACTORS)
    response = post_json(client, validate_url("C6"), {"year": YEAR, "values": c6_air()})
    assert response.status_code == 200, response.content
    assert response.json() == {
        "errors": {},
        "factor": {
            "factor": "0.2",
            "sourceKey": "defra",
            "sourceLabel": "DEFRA",
            "unitLabel": "passenger.km",
        },
        "factorError": None,
    }


def test_validate_has_no_factor_for_typed_values(client: Client) -> None:
    publish_protocol("C1", C1_FACTORS)
    response = post_json(client, validate_url("C1"), {"year": YEAR, "values": c1_supplier()})
    assert response.json() == {"errors": {}, "factor": None, "factorError": None}


def test_validate_answers_the_lookup_message(client: Client) -> None:
    publish_protocol("C1", C1_FACTORS)
    values = c1_average(type="x", loop="y")
    response = post_json(client, validate_url("C1"), {"year": YEAR, "values": values})
    assert response.json() == {
        "errors": {},
        "factor": None,
        "factorError": "Emission factor not found for key: x.y",
    }
