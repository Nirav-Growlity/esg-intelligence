"""The three audit screens (audit.md O3, O4, O6, O7): who sees which row (D2), permissions,
filters, paging, detail, filter options and the actor summary."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from accounts.models import User
from audit.models import AuditLog
from audit.writer import record
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.factories import make_org, make_user

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
ORG = "/api/v1/audit/org"
GROWLITY = "/api/v1/audit/growlity"
ADMIN = "/api/v1/audit/admin"
NO_ACCESS = "You don't have access to audit logs"


def actor_scope(
    org: Organization | None,
    actor: User | None,
    *,
    impersonator: User | None = None,
    email: str = "",
    ip: str | None = None,
) -> Scope:
    """The scope a request by `actor` writes under; no org is a sign-in event."""
    return Scope(
        kind="org" if org else "auth",
        org_id=org.pk if org else None,
        user_id=actor.pk if actor else None,
        actor_kind="user" if actor else "anonymous",
        impersonator_id=impersonator.pk if impersonator else None,
        actor_role=(actor.platform_role or actor.role) if actor else "unknown",
        actor_name=actor.name if actor else None,
        actor_email=actor.email if actor else email,
        ip_address=ip,
        user_agent="pytest-agent",
    )


def write(
    org: Organization | None,
    actor: User | None,
    *,
    impersonator: User | None = None,
    email: str = "",
    ip: str | None = None,
    **entry: Any,
) -> AuditLog:
    values: dict[str, Any] = {"action": "update", "module": "ghg", "object_type": "entries"}
    values |= entry
    with scoped(actor_scope(org, actor, impersonator=impersonator, email=email, ip=ip)):
        row = record(**values)
    assert row is not None
    return row


@dataclass
class World:
    org: Organization
    other_org: Organization
    org_admin: User
    owner: User
    manager: User
    admin: User
    super_admin: User
    member_row: AuditLog
    other_org_row: AuditLog
    staff_row: AuditLog
    impersonated_row: AuditLog
    stranger_row: AuditLog
    staff_signin_row: AuditLog


@pytest.fixture
def world() -> World:
    return make_world()


def make_world() -> World:
    """One row of each D2 kind, plus a second org's member row."""
    org, other_org = make_org(company_name="Acme"), make_org(company_name="Globex")
    org_admin = make_user(org, role="org_admin", name="Olga Admin")
    manager = make_user(org, role="manager", name="Mona Manager")
    other_member = make_user(other_org, role="manager", name="Gus Globex")
    admin = make_user(
        None,
        role="",
        platform_role="admin",
        name="Ada Staff",
        staff_permissions=["audit_logs.view", "admin_logs.view"],
    )
    super_admin = make_user(None, role="", platform_role="super_admin", name="Sam Super")
    return World(
        org=org,
        other_org=other_org,
        org_admin=org_admin,
        owner=make_user(org, role="owner", name="Owen Owner"),
        manager=manager,
        admin=admin,
        super_admin=super_admin,
        member_row=write(org, manager, summary="Manager saved fuel", ip="10.0.0.7"),
        other_org_row=write(other_org, other_member, summary="Globex saved fuel"),
        staff_row=write(
            org, admin, module="organization", object_type="organizations", summary="Staff edit"
        ),
        impersonated_row=write(
            org, org_admin, impersonator=super_admin, summary="Saved while logged in as"
        ),
        stranger_row=write(
            None,
            None,
            action="login_failed",
            module="auth",
            object_type="users",
            email="nobody@example.com",
            summary="Failed sign-in for nobody@example.com",
        ),
        staff_signin_row=write(
            None, admin, action="logout", module="auth", object_type="users", summary="Signed out"
        ),
    )


def ok(response: Any) -> Any:
    assert response.status_code == 200, response.content
    return response.json()


def ids(response: Any) -> set[str]:
    return {row["id"] for row in ok(response)["rows"]}


def detail(response: Any) -> str:
    return str(response.json()["detail"])


# Who sees which row (audit.md D2)


