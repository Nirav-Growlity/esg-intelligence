"""Staff change requests over HTTP (approvals.md, "Admin change requests"): what is held, where,
what is stored, and how a Super Admin's decision applies it."""

from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone

from accounts.models import User
from approvals.models import ChangeRequest, ChangeStatus
from audit.models import AuditLog
from orgs.models import Organization
from sites.models import Site, SiteStatus
from tenancy.scope import scoped
from tests.approvals_requests_factories import (
    PLATFORM,
    admin_log,
    change_request,
    client_for,
    decide_change,
    make_access_request,
    make_change_request,
    staff,
)
from tests.conftest import post_op
from tests.factories import make_org, make_site, make_user, org_scope
from tests.test_orgs_permissions import WRITES as ORG_WRITES

pytestmark = pytest.mark.django_db

DELETES = ("organizations.delete", "users.delete")


def _org() -> Organization:
    org = make_org(industry="1010", measurement_year="Financial Year")
    make_user(org, role="org_admin", mobile="9876543210", designation="Chief")
    return org


def _site_update(site: Site, **changes: Any) -> dict[str, Any]:
    return {
        "id": str(site.id),
        "siteCode": site.site_code,
        "siteName": site.name,
        "address": site.address,
        "landmark": site.landmark,
        "country": site.country,
        "state": site.state,
        "city": site.city,
        "zipCode": site.zip_code,
        "type": site.type,
        **changes,
    }


def _site(site: Site) -> Site:
    with scoped(PLATFORM):
        return Site.objects.get(pk=site.pk)


def _requests() -> int:
    with scoped(PLATFORM):
        return ChangeRequest.objects.count()


def test_an_org_update_is_held_with_only_the_changed_fields() -> None:
    org = _org()
    admin = staff("admin")
    path, body = ORG_WRITES["update"](org)

    response = post_op(client_for(admin), path, body)

    assert response.status_code == 202, response.content
    held = response.json()
    assert held["pending"] is True
    assert held["detail"] == "Sent to Super Admin for approval"
    request = change_request(held["changeRequestId"])
    assert request.change_type == "organization.update"
    assert (request.target_type, request.target_id, request.org_id) == (
        "organizations",
        org.pk,
        org.pk,
    )
    assert request.payload == {"id": str(org.pk), "company_name": "Renamed Org"}
    assert request.before == {"company_name": "Acme Industries"}
    assert request.summary == "Update organization Renamed Org"
    log = admin_log("change_request", request.pk)
    assert (log.org_id, log.actor_id, log.module) == (None, admin.pk, "admin")
    assert log.summary == "Asked for approval: Update organization Renamed Org"
    with scoped(org_scope(org)):
        assert Organization.objects.get(pk=org.pk).company_name == "Acme Industries"
        # Kept off the organization's own log.
        assert not AuditLog.objects.filter(action="change_request").exists()


def test_approving_applies_the_change_as_the_super_admin() -> None:
    org = _org()
    path, body = ORG_WRITES["update"](org)
    held = post_op(client_for(staff("admin")), path, body).json()
    super_admin = staff("super_admin")

    response = decide_change(client_for(super_admin), held["changeRequestId"], note="Checked")

    assert response.status_code == 200, response.content
    assert response.json()["result"]["status"] == "approved"
    with scoped(org_scope(org)):
        assert Organization.objects.get(pk=org.pk).company_name == "Renamed Org"
        applied = AuditLog.objects.get(object_type="organizations", action="update")
    assert applied.actor_id == super_admin.pk
    request = change_request(held["changeRequestId"])
    assert (request.status, request.decided_by_id) == (ChangeStatus.APPROVED, super_admin.pk)
    assert request.decision_note == "Checked"
    assert admin_log("change_approve", request.pk).summary == (
        "Approved: Update organization Renamed Org"
    )


def test_an_unchanged_form_is_refused() -> None:
    org = _org()
    path, body = ORG_WRITES["update"](org)

    response = post_op(client_for(staff("admin")), path, {**body, "companyName": "Acme Industries"})

    assert response.status_code == 400
    assert response.json()["detail"] == "Nothing was changed."
    assert _requests() == 0


def test_a_second_change_to_the_same_record_is_refused() -> None:
    org = _org()
    site = make_site(org)
    client = client_for(staff("admin"))
    first = post_op(client, "/api/v1/sites/update", _site_update(site, siteName="Renamed"))

    second = post_op(client, "/api/v1/sites/update", _site_update(site, siteName="Again"))

    assert first.status_code == 202
    assert second.status_code == 409
    assert second.json()["detail"] == (
        "This record already has a change waiting for Super Admin approval."
    )


