"""Site reads, the site gate before every org page, and the country and state lists
(sites.md "Assignment", "/sites", "/lock-sites", "/site-locked"; accounts.md "/ routing";
ADR 0012)."""

from collections.abc import Callable
from decimal import Decimal

import pytest
from django.test import Client

from accounts.models import User
from orgs.models import FeatureAccess, Organization
from tenancy.scope import scoped
from tests.factories import (
    assign_sites,
    make_entry,
    make_org,
    make_site,
    make_user,
    org_scope,
)

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
SESSION = "/api/v1/accounts/session"
ACCESS = "/api/v1/sites/access"
LIST = "/api/v1/sites/list"


def gate(client: Client) -> str:
    return str(client.get(SESSION).json()["siteGate"])


@pytest.fixture
def org() -> Organization:
    return make_org(site_limit=2)


def manager(org: Organization) -> User:
    return make_user(org, role="manager")


def test_a_user_with_a_live_assigned_site_goes_on(signed_in: SignIn, org: Organization) -> None:
    user = manager(org)
    assign_sites(user, make_site(org))

    assert gate(signed_in(user)) == "ok"


def test_no_assigned_site_is_no_assign(signed_in: SignIn, org: Organization) -> None:
    make_site(org)

    assert gate(signed_in(manager(org))) == "no_assign"


def test_only_deleted_assigned_sites_is_no_assign(signed_in: SignIn, org: Organization) -> None:
    user = manager(org)
    assign_sites(user, make_site(org, status="deleted"))

    assert gate(signed_in(user)) == "no_assign"


def test_only_locked_or_deleted_assigned_sites_is_site_locked(
    signed_in: SignIn, org: Organization
) -> None:
    user = manager(org)
    assign_sites(user, make_site(org, status="locked"), make_site(org, status="deleted"))

    assert gate(signed_in(user)) == "site_locked"


def test_the_assignment_check_comes_before_the_limit(signed_in: SignIn, org: Organization) -> None:
    for _ in range(3):
        make_site(org)

    assert gate(signed_in(manager(org))) == "no_assign"


def test_an_org_over_its_limit_blocks_everyone(signed_in: SignIn, org: Organization) -> None:
    sites = [make_site(org) for _ in range(3)]
    user = manager(org)
    assign_sites(user, sites[0])

    assert gate(signed_in(user)) == "site_locked"
    assert gate(signed_in(make_user(org, role="org_admin"))) == "lock_sites"


def test_the_org_admin_needs_no_assignment(signed_in: SignIn, org: Organization) -> None:
    assert gate(signed_in(make_user(org, role="org_admin"))) == "ok"


def test_staff_and_login_as_skip_the_gate(signed_in: SignIn, org: Organization) -> None:
    for _ in range(3):
        make_site(org)
    admin = make_user(org, role="org_admin")
    super_admin = make_user(None, role="", platform_role="super_admin")

    assert gate(signed_in(admin, as_staff=super_admin)) == "ok"
    assert gate(signed_in(make_user(org, role="manager", platform_role="admin"))) == "ok"


def test_access_names_the_org_admin_and_whether_the_limit_is_the_cause(
    signed_in: SignIn, org: Organization
) -> None:
    make_user(org, role="org_admin", name="Asha", email="asha@x.example")
    sites = [make_site(org) for _ in range(3)]
    user = manager(org)
    assign_sites(user, sites[0])

    assert signed_in(user).get(ACCESS).json() == {
        "gate": "site_locked",
        "lockPending": True,
        "orgAdmin": {"name": "Asha", "email": "asha@x.example"},
    }


def test_access_without_an_active_org_admin(signed_in: SignIn, org: Organization) -> None:
    make_user(org, role="org_admin", is_active=False)

    assert signed_in(manager(org)).get(ACCESS).json()["orgAdmin"] is None


def test_org_admin_list_has_every_site_and_locked_ones_on_request(signed_in: SignIn) -> None:
    org = make_org(subscription="basic")
    live, locked = make_site(org), make_site(org, status="locked")
    make_site(org, status="deleted")
    client = signed_in(make_user(org, role="org_admin"))

    plain = client.get(LIST).json()
    settings = client.get(f"{LIST}?include_locked=true").json()

    assert [s["id"] for s in plain["items"]] == [str(live.id)]
    assert {s["id"] for s in settings["items"]} == {str(live.id), str(locked.id)}
    assert (settings["liveCount"], settings["siteLimit"], settings["canEdit"]) == (1, 5, True)


def test_other_roles_list_only_their_live_assigned_sites(signed_in: SignIn) -> None:
    org = make_org()
    make_user(org, role="org_admin")
    mine, locked, _ = make_site(org), make_site(org, status="locked"), make_site(org)
    user = manager(org)
    assign_sites(user, mine, locked)

    page = signed_in(user).get(f"{LIST}?include_locked=true").json()

    assert [s["id"] for s in page["items"]] == [str(mine.id)]
    assert page["canEdit"] is False


