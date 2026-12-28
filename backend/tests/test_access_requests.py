"""Edit-access requests over HTTP (approvals.md, "Admin access requests"; permissions.md,
"Edit-access requests" and "Read-only enforcement while logged in as a client")."""

from datetime import timedelta
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from accounts.models import User
from approvals.models import AccessRequest, AccessStatus
from orgs.models import Organization
from tenancy.scope import scoped
from tests.approvals_requests_factories import (
    PLATFORM,
    admin_log,
    client_for,
    expire,
    grant,
    make_access_request,
    staff,
)
from tests.conftest import post_json
from tests.factories import make_org, make_user

pytestmark = pytest.mark.django_db

REASON = "Fix the March electricity entries"
# A write the org admin may make, so only the read-only rule can refuse it.
WRITE = ("/api/v1/orgs/change_measurement_year", {"measurementYear": "Calendar Year"})


def _ask(client: Client, org: Organization, **body: Any) -> Any:
    values = {"orgId": str(org.id), "reason": REASON, "hours": 2, **body}
    return post_json(client, "/api/v1/approvals/request_access", values)


def _decide(client: Client, request_id: Any, decision: str, **body: Any) -> Any:
    values = {"id": str(request_id), "decision": decision, **body}
    return post_json(client, "/api/v1/approvals/decide_access", values)


def _stored(request_id: Any) -> AccessRequest:
    with scoped(PLATFORM):
        return AccessRequest.objects.get(pk=request_id)


def _org() -> tuple[Organization, User]:
    org = make_org()
    return org, make_user(org, role="org_admin")


def test_staff_ask_for_edit_access() -> None:
    org, _ = _org()
    admin = staff("admin")

    response = _ask(client_for(admin), org, reason=f"  {REASON}  ")

    assert response.status_code == 201, response.content
    request = _stored(response.json()["result"]["id"])
    assert (request.status, request.requested_hours, request.reason) == ("pending", 2, REASON)
    log = admin_log("org_access_request", request.pk)
    assert log.org_id is None
    assert log.summary == "Asked for 2 h edit access to Acme Industries"


@pytest.mark.parametrize(
    ("body", "status", "detail"),
    [
        ({"reason": "Too short"}, 400, "Reason must be at least 10 characters"),
        ({"hours": 3}, 400, "Pick a valid duration"),
        ({"orgId": "019b0000-0000-7000-8000-000000000000"}, 409, "Organization not found"),
    ],
)
def test_a_request_is_checked(body: dict[str, Any], status: int, detail: str) -> None:
    org, _ = _org()

    response = _ask(client_for(staff("admin")), org, **body)

    assert (response.status_code, response.json()["detail"]) == (status, detail)


def test_who_may_ask() -> None:
    org, org_admin = _org()

    super_admin = _ask(client_for(staff("super_admin")), org)
    no_grant = _ask(client_for(make_user(None, role="", platform_role="admin")), org)
    client = _ask(client_for(org_admin), org)

    assert (super_admin.status_code, super_admin.json()["detail"]) == (
        400,
        "Super Admin already has full access",
    )
    assert (no_grant.status_code, no_grant.json()["detail"]) == (403, "Forbidden")
    assert client.status_code == 403


def test_one_pending_request_or_active_grant_per_org() -> None:
    org, _ = _org()
    admin = staff("admin")
    client = client_for(admin)

    first = _ask(client, org)
    second = _ask(client, org)
    _decide(client_for(staff("super_admin")), first.json()["result"]["id"], "approve", hours=1)
    while_active = _ask(client, org)

    assert first.status_code == 201
    message = "You already have a pending request or active access for this organization."
    assert (second.status_code, second.json()["detail"]) == (409, message)
    assert while_active.status_code == 409


def test_approve_grants_the_hours_the_super_admin_picks() -> None:
    org, _ = _org()
    request = make_access_request(org, staff("admin"), requested_hours=2)
    before = timezone.now()

    response = _decide(client_for(staff("super_admin")), request.pk, "approve", hours=8)

    assert response.status_code == 200, response.content
    stored = _stored(request.pk)
    assert (stored.status, stored.granted_hours, stored.decision_note) == ("approved", 8, "")
    assert stored.expires_at is not None
    assert before + timedelta(hours=8) - timedelta(minutes=1) < stored.expires_at
    assert stored.expires_at < timezone.now() + timedelta(hours=8, minutes=1)
    assert admin_log("org_access_approve", request.pk).summary == (
        "Gave Test User 8 h edit access to Acme Industries"
    )


def test_decisions_are_checked() -> None:
    org, _ = _org()
    request = make_access_request(org, staff("admin"))
    super_admin = client_for(staff("super_admin"))

    by_admin = _decide(client_for(staff("admin")), request.pk, "approve", hours=2)
    no_hours = _decide(super_admin, request.pk, "approve")
    no_reason = _decide(super_admin, request.pk, "reject", note=" ")
    revoke_pending = _decide(super_admin, request.pk, "revoke")
    rejected = _decide(super_admin, request.pk, "reject", note="Not needed")
    again = _decide(super_admin, request.pk, "approve", hours=2)

    assert (by_admin.status_code, by_admin.json()["detail"]) == (
        403,
        "Only Super Admin can decide access requests",
    )
    assert (no_hours.status_code, no_hours.json()["detail"]) == (400, "Pick a valid duration")
    assert (no_reason.status_code, no_reason.json()["detail"]) == (
        400,
        "A reason is required to reject",
    )
    assert revoke_pending.status_code == 409
    assert rejected.status_code == 200
    assert _stored(request.pk).decision_note == "Not needed"
    assert (again.status_code, again.json()["detail"]) == (409, "This request was already decided")