def test_a_held_delete_looks_the_site_up_itself() -> None:
    org = _org()
    locked = make_site(org, status=SiteStatus.LOCKED)
    client = client_for(staff("admin", *DELETES))
    body = {"orgId": str(org.id)}

    missing = post_op(client, "/api/v1/sites/delete", {**body, "siteId": str(org.id)})
    # Today's hold finds live and locked sites, so a locked site's delete is queued.
    queued = post_op(client, "/api/v1/sites/delete", {**body, "siteId": str(locked.id)})

    assert missing.status_code == 404
    assert missing.json()["detail"] == "Record not found"
    assert queued.status_code == 202


def test_a_held_lock_of_a_locked_site_fails_on_approve_and_waits_again() -> None:
    org = _org()
    locked = make_site(org, status=SiteStatus.LOCKED)
    body = {"siteIds": [str(locked.id)], "orgId": str(org.id)}
    held = post_op(client_for(staff("admin")), "/api/v1/sites/lock", body).json()

    response = decide_change(client_for(staff("super_admin")), held["changeRequestId"])

    assert response.status_code == 409
    assert response.json()["detail"] == "Site not found"
    request = change_request(held["changeRequestId"])
    # Saved although the answer is an error: the request records why the approve failed.
    assert (request.status, request.last_error) == (ChangeStatus.PENDING, "Site not found")
    assert admin_log("change_approve_failed", request.pk).new_data == {"error": "Site not found"}


def test_approving_after_the_record_changed_puts_the_request_back() -> None:
    org = _org()
    site = make_site(org)
    held = post_op(
        client_for(staff("admin")), "/api/v1/sites/update", _site_update(site, siteName="Mine")
    ).json()
    super_admin = client_for(staff("super_admin"))
    # Only the fields the request changes are compared (ChangeRequests.ts changedSince).
    edited = post_op(super_admin, "/api/v1/sites/update", _site_update(site, siteName="Theirs"))

    response = decide_change(super_admin, held["changeRequestId"])

    assert edited.status_code == 200
    assert response.status_code == 409
    changed = "This record changed after the request. Reject it and ask for a new one."
    assert response.json()["detail"] == changed
    assert change_request(held["changeRequestId"]).last_error == changed
    assert _site(site).name == "Theirs"


def test_an_approve_that_still_matches_overlays_the_change_on_the_record() -> None:
    org = _org()
    site = make_site(org, facility_area_sqm="250.0000")
    held = post_op(
        client_for(staff("admin")), "/api/v1/sites/update", _site_update(site, siteName="Mine")
    ).json()

    response = decide_change(client_for(staff("super_admin")), held["changeRequestId"])

    assert response.status_code == 200, response.content
    saved = _site(site)
    # The form left the area out, so the approve keeps the record's (fullForm).
    assert (saved.name, str(saved.facility_area_sqm)) == ("Mine", "250.0000")


def test_reject_needs_a_reason_and_changes_nothing() -> None:
    org = _org()
    site = make_site(org)
    held = post_op(
        client_for(staff("admin")), "/api/v1/sites/update", _site_update(site, siteName="Mine")
    ).json()
    client = client_for(staff("super_admin"))

    unexplained = decide_change(client, held["changeRequestId"], "reject", note="  ")
    rejected = decide_change(client, held["changeRequestId"], "reject", note="Wrong site")
    again = decide_change(client, held["changeRequestId"], "approve")

    assert unexplained.status_code == 400
    assert unexplained.json()["detail"] == "A reason is required to reject"
    assert rejected.status_code == 200
    assert rejected.json()["result"]["status"] == "rejected"
    assert again.status_code == 409
    assert again.json()["detail"] == "This request was already decided"
    assert _site(site).name == "Pune Plant"
    log = admin_log("change_reject", held["changeRequestId"])
    assert (log.org_id, log.new_data) == (None, {"note": "Wrong site"})


@pytest.mark.parametrize("role", ["admin", "admin_user"])
def test_only_super_admin_decides(role: str) -> None:
    request = make_change_request(_org())

    response = decide_change(client_for(staff(role)), request.pk)

    assert response.status_code == 403
    assert response.json()["detail"] == "Only Super Admin can approve or reject changes"


def test_a_dry_run_hold_saves_nothing() -> None:
    org = _org()
    path, body = ORG_WRITES["update"](org)

    response = post_op(client_for(staff("admin")), f"{path}?dryRun=true", body)

    assert response.status_code == 202
    assert response.json()["changeRequestId"] is None
    assert _requests() == 0


def test_the_checks_before_the_hold_still_refuse() -> None:
    org = _org()
    with scoped(org_scope(org)):
        Organization.objects.filter(pk=org.pk).update(site_limit=1)
    make_site(org)
    with scoped(org_scope(org)):
        only_admin = User.objects.get(org=org, role="org_admin")
    client = client_for(staff("admin"))

    at_limit = post_op(client, "/api/v1/sites/create", {**_new_site(org)})
    demoted = post_op(
        client,
        "/api/v1/users/update",
        {"id": str(only_admin.id), "isActive": True, "role": "owner"},
    )

    assert at_limit.status_code == 400
    assert demoted.status_code == 409
    assert _requests() == 0


