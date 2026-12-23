"""`GET /api/v1/dashboard/scope-summary` and `/site-summary` (ADR 0036): a site's Scope 1, 2 and 3
figures for a period, question by question."""

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from django.test import Client

from accounts.models import User
from orgs.models import FeatureAccess, Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.factories import assign_sites, make_org, make_site, make_user, org_scope
from tests.totals_factories import c_row, q_row

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
SCOPE_URL = "/api/v1/dashboard/scope-summary"
SITE_URL = "/api/v1/dashboard/site-summary"
CY_2025 = {"fromYear": 2025, "fromMonth": 1, "toYear": 2025, "toMonth": 12}
FY_2025 = {"fromYear": 2025, "fromMonth": 4, "toYear": 2026, "toMonth": 3}


@pytest.fixture
def org() -> Organization:
    return make_org(scope_3_selection="both")


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org, name="Pune Plant")


@pytest.fixture
def client(signed_in: SignIn, org: Organization) -> Client:
    return signed_in(admin(org))


def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


def scope_summary(client: Client, site: Site, scope: str, **query: Any) -> Any:
    return client.get(SCOPE_URL, {"siteId": str(site.pk), "scope": scope, **CY_2025, **query})


def site_summary(client: Client, site: Site, **query: Any) -> Any:
    return client.get(SITE_URL, {"siteId": str(site.pk), **CY_2025, **query})


def turn_off(org: Organization, key: str) -> None:
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key=key, state="disabled")


def problem(response: Any, status: int, detail: str) -> None:
    assert response.status_code == status
    assert response["Content-Type"] == "application/problem+json"
    assert response.json()["detail"] == detail


def by_code(body: Any) -> dict[str, Any]:
    return {c["code"]: c for c in body["categories"]}


def source(label: str, **info: Any) -> dict[str, Any]:
    return {"info": {"emissionSourceLabel": label, **info}}


# A scope's summary