def test_cancel_only_your_own_pending_request() -> None:
    org, _ = _org()
    admin = staff("admin")
    mine = make_access_request(org, admin)
    theirs = make_access_request(make_org(), staff("admin_user"))
    client = client_for(admin)

    cancelled = post_json(client, "/api/v1/approvals/cancel_access", {"id": str(mine.pk)})
    other = post_json(client, "/api/v1/approvals/cancel_access", {"id": str(theirs.pk)})
    twice = post_json(client, "/api/v1/approvals/cancel_access", {"id": str(mine.pk)})

    assert cancelled.status_code == 200
    assert _stored(mine.pk).status == AccessStatus.CANCELLED
    assert (other.status_code, other.json()["detail"]) == (
        409,
        "Only your own pending requests can be cancelled",
    )
    assert twice.status_code == 409


def test_list_views() -> None:
    org, _ = _org()
    admin = staff("admin")
    pending = make_access_request(org, admin)
    active = grant(make_org(), admin)
    expired = grant(make_org(), staff("admin_user"))
    expire(expired.pk)
    super_admin = client_for(staff("super_admin"))

    def ids(client: Client, view: str) -> list[str]:
        rows = client.get("/api/v1/approvals/access", {"view": view}).json()["requests"]
        return sorted(row["id"] for row in rows)

    mine = client_for(admin).get("/api/v1/approvals/access").json()["requests"]

    assert sorted(row["id"] for row in mine) == sorted([str(pending.pk), str(active.pk)])
    assert ids(super_admin, "pending") == [str(pending.pk)]
    assert ids(super_admin, "active") == [str(active.pk)]
    assert ids(super_admin, "history") == [str(expired.pk)]
    history = super_admin.get("/api/v1/approvals/access", {"view": "history"}).json()
    # Never stored as expired: the database clock decides.
    assert history["requests"][0]["state"] == "expired"
    assert _stored(expired.pk).status == AccessStatus.APPROVED
    assert client_for(admin).get("/api/v1/approvals/access", {"view": "pending"}).status_code == 403
    invalid = super_admin.get("/api/v1/approvals/access", {"view": "all"})
    assert (invalid.status_code, invalid.json()["detail"]) == (400, "Invalid view")


def test_the_lists_narrow_to_one_organization() -> None:
    org, org_admin = _org()
    admin = staff("admin")
    mine = make_access_request(org, admin)
    theirs = make_access_request(org, staff("admin_user"))
    make_access_request(make_org(), admin)

    def ask(client: Client, view: str) -> Any:
        params = {"view": view, "orgId": str(org.id)}
        return client.get("/api/v1/approvals/access", params)

    def ids(client: Client, view: str) -> list[str]:
        return sorted(row["id"] for row in ask(client, view).json()["requests"])

    everyones = sorted([str(mine.pk), str(theirs.pk)])
    assert ids(client_for(staff("super_admin")), "pending") == everyones
    # An organization narrows what a caller may see, it never widens it.
    assert ids(client_for(admin), "mine") == [str(mine.pk)]
    assert ask(client_for(admin), "pending").status_code == 403
    no_grant = make_user(None, role="", platform_role="admin")
    assert ask(client_for(no_grant), "mine").status_code == 403
    assert ask(client_for(org_admin), "mine").status_code == 403


def test_login_as_is_read_only_until_a_grant_and_again_after_revoke() -> None:
    org, org_admin = _org()
    admin = staff("admin")
    client = client_for(org_admin, as_staff=admin)
    super_admin = client_for(staff("super_admin"))

    before = post_json(client, *WRITE)
    request = make_access_request(org, admin)
    _decide(super_admin, request.pk, "approve", hours=1)
    granted = post_json(client, *WRITE)
    _decide(super_admin, request.pk, "revoke")
    revoked = post_json(client, *WRITE)

    assert before.status_code == 403
    assert before.json()["type"] == "impersonation_read_only"
    assert granted.status_code == 200, granted.content
    assert revoked.status_code == 403
    assert revoked.json()["type"] == "impersonation_read_only"
    # The session stays: reads still work.
    assert client.get("/api/v1/accounts/session").status_code == 200


def test_an_expired_grant_is_read_only_on_the_next_write() -> None:
    org, org_admin = _org()
    admin = staff("admin")
    access = grant(org, admin)
    client = client_for(org_admin, as_staff=admin)

    granted = post_json(client, *WRITE)
    expire(access.pk)
    expired = post_json(client, *WRITE)

    assert granted.status_code == 200
    assert expired.status_code == 403
    assert expired.json()["type"] == "impersonation_read_only"


def test_a_grant_covers_one_org_and_one_staff_member() -> None:
    org, org_admin = _org()
    admin = staff("admin")
    grant(make_org(), admin)
    grant(org, staff("admin"))

    response = post_json(client_for(org_admin, as_staff=admin), *WRITE)

    assert response.status_code == 403


def test_pending_counts_include_access_requests() -> None:
    org, _ = _org()
    make_access_request(org, staff("admin"))
    grant(make_org(), staff("admin"))

    counts = client_for(staff("super_admin")).get("/api/v1/approvals/pending_counts").json()

    assert counts == {"changes": 0, "access": 1}
