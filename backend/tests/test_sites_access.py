"""Site reads, the site gate before every org page, and the country and state lists
(sites.md "Assignment", "/sites", "/lock-sites", "/site-locked"; accounts.md "/ routing";
ADR 0012)."""

from collections.abc import Callable

import pytest
from django.test import Client

from accounts.models import User
from orgs.models import Organization
from tests.factories import assign_sites, make_org, make_site, make_user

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
