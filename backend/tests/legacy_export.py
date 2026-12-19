"""A made-up B4 export (docs/legacy-export-format.md) for the legacy import tests. No client data:
every name, email and number here is invented."""

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import bcrypt

from legacy.export import FORMAT, TABLES

PASSWORD = "Old-Secret7"
BCRYPT = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt(4, prefix=b"2a")).decode()
SHA256 = hashlib.sha256(PASSWORD.encode()).hexdigest()

ORG = {
    "id": 7,
    "org_code": "ACME",
    "company_name": "Acme Industries",
    "address": "1 Estate Road",
    "country": "India",
    "state": "Maharashtra",
    "city": "Pune",
    "zip_code": "411001",
    "website": "https://acme.example",
    "sector": "C",
    "sub_sector": "10",
    "industry": None,
    "employee": "100-500",
    "about": "",
    "company_image": "development/organizations/ACME/images/1_a_logo.png",
    "subscription": "premium",
    "site_limit": 20,
    "user_limit": 10,
    "expiry_date": "2027-03-31 00:00:00",
    "measurement_year": "Financial Year",
    "scope_3_selection": "both",
    "maker_checker_enabled": 0,
    "access": "all",
    "is_deleted": 0,
    "deleted_at": None,
    "deleted_by": None,
    "created_at": "2024-01-02 03:04:05",
    "updated_at": "2024-06-01 00:00:00",
}


def _site(id_: int, org: int, is_deleted: int, name: str) -> dict[str, Any]:
    return {
        "id": id_,
        "org_id": str(org),
        "org_code": "ACME",
        "site_code": f"S{id_}",
        "name": name,
        "address": "Plot 4, MIDC",
        "landmark": "Toll plaza",
        "country": "India",
        "state": "Maharashtra",
        "city": "Pune",
        "zip_code": 410501,
        "type": "Factory",
        "about": "",
        "facility_area_sqm": "1200.5000",
        "is_deleted": is_deleted,
        "deleted_at": None,
        "deleted_by": None,
        "board_members": None,
        "created_at": f"2024-02-{id_ % 28 + 1:02d} 10:00:00",
        "updated_at": "2024-02-28 10:00:00",
    }


def _user(id_: int, org: str, role: str, email: str, **extra: Any) -> dict[str, Any]:
    return {
        "id": id_,
        "org_id": org,
        "org_code": "ACME" if org else "",
        "name": f"Person {id_}",
        "email": email,
        "role": role,
        "active": 1,
        "is_deleted": 0,
        "site_ids": None,
        "admin_role_id": None,
        "is_super_admin": 0,
        "designation": "",
        "mobile": "",
        "password": None,
        "deleted_at": None,
        "deleted_by": None,
        "created_at": "2024-01-03 00:00:00",
        "updated_at": "2024-01-03 00:00:00",
        **extra,
    }


def _entry(id_: int, code: str, site: int, **extra: Any) -> dict[str, Any]:
    return {
        "id": id_,
        "org_id": 7,
        "org_code": "ACME",
        "site_id": site,
        "site_code": f"S{site}",
        "ques_code": code,
        "ques_id": 1,
        "scope": "2",
        "entry_month": "4",
        "entry_year": "2025",
        "info": {
            "consumption": 100,
            "unit": "kwh",
            "emissionFactor": 0.727,
            "emissions": 0.0727,
            "emissionSource": "defra_v_1_0",
            "emissionSourceLabel": "Defra v 1.0",
            "unitLabel": "kWh",
        },
        "emission": "0.0727",
        "remark": None,
        "approval_status": "approved",
        "approved_by": None,
        "approved_at": None,
        "approval_comment": None,
        "entries_parent_id": None,
        "file_url": None,
        "is_deleted": 0,
        "deleted_at": None,
        "deleted_by": None,
        "created_by": 10,
        "updated_by": 10,
        "created_at": "2025-05-01 09:00:00",
        "updated_at": "2025-05-01 09:00:00",
        **extra,
    }


