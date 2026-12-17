"""The two in-app inboxes (notifications.md; _platform/notifications.md): what Super Admins are
told, the user and admin inboxes over HTTP, and who may see which row."""

import base64
import json
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from django.db import DatabaseError, transaction
from django.utils import timezone

from accounts.models import User
from audit.models import AuditLog
from notifications.models import Notification
from notifications.producers import notify
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.approvals_requests_factories import PLATFORM, change_request, client_for, staff
from tests.conftest import post_form, post_json
from tests.factories import make_user, org_scope
from tests.test_orgs_operations import create_body, make_org, update_body

pytestmark = pytest.mark.django_db

INBOX = "/api/v1/notifications/inbox"
ADMIN_INBOX = "/api/v1/notifications/admin"


def super_admin(**fields: Any) -> User:
    return make_user(None, role="", platform_role="super_admin", **fields)


def rows_for(user: User) -> list[Notification]:
    with scoped(PLATFORM):
        return list(Notification.objects.filter(user=user).order_by("created_at", "id"))


def user_row(user: User, title: str = "Hello", **fields: Any) -> Notification:
    """A user-inbox row; no first-release event sends one, so tests put it there."""
    assert user.org_id is not None
    with scoped(Scope(kind="org", org_id=user.org_id)):
        notify(
            [user.pk],
            org_id=user.org_id,
            type=fields.pop("type", "report.ready"),
            title=title,
            message=fields.pop("message", f"{title} message"),
            data=fields.pop("data", {}),
            dedupe_key=fields.pop("dedupe_key", None),
        )
        return Notification.objects.filter(user=user).latest("created_at")


def admin_row(user: User, title: str = "Approval needed", **fields: Any) -> Notification:
    with scoped(PLATFORM):
        notify(
            [user.pk],
            org_id=None,
            type=fields.pop("type", "admin.change.requested"),
            title=title,
            message=fields.pop("message", "Admin: Update organization X"),
            data=fields.pop("data", {}),
            dedupe_key=fields.pop("dedupe_key", None),
            about_org_id=fields.pop("about_org_id", None),
        )
        return Notification.objects.filter(user=user).latest("created_at")


# Super Admins are told


def test_a_held_change_tells_every_active_super_admin() -> None:
    first, second = super_admin(), super_admin()
    inactive = super_admin(is_active=False)
    deleted = super_admin(is_deleted=True)
    other_staff = staff("admin")
    org = make_org(company_name="Green Works")
    admin = staff("admin", "organizations.update")

    held = post_form(client_for(admin), "/api/v1/orgs/update", update_body(org, city="Nashik"))

    assert held.status_code == 202, held.json()["errors"]
    request = change_request(held.json()["changeRequestId"])
    for recipient in (first, second):
        [row] = rows_for(recipient)
        assert row.org_id is None
        assert row.about_org_id == org.pk
        assert (row.type, row.title) == ("admin.change.requested", "Approval needed")
        assert row.message == f"{admin.name} (Admin): {request.summary}"
        assert row.data == {"changeRequestId": str(request.pk)}
        assert row.dedupe_key == f"admin-change:{request.pk}"
        assert row.read_at is None
    assert rows_for(inactive) == rows_for(deleted) == rows_for(other_staff) == []


def test_an_admin_users_request_names_their_role_and_falls_back_to_the_email() -> None:
    boss = super_admin()
    org = make_org()
    admin_user = staff("admin_user")
    with scoped(PLATFORM):
        User.objects.filter(pk=admin_user.pk).update(name="")

    post_form(client_for(admin_user), "/api/v1/orgs/update", update_body(org, city="Nashik"))

    [row] = rows_for(boss)
    assert row.message.startswith(f"{admin_user.email} (Admin User): ")


def test_a_dry_run_tells_nobody() -> None:
    boss = super_admin()
    org = make_org()
    client = client_for(staff("admin", "organizations.update"))

    post_form(client, "/api/v1/orgs/update?dryRun=true", update_body(org, city="Nashik"))

    assert rows_for(boss) == []


def test_a_dry_run_edit_access_request_or_organization_create_tells_nobody() -> None:
    boss = super_admin()
    org = make_org()
    body = {"orgId": str(org.id), "reason": "Fix the March entries", "hours": 4}

    asked = post_json(
        client_for(staff("admin")), "/api/v1/approvals/request_access?dryRun=true", body
    )
    created = post_form(
        client_for(staff("admin", "organizations.create")),
        "/api/v1/orgs/create?dryRun=true",
        create_body(),
    )

    assert asked.status_code == 200, asked.json()
    assert created.status_code == 200, created.json()
    assert rows_for(boss) == []


