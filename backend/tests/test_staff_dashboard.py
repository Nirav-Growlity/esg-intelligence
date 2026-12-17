"""The staff landing, `/api/v1/dashboard/staff` (navigation.md; A7, counted rows per A9/A10)."""

from datetime import datetime
from typing import Any

import pytest
from django.test import Client

from accounts.models import User
from audit.models import LoginLog
from tenancy.scope import Scope, scoped
from tests.approvals_requests_factories import client_for, staff
from tests.factories import make_org, make_site, make_user, org_scope
from tests.totals_factories import c_row, q_row

pytestmark = pytest.mark.django_db

URL = "/api/v1/dashboard/staff"
LOGINS = f"{URL}/logins"
ALL_LOGINS = f"{URL}/logins/all"
PLATFORM = Scope(kind="platform")


def viewer() -> Client:
    return client_for(staff("admin"))


def problem(response: Any, status: int, detail: str) -> None:
    assert response.status_code == status
    assert response.json()["detail"] == detail


def login(user: User, at: str, **fields: Any) -> LoginLog:
    with scoped(PLATFORM):
        row = LoginLog.objects.create(user=user, **fields)
        LoginLog.objects.filter(pk=row.pk).update(created_at=datetime.fromisoformat(at))
        row.refresh_from_db()
    return row


def delete_user(user: User) -> None:
    assert user.org is not None
    with scoped(org_scope(user.org)):
        User.objects.filter(pk=user.pk).update(is_deleted=True)


# Gates


def test_signed_out_is_401(api: Client) -> None:
    assert api.get(URL).status_code == 401
    assert api.get(LOGINS).status_code == 401


def test_it_needs_dashboard_view() -> None:
    without = client_for(make_user(None, platform_role="admin_user", staff_permissions=[]))
    client = client_for(make_user(make_org(), role="org_admin"))

    for path in (URL, LOGINS, ALL_LOGINS):
        assert without.get(path).status_code == 403
        assert client.get(path).status_code == 403


def test_a_login_as_session_is_the_client_only() -> None:
    org = make_org()
    admin = staff("super_admin")
    as_client = client_for(make_user(org, role="org_admin"), as_staff=admin)

    assert as_client.get(URL).status_code == 403


# Cards


def test_cards_count_undeleted_orgs_live_sites_and_undeleted_users() -> None:
    org = make_org()
    make_org(is_deleted=True)
    make_site(org)
    make_site(org, status="locked")
    make_site(org, status="deleted")
    make_user(org)
    delete_user(make_user(org))
    client = viewer()

    body = client.get(URL).json()

    # Staff count as users, as today.
    assert (body["organizations"], body["sites"], body["users"]) == (1, 1, 2)


def test_the_ghg_total_sums_counted_rows_of_every_org() -> None:
    # navigation.md's example: 3 + 4 + 5 with Q19 of 2 is 12 by DEFRA; with Scope 3 by the
    # protocol of 8 (the lower of two methods in one site-month) it is 15.
    first = make_org()
    site = make_site(first)
    q_row(first, site, "Q2", "3", scope="1")
    q_row(first, site, "Q5", "4", scope="2")
    q_row(first, site, "Q10", "5", scope="3")
    q_row(first, site, "Q19", "2")
    c_row(first, site, "C1", "spend", "8")
    c_row(first, site, "C1", "average", "9")

    body = viewer().get(URL).json()

    assert (body["ghgDefra"], body["ghgProtocol"]) == ("12", "15")


def test_the_ghg_total_skips_what_no_org_total_counts() -> None:
    checked = make_org(maker_checker_enabled=True)
    site = make_site(checked)
    q_row(checked, site, "Q2", "10")
    q_row(checked, site, "Q2", "100", approval_status="review")
    locked = make_site(checked, status="locked")
    q_row(checked, locked, "Q2", "1000")
    gone = make_org(is_deleted=True)
    q_row(gone, make_site(gone), "Q2", "10000")
    other = make_org()
    q_row(other, make_site(other), "Q2", "-1")

    body = viewer().get(URL).json()

    assert body["ghgDefra"] == body["ghgProtocol"] == "9"


def test_no_rows_is_zero() -> None:
    body = viewer().get(URL).json()

    assert (body["ghgDefra"], body["ghgProtocol"]) == ("0", "0")


# Recent records


def test_recent_orgs_are_the_five_newest_undeleted() -> None:
    orgs = [make_org(company_name=f"Org {n}", about=f"About {n}") for n in range(6)]
    make_org(company_name="Gone", is_deleted=True)

    rows = viewer().get(URL).json()["recentOrganizations"]

    assert [r["companyName"] for r in rows] == ["Org 5", "Org 4", "Org 3", "Org 2", "Org 1"]
    newest = orgs[5]
    assert rows[0]["about"] == "About 5"
    assert rows[0]["measurementYear"] == newest.measurement_year
    assert rows[0]["expiryDate"] is not None
    assert rows[0]["createdAt"]


def test_recent_sites_are_the_ten_newest_live_with_their_org() -> None:
    org = make_org(company_name="Acme")
    for n in range(11):
        make_site(org, name=f"Site {n}")
    make_site(org, name="Locked", status="locked")

    rows = viewer().get(URL).json()["recentSites"]

    assert [r["name"] for r in rows] == [f"Site {n}" for n in range(10, 0, -1)]
    assert rows[0]["companyName"] == "Acme"
    assert rows[0]["measurementYear"] == org.measurement_year
    assert rows[0]["expiryDate"] is not None


def test_a_site_of_a_deleted_org_shows_no_org() -> None:
    gone = make_org(company_name="Gone", is_deleted=True)
    make_site(gone, name="Orphan")

    (row,) = viewer().get(URL).json()["recentSites"]

    assert row["name"] == "Orphan"
    assert (row["companyName"], row["measurementYear"], row["expiryDate"]) == (None, None, None)


