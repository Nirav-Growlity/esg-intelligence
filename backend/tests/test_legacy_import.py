"""`import_legacy` on a made-up export (ADR 0026): what comes over, what stays exactly as stored,
and what refuses an org whole."""

import json
from decimal import Decimal
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, override_settings

from accounts.models import PlatformRole, User
from approvals.models import AccessRequest, ChangeRequest
from audit.models import AuditLog, LoginLog
from ghg.models import Entry
from intensity.models import OrgIntensityMetric
from legacy.ids import make_id
from legacy.models import IdMap
from notifications.models import Notification
from orgs.models import FeatureAccess, Organization
from sites.models import Site, SiteAssignment, SiteFuelCvOverride
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.legacy_export import PASSWORD, _entry, _user, tables, write_export

HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "accounts.hashers.LegacyBcryptHasher",
    "accounts.hashers.LegacySha256Hasher",
]

owner = pytest.mark.usefixtures("owner_transaction")


def run(folder: Path, *args: str) -> str:
    out = StringIO()
    try:
        call_command("import_legacy", str(folder), *args, stdout=out)
    except CommandError as refused:
        return out.getvalue() + f"\nCommandError: {refused}"
    return out.getvalue()


def everything(model: Any) -> list[Any]:
    with scoped(Scope(kind="platform")):
        return list(model.objects.all())


def one(model: Any, **filters: Any) -> Any:
    with scoped(Scope(kind="platform")):
        return model.objects.get(**filters)


@pytest.fixture
def imported(tmp_path: Path) -> str:
    return run(write_export(tmp_path / "export"))


# --- orgs, users, sites


@owner
def test_an_org_that_converts_is_imported_and_one_that_doesnt_is_refused_whole(
    imported: str,
) -> None:
    orgs = everything(Organization)

    assert [o.org_code for o in orgs] == ["ACME"]
    acme = orgs[0]
    assert (acme.country, acme.state) == ("IN", "IN-MH")
    assert acme.created_at.isoformat() == "2024-01-02T03:04:05+00:00"
    assert "org 8 Beta Ltd" in imported
    assert "country 'Atlantis'" in imported
    assert not [u for u in everything(User) if u.email == "admin@beta.example"]


@owner
def test_ids_are_made_from_the_old_rows_so_they_never_change(imported: str) -> None:
    acme = one(Organization, org_code="ACME")

    assert acme.id == make_id("organizations", 7, acme.created_at)


@owner
def test_users_keep_role_org_and_email_in_lower_case(imported: str) -> None:
    by_email = {u.email: u for u in everything(User)}

    admin = by_email["admin@acme.example"]
    assert (admin.role, admin.platform_role) == ("org_admin", "")
    assert admin.org_id == one(Organization, org_code="ACME").id
    root = by_email["root@growlity.example"]
    assert (root.org_id, root.role, root.platform_role) == (None, "", PlatformRole.SUPER_ADMIN)


@owner
def test_staff_with_factor_view_also_get_manage_and_approve(imported: str) -> None:
    staff = one(User, email="staff@growlity.example")

    assert staff.platform_role == PlatformRole.ADMIN
    assert staff.staff_permissions == [
        "dashboard.view",
        "emission_factors.approve",
        "emission_factors.manage",
        "emission_factors.view",
    ]


@owner
def test_sites_keep_status_and_assignments_keep_only_this_orgs_sites(imported: str) -> None:
    sites = {s.site_code: s for s in everything(Site)}
    assert {k: s.status for k, s in sites.items()} == {
        "S21": "live",
        "S22": "locked",
        "S23": "deleted",
    }
    manager = one(User, email="manager@acme.example")

    assigned = {a.site_id for a in everything(SiteAssignment) if a.user_id == manager.id}

    assert assigned == {sites["S21"].id, sites["S22"].id}
    assert "names site 99, not of this org; dropped" in imported


@owner
def test_unknown_feature_keys_are_left_out_and_listed(imported: str) -> None:
    assert [f.feature_key for f in everything(FeatureAccess)] == ["ghg"]
    assert "no.such.feature" in imported


@owner
def test_supplier_and_self_signed_up_accounts_with_no_org_are_left_out_and_listed(
    tmp_path: Path,
) -> None:
    data = tables()
    data["users"] += [
        _user(30, "", "supplier", "contact@supplier.example", is_super_admin=None),
        _user(31, "", "user", "someone@signup.example"),
    ]

    report = run(write_export(tmp_path / "x", data))

    emails = {u.email for u in everything(User)}
    assert {"root@growlity.example", "admin@acme.example"} <= emails
    assert not emails & {"contact@supplier.example", "someone@signup.example"}
    assert "users with no organization who are not staff, left out: [30, 31]" in report
    assert "platform staff" not in report