def test_org_sees_only_its_own_members_work(signed_in: SignIn, world: World) -> None:
    client = signed_in(world.org_admin)

    assert ids(client.get(f"{ORG}/logs")) == {str(world.member_row.pk)}


def test_upload_bookkeeping_stays_off_the_org_screen(signed_in: SignIn, world: World) -> None:
    """Rows today's org log never had (ADR 0024): presigned uploads. Growlity still sees them."""
    upload = write(world.org, world.manager, action="insert", module="files", object_type="uploads")

    assert str(upload.pk) not in ids(signed_in(world.org_admin).get(f"{ORG}/logs"))
    assert str(upload.pk) in ids(signed_in(world.admin).get(f"{GROWLITY}/logs"))


def test_org_route_ignores_the_org_and_platform_picks(signed_in: SignIn, world: World) -> None:
    client = signed_in(world.owner)

    picked = client.get(f"{ORG}/logs", {"orgId": str(world.other_org.pk), "platformOnly": "true"})

    assert ids(picked) == {str(world.member_row.pk)}


def test_growlity_sees_client_and_anonymous_rows_but_no_staff_work(
    signed_in: SignIn, world: World
) -> None:
    client = signed_in(world.admin)

    assert ids(client.get(f"{GROWLITY}/logs")) == {
        str(world.member_row.pk),
        str(world.other_org_row.pk),
        str(world.stranger_row.pk),
    }


def test_growlity_narrows_to_a_picked_org_or_to_platform_rows(
    signed_in: SignIn, world: World
) -> None:
    client = signed_in(world.admin)

    assert ids(client.get(f"{GROWLITY}/logs", {"orgId": str(world.other_org.pk)})) == {
        str(world.other_org_row.pk)
    }
    assert ids(client.get(f"{GROWLITY}/logs", {"platformOnly": "true"})) == {
        str(world.stranger_row.pk)
    }


def test_admin_logs_show_staff_work_without_login_as_to_other_staff(
    signed_in: SignIn, world: World
) -> None:
    client = signed_in(world.admin)

    assert ids(client.get(f"{ADMIN}/logs")) == {
        str(world.staff_row.pk),
        str(world.staff_signin_row.pk),
    }


def test_admin_logs_show_login_as_work_to_super_admin(signed_in: SignIn, world: World) -> None:
    client = signed_in(world.super_admin)

    assert ids(client.get(f"{ADMIN}/logs")) == {
        str(world.staff_row.pk),
        str(world.staff_signin_row.pk),
        str(world.impersonated_row.pk),
    }


def test_super_admin_finds_login_as_work_by_the_staff_member(
    signed_in: SignIn, world: World
) -> None:
    client = signed_in(world.super_admin)

    found = client.get(f"{ADMIN}/logs", {"actorId": str(world.super_admin.pk)})

    assert ids(found) == {str(world.impersonated_row.pk)}


def test_details_outside_the_screen_read_as_not_found(signed_in: SignIn, world: World) -> None:
    client = signed_in(world.org_admin)
    for row in (world.staff_row, world.impersonated_row, world.other_org_row, world.stranger_row):
        response = client.get(f"{ORG}/logs/{row.pk}")
        assert response.status_code == 404
        assert detail(response) == "Audit log not found"

    client = signed_in(world.admin)
    assert client.get(f"{GROWLITY}/logs/{world.staff_row.pk}").status_code == 404
    hidden = client.get(f"{ADMIN}/logs/{world.impersonated_row.pk}")
    assert hidden.status_code == 404
    assert detail(hidden) == "Admin log not found"
    assert client.get(f"{ADMIN}/logs/{world.member_row.pk}").status_code == 404

    client = signed_in(world.super_admin)
    shown = ok(client.get(f"{ADMIN}/logs/{world.impersonated_row.pk}"))
    assert shown["id"] == str(world.impersonated_row.pk)


# Who may open each screen


def test_org_screen_is_for_org_admin_and_owner(signed_in: SignIn, world: World) -> None:
    for user in (world.manager, world.admin):
        client = signed_in(user)
        for path in (
            f"{ORG}/logs",
            f"{ORG}/logs/{world.member_row.pk}",
            f"{ORG}/filter-options",
            f"{ORG}/actors/me/summary",
        ):
            response = client.get(path)
            assert response.status_code == 403, path
            assert detail(response) == NO_ACCESS