def tables() -> dict[str, list[dict[str, Any]]]:
    """Org 7 imports cleanly; org 8 names a country no list holds, so it is refused whole."""
    other = {
        **ORG,
        "id": 8,
        "org_code": "BETA",
        "company_name": "Beta Ltd",
        "country": "Atlantis",
        "company_image": None,
    }
    protocol = {
        **_entry(100, "C1", 21),
        "scope": None,
        "emission": "1.2345678901",
        "info": {"methodology": "spend_based", "emissions": 1.23456789012},
    }
    return copy.deepcopy(
        {
            "organizations": [ORG, other],
            "organization_feature_access": [
                {
                    "org_id": 7,
                    "feature_key": "ghg",
                    "state": "enabled",
                    "updated_by": 1,
                    "updated_at": "2024-01-02 03:04:05",
                },
                {
                    "org_id": 7,
                    "feature_key": "no.such.feature",
                    "state": "enabled",
                    "updated_by": 1,
                    "updated_at": "2024-01-02 03:04:05",
                },
            ],
            "growlity_admin_role": [
                {"id": 1, "role_key": "super_admin", "is_active": 1},
                {"id": 2, "role_key": "admin", "is_active": 1},
                {"id": 3, "role_key": "admin_user", "is_active": 1},
            ],
            "growlity_admin_user_permission": [
                {
                    "user_id": 2,
                    "permissions_json": ["dashboard.view", "emission_factors.view", "made.up"],
                    "updated_by": 1,
                    "updated_at": "2024-01-03 00:00:00",
                },
            ],
            "users": [
                _user(1, "", "admin", "root@growlity.example", is_super_admin=1, password=SHA256),
                _user(2, "", "admin", "staff@growlity.example", admin_role_id=2),
                _user(10, "7", "org_admin", "Admin@Acme.example"),
                _user(11, "7", "manager", "manager@acme.example", site_ids="21,99,-1,22"),
                _user(20, "8", "org_admin", "admin@beta.example"),
            ],
            "account": [
                {"userId": "2", "providerId": "credential", "password": BCRYPT},
                {"userId": "10", "providerId": "credential", "password": BCRYPT},
            ],
            "sites": [
                _site(21, 7, 0, "Pune Plant"),
                _site(22, 7, 2, "Locked Plant"),
                _site(23, 7, 1, "Closed Plant"),
                _site(99, 8, 0, "Beta Plant"),
            ],
            "entries": [
                _entry(100, "Q4", 21),
                _entry(101, "Q17", 21, scope="3", emission="0.01", entries_parent_id=100),
                _entry(102, "C3", 21, scope=None, emission="0"),
                _entry(103, "Q4", 21, is_deleted=1, deleted_at=None, emission="5"),
                _entry(
                    104,
                    "Q1",
                    21,
                    scope="1",
                    entry_month="January",
                    emission="null",
                    info=json.dumps({"status": "skipped"}),
                ),
                {**_entry(900, "Q1", 99, scope="1"), "org_id": 8},
            ],
            "ghg_protocol_entries": [protocol],
            "site_fuel_cv_overrides": [
                {
                    "id": 1,
                    "site_id": 21,
                    "fuel_type_key": "gaseous_fuels_natural_gas",
                    "unit": "cubic_metres",
                    "net_cv_value": "0.038000",
                    "gross_cv_value": None,
                    "created_by": 10,
                    "updated_by": 10,
                    "created_at": "2025-01-01 00:00:00",
                    "updated_at": "2025-01-01 00:00:00",
                },
            ],
            "site_operational_metrics": [],
            "org_intensity_metrics": [
                {
                    "id": 1,
                    "org_id": 7,
                    "reporting_year": 2025,
                    "reporting_month": 4,
                    "revenue": "1000000.0000",
                    "revenue_currency": "INR",
                    "turnover": None,
                    "ppp_adjusted_revenue": None,
                    "facility_area_sqm": None,
                    "employee_count": 120,
                    "production_output": None,
                    "production_unit": None,
                    "created_at": "2025-04-02 00:00:00",
                    "updated_at": "2025-04-02 00:00:00",
                },
            ],
            "notifications": [
                {
                    "id": "6b0b1c5e-2f2a-4f4e-9a59-0a3b1a1b2c3d",
                    "user_id": 1,
                    "org_id": "7",
                    "type": "admin.change.requested",
                    "title": "Change requested",
                    "message": "A change",
                    "data_json": {"changeRequestId": 5},
                    "dedupe_key": None,
                    "read_at": None,
                    "created_at": "2025-05-02 00:00:00",
                },
            ],
            "admin_change_requests": [
                {
                    "id": 5,
                    "requester_id": 2,
                    "change_type": "site.update",
                    "target_type": "sites",
                    "target_id": 21,
                    "org_id": 7,
                    "summary": "Update site Pune Plant",
                    "payload_json": {"id": 21, "name": "Pune"},
                    "before_json": {"name": "Pune Plant"},
                    "file_json": None,
                    "status": "approved",
                    "decided_by": 1,
                    "decided_at": "2025-05-03 00:00:00",
                    "decision_note": None,
                    "last_error": None,
                    "created_at": "2025-05-02 00:00:00",
                    "updated_at": "2025-05-03 00:00:00",
                },
                {
                    "id": 6,
                    "requester_id": 2,
                    "change_type": "site.delete",
                    "target_type": "sites",
                    "target_id": 21,
                    "org_id": 7,
                    "summary": "Delete site",
                    "payload_json": {"id": 21},
                    "before_json": None,
                    "file_json": None,
                    "status": "pending",
                    "decided_by": None,
                    "decided_at": None,
                    "decision_note": None,
                    "last_error": None,
                    "created_at": "2025-05-04 00:00:00",
                    "updated_at": "2025-05-04 00:00:00",
                },
            ],
            "admin_org_access_requests": [
                {
                    "id": 3,
                    "requester_id": 2,
                    "org_id": 7,
                    "reason": "Fix entries",
                    "requested_hours": 4,
                    "granted_hours": 4,
                    "expires_at": "2025-05-05 04:00:00",
                    "status": "approved",
                    "decided_by": 1,
                    "decided_at": "2025-05-05 00:00:00",
                    "decision_note": None,
                    "created_at": "2025-05-04 00:00:00",
                    "updated_at": "2025-05-05 00:00:00",
                },
            ],
            "login_logs": [
                {
                    "id": 1,
                    "user_id": 10,
                    "device": "Desktop",
                    "browser": "Firefox",
                    "ip_address": "203.0.113.9",
                    "ip_check": "",
                    "created_at": "2025-05-01 08:00:00",
                    "updated_at": "2025-05-01 08:00:00",
                },
            ],
            "audit_logs": [
                {
                    "id": 500,
                    "action": "create",
                    "action_at": "2025-05-01 09:00:00",
                    "action_by": 10,
                    "action_role": "org_admin",
                    "actor_email": "admin@acme.example",
                    "actor_name": "Person 10",
                    "changed_fields": None,
                    "impersonated_by": None,
                    "ip_address": "203.0.113.9",
                    "module": "ghg",
                    "new_data": '{"emission": 0.0727}',
                    "object_id": 100,
                    "object_type": "entries",
                    "old_data": None,
                    "org_id": 7,
                    "period_start": "2025-04-01",
                    "ques_code": "Q4",
                    "request_id": "r-1",
                    "site_id": 21,
                    "source": "web",
                    "summary": "Added Q4",
                    "user_agent": "Firefox",
                },
                {
                    "id": 501,
                    "action": "update",
                    "action_at": "2025-05-03 00:00:00",
                    "action_by": 1,
                    "action_role": "super_admin",
                    "actor_email": None,
                    "actor_name": None,
                    "changed_fields": '["status"]',
                    "impersonated_by": None,
                    "ip_address": None,
                    "module": "admin",
                    "new_data": None,
                    "object_id": 5,
                    "object_type": "admin_change_requests",
                    "old_data": None,
                    "org_id": None,
                    "period_start": None,
                    "ques_code": None,
                    "request_id": None,
                    "site_id": None,
                    "source": None,
                    "summary": "Approved",
                    "user_agent": None,
                },
            ],
            # A line of today's FY2021-22 archive file for ACME.
            "audit_logs_archived": [
                {
                    "id": 400,
                    "action": "update",
                    "action_at": "2021-06-01 10:00:00",
                    "action_by": 10,
                    "action_role": "org_admin",
                    "actor_email": None,
                    "actor_name": "Person 10",
                    "changed_fields": None,
                    "impersonated_by": None,
                    "ip_address": None,
                    "module": "ghg",
                    "new_data": None,
                    "object_id": None,
                    "object_type": "entries",
                    "old_data": None,
                    "org_id": 7,
                    "period_start": None,
                    "ques_code": None,
                    "request_id": None,
                    "site_id": None,
                    "source": "web",
                    "summary": "Archived long ago",
                    "user_agent": None,
                },
            ],
        }
    )


def write_export(
    folder: Path,
    data: dict[str, list[dict[str, Any]]] | None = None,
    *,
    environment: str = "development",
    totals: dict[str, list[dict[str, Any]]] | None = None,
) -> Path:
    data = copy.deepcopy(tables() if data is None else data)
    (folder / "tables").mkdir(parents=True)
    manifest: dict[str, Any] = {
        "format": FORMAT,
        "environment": environment,
        "oldAppCommit": "d4a35ffd2",
        "runStarted": "2026-12-18T00:00:00Z",
        "runFinished": "2026-12-18T00:05:00Z",
        "timeZone": "UTC",
        "tables": {},
    }
    for table in TABLES:
        rows = data.get(table, [])
        body = "".join(json.dumps(r) + "\n" for r in rows).encode()
        (folder / "tables" / f"{table}.jsonl").write_bytes(body)
        manifest["tables"][table] = {"rows": len(rows), "sha256": hashlib.sha256(body).hexdigest()}
    if totals is not None:
        (folder / "totals").mkdir()
        for name, rows in totals.items():
            (folder / "totals" / name).write_text(json.dumps({"rows": rows}), encoding="utf-8")
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (folder / "complete.json").write_text("{}", encoding="utf-8")
    return folder
