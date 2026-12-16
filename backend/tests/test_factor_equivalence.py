"""The imported year sets give today's factors for every call the B1 export made (proposal 6.2).

The export is imported once for this module, inside a transaction rolled back at the end. Each
manifest call is compared with `resolve()` at all three levels (context, unit, source) in order,
factors bit-equal as floats. Base files were built with the CEA lookup stubbed to null, so
their calls run with no CEA rows; the Q4/Q19 month files used the real lookup, and so do we.
"""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from django.db import connection, transaction

from audit.models import AuditLog
from factors.importer import Report, import_export
from factors.lookup import Factors, resolve
from factors.models import Method
from factors.seed import export_dir
from ghg.legacy_config import DROPPED_KEYS, UnitData, join, load_config, plain, split
from tenancy.scope import Scope, scoped

EXPORT = export_dir()
CALLS = [
    entry
    for entry in json.loads((EXPORT / "manifest.json").read_text(encoding="utf-8"))["files"]
    if "function" in entry["args"]
]
BASE_CALLS = [entry for entry in CALLS if "month" not in entry["args"]]
METHOD = {"getFormConfig": Method.DEFRA, "getGhgFormConfig": Method.GHGP}
LAST_DEFRA_SET = 2026

Row = tuple[Any, ...]
# Each test runs in a savepoint inside the module's import transaction.
pytestmark = pytest.mark.django_db


@pytest.fixture(scope="module")
def imported(django_db_setup: Any, django_db_blocker: Any) -> Iterator[Report]:
    with django_db_blocker.unblock(), transaction.atomic():
        report = import_export(EXPORT)
        # Fire the deferred foreign-key checks once here, not again in every test's teardown.
        connection.check_constraints()
        yield report
        transaction.set_rollback(True)


def test_the_import_is_audited_once_with_its_counts_and_export(imported: Report) -> None:
    with scoped(Scope(kind="platform")):
        rows = list(AuditLog.objects.filter(module="emission_factors"))

    assert len(rows) == 1
    row = rows[0]
    manifest = json.loads((EXPORT / "manifest.json").read_text(encoding="utf-8"))
    assert (row.action, row.object_type, row.org_id, row.actor_kind) == (
        "import",
        "emission_factors",
        None,
        "system",
    )
    assert row.summary.startswith("Imported factor export")
    assert row.new_data is not None
    assert row.new_data["counts"] == imported.counts
    assert row.new_data["export"] == {
        "commit": manifest["oldAppCommit"],
        "runStarted": manifest["runStarted"],
        "runFinished": manifest["runFinished"],
    }


def _resolve(args: dict[str, Any]) -> Any:
    method, question, year = METHOD[args["function"]], args["question"], int(args["year"])
    if "month" not in args:
        with patch("factors.lookup._cea_rows", return_value=[]):
            return resolve(method, question, year)
    return resolve(method, question, year, int(args["month"]), bool(args.get("isBulkImport")))


def _factor(value: Any) -> str | None:
    return None if value is None else float(value).hex()


def _expected_rows(units: list[UnitData]) -> list[Row]:
    rows: list[Row] = []
    for u in units:
        rows.append(("unit", u.context_key, u.unit_key, u.label))
        rows += [
            (
                "source",
                u.context_key,
                u.unit_key,
                s.key,
                s.name,
                _factor(s.factor),
                json.dumps(s.attrs),
            )
            for s in u.sources
        ]
    return rows


def _resolved_rows(factors: Factors) -> list[Row]:
    rows: list[Row] = []
    for ctx, units in factors.items():
        for unit_key, unit in units.items():
            rows.append(("unit", ctx, unit_key, unit["label"]))
            for key, src in unit["source"].items():
                attrs = {k: v for k, v in src.items() if k not in ("name", "factor")}
                rows.append(
                    (
                        "source",
                        ctx,
                        unit_key,
                        key,
                        src["name"],
                        _factor(src["factor"]),
                        json.dumps(attrs),
                    )
                )
    return rows


def _first_differences(expected: list[Row], got: list[Row], limit: int = 5) -> str:
    out = [f"{len(expected)} rows expected, {len(got)} resolved"]
    for i in range(max(len(expected), len(got))):
        a = expected[i] if i < len(expected) else None
        b = got[i] if i < len(got) else None
        if a != b:
            out.append(f"  row {i}: today {a}\n          ours  {b}")
            if len(out) > limit:
                break
    return "\n".join(out)


@pytest.mark.parametrize("entry", CALLS, ids=[entry["file"] for entry in CALLS])
def test_resolve_matches_today(entry: dict[str, Any], imported: Report) -> None:
    args = entry["args"]
    config = load_config(EXPORT / entry["file"])
    resolved = _resolve(args)
    if config is None:
        assert resolved is None, f"{entry['file']}: today null, ours the {resolved.year} set"
        return
    assert resolved is not None, f"{entry['file']}: today has a config, ours none"

    year = int(args["year"])
    expected = _expected_rows(split(config, year).units)
    got = _resolved_rows(resolved.factors)
    if resolved.year == year:
        assert got == expected, f"{entry['file']}: {_first_differences(expected, got)}"
        return

    # The DEFRA waiver: a later year resolves to the last set, a superset of today's bucket.
    assert resolved.method == Method.DEFRA, entry["file"]
    assert resolved.year == LAST_DEFRA_SET, entry["file"]
    present = {(row[1], row[2]) for row in expected}
    kept = [row for row in got if (row[1], row[2]) in present]
    assert kept == expected, f"{entry['file']}: {_first_differences(expected, kept)}"
    extra = [
        (row[1], row[2]) for row in got if row[0] == "unit" and (row[1], row[2]) not in present
    ]
    assert extra == imported.waiver.get(args["question"], []), entry["file"]


@pytest.mark.parametrize("entry", BASE_CALLS, ids=[entry["file"] for entry in BASE_CALLS])
def test_choice_lists_and_resolver_data_rebuild_the_form(entry: dict[str, Any]) -> None:
    config = load_config(EXPORT / entry["file"])
    if config is None:
        return
    year = int(entry["args"]["year"])
    parts = split(config, year)
    resolved = _resolve(entry["args"])
    assert resolved is not None, entry["file"]

    def lists(choice_lists: Any) -> str:
        return json.dumps([[c.name, list(c.path), c.options] for c in choice_lists])

    assert lists(resolved.choice_lists) == lists(parts.choice_lists), entry["file"]
    assert json.dumps(resolved.resolver_data) == json.dumps(parts.resolver_data), entry["file"]
    form = {k: v for k, v in config.items() if k not in DROPPED_KEYS}
    rebuilt = join(parts.structure, resolved.choice_lists, resolved.resolver_data)
    assert json.dumps(rebuilt) == json.dumps(plain(form)), entry["file"]


def test_the_report_lists_the_2027_waiver(imported: Report) -> None:
    assert {q: len(keys) for q, keys in imported.waiver.items()} == {
        "Q3": 165,
        "Q4": 26,
        "Q8": 25,
        "Q19": 2,
    }
    assert imported.counts["CEA rows"] == 13
    assert "## Waiver: DEFRA after 2026 uses the 2026 set" in imported.text()


def test_every_call_was_compared() -> None:
    assert len(CALLS) == 266 + 672 + 135
    assert all(Path(EXPORT / entry["file"]).exists() for entry in CALLS)