def test_an_edit_access_request_tells_the_super_admins() -> None:
    boss = super_admin()
    org = make_org(company_name="Green Works")
    admin = staff("admin")
    reason = "Fix the March electricity entries " + "x" * 990

    response = post_json(
        client_for(admin),
        "/api/v1/approvals/request_access",
        {"orgId": str(org.id), "reason": reason[:1000], "hours": 4},
    )

    assert response.status_code == 201, response.json()
    [row] = rows_for(boss)
    assert (row.type, row.title) == ("admin.org_access.requested", "Edit access requested")
    expected = f"{admin.name} (Admin) asked for 4 h edit access: {reason[:1000]}"
    assert row.message == expected[:1000]
    assert row.data == {"accessRequestId": response.json()["result"]["id"]}
    assert row.dedupe_key == f"admin-org-access:{response.json()['result']['id']}"
    assert row.about_org_id == org.pk


def test_an_organization_created_by_an_admin_tells_the_super_admins() -> None:
    boss = super_admin()
    admin = staff("admin", "organizations.create")

    response = post_form(client_for(admin), "/api/v1/orgs/create", create_body())

    assert response.status_code == 200, response.json()
    with scoped(PLATFORM):
        org = Organization.objects.get(org_code="GRW001")
    [row] = rows_for(boss)
    assert (row.type, row.title) == ("admin.organization.changed", "Organization changed")
    assert row.message == "Admin created Green Works."
    assert row.about_org_id == org.pk
    assert row.data["targetType"] == "organizations"
    assert row.data["targetId"] == str(org.pk)
    assert row.data["actorId"] == str(admin.pk)
    assert row.data["action"] == "insert"
    assert "company_name" in row.data["changedFields"]
    assert row.dedupe_key == f"admin-org-change:{row.data['requestId']}"


def test_super_admins_creating_or_changing_an_organization_tell_nobody() -> None:
    boss = super_admin()
    other = super_admin()
    client = client_for(boss)

    post_form(client, "/api/v1/orgs/create", create_body())
    with scoped(PLATFORM):
        org = Organization.objects.get(org_code="GRW001")
    post_form(client, "/api/v1/orgs/update", update_body(org, city="Nashik"))

    assert rows_for(boss) == rows_for(other) == []


def test_a_repeated_dedupe_key_is_a_no_op_where_today_ignores_it() -> None:
    boss = super_admin()
    with scoped(PLATFORM):
        for _ in range(2):
            notify(
                [boss.pk],
                org_id=None,
                type="admin.organization.changed",
                title="Organization changed",
                message="Admin created X.",
                data={},
                dedupe_key="admin-org-change:1",
                ignore_duplicates=True,
            )

    assert len(rows_for(boss)) == 1


# The admin inbox


def test_the_admin_inbox_lists_the_callers_admin_rows_newest_first() -> None:
    boss = super_admin()
    org = make_org(company_name="Green Works")
    older = admin_row(boss, "Approval needed", about_org_id=org.pk)
    newer = admin_row(boss, "Edit access requested", type="admin.org_access.requested")
    admin_row(super_admin(), "Someone else's")
    member = make_user(org, role="org_admin")
    user_row(member)

    body = client_for(boss).get(ADMIN_INBOX).json()

    assert [item["id"] for item in body["items"]] == [str(newer.pk), str(older.pk)]
    assert body["items"][1]["organizationName"] == "Green Works"
    assert body["items"][0]["organizationName"] is None
    assert body["unreadCount"] == 2
    assert body["nextCursor"] is None
    assert body["pendingApprovals"] == {"changes": 0, "access": 0}


def test_only_super_admins_read_the_admin_inbox() -> None:
    response = client_for(staff("admin")).get(ADMIN_INBOX)

    assert response.status_code == 403
    assert response.json()["detail"] == "Forbidden"


def test_the_admin_inbox_pages_by_cursor() -> None:
    boss = super_admin()
    made = [admin_row(boss, f"Row {n}") for n in range(3)]
    client = client_for(boss)

    first = client.get(f"{ADMIN_INBOX}?limit=2").json()
    second = client.get(f"{ADMIN_INBOX}?limit=2&cursor={first['nextCursor']}").json()

    assert [i["id"] for i in first["items"]] == [str(made[2].pk), str(made[1].pk)]
    assert [i["id"] for i in second["items"]] == [str(made[0].pk)]
    assert second["nextCursor"] is None


def _stamp(rows: list[Notification], times: list[Any], scope: Scope) -> None:
    with scoped(scope):
        for row, at in zip(rows, times, strict=True):
            Notification.objects.filter(pk=row.pk).update(created_at=at)