def test_growlity_screen_needs_the_audit_logs_grant(signed_in: SignIn, world: World) -> None:
    without = make_user(None, role="", platform_role="admin", staff_permissions=["users.view"])
    for user in (without, world.org_admin):
        client = signed_in(user)
        for path in (
            f"{GROWLITY}/logs",
            f"{GROWLITY}/logs/{world.member_row.pk}",
            f"{GROWLITY}/filter-options",
            f"{GROWLITY}/actors/me/summary",
        ):
            assert client.get(path).status_code == 403, path


def test_admin_logs_need_the_admin_logs_grant(signed_in: SignIn, world: World) -> None:
    without = make_user(None, role="", platform_role="admin", staff_permissions=["audit_logs.view"])
    client = signed_in(without)

    for path in (
        f"{ADMIN}/logs",
        f"{ADMIN}/logs/{world.staff_row.pk}",
        f"{ADMIN}/filter-options",
    ):
        assert client.get(path).status_code == 403, path


def test_screens_need_a_session(api: Client) -> None:
    assert api.get(f"{ORG}/logs").status_code == 401
    assert api.get(f"{GROWLITY}/logs").status_code == 401


# List rows


def test_list_row_fields(signed_in: SignIn, world: World) -> None:
    client = signed_in(world.admin)

    body = ok(client.get(f"{GROWLITY}/logs", {"orgId": str(world.org.pk)}))

    assert body["total"] == 1
    (row,) = body["rows"]
    assert row["actorId"] == str(world.manager.pk)
    assert row["actorName"] == "Mona Manager"
    assert row["actorRole"] == "manager"
    assert row["orgId"] == str(world.org.pk)
    assert row["orgName"] == "Acme"
    assert row["summary"] == "Manager saved fuel"
    assert row["source"] == "web"
    assert row["impersonatedBy"] is None
    assert "ipAddress" not in row


def test_super_admin_sees_who_logged_in_as(signed_in: SignIn, world: World) -> None:
    client = signed_in(world.super_admin)

    row = ok(client.get(f"{ADMIN}/logs/{world.impersonated_row.pk}"))

    assert row["actorName"] == "Olga Admin"
    assert row["impersonatedBy"] == str(world.super_admin.pk)
    assert row["impersonatorName"] == "Sam Super"
    assert row["impersonatorRole"] == "super_admin"


def test_rows_without_a_summary_get_a_readable_one(signed_in: SignIn) -> None:
    org = make_org()
    viewer = make_user(org, role="org_admin")
    write(
        org,
        viewer,
        action="delete",
        ques_code="fuel_type",
        period_start=date(2025, 4, 1),
        summary="",
    )
    write(org, viewer, action="create", object_type="mystery_rows", summary="", source="legacy")

    rows = ok(signed_in(viewer).get(f"{ORG}/logs"))["rows"]

    assert [r["summary"] for r in rows] == [
        "Added Mystery rows",
        "Deleted GHG entry · Fuel type · Apr 2025",
    ]
    assert rows[1]["quesLabel"] == "Fuel type"
    assert rows[0]["quesLabel"] is None


def test_newest_first_in_pages(signed_in: SignIn) -> None:
    org = make_org()
    viewer = make_user(org, role="org_admin")
    written = [write(org, viewer, summary=f"row {n}") for n in range(5)]

    page = ok(signed_in(viewer).get(f"{ORG}/logs", {"limit": 2, "page": 2}))

    assert page["total"] == 5
    assert [r["id"] for r in page["rows"]] == [str(written[2].pk), str(written[1].pk)]


@pytest.mark.parametrize(
    "query",
    [
        {"limit": 0},
        {"limit": 101},
        {"page": 0},
        {"actorId": "someone"},
        {"module": ["x"] * 51},
        {"module": "y" * 61},
        {"module": "  "},
        {"from": "yesterday"},
    ],
)
def test_bad_filters_are_refused(signed_in: SignIn, world: World, query: dict[str, Any]) -> None:
    response = signed_in(world.org_admin).get(f"{ORG}/logs", query)

    assert response.status_code == 422