@owner
def test_a_capitalised_role_comes_over_as_user_the_reach_it_has_today(tmp_path: Path) -> None:
    # Today's role checks are case-sensitive, so 'Manager' and 'Owner' pass none of the owner
    # or manager checks and reach what `user` reaches.
    data = tables()
    data["users"] += [
        _user(12, "7", "Manager", "cap.manager@acme.example"),
        _user(13, "7", "Owner", "cap.owner@acme.example"),
    ]

    report = run(write_export(tmp_path / "x", data))

    assert one(User, email="cap.manager@acme.example").role == "user"
    assert one(User, email="cap.owner@acme.example").role == "user"
    assert one(User, email="manager@acme.example").role == "manager"
    assert "org 7: user 12 role 'Manager' imported as user" in report
    assert "org 7: user 13 role 'Owner' imported as user" in report


@owner
@pytest.mark.parametrize("plan", [None, "", "  "])
def test_an_org_with_no_plan_comes_over_as_not_set(tmp_path: Path, plan: str | None) -> None:
    data = tables()
    data["organizations"][0]["subscription"] = plan

    report = run(write_export(tmp_path / "x", data))

    assert one(Organization, org_code="ACME").subscription == ""
    assert "subscription" not in report


@owner
def test_rows_of_an_org_refused_part_way_are_not_counted_as_written(tmp_path: Path) -> None:
    data = tables()
    data["sites"][0]["state"] = "Nowhere Province"
    data["users"].append(_user(12, "7", "Manager", "ADMIN@acme.example"))  # a merge, a note

    report = run(write_export(tmp_path / "x", data))

    assert not everything(Organization)
    assert "- organizations:" not in report
    assert "- users: 2" in report  # the two staff, written before any org
    assert "org 7:" not in report.split("## Notes")[1]  # nor its notes of what was done


@owner
def test_two_users_of_an_org_with_one_email_become_the_one_sign_in_finds_today(
    tmp_path: Path,
) -> None:
    # Today's sign-in takes the first row with that email (auth.ts:39), the lowest id.
    data = tables()
    data["users"].append(_user(12, "7", "Manager", "ADMIN@acme.example"))
    data["entries"][0]["created_by"] = 12
    data["audit_logs"][0]["action_by"] = 12

    report = run(write_export(tmp_path / "x", data))

    admin = one(User, email="admin@acme.example")
    assert admin.role == "org_admin"
    assert len([u for u in everything(User) if u.org_id == admin.org_id]) == 2  # admin, manager
    entry_id = one(IdMap, source_table="entries", legacy_id=str(data["entries"][0]["id"])).new_id
    assert one(Entry, id=entry_id).created_by == admin.id
    assert one(AuditLog, actor_email="admin@acme.example").actor_id == admin.id
    assert "org 7: user 12 has the email of user 10; merged into user 10" in report


@owner
def test_an_entry_with_a_month_that_is_no_month_is_left_out_and_listed(tmp_path: Path) -> None:
    # Owner's decision 2026-12-18: today's totals never count such a row.
    data = tables()
    data["entries"].append(_entry(130, "Q1", 21, scope="1", entry_month="13"))

    report = run(write_export(tmp_path / "x", data))

    assert one(Organization, org_code="ACME")
    assert not [i for i in everything(IdMap) if (i.source_table, i.legacy_id) == ("entries", "130")]
    assert "org 7: entries 130 has entry month '13'; left out" in report


@owner
def test_a_parent_in_an_org_imported_earlier_drops_the_link_not_the_org(tmp_path: Path) -> None:
    data = tables()
    data["organizations"][1]["country"] = "India"
    data["entries"].append(
        {**_entry(901, "Q17", 99, scope="3", entries_parent_id=100), "org_id": 8}
    )

    report = run(write_export(tmp_path / "x", data))

    child = one(Entry, pk=one(IdMap, source_table="entries", legacy_id="901").new_id)
    assert child.parent_id is None
    dropped = "org 8: entry parent 100 is not among this org's imported entries; link dropped"
    assert dropped in report
    assert "## Refused (nothing of these was written)\n\n- none\n" in report


@owner
def test_a_logo_key_of_another_environment_refuses_the_org(tmp_path: Path) -> None:
    data = tables()
    data["organizations"][0]["company_image"] = "production/organizations/ACME/images/1_a.png"

    report = run(write_export(tmp_path / "x", data))

    assert "logo key prefix 'production', expected 'development'" in report
    assert not everything(Organization)