def test_both_inboxes_page_across_distinct_times_to_the_microsecond_and_a_tie() -> None:
    boss = super_admin()
    me = make_user(make_org(), role="org_admin")
    base = timezone.now().replace(microsecond=123456)
    # Newest first: one row, two rows tied on the page boundary, then one a microsecond older.
    times = [base + timedelta(seconds=1), base, base, base - timedelta(microseconds=1)]
    staff_rows = [admin_row(boss, f"Row {n}") for n in range(4)]
    _stamp(staff_rows, times, PLATFORM)
    my_rows = [user_row(me, f"Row {n}") for n in range(4)]
    _stamp(my_rows, times, Scope(kind="org", org_id=me.org_id))

    for client, path, made in (
        (client_for(boss), ADMIN_INBOX, staff_rows),
        (client_for(me), INBOX, my_rows),
    ):
        tied = sorted((made[1].pk, made[2].pk), reverse=True)
        first = client.get(f"{path}?limit=2").json()
        second = client.get(f"{path}?limit=2&cursor={first['nextCursor']}").json()

        assert _ids(first) == [made[0].pk, tied[0]]
        assert _ids(second) == [tied[1], made[3].pk]
        assert second["nextCursor"] is None


def test_the_limit_reads_like_todays_routes() -> None:
    boss = super_admin()
    me = make_user(make_org(), role="org_admin")
    for n in range(52):
        admin_row(boss, f"Row {n}")
        user_row(me, f"Row {n}")

    def count(client: Any, path: str, limit: str) -> int:
        return len(client.get(f"{path}?limit={limit}").json()["items"])

    mine, admins = client_for(me), client_for(boss)
    # route.ts getLimit: Number, then 20 when not finite, then floor and clamp to 1-50.
    for limit, expected in (("2.5", 2), ("1e1", 10), ("0", 1), ("-3", 1), ("Infinity", 20)):
        assert count(mine, INBOX, limit) == expected, limit
    # The admin route: Number(limit || 20), then `|| 20`, so 0 and NaN are 20 and Infinity is 50.
    for limit, expected in (("2.5", 2), ("0", 20), ("abc", 20), ("Infinity", 50), ("-3", 1)):
        assert count(admins, ADMIN_INBOX, limit) == expected, limit


def test_a_bad_cursor_is_400_in_both_inboxes() -> None:
    boss = super_admin()
    member = make_user(make_org(), role="org_admin")

    numeric_id = base64.urlsafe_b64encode(
        json.dumps({"createdAt": "2026-01-01T00:00:00+00:00", "id": 5}).encode()
    ).decode()
    beyond_utc = base64.urlsafe_b64encode(
        json.dumps({"createdAt": "0001-01-01T00:00:00+05:00", "id": str(UUID(int=1))}).encode()
    ).decode()
    for client, path in ((client_for(boss), ADMIN_INBOX), (client_for(member), INBOX)):
        for cursor in ("not-a-cursor", numeric_id, beyond_utc):
            response = client.get(f"{path}?cursor={cursor}")
            assert response.status_code == 400
            assert response.json()["detail"] == "Invalid notification cursor"


def test_admin_mark_read_sets_the_time_again_and_clear_takes_only_admin_rows() -> None:
    boss = super_admin()
    row = admin_row(boss)
    earlier = timezone.now() - timedelta(days=1)
    with scoped(PLATFORM):
        Notification.objects.filter(pk=row.pk).update(read_at=earlier)
    client = client_for(boss)

    read = post_json(client, "/api/v1/notifications/admin_mark_read", {"id": str(row.pk)})

    assert read.status_code == 200, read.json()
    read_at = rows_for(boss)[0].read_at
    assert read_at is not None
    assert read_at > earlier

    admin_row(boss, type="admin.org_access.requested")
    cleared = post_json(client, "/api/v1/notifications/admin_clear", {})

    assert cleared.status_code == 200, cleared.json()
    assert rows_for(boss) == []
    with scoped(PLATFORM):
        audit = AuditLog.objects.get(module="admin", object_type="notifications", action="delete")
    assert audit.summary == "Cleared 2 admin notifications"
    assert audit.old_data == {"count": 2}
    assert audit.org_id is None