def test_recent_users_leave_out_staff_without_an_org() -> None:
    # Today creates every staff account with the raw role `admin` (role-management/users/
    # route.ts:90), so its "admin without an org" rule leaves out every org-less staff account.
    staff("super_admin")
    staff("admin_user")
    org = make_org(company_name="Acme")
    users = [make_user(org, name=f"User {n}") for n in range(11)]
    inactive = make_user(org, name="Idle", is_active=False)
    delete_user(make_user(org, name="Removed"))
    client = viewer()

    rows = client.get(URL).json()["recentUsers"]

    assert "Removed" not in [r["name"] for r in rows]
    assert all(r["companyName"] == "Acme" for r in rows)
    assert rows[0]["name"] == inactive.name
    assert rows[0]["isActive"] is False
    assert rows[1] == {
        "id": str(users[10].pk),
        "createdAt": rows[1]["createdAt"],
        "companyName": "Acme",
        "name": "User 10",
        "email": rows[1]["email"],
        "isActive": True,
    }
    assert len(rows) == 10


# Login activity


def test_logins_run_newest_first_with_the_user() -> None:
    org = make_org()
    ana = make_user(org, name="Ana", email="ana@example.com")
    older = login(ana, "2026-12-01T09:00:00+00:00", browser="Chrome", ip_address="10.0.0.1")
    newer = login(ana, "2026-12-02T09:00:00+00:00", browser="Firefox")

    body = viewer().get(f"{LOGINS}?from=2026-12-01&to=2026-12-31").json()

    assert [r["id"] for r in body["items"]] == [str(newer.pk), str(older.pk)]
    assert body["items"][1] == {
        "id": str(older.pk),
        "createdAt": "2026-12-01T09:00:00Z",
        "userName": "Ana",
        "email": "ana@example.com",
        "userDeleted": False,
        "ipAddress": "10.0.0.1",
        "browser": "Chrome",
    }
    assert (body["page"], body["pageSize"], body["total"], body["totalPages"]) == (1, 10, 2, 1)


def test_the_range_is_whole_utc_days() -> None:
    user = make_user(make_org())
    login(user, "2026-11-30T23:59:59+00:00")
    first = login(user, "2026-12-01T00:00:00+00:00")
    last = login(user, "2026-12-02T23:59:59+00:00")
    login(user, "2026-12-03T00:00:00+00:00")

    items = viewer().get(f"{LOGINS}?from=2026-12-01&to=2026-12-02").json()["items"]

    assert [r["id"] for r in items] == [str(last.pk), str(first.pk)]


def test_open_bounds_and_a_reversed_range_read_everything() -> None:
    user = make_user(make_org())
    login(user, "2020-01-01T00:00:00+00:00")
    login(user, "2026-12-01T00:00:00+00:00")
    client = viewer()

    assert client.get(LOGINS).json()["total"] == 2
    assert client.get(f"{LOGINS}?from=2026-01-01").json()["total"] == 1
    assert client.get(f"{LOGINS}?from=2026-12-31&to=2026-01-01").json()["total"] == 2


def test_a_page_past_the_end_shows_the_last_page() -> None:
    user = make_user(make_org())
    for day in range(1, 13):
        login(user, f"2026-12-{day:02d}T00:00:00+00:00")

    body = viewer().get(f"{LOGINS}?page=9").json()

    assert (body["page"], body["total"], body["totalPages"]) == (2, 12, 2)
    assert len(body["items"]) == 2


def test_no_logins_is_one_empty_page() -> None:
    body = viewer().get(LOGINS).json()

    assert (body["page"], body["total"], body["totalPages"], body["items"]) == (1, 0, 1, [])


def test_a_page_holds_at_most_a_hundred() -> None:
    client = viewer()

    assert client.get(f"{LOGINS}?pageSize=100").status_code == 200
    assert client.get(f"{LOGINS}?pageSize=101").status_code == 422


def test_a_deleted_user_is_flagged() -> None:
    user = make_user(make_org(), name="Gone")
    login(user, "2026-12-01T00:00:00+00:00")
    delete_user(user)

    (row,) = viewer().get(LOGINS).json()["items"]

    assert (row["userName"], row["userDeleted"]) == ("Gone", True)


def test_the_export_reads_every_row_in_the_range() -> None:
    user = make_user(make_org())
    for day in range(1, 13):
        login(user, f"2026-12-{day:02d}T00:00:00+00:00")
    login(user, "2027-01-01T00:00:00+00:00")

    items = viewer().get(f"{ALL_LOGINS}?from=2026-12-01&to=2026-12-31").json()["items"]

    assert len(items) == 12
    assert items[0]["createdAt"] == "2026-12-12T00:00:00Z"


def test_the_export_refuses_bad_dates() -> None:
    client = viewer()

    problem(client.get(f"{ALL_LOGINS}?from=2026-02-30"), 400, "Invalid from date")
    problem(client.get(f"{ALL_LOGINS}?to=12/01/2026"), 400, "Invalid to date")
    problem(
        client.get(f"{ALL_LOGINS}?from=2026-12-02&to=2026-12-01"),
        400,
        "From date must be before or equal to To date",
    )


def test_staff_read_every_org() -> None:
    first, second = make_org(), make_org()
    login(make_user(first), "2026-12-01T00:00:00+00:00")
    login(make_user(second), "2026-12-01T00:00:00+00:00")
    make_site(first)
    make_site(second)

    client = viewer()

    assert client.get(LOGINS).json()["total"] == 2
    assert client.get(URL).json()["sites"] == 2
