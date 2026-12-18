"""reconcile_legacy: an imported org against today's rows and totals (ADR 0025)."""

import json
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from tests.legacy_export import tables, write_export

owner = pytest.mark.usefixtures("owner_transaction")

SITE_MONTH = {"org": 7, "site": 21, "year": 2025, "month": 4}


def today_totals() -> dict[str, list[dict[str, Any]]]:
    """What today's app reports for ACME, worked out by hand from the made-up export."""
    return {
        "ghg-detail-by-scope-question-site-month.json": [
            {
                **SITE_MONTH,
                "scope": "2",
                "question": "Q4",
                "method": "defra",
                "methodology": None,
                "entryCount": 1,
                "emission": "0.0727",
                "financialYear": "FY 2025-26",
            },
            {
                **SITE_MONTH,
                "scope": "3",
                "question": "Q17",
                "method": "defra",
                "methodology": None,
                "entryCount": 1,
                "emission": "0.01",
                "financialYear": "FY 2025-26",
            },
            {
                **SITE_MONTH,
                "scope": None,
                "question": "C3",
                "method": "defra",
                "methodology": None,
                "entryCount": 1,
                "emission": "0",
                "financialYear": "FY 2025-26",
            },
            {
                **SITE_MONTH,
                "scope": "3",
                "question": "C1",
                "method": "ghg_protocol",
                "methodology": "spend_based",
                "entryCount": 1,
                "emission": "1.2345678901",
                "financialYear": "FY 2025-26",
            },
        ],
        "ghg-monthly-by-site.json": [
            {
                **SITE_MONTH,
                "scope1": "0",
                "scope2": "0.0727",
                "scope3Defra": "0.01",
                "avoided": "0",
                "scope3GhgProtocol": "1.2345678901",
            },
        ],
        "ghg-totals-by-org-financial-year.json": [
            {
                "org": 7,
                "financialYear": "FY 2025-26",
                "scope1": "0",
                "scope2": "0.0727",
                "scope3Defra": "0.01",
                "totalDefra": "0.0827",
                "avoided": "0",
                "scope3GhgProtocol": "1.2345678901",
                "totalGhgProtocol": "1.3072678901",
                "ghgProtocolByCategory": {"C1": {"total": "1.2345678901"}},
            },
        ],
    }


def imported(folder: Path, data: dict[str, Any] | None = None, totals: Any = None) -> Path:
    """Org 8 of the made-up export is refused on purpose, so only ACME comes in."""
    export = write_export(folder, data, totals=totals or today_totals())
    with pytest.raises(CommandError, match="1 refused"):
        call_command("import_legacy", str(export), stdout=StringIO())
    return export


def reconcile(export: Path, *args: str) -> str:
    out = StringIO()
    try:
        call_command("reconcile_legacy", str(export), *args, stdout=out)
    except CommandError as failed:
        return out.getvalue() + f"\nCommandError: {failed}"
    return out.getvalue()


@owner
def test_an_imported_org_reconciles_with_todays_rows_and_totals(tmp_path: Path) -> None:
    out = reconcile(imported(tmp_path / "x"), "--org", "7")

    assert "1 of 1 orgs reconcile" in out, out
    assert "CommandError" not in out


@owner
def test_an_org_the_import_refused_is_listed_and_fails_the_run(tmp_path: Path) -> None:
    out = reconcile(imported(tmp_path / "x"))

    assert "1 of 2 orgs reconcile" in out, out
    assert "## org 8: 1 differences" in out
    assert "- not imported" in out
    assert "CommandError: Some orgs do not reconcile" in out


@owner
def test_an_org_asked_for_that_is_not_in_the_export_fails_the_run(tmp_path: Path) -> None:
    out = reconcile(imported(tmp_path / "x"), "--org", "99")

    assert "0 of 1 orgs reconcile" in out, out
    assert "- not in the export" in out
    assert "CommandError: Some orgs do not reconcile" in out


@owner
def test_a_total_that_differs_is_listed_and_fails_the_run(tmp_path: Path) -> None:
    totals = today_totals()
    totals["ghg-totals-by-org-financial-year.json"][0]["scope2"] = "0.0728"

    out = reconcile(imported(tmp_path / "x", totals=totals))

    assert "yearly ('FY 2025-26',) scope2: 0.0727 here, 0.0728 today" in out
    assert "CommandError: Some orgs do not reconcile" in out


@owner
def test_float_noise_within_adr_0019s_tolerance_reconciles(tmp_path: Path) -> None:
    totals = today_totals()
    totals["ghg-totals-by-org-financial-year.json"][0]["totalGhgProtocol"] = "1.3072678901000000001"

    assert "1 of 1 orgs reconcile" in reconcile(
        imported(tmp_path / "x", totals=totals), "--org", "7"
    )


@owner
def test_a_signed_off_difference_no_longer_fails_the_run(tmp_path: Path) -> None:
    totals = today_totals()
    totals["ghg-totals-by-org-financial-year.json"][0]["scope2"] = "0.0728"
    export = imported(tmp_path / "x", totals=totals)
    signed = tmp_path / "exceptions.json"
    signed.write_text(
        json.dumps(
            {
                "7": ["yearly ('FY 2025-26',) scope2: 0.0727 here, 0.0728 today"],
                "8": ["not imported"],
            }
        )
    )

    out = reconcile(export, "--exceptions", str(signed))

    assert "2 of 2 orgs reconcile" in out, out
    assert "1 signed off" in out
    assert "CommandError" not in out


@owner
def test_a_row_that_changed_after_import_is_listed(tmp_path: Path) -> None:
    imported(tmp_path / "x")
    later = tables()
    later["entries"][0]["emission"] = "0.0730"
    report = tmp_path / "report.md"

    out = reconcile(
        write_export(tmp_path / "y", later, totals=today_totals()), "--report", str(report)
    )

    assert "entries 100: emission 0.0727 here, '0.0730' today" in out
    assert report.read_text(encoding="utf-8") == out.split("\nCommandError")[0]


@owner
def test_a_row_the_import_never_saw_is_listed(tmp_path: Path) -> None:
    imported(tmp_path / "x")
    later = tables()
    later["entries"].append({**later["entries"][0], "id": 105})

    out = reconcile(write_export(tmp_path / "y", later, totals=today_totals()))

    assert "entries 105: not imported" in out


@owner
def test_an_org_imported_before_but_missing_from_this_export_fails_the_run(tmp_path: Path) -> None:
    imported(tmp_path / "x")
    later = tables()
    later["organizations"] = later["organizations"][1:]
    later["entries"] = []
    later["ghg_protocol_entries"] = []

    out = reconcile(write_export(tmp_path / "y", later, totals=today_totals()), "--org", "7")

    assert "## org 7: 1 differences" in out, out
    assert "- not in the export" in out
    assert "CommandError: Some orgs do not reconcile" in out
