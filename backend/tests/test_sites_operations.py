"""Site writes and their edge cases (sites.md, "Operations", "Edge cases and quirks")."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from django.db import DatabaseError, IntegrityError, transaction
from django.test import Client

from audit.models import AuditLog
from ghg.models import Entry
from orgs.models import Organization
from sites.models import Site, SiteAssignment
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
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
CREATE = "/api/v1/sites/create"
UPDATE = "/api/v1/sites/update"
DELETE = "/api/v1/sites/delete"
LOCK = "/api/v1/sites/lock"
UNLOCK = "/api/v1/sites/unlock"
AREA = "/api/v1/sites/set_facility_area"


def form(**over: Any) -> dict[str, Any]:
    return {
        "siteCode": "PUNE01",
        "siteName": "Pune Plant",
        "address": "Plot 4, MIDC Chakan, Pune",
        "landmark": "Toll plaza",
        "country": "IN",
        "state": "IN-MH",
        "city": "Pune",
        "zipCode": "410501",
        "type": "Factory",
        "about": "Moulding",
        **over,
    }


@pytest.fixture
def org() -> Organization:
    return make_org()


@pytest.fixture
def admin_client(signed_in: SignIn, org: Organization) -> Client:
    return signed_in(make_user(org, role="org_admin"))


def super_admin_client(signed_in: SignIn) -> Client:
    return signed_in(make_user(None, role="", platform_role="super_admin"))


def site_row(site_id: Any) -> Site:
    with scoped(Scope(kind="platform")):
        return Site.objects.get(pk=site_id)


def audit_rows(**filters: Any) -> list[AuditLog]:
    with scoped(Scope(kind="platform")):
        return list(AuditLog.objects.filter(object_type="sites", **filters).order_by("action_at"))


def set_limit(org: Organization, **fields: Any) -> None:
    with scoped(org_scope(org)):
        Organization.objects.filter(pk=org.pk).update(**fields)


def errors(response: Any) -> dict[str, str]:
    return {e["field"]: e["message"] for e in response.json()["errors"]}


# Create


def test_org_admin_creates_a_site_in_their_org_with_an_audit_row(
    admin_client: Client, org: Organization
) -> None:
    response = post_json(admin_client, CREATE, form())

    assert response.status_code == 200
    site = site_row(response.json()["result"]["id"])
    assert (site.org_id, site.site_code, site.name, site.status) == (
        org.pk,
        "PUNE01",
        "Pune Plant",
        "live",
    )
    assert (site.country, site.state, site.facility_area_sqm) == ("IN", "IN-MH", None)
    [row] = audit_rows(action="create")
    assert (row.module, row.summary, row.org_id, row.site_id) == (
        "organization",
        "Added site Pune Plant",
        org.pk,
        site.pk,
    )
    assert row.new_data is not None
    assert row.new_data["site_code"] == "PUNE01"


def test_dry_run_saves_nothing_and_returns_no_id(admin_client: Client) -> None:
    response = post_json(admin_client, f"{CREATE}?dryRun=true", form())

    assert response.json() == {"dryRun": True, "result": {"id": None}}
    with scoped(Scope(kind="platform")):
        assert not Site.objects.exists()


def test_site_code_need_not_be_unique(admin_client: Client) -> None:
    post_json(admin_client, CREATE, form())

    assert post_json(admin_client, CREATE, form()).status_code == 200


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        # Code, name and city test their minimum before "required": empty says "at least".
        ("siteCode", "", "Site code must be at least 5 characters"),
        ("siteCode", None, "Site code is required"),
        ("siteCode", "A" * 26, "Site code must not exceed 25 characters"),
        ("siteName", "", "Site name must be at least 3 characters"),
        ("siteName", None, "Site name is required"),
        ("siteName", "A" * 51, "Site name must not exceed 50 characters"),
        ("city", "", "City must be at least 3 characters"),
        ("city", None, "City is required"),
        ("city", "A" * 51, "City must not exceed 50 characters"),
        # Address and landmark test "required" first.
        ("address", "", "Address is required"),
        ("address", "Short", "Address must be at least 10 characters"),
        ("address", "A" * 101, "Address must not exceed 100 characters"),
        ("landmark", "", "Landmark is required"),
        ("landmark", "A", "Landmark must be at least 2 characters"),
        ("landmark", "A" * 101, "Landmark must not exceed 100 characters"),
        ("country", "", "Country is required"),
        ("country", "India", "Select a valid country"),
        ("state", "DE-BY", "Select a valid state"),
        ("zipCode", "", "Zip Code is required"),
        ("type", "", "Type is required"),
    ],
)
def test_create_field_rules(admin_client: Client, field: str, value: Any, message: str) -> None:
    body = form()
    if value is None:
        del body[field]
    else:
        body[field] = value

    response = post_json(admin_client, CREATE, body)

    assert response.status_code == 422
    assert errors(response)[field] == message


def test_state_and_about_are_optional_and_type_is_not_checked_against_a_list(
    admin_client: Client,
) -> None:
    body = form(state="", type="Cold store")
    del body["about"]

    assert post_json(admin_client, CREATE, body).status_code == 200


@pytest.mark.parametrize(
    ("plan", "own_limit", "live", "refused"),
    [
        ("basic", None, 5, True),
        ("basic", None, 4, False),
        ("pro", None, 10, True),
        ("premium", None, 20, True),
        ("premium", None, 19, False),
        # No plan default: no limit.
        ("enterprise", None, 50, False),
        # The org's own limit wins over the plan's.
        ("basic", 2, 2, True),
        ("basic", 8, 5, False),
        # A limit of 0 means none.
        ("basic", 0, 9, False),
    ],
)
def test_site_limit(
    signed_in: SignIn, plan: str, own_limit: int | None, live: int, refused: bool
) -> None:
    org = make_org(subscription=plan, site_limit=own_limit)
    for _ in range(live):
        make_site(org)
    client = signed_in(make_user(org, role="org_admin"))

    response = post_json(client, CREATE, form())

    if refused:
        assert response.status_code == 400
        assert response.json()["detail"] == "Please upgrade to add more."
    else:
        assert response.status_code == 200


def test_locked_and_deleted_sites_do_not_count_against_the_limit(signed_in: SignIn) -> None:
    org = make_org(site_limit=2)
    make_site(org)
    make_site(org, status="locked")
    make_site(org, status="deleted")
    client = signed_in(make_user(org, role="org_admin"))

    assert post_json(client, CREATE, form()).status_code == 200


def test_held_staff_create_is_refused_at_the_limit_before_the_hold(signed_in: SignIn) -> None:
    org = make_org(site_limit=1)
    make_site(org)
    admin = make_user(
        None, role="", platform_role="admin", staff_permissions=["organizations.create"]
    )

    response = post_json(signed_in(admin), CREATE, form(orgId=str(org.id)))

    assert (response.status_code, response.json()["detail"]) == (
        400,
        "Please upgrade to add more.",
    )


def test_super_admin_creates_in_the_named_org(signed_in: SignIn, org: Organization) -> None:
    response = post_json(super_admin_client(signed_in), CREATE, form(orgId=str(org.id)))

    assert response.status_code == 200
    assert site_row(response.json()["result"]["id"]).org_id == org.pk
    [row] = audit_rows(action="create")
    assert row.org_id == org.pk


def test_staff_must_name_a_live_org(signed_in: SignIn) -> None:
    client = super_admin_client(signed_in)
    deleted = make_org(is_deleted=True)

    assert post_json(client, CREATE, form()).status_code == 400
    assert post_json(client, CREATE, form(orgId=str(deleted.id))).status_code == 404


# Update


def test_update_writes_the_ten_fields_and_never_the_code(
    admin_client: Client, org: Organization
) -> None:
    site = make_site(org, site_code="OLD001", facility_area_sqm=Decimal("250.0000"))
    body = form(id=str(site.id), siteCode="NEW001", siteName="Renamed", city="Mumbai")

    response = post_json(admin_client, UPDATE, body)

    assert response.status_code == 200
    saved = site_row(site.id)
    assert (saved.site_code, saved.name, saved.city) == ("OLD001", "Renamed", "Mumbai")
    # The edit form doesn't send the area, so a save clears it, as today.
    assert saved.facility_area_sqm is None
    [row] = audit_rows(action="update")
    assert row.summary == "Updated site Renamed"
    assert set(row.changed_fields or []) == {
        "name",
        "landmark",
        "city",
        "about",
        "facility_area_sqm",
    }


def test_update_keeps_an_area_it_is_given(admin_client: Client, org: Organization) -> None:
    site = make_site(org)

    post_json(admin_client, UPDATE, form(id=str(site.id), facilityAreaSqm="99.123456"))

    assert site_row(site.id).facility_area_sqm == Decimal("99.1235")


def test_update_still_requires_the_site_code(admin_client: Client, org: Organization) -> None:
    body = form(id=str(make_site(org).id))
    del body["siteCode"]

    response = post_json(admin_client, UPDATE, body)

    assert errors(response)["siteCode"] == "Site code is required"


@pytest.mark.parametrize("status", ["locked", "deleted"])
def test_update_of_a_site_that_is_not_live_is_not_found(
    admin_client: Client, org: Organization, status: str
) -> None:
    site = make_site(org, status=status)

    response = post_json(admin_client, UPDATE, form(id=str(site.id)))

    assert (response.status_code, response.json()["detail"]) == (404, "Site not found")


def test_update_of_another_orgs_site_is_not_found(admin_client: Client) -> None:
    other = make_site(make_org())

    assert post_json(admin_client, UPDATE, form(id=str(other.id))).status_code == 404


def test_super_admin_updates_a_site_of_any_org(signed_in: SignIn, org: Organization) -> None:
    site = make_site(org)

    response = post_json(super_admin_client(signed_in), UPDATE, form(id=str(site.id)))

    assert response.status_code == 200
    assert audit_rows(action="update")[0].org_id == org.pk


# Delete


def test_delete_soft_deletes_with_who_and_when(admin_client: Client, org: Organization) -> None:
    site = make_site(org, name="Chakan")

    response = post_json(admin_client, DELETE, {"siteId": str(site.id)})

    assert response.status_code == 200
    saved = site_row(site.id)
    assert saved.status == "deleted"
    assert saved.deleted_at is not None
    assert saved.deleted_by is not None
    [row] = audit_rows(action="delete")
    assert row.summary == "Deleted site Chakan and its data"
    assert row.old_data is not None
    assert row.old_data["name"] == "Chakan"


def test_a_locked_site_can_be_deleted(admin_client: Client, org: Organization) -> None:
    site = make_site(org, status="locked")

    assert post_json(admin_client, DELETE, {"siteId": str(site.id)}).status_code == 200
    assert site_row(site.id).status == "deleted"


def test_deleting_a_deleted_site_again_rewrites_when(
    admin_client: Client, org: Organization
) -> None:
    site = make_site(org)
    post_json(admin_client, DELETE, {"siteId": str(site.id)})
    first = site_row(site.id).deleted_at

    assert post_json(admin_client, DELETE, {"siteId": str(site.id)}).status_code == 200
    assert site_row(site.id).deleted_at != first
    assert len(audit_rows(action="delete")) == 2


@pytest.mark.parametrize("mismatch", ["siteCode", "orgCode"])
def test_delete_with_a_code_that_does_not_match_is_not_found(
    admin_client: Client, org: Organization, mismatch: str
) -> None:
    site = make_site(org)

    response = post_json(admin_client, DELETE, {"siteId": str(site.id), mismatch: "WRONG1"})

    assert (response.status_code, response.json()["detail"]) == (404, "Site not found")
    assert site_row(site.id).status == "live"


def test_delete_with_matching_codes(admin_client: Client, org: Organization) -> None:
    site = make_site(org)
    body = {"siteId": str(site.id), "siteCode": site.site_code, "orgCode": org.org_code}

    assert post_json(admin_client, DELETE, body).status_code == 200


def test_delete_of_another_orgs_site_is_not_found(admin_client: Client) -> None:
    other = make_site(make_org())

    assert post_json(admin_client, DELETE, {"siteId": str(other.id)}).status_code == 404
    assert site_row(other.id).status == "live"


# Lock


def lock_org(
    signed_in: SignIn, *, live: int, limit: int | None
) -> tuple[Client, list[Site], Organization]:
    org = make_org(site_limit=limit, subscription="enterprise")
    sites = [make_site(org, name=f"Site {n}") for n in range(live)]
    return signed_in(make_user(org, role="org_admin")), sites, org


def lock_setup(signed_in: SignIn, *, live: int, limit: int | None) -> tuple[Client, list[Site]]:
    client, sites, _ = lock_org(signed_in, live=live, limit=limit)
    return client, sites


def ids(*sites: Site) -> list[str]:
    return [str(s.id) for s in sites]


def test_org_admin_locks_exactly_down_to_the_limit(signed_in: SignIn) -> None:
    client, sites = lock_setup(signed_in, live=4, limit=2)

    response = post_json(client, LOCK, {"siteIds": ids(*sites[:2])})

    assert response.json()["result"] == {"locked": 2}
    assert [site_row(s.id).status for s in sites] == ["locked", "locked", "live", "live"]
    assert sorted(r.summary for r in audit_rows(action="lock")) == [
        "Locked site Site 0",
        "Locked site Site 1",
    ]


@pytest.mark.parametrize(
    ("live", "limit", "chosen", "message"),
    [
        (4, 2, 1, "Select exactly 2 sites to lock"),
        (4, 3, 2, "Select exactly 1 site to lock"),
        # No limit: today's arithmetic asks for exactly 0 sites (sites.md FIX, kept).
        (3, None, 1, "Select exactly 0 sites to lock"),
        # Under the limit the count goes negative, as today.
        (2, 4, 1, "Select exactly -2 sites to lock"),
    ],
)
def test_org_admin_lock_count_rule(
    signed_in: SignIn, live: int, limit: int | None, chosen: int, message: str
) -> None:
    client, sites = lock_setup(signed_in, live=live, limit=limit)

    response = post_json(client, LOCK, {"siteIds": ids(*sites[:chosen])})

    assert (response.status_code, response.json()["detail"]) == (400, message)
    assert all(site_row(s.id).status == "live" for s in sites)


def test_duplicate_ids_are_collapsed_before_the_count(signed_in: SignIn) -> None:
    client, sites = lock_setup(signed_in, live=3, limit=2)

    response = post_json(client, LOCK, {"siteIds": ids(sites[0], sites[0])})

    assert response.json()["result"] == {"locked": 1}


def test_lock_needs_at_least_one_site(signed_in: SignIn) -> None:
    client, _ = lock_setup(signed_in, live=3, limit=2)

    response = post_json(client, LOCK, {"siteIds": []})

    assert errors(response)["siteIds"] == "Select at least one site to lock"


@pytest.mark.parametrize("status", ["locked", "deleted", "other_org"])
def test_lock_of_a_site_that_is_not_live_in_the_org_is_refused(
    signed_in: SignIn, status: str
) -> None:
    client, _, org = lock_org(signed_in, live=3, limit=2)
    target = make_site(make_org()) if status == "other_org" else make_site(org, status=status)

    response = post_json(client, LOCK, {"siteIds": ids(target)})

    assert (response.status_code, response.json()["detail"]) == (400, "Site not found")


def test_org_admin_lock_ignores_an_org_id_in_the_body(signed_in: SignIn) -> None:
    client, sites = lock_setup(signed_in, live=3, limit=2)
    other = make_org()

    response = post_json(client, LOCK, {"siteIds": ids(sites[0]), "orgId": str(other.id)})

    assert response.status_code == 200
    assert site_row(sites[0].id).status == "locked"


def test_staff_lock_one_site_at_a_time_and_may_go_below_the_limit(signed_in: SignIn) -> None:
    org = make_org(site_limit=3)
    sites = [make_site(org) for _ in range(3)]
    client = super_admin_client(signed_in)

    two = post_json(client, LOCK, {"siteIds": ids(*sites[:2]), "orgId": str(org.id)})
    one = post_json(client, LOCK, {"siteIds": ids(sites[0], sites[0]), "orgId": str(org.id)})

    assert (two.status_code, two.json()["detail"]) == (400, "Lock one site at a time")
    assert one.json()["result"] == {"locked": 1}
    assert site_row(sites[0].id).status == "locked"


# Unlock


def test_staff_unlock_a_locked_site(signed_in: SignIn) -> None:
    org = make_org(site_limit=2)
    make_site(org)
    site = make_site(org, status="locked", name="Chakan")

    response = post_json(
        super_admin_client(signed_in), UNLOCK, {"siteId": str(site.id), "orgId": str(org.id)}
    )

    assert response.status_code == 200
    assert site_row(site.id).status == "live"
    [row] = audit_rows(action="unlock")
    assert (row.summary, row.org_id) == ("Unlocked site Chakan", org.pk)


def test_unlock_is_refused_at_the_limit(signed_in: SignIn) -> None:
    org = make_org(site_limit=1)
    make_site(org)
    site = make_site(org, status="locked")

    response = post_json(
        super_admin_client(signed_in), UNLOCK, {"siteId": str(site.id), "orgId": str(org.id)}
    )

    assert (response.status_code, response.json()["detail"]) == (
        400,
        "Site limit reached. Raise the site limit before unlocking.",
    )


@pytest.mark.parametrize("status", ["live", "deleted"])
def test_unlock_needs_a_locked_site(signed_in: SignIn, status: str) -> None:
    org = make_org()
    site = make_site(org, status=status)

    response = post_json(
        super_admin_client(signed_in), UNLOCK, {"siteId": str(site.id), "orgId": str(org.id)}
    )

    assert (response.status_code, response.json()["detail"]) == (400, "Locked site not found")


def test_unlock_in_a_deleted_org(signed_in: SignIn) -> None:
    org = make_org(is_deleted=True)
    site = make_site(org, status="locked")

    response = post_json(
        super_admin_client(signed_in), UNLOCK, {"siteId": str(site.id), "orgId": str(org.id)}
    )

    assert (response.status_code, response.json()["detail"]) == (400, "Organization not found")


# Facility area


def test_assigned_user_sets_the_area_with_an_audit_row(signed_in: SignIn) -> None:
    org = make_org()
    site = make_site(org)
    user = make_user(org, role="manager")
    assign_sites(user, site)

    response = post_json(signed_in(user), AREA, {"id": str(site.id), "facilityAreaSqm": "1500.5"})

    assert response.status_code == 200
    assert site_row(site.id).facility_area_sqm == Decimal("1500.5000")
    [row] = audit_rows(action="update")
    assert (row.old_data, row.new_data) == (
        {"facility_area_sqm": None},
        {"facility_area_sqm": "1500.5000"},
    )


def test_area_can_be_cleared(signed_in: SignIn) -> None:
    org = make_org()
    site = make_site(org, facility_area_sqm=Decimal(10))
    client = signed_in(make_user(org, role="org_admin"))

    post_json(client, AREA, {"id": str(site.id)})

    assert site_row(site.id).facility_area_sqm is None


@pytest.mark.parametrize("case", ["unassigned", "locked", "other_org"])
def test_area_needs_a_reachable_live_site(signed_in: SignIn, case: str) -> None:
    org = make_org()
    user = make_user(org, role="manager")
    site = make_site(make_org() if case == "other_org" else org)
    if case == "locked":
        site = make_site(org, status="locked")
        assign_sites(user, site)

    response = post_json(signed_in(user), AREA, {"id": str(site.id), "facilityAreaSqm": "1"})

    assert (response.status_code, response.json()["detail"]) == (404, "Site not found")


def test_reading_the_area(signed_in: SignIn) -> None:
    org = make_org()
    site = make_site(org, facility_area_sqm=Decimal("12.5"))
    client = signed_in(make_user(org, role="org_admin"))

    assert client.get(f"/api/v1/sites/{site.id}/facility_area").json() == {
        "facilityAreaSqm": "12.5000"
    }
    assert signed_in(make_user(org)).get(f"/api/v1/sites/{site.id}/facility_area").status_code == (
        404
    )


# Database guarantees and the org cascade


def test_an_assignment_cannot_point_at_another_orgs_site() -> None:
    org, other = make_org(), make_org()
    user, foreign = make_user(org), make_site(other)

    with scoped(org_scope(org)), pytest.raises(IntegrityError), transaction.atomic():
        SiteAssignment.objects.create(org=org, user=user, site=foreign)


def test_an_assignment_cannot_point_at_another_orgs_user() -> None:
    org, other = make_org(), make_org()
    site, stranger = make_site(org), make_user(other)

    with scoped(org_scope(org)), pytest.raises(DatabaseError), transaction.atomic():
        SiteAssignment.objects.create(org=org, user=stranger, site=site)


def test_deleting_an_org_deletes_its_sites(signed_in: SignIn) -> None:
    org = make_org()
    live, locked = make_site(org), make_site(org, status="locked")
    client = super_admin_client(signed_in)

    response = post_json(
        client, "/api/v1/orgs/delete", {"id": str(org.id), "orgCode": org.org_code}
    )

    assert response.status_code == 200
    assert {site_row(live.id).status, site_row(locked.id).status} == {"deleted"}
    assert site_row(locked.id).deleted_by is not None


def test_admin_org_list_counts_live_sites_only(signed_in: SignIn) -> None:
    org = make_org(org_code="COUNT1")
    make_site(org)
    make_site(org)
    make_site(org, status="locked")
    make_site(org, status="deleted")
    client = super_admin_client(signed_in)

    rows = client.get("/api/v1/orgs/list?search=COUNT1").json()["items"]

    assert rows[0]["sitesCount"] == 2


def test_audit_rows_name_their_site_even_after_delete(
    admin_client: Client, org: Organization
) -> None:
    site = make_site(org, name="Chakan")
    post_json(admin_client, DELETE, {"siteId": str(site.id)})

    page = admin_client.get("/api/v1/audit/org/logs").json()

    [row] = [r for r in page["rows"] if r["objectType"] == "sites"]
    assert (row["siteId"], row["siteName"]) == (str(site.id), "Chakan")


# GHG entries of a deleted or unlocked site (M4)


def entry_rows(org: Organization) -> list[Entry]:
    with scoped(Scope(kind="platform")):
        return list(Entry.objects.filter(org_id=org.pk).order_by("created_at", "pk"))


def test_deleting_a_site_deletes_its_entries(admin_client: Client, org: Organization) -> None:
    site, other = make_site(org), make_site(org)
    make_entry(org, site)
    make_entry(org, site, approval_status="review")
    kept = make_entry(org, other)

    assert post_json(admin_client, DELETE, {"siteId": str(site.id)}).status_code == 200

    rows = entry_rows(org)
    assert [r.pk for r in rows if r.deleted_at is None] == [kept.pk]
    assert all(r.deleted_by is not None for r in rows if r.deleted_at is not None)
    [row] = audit_rows(action="delete")
    assert row.old_data is not None
    assert row.old_data["_meta"] == {
        "esg_dm_submissions_deleted": 0,
        "ghg_entries_deleted": 2,
        "snapshots_deleted": 0,
    }


def test_unlocking_with_maker_checker_off_catches_the_site_up(signed_in: SignIn) -> None:
    org = make_org(site_limit=2)
    site = make_site(org, status="locked", name="Chakan")
    review = make_entry(org, site, approval_status="review")
    rejected = make_entry(org, site, question_code="Q4", scope="2", approval_status="rejected")
    child = make_entry(org, site, question_code="Q17", scope="3", parent=rejected)

    response = post_json(
        super_admin_client(signed_in), UNLOCK, {"siteId": str(site.id), "orgId": str(org.id)}
    )

    assert response.status_code == 200
    rows = {r.pk: r for r in entry_rows(org)}
    assert rows[review.pk].approval_status == "approved"
    assert rows[review.pk].deleted_at is None
    assert rows[rejected.pk].deleted_at is not None
    assert rows[child.pk].deleted_at is not None
    with scoped(Scope(kind="platform")):
        deleted = list(
            AuditLog.objects.filter(action="maker_checker_disabled_delete").order_by("action_at")
        )
    assert [(a.object_id, a.source) for a in deleted] == [
        (rejected.pk, "web"),
        (child.pk, "system"),
    ]
    assert deleted[0].summary == (
        "Deleted Purchased Electricity · Chakan · Jan 2025 · "
        "Rejected, removed when the site was unlocked with approvals off"
    )
    assert deleted[1].summary.endswith("· Its Q4 entry was rejected")
    with scoped(Scope(kind="platform")):
        [approved] = AuditLog.objects.filter(action="maker_checker_unlock_approve")
    assert (approved.object_id, approved.source) == (review.pk, "system")
    assert approved.old_data == {"approval_status": "review"}
    assert approved.new_data == {"approval_status": "approved"}
    assert approved.summary.endswith("· Approved when the site was unlocked with approvals off")


def test_unlocking_with_maker_checker_on_leaves_entries_alone(signed_in: SignIn) -> None:
    org = make_org(site_limit=2, maker_checker_enabled=True)
    site = make_site(org, status="locked")
    make_entry(org, site, approval_status="review")
    make_entry(org, site, approval_status="rejected")

    post_json(super_admin_client(signed_in), UNLOCK, {"siteId": str(site.id), "orgId": str(org.id)})

    assert sorted(r.approval_status for r in entry_rows(org)) == ["rejected", "review"]
    assert all(r.deleted_at is None for r in entry_rows(org))
