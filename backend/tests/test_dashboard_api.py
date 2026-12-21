"""`GET /api/v1/dashboard/ghg` (dashboard.md O1, Calculations, "Access and states")."""

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from accounts.models import User
from orgs.models import FeatureAccess, Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.factories import assign_sites, make_org, make_site, make_user, org_scope
from tests.totals_factories import c_row, q_row

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
URL = "/api/v1/dashboard/ghg"
CY_2025 = "fromYear=2025&fromMonth=1&toYear=2025&toMonth=12"


def get(client: Client, query: str = CY_2025) -> Any:
    return client.get(f"{URL}?{query}")


def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


def turn_off(org: Organization, key: str) -> None:
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key=key, state="disabled")


def problem(response: Any, status: int, detail: str) -> None:
    assert response.status_code == status
    assert response["Content-Type"] == "application/problem+json"
    assert response.json()["detail"] == detail


@pytest.fixture
def org() -> Organization:
    return make_org(scope_3_selection="both")


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org, name="Pune Plant")


# Gates


def test_signed_out_is_401(api: Client) -> None:
    assert api.get(f"{URL}?{CY_2025}").status_code == 401


@pytest.mark.parametrize("key", ["ghg", "dashboards", "dashboards.ghg"])
def test_the_dashboard_needs_ghg_and_its_dashboard_key(
    signed_in: SignIn, org: Organization, key: str
) -> None:
    turn_off(org, key)

    problem(get(signed_in(admin(org))), 403, "Feature unavailable")


@pytest.mark.parametrize("role", ["org_admin", "owner", "manager", "user"])
def test_any_client_role_may_look(signed_in: SignIn, org: Organization, role: str) -> None:
    user = make_user(org, role=role)
    assign_sites(user, make_site(org))

    assert get(signed_in(user)).status_code == 200


def test_staff_outside_an_org_have_no_dashboard(signed_in: SignIn) -> None:
    staff = make_user(None, platform_role="super_admin")

    problem(get(signed_in(staff)), 403, "Feature unavailable")


# Sites


def test_an_unknown_or_locked_site_is_404(signed_in: SignIn, org: Organization) -> None:
    client = signed_in(admin(org))
    locked = make_site(org, status="locked")
    elsewhere = make_site(make_org())

    problem(get(client, f"site={uuid.uuid4()}"), 404, "Site not found in your organization")
    problem(get(client, f"site={locked.pk}"), 404, "Site not found in your organization")
    problem(get(client, f"site={elsewhere.pk}"), 404, "Site not found in your organization")
    problem(get(client, "site=st-abc"), 404, "Invalid or malformed site token")