def test_from_after_to_is_refused(signed_in: SignIn, world: World) -> None:
    response = signed_in(world.org_admin).get(
        f"{ORG}/logs", {"from": "2026-02-01", "to": "2026-01-01"}
    )

    assert response.status_code == 422
    assert "from must be before to" in response.json()["errors"][0]["message"]


# Filters

Busy = tuple[Organization, Any, Any, dict[str, AuditLog]]


@pytest.fixture
def busy_org() -> Busy:
    org = make_org()
    viewer = make_user(org, role="owner", name="Vik Viewer")
    other = make_user(org, role="user", name="Uma User")
    rows = {
        "fuel": write(
            org,
            other,
            ques_code="Q1",
            site_id=uuid.uuid7(),
            object_id=uuid.uuid7(),
            period_start=date(2025, 4, 1),
            before={"consumption": 1, "unit": "kg"},
            after={"consumption": 2, "unit": "kg"},
            summary="Updated diesel consumption",
        ),
        "travel": write(
            org,
            other,
            action="create",
            ques_code="Q6",
            period_start=date(2025, 6, 1),
            summary="Added business travel in Mumbai",
            source="bulk_import",
        ),
        "mine": write(org, viewer, module="org_users", object_type="users", summary="Changed name"),
    }
    return org, viewer, other, rows


def found(client: Client, query: dict[str, Any]) -> set[str]:
    return ids(client.get(f"{ORG}/logs", query))


def test_filters_narrow_the_list(signed_in: SignIn, busy_org: Busy) -> None:
    _org, viewer, other, rows = busy_org
    client = signed_in(viewer)
    fuel, travel, mine = (str(rows[k].pk) for k in ("fuel", "travel", "mine"))

    assert found(client, {"module": ["ghg", "org_users"]}) == {fuel, travel, mine}
    assert found(client, {"module": " org_users "}) == {mine}
    assert found(client, {"action": "create"}) == {travel}
    assert found(client, {"source": "bulk_import"}) == {travel}
    assert found(client, {"quesCode": ["Q1", "Q6"]}) == {fuel, travel}
    assert found(client, {"siteId": str(rows["fuel"].site_id)}) == {fuel}
    assert found(client, {"actorId": "me"}) == {mine}
    assert found(client, {"actorId": str(other.pk)}) == {fuel, travel}
    by_record = {"objectType": "entries", "objectId": str(rows["fuel"].object_id)}
    assert found(client, by_record) == {fuel}
    assert found(client, {"periodFrom": "2025-05-01"}) == {travel}
    assert found(client, {"periodTo": "2025-05-01"}) == {fuel}
    assert found(client, {"changedField": "consumption"}) == {fuel}
    assert found(client, {"changedField": "unit"}) == set()
    assert found(client, {"requestId": "no-such-request"}) == set()


def test_time_range_filters(signed_in: SignIn, busy_org: Busy) -> None:
    _org, viewer, _other, rows = busy_org
    client = signed_in(viewer)
    everything = {str(row.pk) for row in rows.values()}
    today = timezone.localdate(timezone=timezone.get_fixed_timezone(330))
    later = (timezone.now() + timedelta(minutes=5)).isoformat()

    assert found(client, {"from": today.isoformat(), "to": today.isoformat()}) == everything
    assert found(client, {"from": (today + timedelta(days=1)).isoformat()}) == set()
    assert found(client, {"to": (today - timedelta(days=1)).isoformat()}) == set()
    assert found(client, {"from": later}) == set()
    assert found(client, {"to": later}) == everything


def test_search(signed_in: SignIn, busy_org: Busy) -> None:
    _org, viewer, _other, rows = busy_org
    client = signed_in(viewer)
    fuel, travel = str(rows["fuel"].pk), str(rows["travel"].pk)

    assert found(client, {"q": "dies"}) == {fuel}
    assert found(client, {"q": "uma"}) == {fuel, travel}
    assert found(client, {"q": "travel mum"}) == {travel}
    assert found(client, {"q": "in"}) == {travel}
    assert found(client, {"q": "+dies*"}) == {fuel}
    assert found(client, {"q": str(rows["fuel"].object_id)}) == {fuel}
    assert found(client, {"q": "100%"}) == set()