def test_admin_mark_read_of_a_row_that_is_not_yours_is_404() -> None:
    row = admin_row(super_admin())

    response = post_json(
        client_for(super_admin()), "/api/v1/notifications/admin_mark_read", {"id": str(row.pk)}
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Notification not found"


# The user inbox


def test_the_user_inbox_shows_only_your_rows_in_your_org() -> None:
    org = make_org()
    me, colleague = make_user(org, role="org_admin"), make_user(org, role="manager")
    mine = user_row(me, "Mine")
    user_row(colleague, "Theirs")

    body = client_for(me).get(INBOX).json()

    assert [item["id"] for item in body["items"]] == [str(mine.pk)]
    item = body["items"][0]
    assert (item["title"], item["message"], item["type"]) == (
        "Mine",
        "Mine message",
        "report.ready",
    )
    assert item["readAt"] is None
    assert body["unreadCount"] == 1


def test_the_user_inbox_needs_an_organization() -> None:
    response = client_for(staff("admin")).get(INBOX)

    assert response.status_code == 401
    assert response.json()["detail"] == "Unauthorized"


def test_the_user_inbox_limit_defaults_and_clamps() -> None:
    me = make_user(make_org(), role="org_admin")
    for n in range(22):
        user_row(me, f"Row {n}")
    client = client_for(me)

    assert len(client.get(f"{INBOX}?limit=abc").json()["items"]) == 20
    assert len(client.get(f"{INBOX}?limit=0").json()["items"]) == 1
    assert len(client.get(f"{INBOX}?limit=500").json()["items"]) == 22
    page = client.get(f"{INBOX}?limit=21").json()
    assert page["unreadCount"] == 22
    cursor = json.loads(base64.urlsafe_b64decode(page["nextCursor"] + "=="))
    assert set(cursor) == {"createdAt", "id"}


def test_mark_read_keeps_the_first_read_time_and_is_audited_off_the_org_log() -> None:
    org = make_org()
    me = make_user(org, role="org_admin")
    row = user_row(me)
    client = client_for(me)

    first = post_json(client, "/api/v1/notifications/mark_read", {"id": str(row.pk)})
    read_at = rows_for(me)[0].read_at
    again = post_json(client, "/api/v1/notifications/mark_read", {"id": str(row.pk)})

    assert first.status_code == again.status_code == 200
    assert first.json()["result"]["readAt"] is not None
    assert rows_for(me)[0].read_at == read_at
    assert client.get(INBOX).json()["unreadCount"] == 0
    with scoped(org_scope(org)):
        audited = AuditLog.objects.filter(module="notifications", object_id=row.pk)
        assert audited.count() == 2
    logs = client.get("/api/v1/audit/org/logs").json()
    assert logs["total"] == 0


def test_you_cannot_mark_or_see_a_colleagues_row() -> None:
    org = make_org()
    me, colleague = make_user(org, role="org_admin"), make_user(org)
    theirs = user_row(colleague)

    response = post_json(client_for(me), "/api/v1/notifications/mark_read", {"id": str(theirs.pk)})

    assert response.status_code == 404
    assert response.json()["detail"] == "Notification not found"
    assert rows_for(colleague)[0].read_at is None


def test_clear_deletes_every_row_of_yours_in_your_org_only() -> None:
    org = make_org()
    me, colleague = make_user(org, role="org_admin"), make_user(org)
    user_row(me, "One")
    user_row(me, "Two")
    user_row(colleague)

    response = post_json(client_for(me), "/api/v1/notifications/clear", {})

    assert response.status_code == 200, response.json()
    assert rows_for(me) == []
    assert len(rows_for(colleague)) == 1


# Isolation


def test_no_org_scope_sees_or_changes_a_staff_row() -> None:
    org = make_org()
    row = admin_row(super_admin(), about_org_id=org.pk)

    with scoped(org_scope(org)):
        assert not Notification._base_manager.filter(pk=row.pk).exists()
        assert Notification._base_manager.filter(pk=row.pk).update(title="x") == 0
        assert Notification._base_manager.filter(pk=row.pk).delete()[0] == 0
    with scoped(Scope()):
        assert not Notification._base_manager.filter(pk=row.pk).exists()
        assert Notification._base_manager.filter(pk=row.pk).update(title="x") == 0
        assert Notification._base_manager.filter(pk=row.pk).delete()[0] == 0


@pytest.mark.parametrize(
    "into_org", [False, True], ids=["staff-row-from-org", "org-row-from-platform"]
)
def test_nobody_writes_a_row_outside_their_scope(into_org: bool) -> None:
    org = make_org()
    boss = super_admin()
    member = make_user(org, role="org_admin")
    scope, user, row_org = (PLATFORM, member, org) if into_org else (org_scope(org), boss, None)

    with scoped(scope), pytest.raises(DatabaseError), transaction.atomic():
        Notification._base_manager.create(
            user=user, org=row_org, type="report.ready", title="x", message="x"
        )


def _ids(body: dict[str, Any]) -> list[UUID]:
    return [UUID(item["id"]) for item in body["items"]]


def test_login_as_reads_the_org_users_inbox_but_cannot_clear_it() -> None:
    org = make_org()
    member = make_user(org, role="org_admin")
    row = user_row(member)
    client = client_for(member, as_staff=staff("admin", "organizations.context_switch"))

    assert _ids(client.get(INBOX).json()) == [row.pk]
    response = post_json(client, "/api/v1/notifications/clear", {})

    assert response.status_code == 403
    assert len(rows_for(member)) == 1