def test_a_site_outside_the_assignment_is_403(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    user = make_user(org, role="manager")
    assign_sites(user, make_site(org))

    problem(
        get(signed_in(user), f"site={site.pk}&{CY_2025}"),
        403,
        "You do not have permission to view dashboard data for this site.",
    )


def test_all_sites_means_the_sites_the_caller_reaches(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    mine = make_site(org, name="Chakan")
    q_row(org, site, "Q1", "1")
    q_row(org, mine, "Q1", "2")
    user = make_user(org, role="manager")
    assign_sites(user, mine)

    body = get(signed_in(user)).json()

    assert body["sites"] == [{"id": str(mine.pk), "name": "Chakan"}]
    assert body["hasAllSitesAccess"] is False
    assert body["orgHasSites"] is True
    assert body["current"]["scope1"] == "2"
    whole = get(signed_in(admin(org))).json()
    assert whole["hasAllSitesAccess"] is True
    assert whole["current"]["scope1"] == "3"


def test_one_site_narrows_the_figures(signed_in: SignIn, org: Organization, site: Site) -> None:
    other = make_site(org)
    q_row(org, site, "Q1", "1")
    q_row(org, other, "Q1", "2")

    body = get(signed_in(admin(org)), f"site={site.pk}&{CY_2025}").json()

    assert body["current"]["scope1"] == "1"
    assert len(body["sites"]) == 2


def test_a_user_assigned_every_live_site_has_all_sites_access(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    user = make_user(org, role="user")
    assign_sites(user, site)
    make_site(org, status="locked")

    assert get(signed_in(user)).json()["hasAllSitesAccess"] is True


def test_a_user_without_sites_sees_zeros_while_the_org_has_sites(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    # FIX kept: the empty-dashboard check counts the org's sites, not the caller's.
    q_row(org, site, "Q1", "1")

    body = get(signed_in(make_user(org, role="user"))).json()

    assert (body["sites"], body["orgHasSites"]) == ([], True)
    assert body["current"]["totalDefra"] == "0"


def test_an_org_without_live_sites_says_so(signed_in: SignIn, org: Organization) -> None:
    make_site(org, status="deleted")

    assert get(signed_in(admin(org))).json()["orgHasSites"] is False


# Figures


def test_the_period_carries_both_methods_and_their_breakdowns(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q1", "10.5")
    q_row(org, site, "Q4", "4.5", month=2)
    q_row(org, site, "Q19", "2.0", month=2)
    q_row(org, site, "Q9", "5.0", month=3)
    c_row(org, site, "C1", "spend_based_method", "12.0", month=3)
    c_row(org, site, "C1", "average_data_method", "8.0", month=3)
    c_row(org, site, "C1", "spend_based_method", "3.0", month=4)
    q_row(org, site, "Q1", "99", year=2024)

    body = get(signed_in(admin(org))).json()

    assert body["scope3Selection"] == "both"
    assert body["baseline"] is None
    cur = body["current"]
    assert cur["window"] == {"fromYear": 2025, "fromMonth": 1, "toYear": 2025, "toMonth": 12}
    assert (cur["scope1"], cur["scope2"], cur["scope3Defra"]) == ("10.5", "4.5", "5.0")
    assert (cur["scope3Protocol"], cur["avoided"]) == ("11.0", "2.0")
    assert (cur["totalDefra"], cur["totalProtocol"]) == ("20.0", "26.0")
    assert cur["monthly"]["Q1"][0] == "10.5"
    assert cur["monthly"]["Q19"][1] == "2.0"
    assert cur["monthly"]["Q4"][1] == "4.5"
    assert cur["defraCategories"] == [{"code": "Q9", "emission": "5.0"}]
    assert cur["protocolCategories"] == [
        {
            "code": "C1",
            "emission": "11.0",
            "methods": [
                {"method": "average_data_method", "emission": "8.0", "picked": True},
                {"method": "spend_based_method", "emission": "15.0", "picked": True},
            ],
        }
    ]
    [year] = cur["years"]
    assert year["year"] == 2025
    assert year["defraCategories"] == cur["defraCategories"]
    assert year["monthly"] == cur["monthly"]
    scopes = year["scopeMonthly"]
    assert (scopes["scope1"][0], scopes["scope2"][1]) == ("10.5", "4.5")
    assert (scopes["scope3Defra"][2], scopes["scope3Protocol"][2:4]) == ("5.0", ["8.0", "3.0"])


def test_amounts_keep_every_stored_digit(signed_in: SignIn, org: Organization, site: Site) -> None:
    c_row(org, site, "C1", "a", "0.0000000000")
    q_row(org, site, "Q1", "159.04999590603998")

    cur = get(signed_in(admin(org))).json()["current"]

    assert cur["scope3Protocol"] == "0"
    assert cur["protocolCategories"][0]["emission"] == "0"
    assert cur["protocolCategories"][0]["methods"][0]["emission"] == "0.0000000000"
    assert cur["scope1"] == "159.04999590603998"


def test_a_financial_year_spans_two_calendar_years(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q1", "1", year=2025, month=3)
    q_row(org, site, "Q1", "2", year=2025, month=4)
    q_row(org, site, "Q1", "4", year=2026, month=3)
    q_row(org, site, "Q1", "8", year=2026, month=4)

    cur = get(signed_in(admin(org)), "fromYear=2025&fromMonth=4&toYear=2026&toMonth=3").json()[
        "current"
    ]

    assert cur["scope1"] == "6"
    assert [(y["year"], y["monthly"]["Q1"][3], y["monthly"]["Q1"][2]) for y in cur["years"]] == [
        (2025, "2", "0"),
        (2026, "0", "4"),
    ]
    # Months outside the window hold 0, so the window's cells add up to the period.
    assert [y["scopeMonthly"]["scope1"][2:4] for y in cur["years"]] == [["0", "2"], ["4", "0"]]


def test_the_baseline_follows_the_view(signed_in: SignIn, org: Organization, site: Site) -> None:
    q_row(org, site, "Q1", "1", year=2023, month=3)
    q_row(org, site, "Q1", "2", year=2023, month=4)
    q_row(org, site, "Q1", "4", year=2024, month=3)
    client = signed_in(admin(org))

    fy = get(client, "fromYear=2025&fromMonth=4&toYear=2026&toMonth=3&baselineYear=2023").json()
    cy = get(client, f"{CY_2025}&baselineYear=2023").json()
    custom = get(client, "fromYear=2025&fromMonth=2&toYear=2025&toMonth=6&baselineYear=2023")

    assert fy["baseline"]["window"] == {
        "fromYear": 2023,
        "fromMonth": 4,
        "toYear": 2024,
        "toMonth": 3,
    }
    assert fy["baseline"]["scope1"] == "6"
    assert cy["baseline"]["scope1"] == "3"
    assert custom.json()["baseline"]["window"]["toMonth"] == 12


def test_a_start_after_the_end_collapses_to_the_end_month(
    signed_in: SignIn, org: Organization, site: Site
) -> None:
    q_row(org, site, "Q1", "1", year=2025, month=2)
    q_row(org, site, "Q1", "2", year=2025, month=3)

    cur = get(signed_in(admin(org)), "fromYear=2025&fromMonth=5&toYear=2025&toMonth=2").json()[
        "current"
    ]

    assert cur["window"] == {"fromYear": 2025, "fromMonth": 2, "toYear": 2025, "toMonth": 2}
    assert cur["scope1"] == "1"


def test_the_window_defaults_to_this_calendar_year(signed_in: SignIn, org: Organization) -> None:
    year = timezone.localdate().year
    cur = get(signed_in(admin(org)), "").json()["current"]

    assert cur["window"] == {"fromYear": year, "fromMonth": 1, "toYear": year, "toMonth": 12}


@pytest.mark.parametrize(
    "query", ["fromMonth=13", "toMonth=0", "fromYear=1899", "toYear=2101", "baselineYear=abc"]
)
def test_out_of_range_periods_are_422(signed_in: SignIn, org: Organization, query: str) -> None:
    assert get(signed_in(admin(org)), query).status_code == 422


def test_maker_checker_shows_approved_rows_only(signed_in: SignIn) -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    q_row(org, site, "Q1", "1")
    q_row(org, site, "Q1", "2", approval_status="review")
    c_row(org, site, "C1", "a", "4", approval_status="review")

    cur = get(signed_in(admin(org))).json()["current"]

    assert (cur["scope1"], cur["scope3Protocol"]) == ("1", "0")