def test_every_question_of_the_scope_is_listed_with_its_total_and_sources(
    client: Client, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q1", "10.5", month=1, **source("Defra v 1.0"))
    q_row(org, site, "Q1", "4.5", month=2, **source("Defra v 1.0"))
    q_row(org, site, "Q1", "5", month=2, **source("Custom"))
    q_row(org, site, "Q3", "30", month=3, **source("Defra v 1.0"))

    body = scope_summary(client, site, "1").json()

    assert body["siteName"] == "Pune Plant"
    assert float(body["total"]) == 50
    assert [c["code"] for c in body["categories"]] == ["Q1", "Q2", "Q3"]
    first = by_code(body)["Q1"]
    assert float(first["emission"]) == 20
    assert first["entryCount"] == 3
    assert [(s["name"], float(s["emission"])) for s in first["sources"]] == [
        ("Defra v 1.0", 15.0),
        ("Custom", 5.0),
    ]
    assert by_code(body)["Q2"] == {
        "code": "Q2",
        "emission": "0",
        "entryCount": 0,
        "sources": [],
        "methods": [],
    }


def test_a_source_is_named_by_the_first_of_its_label_source_type_and_origin(
    client: Client, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q2", "1", info={"emissionSourceLabel": None, "emissionSource": "defra"})
    q_row(org, site, "Q2", "2", info={"emissionSourceLabel": "null", "type": "petrol"})
    q_row(org, site, "Q2", "3", info={"source": "invoice"})
    # Nothing names this one: it counts in the total and is in no source.
    q_row(org, site, "Q2", "4", info={"unit": "litres"})

    row = by_code(scope_summary(client, site, "1").json())["Q2"]

    assert float(row["emission"]) == 10
    assert [(s["name"], float(s["emission"])) for s in row["sources"]] == [
        ("invoice", 3.0),
        ("petrol", 2.0),
        ("defra", 1.0),
    ]


def test_avoided_emissions_are_listed_in_scope_2_and_left_out_of_its_total(
    client: Client, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q4", "7")
    q_row(org, site, "Q19", "3")

    body = scope_summary(client, site, "2").json()

    assert float(body["total"]) == 7
    assert [c["code"] for c in body["categories"]] == ["Q4", "Q5", "Q19"]
    assert float(by_code(body)["Q19"]["emission"]) == 3
    january = body["years"][0]
    assert float(january["monthly"]["Q19"][0]) == 3
    assert float(january["total"][0]) == 7


def test_scope_3_defra_lists_its_13_questions(
    client: Client, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q17", "2")
    q_row(org, site, "Q6", "1")

    body = scope_summary(client, site, "3").json()

    assert [c["code"] for c in body["categories"]] == [f"Q{n}" for n in range(6, 19)]
    assert float(body["total"]) == 3
    assert body["previous"] is None


def test_a_protocol_category_takes_its_lowest_method_each_month(
    client: Client, org: Organization, site: Site
) -> None:
    c_row(org, site, "C1", "average_data_method", "10", month=1)
    c_row(org, site, "C1", "spend_based_method", "4", month=1)

    body = scope_summary(client, site, "3-ghg").json()

    assert [c["code"] for c in body["categories"]] == [f"C{n}" for n in range(1, 16)]
    assert float(body["total"]) == 4
    first = by_code(body)["C1"]
    assert first["sources"] == []
    assert first["entryCount"] == 2
    assert {(m["method"], float(m["emission"]), m["picked"]) for m in first["methods"]} == {
        ("average_data_method", 10.0, False),
        ("spend_based_method", 4.0, True),
    }


def test_months_outside_the_window_count_nowhere(
    client: Client, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q1", "1", year=2025, month=3)
    q_row(org, site, "Q1", "2", year=2025, month=4)
    q_row(org, site, "Q1", "4", year=2026, month=3)
    q_row(org, site, "Q1", "8", year=2026, month=4)

    body = scope_summary(client, site, "1", **FY_2025).json()

    assert float(body["total"]) == 6
    cells = {y["year"]: [float(v) for v in y["monthly"]["Q1"]] for y in body["years"]}
    assert cells == {2025: [0, 0, 0, 2] + [0] * 8, 2026: [0, 0, 4] + [0] * 9}


def test_only_approved_rows_count_while_maker_checker_is_on(signed_in: SignIn) -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    q_row(org, site, "Q1", "5", approval_status="approved")
    q_row(org, site, "Q1", "9", approval_status="review")

    assert float(scope_summary(signed_in(admin(org)), site, "1").json()["total"]) == 5


# The period before


@pytest.mark.parametrize(
    ("window", "timeframe", "before", "expected"),
    [
        (CY_2025, False, (2024, 6), (2024, 1, 2024, 12)),
        (FY_2025, False, (2025, 2), (2024, 4, 2025, 3)),
        # A Timeframe moves back by the calendar years it touches.
        (
            {"fromYear": 2025, "fromMonth": 2, "toYear": 2025, "toMonth": 5},
            True,
            (2024, 3),
            (2024, 2, 2024, 5),
        ),
        (
            {"fromYear": 2024, "fromMonth": 11, "toYear": 2025, "toMonth": 2},
            True,
            (2022, 12),
            (2022, 11, 2023, 2),
        ),
    ],
)
def test_scopes_1_and_2_compare_with_the_period_before(
    client: Client,
    org: Organization,
    site: Site,
    window: dict[str, int],
    timeframe: bool,
    before: tuple[int, int],
    expected: tuple[int, int, int, int],
) -> None:
    year, month = before
    q_row(org, site, "Q1", "40", year=year, month=month)

    previous = scope_summary(client, site, "1", **window, timeframe=timeframe).json()["previous"]

    assert float(previous["total"]) == 40
    assert (
        tuple(previous["window"][k] for k in ("fromYear", "fromMonth", "toYear", "toMonth"))
        == expected
    )


# Data completion


def test_completion_counts_the_questions_with_any_row_in_the_window(
    client: Client, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q1", "1", month=2)
    q_row(org, site, "Q1", "1", month=3)
    # A skip answers its question, as the entry screens count it.
    q_row(org, site, "Q3", None, month=5)
    q_row(org, site, "Q2", "1", year=2024)

    body = scope_summary(client, site, "1").json()

    assert body["progress"] == {"answered": 2, "total": 3}


# The site's summary


def test_the_site_summary_has_both_totals_and_the_scope_1_and_2_questions(
    client: Client, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q1", "1")
    q_row(org, site, "Q4", "2")
    q_row(org, site, "Q19", "100")
    q_row(org, site, "Q6", "4")
    c_row(org, site, "C1", "average_data_method", "8")
    q_row(org, make_site(org), "Q1", "1000")

    body = site_summary(client, site).json()

    assert body["siteName"] == "Pune Plant"
    assert body["scope3Selection"] == "both"
    period = body["period"]
    assert float(period["totalDefra"]) == 7
    assert float(period["totalProtocol"]) == 11
    assert float(period["avoided"]) == 100
    assert [(c["code"], float(c["emission"])) for c in body["scope1"]] == [
        ("Q1", 1.0),
        ("Q2", 0.0),
        ("Q3", 0.0),
    ]
    assert [(c["code"], float(c["emission"])) for c in body["scope2"]] == [
        ("Q4", 2.0),
        ("Q5", 0.0),
        ("Q19", 100.0),
    ]


# Gates


@pytest.mark.parametrize(
    ("scope", "key"),
    [
        ("1", "ghg.scope1"),
        ("2", "ghg.scope2"),
        ("3", "ghg.scope3.defra"),
        ("3-ghg", "ghg.scope3.protocol"),
        ("1", "ghg"),
    ],
)
def test_a_scope_summary_needs_its_scope_enabled(
    client: Client, org: Organization, site: Site, scope: str, key: str
) -> None:
    turn_off(org, key)

    problem(scope_summary(client, site, scope), 403, "Feature unavailable")


def test_the_summaries_do_not_need_the_dashboard(
    client: Client, org: Organization, site: Site
) -> None:
    turn_off(org, "dashboards.ghg")

    assert scope_summary(client, site, "1").status_code == 200
    assert site_summary(client, site).status_code == 200


def test_the_site_summary_needs_ghg(client: Client, org: Organization, site: Site) -> None:
    turn_off(org, "ghg")

    problem(site_summary(client, site), 403, "Feature unavailable")


@pytest.mark.parametrize("read", [lambda c, s: scope_summary(c, s, "1"), site_summary])
def test_another_site_is_out_of_reach(
    signed_in: SignIn, org: Organization, site: Site, read: Callable[[Client, Site], Any]
) -> None:
    user = make_user(org, role="user")
    assign_sites(user, site)
    client = signed_in(user)

    assert read(client, site).status_code == 200
    assert read(client, make_site(org)).status_code == 403
    assert read(client, make_site(org, status="locked")).status_code == 404
    assert read(client, make_site(make_org())).status_code == 404


def test_signed_out_or_an_unknown_scope_is_refused(
    api: Client, signed_in: SignIn, org: Organization, site: Site
) -> None:
    assert api.get(SITE_URL, {"siteId": str(uuid.uuid4())}).status_code == 401
    assert scope_summary(api, site, "1").status_code == 401
    assert scope_summary(signed_in(admin(org)), site, "4").status_code == 422