# Detail


def test_detail_snapshots_and_who(signed_in: SignIn, world: World) -> None:
    row = write(world.org, world.manager, before={"fuel": "diesel"}, after={"fuel": "petrol"})

    body = ok(signed_in(world.admin).get(f"{GROWLITY}/logs/{row.pk}"))

    assert body["changedFields"] == ["fuel"]
    assert body["userAgent"] == "pytest-agent"
    preview = '{\n  "fuel": "diesel"\n}'
    assert body["oldData"] == {
        "data": {"fuel": "diesel"},
        "preview": preview,
        "truncated": False,
        "size": len(preview.encode()),
    }
    assert body["newData"]["data"] == {"fuel": "petrol"}


def test_org_detail_hides_the_ip_address(signed_in: SignIn, world: World) -> None:
    path = f"/logs/{world.member_row.pk}"

    assert ok(signed_in(world.admin).get(GROWLITY + path))["ipAddress"] == "10.0.0.7"
    assert ok(signed_in(world.org_admin).get(ORG + path))["ipAddress"] is None


def test_detail_masks_secrets_stored_before_the_key_list_grew(
    signed_in: SignIn, world: World
) -> None:
    with scoped(actor_scope(world.org, world.manager)):
        row = AuditLog.objects.create(
            action="update",
            module="org_users",
            object_type="users",
            actor_role="manager",
            old_data={"accessToken": "abc", "name": "x"},
        )

    body = ok(signed_in(world.org_admin).get(f"{ORG}/logs/{row.pk}"))

    assert body["oldData"]["data"] == {"accessToken": "[REDACTED]", "name": "x"}
    assert body["newData"] == {"data": None, "preview": None, "truncated": False, "size": 0}


def test_detail_cuts_a_large_snapshot_to_a_preview(signed_in: SignIn, world: World) -> None:
    # Stored compactly under the cap, but its indented form is larger than the preview limit.
    with scoped(actor_scope(world.org, world.manager)):
        row = AuditLog.objects.create(
            action="create",
            module="ghg",
            object_type="entries",
            actor_role="manager",
            new_data={"values": [0] * 40000},
        )

    snapshot = ok(signed_in(world.org_admin).get(f"{ORG}/logs/{row.pk}"))["newData"]

    assert snapshot["truncated"] is True
    assert snapshot["data"] is None
    assert snapshot["size"] > 262144
    assert len(snapshot["preview"]) == 262144


def test_detail_of_an_unknown_id(signed_in: SignIn, world: World) -> None:
    response = signed_in(world.org_admin).get(f"{ORG}/logs/{uuid.uuid7()}")

    assert response.status_code == 404
    assert detail(response) == "Audit log not found"


# Filter options (O6)


def options(client: Client, base: str, query: dict[str, Any] | None = None) -> Any:
    return ok(client.get(f"{base}/filter-options", query or {}))


def test_org_options_count_what_the_org_can_see(signed_in: SignIn, busy_org: Busy) -> None:
    org, viewer, other, rows = busy_org
    write(org, other, module="ghg", ques_code="Q1", object_type="ghg_protocol_entries")

    body = options(signed_in(viewer), ORG)

    assert body["modules"] == [
        {"value": "ghg", "count": 3},
        {"value": "org_users", "count": 1},
    ]
    assert {a["value"]: a["count"] for a in body["actions"]} == {"update": 3, "create": 1}
    assert body["actors"] == [
        {"id": str(other.pk), "name": "Uma User", "role": "user", "count": 3},
        {"id": str(viewer.pk), "name": "Vik Viewer", "role": "owner", "count": 1},
    ]
    assert body["sites"] == [{"id": str(rows["fuel"].site_id), "name": None, "count": 1}]
    assert body["questions"] == [
        {"module": "ghg", "code": "Q1", "label": "Q1", "count": 2},
        {"module": "ghg", "code": "Q6", "label": "Q6", "count": 1},
    ]
    assert body["organizations"] == []


