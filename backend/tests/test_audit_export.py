"""Audit log export (audit.md O8, "Reports and exports"): the org and Growlity CSV and Excel
files, their range and rate limits, and the audit row every export writes first."""

import csv
import io
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.test import Client
from django.utils import timezone
from python_calamine import CalamineWorkbook

from audit import export
from audit.models import AuditLog
from tenancy.scope import Scope, scoped
from tests.approvals_requests_factories import client_for
from tests.conftest import post_json
from tests.factories import make_site
from tests.test_audit_logs import World, make_world, write

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
ORG = "/api/v1/audit/org/export"
GROWLITY = "/api/v1/audit/growlity/export"
KOLKATA = ZoneInfo("Asia/Kolkata")
HEADERS = [
    "Time (IST)",
    "Actor",
    "Role",
    "Action",
    "Module",
    "Site",
    "Summary",
    "Changed fields",
    "Record type",
    "Record ID",
]


def today() -> str:
    return timezone.now().astimezone(KOLKATA).date().isoformat()


def week() -> str:
    day = timezone.now().astimezone(KOLKATA).date()
    return f"from={(day - timedelta(days=7)).isoformat()}&to={day.isoformat()}"


def csv_rows(response: Any) -> list[list[str]]:
    assert response.status_code == 200, response.content
    text = response.content.decode("utf-8")
    assert text.startswith("\ufeff")
    return list(csv.reader(io.StringIO(text[1:], newline="")))


def platform_rows(**filters: Any) -> list[AuditLog]:
    with scoped(Scope(kind="platform")):
        return list(AuditLog.objects.filter(**filters))


@pytest.fixture
def world() -> World:
    return make_world()


# The files


def test_the_org_csv_has_todays_columns_and_the_screens_rows(
    signed_in: SignIn, world: World
) -> None:
    site = make_site(world.org, name="Pune Plant")
    row = write(
        world.org,
        world.manager,
        summary="=SUM(A1:A9), 'quoted' \"text\"",
        site_id=site.pk,
        before={"emission": 1, "unit": "kg"},
        after={"emission": 2, "unit": "t"},
    )

    response = post_json(signed_in(world.org_admin), f"{ORG}?{week()}", {})
    lines = csv_rows(response)

    assert response["Content-Type"] == "text/csv; charset=utf-8"
    assert response["Cache-Control"] == "no-store"
    day = timezone.now().astimezone(KOLKATA).date()
    name = f"audit-log-{(day - timedelta(days=7)).isoformat()}-to-{day.isoformat()}.csv"
    assert response["Content-Disposition"] == f'attachment; filename="{name}"'
    assert response.content.decode("utf-8").count("\r\n") == len(lines)
    assert lines[0] == HEADERS
    at = row.action_at.astimezone(KOLKATA).strftime("%Y-%m-%d %H:%M:%S")
    assert [
        at,
        "Mona Manager",
        "Manager",
        "Updated",
        "GHG",
        "Pune Plant",
        "'=SUM(A1:A9), 'quoted' \"text\"",
        "Emission (tCO₂e), Unit",
        "GHG entry",
        str(row.object_id or ""),
    ] in lines
    summaries = {line[6] for line in lines[1:]}
    # The org screen's rows: its members' work, never staff's or another org's.
    assert "Manager saved fuel" in summaries
    assert not summaries & {"Staff edit", "Globex saved fuel", "Saved while logged in as"}
    # The export's own row is written first, so the file includes it.
    assert "Exported the audit log as CSV" in summaries


def test_rows_run_newest_first(signed_in: SignIn, world: World) -> None:
    lines = csv_rows(post_json(signed_in(world.org_admin), f"{ORG}?{week()}", {}))

    times = [line[0] for line in lines[1:]]
    assert times == sorted(times, reverse=True)


def test_the_growlity_csv_adds_organization_ip_and_request_id(
    signed_in: SignIn, world: World
) -> None:
    lines = csv_rows(post_json(signed_in(world.admin), f"{GROWLITY}?{week()}", {}))

    assert lines[0] == [*HEADERS, "Organization", "IP", "Request ID"]
    by_summary = {line[6]: line for line in lines[1:]}
    member = by_summary["Manager saved fuel"]
    assert member[10:12] == ["Acme", "10.0.0.7"]
    assert by_summary["Failed sign-in for nobody@example.com"][10] == "Platform"
    # Growlity Audit Logs leaves out the staff's own work, as the screen does.
    assert "Staff edit" not in by_summary


