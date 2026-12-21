"""Archived years in the audit screens (audit.md O3 step 6, O4, O8, O9, "Archive cutoff and
paging"): appended after live rows for a range of at most a year, under the same visibility."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from io import StringIO
from typing import Any

import pytest
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.utils import timezone

from accounts.models import User
from audit import years
from audit.models import AuditArchive, AuditLog
from files.storage import MemoryStorage
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_user

owner = pytest.mark.usefixtures("owner_transaction")

SignIn = Callable[..., Client]
ORG = "/api/v1/audit/org"
GROWLITY = "/api/v1/audit/growlity"
ADMIN = "/api/v1/audit/admin"
YEAR = years.hot_start(timezone.now()) - 2
FROM, TO = f"{YEAR}-04-01", f"{YEAR + 1}-03-31"


def at(year: int, days: int) -> datetime:
    return years.start_of(year).astimezone(UTC) + timedelta(days=days)


def history(
    org: Organization, actor: User, when: datetime, summary: str, role: str = ""
) -> uuid.UUID:
    row_id = uuid.uuid7()
    with scoped(Scope(kind="import", org_id=org.pk)), connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO audit_log (id, action, action_at, actor_id, actor_kind, org_id,"
            " request_id, actor_role, actor_name, actor_email, ip_address, user_agent, module,"
            " object_type, ques_code, summary, source)"
            " VALUES (%s, 'update', %s, %s, 'user', %s, '', %s, %s, '', '', '', 'ghg',"
            " 'entries', '', %s, 'web')",
            [row_id, when, actor.pk, org.pk, role or actor.role, actor.name, summary],
        )
    return row_id


@dataclass
class World:
    org: Organization
    org_admin: User
    staff: User
    archived: list[uuid.UUID]
    staff_row: uuid.UUID
    leftover: uuid.UUID
    live: uuid.UUID


@pytest.fixture
def world(owner_transaction: None) -> World:
    org = make_org(company_name="Acme")
    org_admin = make_user(org, role="org_admin", name="Olga Admin")
    staff = make_user(
        None,
        role="",
        platform_role="admin",
        name="Ada Staff",
        staff_permissions=["audit_logs.view", "admin_logs.view"],
    )
    archived = [history(org, org_admin, at(YEAR, d), f"old {d}") for d in (10, 20, 30)]
    staff_row = history(org, staff, at(YEAR, 40), "staff did it", role="admin")
    call_command("archive_audit_log", "--fy", str(YEAR), "--org", str(org.pk), stdout=StringIO())
    # Rows a stopped run left behind, or written into the year later: the archive holds the year.
    leftover = history(org, org_admin, at(YEAR, 50), "leftover")
    live = history(org, org_admin, at(YEAR + 2, 5), "new")
    return World(org, org_admin, staff, archived, staff_row, leftover, live)


def logs(client: Client, base: str, **query: Any) -> dict[str, Any]:
    response = client.get(f"{base}/logs", query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    return body


def ids(body: dict[str, Any]) -> list[str]:
    return [r["id"] for r in body["rows"]]


@owner
def test_live_rows_before_the_cutoff_never_show_and_the_years_are_listed(
    world: World, signed_in: SignIn
) -> None:
    body = logs(signed_in(world.org_admin), ORG)

    assert ids(body) == [str(world.live)]
    [year] = body["archive"]["years"]
    assert (year["label"], year["startYear"]) == (years.label(YEAR), YEAR)
    assert (body["archive"]["showing"], body["archive"]["notice"]) == ([], None)


@owner
def test_a_range_in_an_archived_year_reads_it_under_the_screens_rules(
    world: World, signed_in: SignIn
) -> None:
    body = logs(signed_in(world.org_admin), ORG, **{"from": FROM, "to": TO})

    # Newest first; the staff row stays hidden from the org, archived or not.
    assert ids(body) == [str(i) for i in reversed(world.archived)]
    assert body["total"] == 3
    assert body["archive"]["showing"] == [years.label(YEAR)]
    assert {r["archiveId"] for r in body["rows"]} == {body["archive"]["years"][0]["id"]}


@owner
def test_archived_rows_follow_the_live_ones_across_pages(world: World, signed_in: SignIn) -> None:
    client = signed_in(world.org_admin)
    # From after the first archived row to a year later: one live row, then two archived.
    live_in_range = history(world.org, world.org_admin, at(YEAR + 1, 5), "live in range")
    reading = {"from": f"{YEAR}-04-15", "to": f"{YEAR + 1}-04-14", "limit": 2}

    first = logs(client, ORG, **reading, page=1)
    second = logs(client, ORG, **reading, page=2)

    assert first["total"] == second["total"] == 3
    assert ids(first) == [str(live_in_range), str(world.archived[2])]
    assert ids(second) == [str(world.archived[1])]


@owner
def test_more_than_a_year_reads_no_archive_and_says_so(world: World, signed_in: SignIn) -> None:
    body = logs(signed_in(world.org_admin), ORG, **{"from": FROM, "to": f"{YEAR + 1}-06-30"})

    assert body["archive"]["notice"] == "range"
    assert body["archive"]["showing"] == []
    assert not any(r["archiveId"] for r in body["rows"])


@owner
def test_a_platform_screen_reads_archives_only_for_a_picked_org(
    world: World, signed_in: SignIn
) -> None:
    client = signed_in(world.staff)

    unpicked = logs(client, GROWLITY, **{"from": FROM, "to": TO})
    picked = logs(client, GROWLITY, **{"from": FROM, "to": TO, "orgId": str(world.org.pk)})

    assert (unpicked["archive"]["notice"], unpicked["archive"]["years"]) == ("org", [])
    assert ids(picked) == [str(i) for i in reversed(world.archived)]
    admin = logs(client, ADMIN, **{"from": FROM, "to": TO, "orgId": str(world.org.pk)})
    assert ids(admin) == [str(world.staff_row)]


@owner
def test_detail_reads_an_archived_row_by_its_archive_and_ignores_leftovers(
    world: World, signed_in: SignIn
) -> None:
    client = signed_in(world.org_admin)
    [archive] = logs(client, ORG)["archive"]["years"]

    found = client.get(f"{ORG}/logs/{world.archived[0]}", {"archiveId": archive["id"]})
    hidden = client.get(f"{ORG}/logs/{world.staff_row}", {"archiveId": archive["id"]})
    leftover = client.get(f"{ORG}/logs/{world.leftover}")
    live_id_as_archived = client.get(f"{ORG}/logs/{world.live}", {"archiveId": archive["id"]})

    assert found.status_code == 200
    assert (found.json()["summary"], found.json()["archiveId"]) == ("old 10", archive["id"])
    assert [r.status_code for r in (hidden, leftover, live_id_as_archived)] == [404, 404, 404]


@owner
def test_the_export_appends_archived_rows(world: World, signed_in: SignIn) -> None:
    client = signed_in(world.org_admin)

    response = post_json(client, f"{ORG}/export?from={FROM}&to={TO}&format=csv", {})

    assert response.status_code == 200
    text = response.content.decode("utf-8-sig")
    assert [line.split(",")[6] for line in text.splitlines()[1:]] == ["old 30", "old 20", "old 10"]


@owner
def test_growlity_downloads_the_raw_file_and_the_download_is_audited(
    world: World, signed_in: SignIn, memory_storage: MemoryStorage
) -> None:
    client = signed_in(world.staff)
    with scoped(Scope(kind="platform")):
        archive = AuditArchive.objects.get()

    response = post_json(client, f"{GROWLITY}/archives/{archive.pk}", {})

    assert response.status_code == 200
    assert response.json()["sha256"] == archive.sha256
    assert archive.storage_key in response.json()["url"]
    with scoped(Scope(kind="platform")):
        row = AuditLog.objects.get(object_type="audit_log_archives")
    assert (row.action, row.module, row.object_id, row.org_id) == (
        "export",
        "admin",
        archive.pk,
        world.org.pk,
    )
    assert row.summary == f"Downloaded archived audit log {archive.label} (Acme)"
    assert post_json(client, f"{GROWLITY}/archives/{uuid.uuid4()}", {}).status_code == 404


@owner
def test_only_growlity_audit_logs_offers_the_raw_file(world: World, signed_in: SignIn) -> None:
    with scoped(Scope(kind="platform")):
        archive = AuditArchive.objects.get()

    org_screen = post_json(signed_in(world.org_admin), f"{ORG}/archives/{archive.pk}", {})
    admin_screen = post_json(signed_in(world.staff), f"{ADMIN}/archives/{archive.pk}", {})

    assert (org_screen.status_code, admin_screen.status_code) == (404, 404)


@pytest.mark.django_db
def test_with_nothing_archived_the_screen_reads_as_before(signed_in: SignIn) -> None:
    org = make_org()
    body = logs(signed_in(make_user(org, role="org_admin")), ORG, **{"from": FROM, "to": TO})

    assert body["archive"] == {"years": [], "showing": [], "notice": None}


@owner
def test_a_list_with_no_org_picked_hides_leftovers_too(world: World, signed_in: SignIn) -> None:
    client = signed_in(world.staff)

    body = logs(client, GROWLITY)

    assert str(world.leftover) not in ids(body)
    assert str(world.live) in ids(body)
    assert client.get(f"{GROWLITY}/logs/{world.leftover}").status_code == 404