def test_a_picked_module_narrows_every_list_but_the_modules(
    signed_in: SignIn, busy_org: Busy
) -> None:
    _org, viewer, _other, _rows = busy_org

    body = options(signed_in(viewer), ORG, {"module": "org_users"})

    assert [m["value"] for m in body["modules"]] == ["ghg", "org_users"]
    assert [a["value"] for a in body["actions"]] == ["update"]
    assert [a["id"] for a in body["actors"]] == [str(viewer.pk)]
    assert body["questions"] == []


def test_growlity_options_wait_for_an_org_pick(signed_in: SignIn, world: World) -> None:
    client = signed_in(world.admin)

    everything = options(client, GROWLITY)
    picked = options(client, GROWLITY, {"orgId": str(world.org.pk)})

    assert everything["actors"] == everything["sites"] == everything["questions"] == []
    assert {m["value"] for m in everything["modules"]} == {"ghg", "auth"}
    organizations = [
        {"id": str(world.org.pk), "name": "Acme", "count": 1},
        {"id": str(world.other_org.pk), "name": "Globex", "count": 1},
    ]
    assert sorted(everything["organizations"], key=lambda o: o["name"]) == organizations
    assert sorted(picked["organizations"], key=lambda o: o["name"]) == organizations
    assert [a["id"] for a in picked["actors"]] == [str(world.manager.pk)]


def test_admin_options_add_the_staff_member_behind_a_login_as(
    signed_in: SignIn, world: World
) -> None:
    body = options(signed_in(world.super_admin), ADMIN, {"orgId": str(world.org.pk)})

    actors = {a["id"]: a for a in body["actors"]}
    assert set(actors) == {
        str(world.admin.pk),
        str(world.org_admin.pk),
        str(world.super_admin.pk),
    }
    assert actors[str(world.super_admin.pk)] == {
        "id": str(world.super_admin.pk),
        "name": "Sam Super",
        "role": "super_admin",
        "count": 1,
    }


# Actor summary (O7)


def test_actor_summary(signed_in: SignIn, busy_org: Busy) -> None:
    _org, viewer, other, rows = busy_org
    today = timezone.localdate(timezone=timezone.get_fixed_timezone(330)).isoformat()

    body = ok(signed_in(viewer).get(f"{ORG}/actors/{other.pk}/summary"))

    assert body["actor"]["id"] == str(other.pk)
    assert body["actor"]["name"] == "Uma User"
    assert body["actor"]["role"] == "user"
    assert body["actor"]["lastActiveAt"]
    assert sorted((t["module"], t["action"], t["count"]) for t in body["totals"]) == [
        ("ghg", "create", 1),
        ("ghg", "update", 1),
    ]
    assert body["byDay"] == [{"day": today, "count": 2}]
    assert body["topSites"] == [{"siteId": str(rows["fuel"].site_id), "name": None, "count": 1}]


def test_actor_summary_of_me_and_of_nobody(signed_in: SignIn, busy_org: Busy) -> None:
    _org, viewer, _other, _rows = busy_org
    client = signed_in(viewer)

    assert ok(client.get(f"{ORG}/actors/me/summary"))["actor"]["id"] == str(viewer.pk)
    nobody = client.get(f"{ORG}/actors/{uuid.uuid7()}/summary")
    assert nobody.status_code == 404
    assert detail(nobody) == "No activity for this person"
    assert client.get(f"{ORG}/actors/someone/summary").status_code == 422


def test_growlity_summary_leaves_out_staff_work(signed_in: SignIn, world: World) -> None:
    client = signed_in(world.admin)

    assert client.get(f"{GROWLITY}/actors/{world.admin.pk}/summary").status_code == 404
    summary = ok(client.get(f"{GROWLITY}/actors/{world.manager.pk}/summary"))
    assert summary["totals"] == [{"module": "ghg", "action": "update", "count": 1}]