def test_the_excel_file_keeps_formula_text_as_text(signed_in: SignIn, world: World) -> None:
    write(world.org, world.manager, summary='=HYPERLINK("http://x.example","x")')

    response = post_json(signed_in(world.org_admin), f"{ORG}?{week()}&format=xlsx", {})

    assert response.status_code == 200, response.content
    assert response["Content-Type"] == (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert response["Content-Disposition"].endswith('.xlsx"')
    book = CalamineWorkbook.from_filelike(io.BytesIO(response.content))
    assert book.sheet_names == ["Audit log"]
    rows = book.get_sheet_by_name("Audit log").to_python()
    assert rows[0] == HEADERS
    assert '=HYPERLINK("http://x.example","x")' in {row[6] for row in rows[1:]}


def test_an_export_stops_at_the_row_cap(
    signed_in: SignIn, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(export, "MAX_ROWS", 2)

    lines = csv_rows(post_json(signed_in(world.org_admin), f"{ORG}?{week()}", {}))

    assert len(lines) == 3


# Limits


@pytest.mark.parametrize(
    ("query", "message"),
    [
        ("", "Pick a from and to date to export"),
        (f"from={today()}", "Pick a from and to date to export"),
        ("from=2025-01-01&to=2026-01-02", "Export at most 1 year at a time"),
    ],
)
def test_an_export_needs_a_range_of_at_most_a_year(
    signed_in: SignIn, world: World, query: str, message: str
) -> None:
    response = post_json(signed_in(world.org_admin), f"{ORG}?{query}", {})

    assert response.status_code == 400
    assert response.json()["detail"] == message
    assert not platform_rows(action="export")


def test_a_year_to_the_day_is_allowed(signed_in: SignIn, world: World) -> None:
    response = post_json(signed_in(world.org_admin), f"{ORG}?from=2025-01-01&to=2026-01-01", {})

    assert response.status_code == 200, response.content


def test_five_exports_a_minute_per_person(world: World) -> None:
    client = client_for(world.org_admin)
    for _ in range(5):
        assert post_json(client, f"{ORG}?{week()}", {}).status_code == 200

    refused = post_json(client, f"{ORG}?{week()}", {})

    assert refused.status_code == 429
    assert refused.json()["detail"] == "Too many exports, try again in a minute"
    assert len(platform_rows(action="export")) == 5
    assert post_json(client_for(world.owner), f"{ORG}?{week()}", {}).status_code == 200


def test_the_window_ends_a_minute_after_the_first_export(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = client_for(world.org_admin)
    start = timezone.now()
    monkeypatch.setattr(export, "_now", lambda: start)
    for _ in range(5):
        post_json(client, f"{ORG}?{week()}", {})
    monkeypatch.setattr(export, "_now", lambda: start + timedelta(seconds=61))

    assert post_json(client, f"{ORG}?{week()}", {}).status_code == 200


# Who may export, and the audit row


def test_only_org_admins_and_owners_export_the_org_log(signed_in: SignIn, world: World) -> None:
    response = post_json(signed_in(world.manager), f"{ORG}?{week()}", {})

    assert response.status_code == 403
    assert response.json()["detail"] == "You don't have access to audit logs"


def test_growlity_export_needs_audit_logs_view(world: World) -> None:
    world.admin.staff_permissions = ["admin_logs.view"]
    with scoped(Scope(kind="platform")):
        world.admin.save(update_fields=["staff_permissions"])

    assert post_json(client_for(world.admin), f"{GROWLITY}?{week()}", {}).status_code == 403


def test_an_export_needs_the_csrf_token_and_a_post(world: World) -> None:
    client = client_for(world.org_admin)

    assert client.post(f"{ORG}?{week()}").status_code == 403
    assert client.get(f"{ORG}?{week()}").status_code == 405
    assert not platform_rows(action="export")


def test_a_bearer_token_alone_cannot_export(world: World) -> None:
    client = Client(enforce_csrf_checks=True, HTTP_AUTHORIZATION="Bearer agent-token")

    assert client.post(f"{ORG}?{week()}").status_code == 403
    assert not platform_rows(action="export")


def test_admin_logs_have_no_export(signed_in: SignIn, world: World) -> None:
    response = post_json(signed_in(world.super_admin), f"/api/v1/audit/admin/export?{week()}", {})

    assert response.status_code == 404


def test_every_export_is_audited_with_its_format_and_filters(
    signed_in: SignIn, world: World
) -> None:
    post_json(signed_in(world.org_admin), f"{ORG}?{week()}&format=xlsx&module=ghg&q=fuel", {})

    [row] = platform_rows(action="export")
    assert (row.module, row.object_type, row.object_id) == ("admin", "audit_logs", None)
    assert row.org_id == world.org.pk
    assert row.actor_id == world.org_admin.pk
    assert row.summary == "Exported the audit log as XLSX"
    assert row.new_data is not None
    assert row.new_data["format"] == "xlsx"
    assert row.new_data["filters"]["module"] == ["ghg"]
    assert row.new_data["filters"]["q"] == "fuel"
    assert datetime.fromisoformat(row.new_data["filters"]["from"]).tzinfo is not None


def test_a_growlity_export_is_audited_on_the_picked_org(world: World) -> None:
    client = client_for(world.admin)
    post_json(client, f"{GROWLITY}?{week()}&orgId={world.org.pk}", {})
    post_json(client, f"{GROWLITY}?{week()}&platformOnly=true", {})

    post_json(client, f"{GROWLITY}?{week()}&orgId={world.org.pk}&platformOnly=true", {})

    picked, platform_only, both = sorted(platform_rows(action="export"), key=lambda r: r.id)
    assert picked.org_id == world.org.pk
    assert platform_only.org_id is None
    # Today files the row under the picked org whatever else is picked (export/route.ts:36).
    assert both.org_id == world.org.pk
    assert platform_only.new_data is not None
    assert platform_only.new_data["platformOnly"] is True