def test_staff_list_an_orgs_live_and_locked_sites(signed_in: SignIn) -> None:
    org = make_org(site_limit=0)
    live, locked = make_site(org), make_site(org, status="locked")
    make_site(org, status="deleted")
    staff = make_user(
        None, role="", platform_role="admin_user", staff_permissions=["organizations.view"]
    )

    page = signed_in(staff).get(f"/api/v1/sites/org/{org.id}").json()

    assert {s["id"] for s in page["items"]} == {str(live.id), str(locked.id)}
    # A limit of 0 means none.
    assert (page["liveCount"], page["siteLimit"]) == (1, None)


def test_geo_lists_need_a_session(api: Client) -> None:
    assert api.get("/api/v1/geo/countries").status_code == 401
    assert api.get("/api/v1/geo/states?country=IN").status_code == 401


def test_geo_lists(signed_in: SignIn, org: Organization) -> None:
    client = signed_in(manager(org))

    countries = client.get("/api/v1/geo/countries").json()
    german = client.get("/api/v1/geo/countries?lang=de").json()
    states = client.get("/api/v1/geo/states?country=IN").json()

    assert {"code": "IN", "name": "India"} in countries
    assert [c["name"] for c in countries] == sorted(
        (c["name"] for c in countries), key=str.casefold
    )
    assert {"code": "DE", "name": "Deutschland"} in german
    assert {"code": "IN-MH", "name": "Maharashtra"} in states
    assert client.get("/api/v1/geo/states?country=ZZ").json() == []


# GHG progress per site (GetSites.tsx) and the one-site landing page (sites/page.tsx)


def test_the_list_carries_each_sites_progress_for_the_month(signed_in: SignIn) -> None:
    org = make_org(maker_checker_enabled=True)
    site = make_site(org)
    make_entry(org, site, question_code="Q1", emission=Decimal("1.5"))
    make_entry(org, site, question_code="Q2", emission=Decimal("0.25"))
    make_entry(org, site, question_code="Q2", emission=Decimal("2"), approval_status="review")
    make_entry(org, site, question_code="Q3", info={"status": "skipped"}, emission=None)
    make_entry(org, site, question_code="Q4", scope="2", emission=Decimal("3"), month=2)
    make_entry(org, site, question_code="Q9", scope="3", emission=Decimal("4"))

    body = signed_in(make_user(org, role="org_admin")).get(f"{LIST}?month=1&year=2025").json()

    [row] = body["items"]
    assert (body["month"], body["year"]) == (1, 2025)
    assert row["completion"] == {
        "1": {"answered": 3, "total": 3},
        "2": {"answered": 0, "total": 3},
        "3": {"answered": 1, "total": 13},
        "3-ghg": {"answered": 0, "total": 15},
    }
    assert row["emission"] == {"1": "1.75", "2": "0", "3": "4", "3-ghg": "0"}
    assert body["entryPage"] is None


def test_a_locked_sites_entries_count_for_nothing_in_the_list(signed_in: SignIn) -> None:
    org = make_org()
    site = make_site(org, status="locked")
    make_entry(org, site, question_code="Q1", emission=Decimal("1.5"))

    client = signed_in(make_user(org, role="org_admin"))
    body = client.get(f"{LIST}?include_locked=true&month=1&year=2025").json()

    [row] = body["items"]
    assert row["completion"]["1"] == {"answered": 0, "total": 3}
    assert row["emission"]["1"] == "0"


def test_a_user_with_one_site_lands_on_its_first_enabled_question(
    signed_in: SignIn, org: Organization
) -> None:
    site = make_site(org)
    user = manager(org)
    assign_sites(user, site)
    with scoped(org_scope(org)):
        FeatureAccess.objects.create(org=org, feature_key="ghg.scope1", state="disabled")

    page = signed_in(user).get(LIST).json()["entryPage"]

    assert page == {"siteId": str(site.id), "questionCode": "Q4", "methodology": None}


def test_with_no_ghg_scope_the_one_site_landing_has_no_question(
    signed_in: SignIn, org: Organization
) -> None:
    site = make_site(org)
    user = manager(org)
    assign_sites(user, site)
    with scoped(org_scope(org)):
        for key in ("ghg.scope1", "ghg.scope2", "ghg.scope3.defra", "ghg.scope3.protocol"):
            FeatureAccess.objects.create(org=org, feature_key=key, state="disabled")

    page = signed_in(user).get(LIST).json()["entryPage"]

    assert page == {"siteId": str(site.id), "questionCode": None, "methodology": None}