@owner
def test_a_logo_key_with_no_environment_prefix_is_left_out_and_listed(tmp_path: Path) -> None:
    # Owner's decision 2026-12-19: a logo never holds back an org; staff upload it again.
    data = tables()
    data["organizations"][0]["company_image"] = "organizations/ACME/images/1_a.png"

    report = run(write_export(tmp_path / "x", data))

    assert one(Organization, org_code="ACME").company_image is None
    assert (
        "org 7: logo key 'organizations/ACME/images/1_a.png' has no environment prefix;"
        " left out" in report
    )


@owner
@pytest.mark.parametrize(
    ("table", "field", "value", "reason"),
    [
        ("site_fuel_cv_overrides", "net_cv_value", "abc", "number 'abc'"),
        ("organizations", "site_limit", 10**12, "out of range"),
    ],
)
def test_a_bad_value_past_the_checks_refuses_its_org_not_the_run(
    tmp_path: Path, table: str, field: str, value: object, reason: str
) -> None:
    data = tables()
    data["organizations"][1]["country"] = "India"
    data[table][0][field] = value

    report = run(write_export(tmp_path / "x", data))

    refused = report[report.index("## Refused") : report.index("## Notes")]
    assert "org 7" in refused
    assert reason in refused
    assert [o.org_code for o in everything(Organization)] == ["BETA"]


# --- entries


@owner
def test_entries_keep_their_stored_values_exactly(imported: str) -> None:
    q4 = one(Entry, question_code="Q4", deleted_at__isnull=True)

    assert q4.emission == Decimal("0.0727")
    assert q4.info["emissionFactor"] == Decimal("0.727")
    assert (q4.month, q4.year, q4.approval_status) == (4, 2025, "approved")
    assert (q4.factor_value, q4.factor_source_key) == (Decimal("0.727"), "defra_v_1_0")


@owner
def test_a_q17_points_at_its_q4(imported: str) -> None:
    q4 = one(Entry, question_code="Q4", deleted_at__isnull=True)

    assert one(Entry, question_code="Q17").parent_id == q4.id


@owner
def test_entries_and_protocol_rows_with_the_same_old_id_stay_two_rows(imported: str) -> None:
    c1 = one(Entry, question_code="C1")

    assert c1.scope == "3-ghg"
    assert c1.emission == Decimal("1.2345678901")
    assert c1.id != one(Entry, question_code="Q4", deleted_at__isnull=True).id


@owner
def test_a_deleted_row_with_no_time_reads_as_deleted(imported: str) -> None:
    deleted = [e for e in everything(Entry) if e.question_code == "Q4" and e.deleted_at]

    assert len(deleted) == 1
    assert "deleted with no deleted_at; took updated_at" in imported


@owner
def test_text_json_and_a_month_name_are_read_as_today_reads_them(imported: str) -> None:
    skipped = one(Entry, question_code="Q1")

    assert skipped.info == {"status": "skipped"}
    assert (skipped.month, skipped.emission) == (1, None)


@owner
def test_c_codes_stored_in_entries_are_left_out_and_listed(imported: str) -> None:
    assert not [e for e in everything(Entry) if e.question_code == "C3"]
    assert "entries row 102 carries C3; left out" in imported


# --- other rows


@owner
def test_figures_and_calorific_values_come_over(imported: str) -> None:
    assert everything(OrgIntensityMetric)[0].revenue == Decimal("1000000.0000")
    assert everything(SiteFuelCvOverride)[0].net_cv_value == Decimal("0.038")


@owner
def test_decided_change_requests_come_over_and_a_waiting_one_is_listed(imported: str) -> None:
    requests = everything(ChangeRequest)

    assert [r.status for r in requests] == ["approved"]
    assert requests[0].target_id == one(Site, site_code="S21").id
    assert "change request 6 is still pending; decide it in the old app first" in imported
    assert everything(AccessRequest)[0].requested_hours == 4


@owner
def test_a_super_admin_notification_has_no_org_and_names_the_one_it_is_about(imported: str) -> None:
    note = everything(Notification)[0]

    assert (note.org_id, note.about_org_id) == (None, one(Organization, org_code="ACME").id)


@owner
def test_the_sign_in_log_comes_over_with_an_empty_ip_check_as_none(imported: str) -> None:
    assert [(r.browser, r.ip_check) for r in everything(LoginLog)] == [("Firefox", None)]


# --- audit