def _new_site(org: Organization) -> dict[str, Any]:
    return {
        "orgId": str(org.id),
        "siteCode": "PUNE01",
        "siteName": "Pune Plant",
        "address": "Plot 4, MIDC Chakan, Pune",
        "landmark": "Toll plaza",
        "country": "IN",
        "state": "IN-MH",
        "city": "Pune",
        "zipCode": "410501",
        "type": "Factory",
    }


def test_lists_detail_and_pending_counts() -> None:
    org = _org()
    site = make_site(org)
    admin = staff("admin", *DELETES)
    held = post_op(
        client_for(admin), "/api/v1/sites/delete", {"siteId": str(site.id), "orgId": str(org.id)}
    ).json()
    decided = make_change_request(org, status=ChangeStatus.REJECTED)
    make_access_request(org)
    super_admin = client_for(staff("super_admin"))

    pending = super_admin.get("/api/v1/approvals/changes").json()["requests"]
    history = super_admin.get("/api/v1/approvals/changes", {"view": "history"}).json()["requests"]
    detail = super_admin.get(f"/api/v1/approvals/changes/{held['changeRequestId']}").json()
    counts = super_admin.get("/api/v1/approvals/pending_counts").json()

    assert [row["id"] for row in pending] == [held["changeRequestId"]]
    assert pending[0]["requesterName"] == admin.name
    assert pending[0]["orgName"] == "Acme Industries"
    assert [row["id"] for row in history] == [str(decided.pk)]
    assert detail["summary"] == "Delete site Pune Plant"
    assert detail["after"] is None
    assert detail["before"]["site_name"] == "Pune Plant"
    assert counts == {"changes": 1, "access": 1}
    assert super_admin.get("/api/v1/approvals/changes", {"view": "x"}).json()["detail"] == (
        "Invalid view"
    )
    unknown = super_admin.get(f"/api/v1/approvals/changes/{org.id}")
    assert (unknown.status_code, unknown.json()["detail"]) == (404, "Change request not found")
    other = client_for(admin)
    assert other.get("/api/v1/approvals/changes").status_code == 403
    assert other.get("/api/v1/approvals/pending_counts").status_code == 403


def test_the_lists_narrow_to_one_organization() -> None:
    org, other = _org(), _org()
    waiting = make_change_request(org)
    decided = make_change_request(org, status=ChangeStatus.REJECTED)
    make_change_request(other)
    make_change_request(other, status=ChangeStatus.REJECTED)
    super_admin = client_for(staff("super_admin"))

    def ids(view: str) -> list[str]:
        params = {"view": view, "orgId": str(org.id)}
        rows = super_admin.get("/api/v1/approvals/changes", params).json()["requests"]
        return [row["id"] for row in rows]

    assert ids("pending") == [str(waiting.pk)]
    assert ids("history") == [str(decided.pk)]


@pytest.mark.parametrize("role", ["admin", "admin_user"])
def test_only_super_admin_lists_an_organizations_changes(role: str) -> None:
    org = _org()
    make_change_request(org)

    response = client_for(staff(role)).get("/api/v1/approvals/changes", {"orgId": str(org.id)})

    assert response.status_code == 403


def test_staff_lists_see_which_records_wait() -> None:
    org = _org()
    site, other = make_site(org), make_site(org)
    admin = staff("admin")
    post_op(client_for(admin), "/api/v1/sites/update", _site_update(site, siteName="Mine"))

    response = client_for(admin).get("/api/v1/approvals/changes/waiting", {"targetType": "sites"})

    assert response.status_code == 200
    assert response.json()["targetIds"] == [str(site.id)]
    assert str(other.id) not in response.json()["targetIds"]


def test_a_stale_applying_request_reads_as_pending_and_can_be_decided() -> None:
    # A migrated request whose approve was cut off (ChangeRequests.ts:17-20).
    request = make_change_request(_org(), status=ChangeStatus.APPLYING)
    with scoped(PLATFORM):
        ChangeRequest.objects.filter(pk=request.pk).update(
            updated_at=timezone.now() - timedelta(minutes=11)
        )
    client = client_for(staff("super_admin"))

    row = client.get("/api/v1/approvals/changes").json()["requests"][0]
    rejected = decide_change(client, request.pk, "reject", note="Stale")

    assert row["status"] == "pending"
    assert row["lastError"] == (
        "The last approve did not finish. Check the record before approving again."
    )
    assert rejected.status_code == 200


def test_a_fresh_applying_request_is_not_decidable() -> None:
    request = make_change_request(_org(), status=ChangeStatus.APPLYING)

    response = decide_change(client_for(staff("super_admin")), request.pk, "reject", note="x")

    assert response.status_code == 409