@owner
def test_audit_rows_keep_their_actor_time_and_point_at_the_new_rows(imported: str) -> None:
    rows = {r.summary: r for r in everything(AuditLog) if r.source != "script"}
    added, approved = rows["Added Q4"], rows["Approved"]
    q4 = one(Entry, question_code="Q4", deleted_at__isnull=True)

    assert added.actor_id == one(User, email="admin@acme.example").id
    assert added.action_at.isoformat() == "2025-05-01T09:00:00+00:00"
    assert (added.org_id, added.object_id) == (q4.org_id, q4.id)
    assert added.new_data == {"emission": 0.0727}
    assert (approved.org_id, approved.changed_fields) == (None, ["status"])


# --- runs


@owner
def test_running_the_same_export_again_adds_nothing(tmp_path: Path) -> None:
    folder = write_export(tmp_path / "export")
    run(folder)
    counts = [len(everything(m)) for m in (Organization, User, Entry, AuditLog)]

    run(folder)

    assert [len(everything(m)) for m in (Organization, User, Entry, AuditLog)] == counts


@owner
def test_a_dry_run_keeps_nothing(tmp_path: Path) -> None:
    report = run(write_export(tmp_path / "export"), "--dry-run")

    assert "org 7 Acme Industries" in report
    assert not everything(Organization)


@owner
def test_names_the_owner_mapped_let_a_refused_org_in(tmp_path: Path) -> None:
    names = tmp_path / "names.json"
    names.write_text(json.dumps({"countries": {"Atlantis": "IN"}}), encoding="utf-8")

    run(write_export(tmp_path / "export"), "--names", str(names))

    assert sorted(o.org_code for o in everything(Organization)) == ["ACME", "BETA"]


@owner
def test_a_changed_table_file_stops_the_import(tmp_path: Path) -> None:
    folder = write_export(tmp_path / "export")
    with (folder / "tables" / "entries.jsonl").open("a", encoding="utf-8") as f:
        f.write("{}\n")

    assert "entries.jsonl: 7 rows" in run(folder)
    assert not everything(Organization)


@pytest.mark.django_db
def test_the_app_role_may_not_import(tmp_path: Path) -> None:
    assert "Run as the schema owner" in run(write_export(tmp_path / "export"))


@owner
@override_settings(PASSWORD_HASHERS=HASHERS)
@pytest.mark.parametrize("email", ["admin@acme.example", "root@growlity.example"])
def test_imported_people_sign_in_with_their_old_password(imported: str, email: str) -> None:
    client = Client(enforce_csrf_checks=True)
    client.get("/api/v1/csrf")

    response = post_json(
        client, "/api/auth/browser/v1/auth/login", {"email": email, "password": PASSWORD}
    )

    assert response.status_code == 200, response.content


@owner
def test_todays_archived_rows_come_back_as_history_to_archive_again(imported: str) -> None:
    row = one(AuditLog, summary="Archived long ago")

    assert row.org_id == one(Organization, org_code="ACME").pk
    assert row.action_at.isoformat() == "2021-06-01T10:00:00+00:00"
    assert "archived today: org 7 FY2021-22; run archive_audit_log --fy 2021 --org" in imported


@owner
def test_a_year_archived_here_keeps_rows_out_of_the_live_log(tmp_path: Path) -> None:
    folder = write_export(tmp_path / "export")
    run(folder)
    org = one(Organization, org_code="ACME")
    call_command("archive_audit_log", "--fy", "2021", "--org", str(org.pk), stdout=StringIO())
    data = tables()
    data["audit_logs_archived"].append(
        {**data["audit_logs_archived"][0], "id": 401, "summary": "Found later"}
    )

    again = run(write_export(tmp_path / "again", data))

    assert "1 audit rows dated in a year already archived here, left out" in again
    assert not [
        r for r in everything(AuditLog) if r.summary in ("Found later", "Archived long ago")
    ]


@owner
def test_a_row_both_live_and_archived_today_comes_once_and_a_timeless_one_is_listed(
    tmp_path: Path,
) -> None:
    data = tables()
    data["audit_logs_archived"].append({**data["audit_logs"][0]})
    data["audit_logs"].append(
        {**data["audit_logs"][0], "id": 502, "action_at": "0000-00-00 00:00:00"}
    )

    out = run(write_export(tmp_path / "export", data))

    assert "org 8 Beta Ltd" in out
    assert "audit rows with no readable time, left out: [502]" in out
    assert len([r for r in everything(AuditLog) if r.summary == "Added Q4"]) == 1


@owner
def test_a_database_refusal_in_the_staff_step_is_reported_not_raised(tmp_path: Path) -> None:
    data = tables()
    data["users"].append(_user(3, "", "admin", "Staff@Growlity.example", admin_role_id=2))

    out = run(write_export(tmp_path / "export", data))

    assert "platform staff" in out, out
    assert "database refused a row" in out
    assert "CommandError" in out
    assert everything(Organization) == []
