"""Every C1 to C15 row that today's calculator reproduces (B2's golden export, outside the repo)
comes out of our calculation with the `info.emissions` text and the `emission` column it was
stored with (build plan M5, ADR 0019).

B2 replayed each row twice: (A) with the config `getGhgFormConfig` gives today, and (B) with a
config that answers the row's saved factor, unit label and source for any context, year and
unit (`tools/protocol-replay.mjs`, `savedFactors`). Rows classed `match_current` replay here
through the published GHG Protocol sets, the config path entry writes use; rows classed
`match_saved` replay with the same saved-factor config.

B2 replayed the raw rows but exported them redacted. The one input it hashes that the calculator
reads as text is C12's "/"-separated material composition (`mc_composition_string`,
`mc_ef_string`: "60/40" is not a number and not a config code), so the one matched row that uses
it can't be replayed from the export and is counted apart."""

import json
import os
from collections import Counter
from collections.abc import Iterator, Mapping
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from django.db import connection, transaction

from factors.importer import import_export
from factors.models import Method
from factors.seed import export_dir
from ghg.calc import CalculationError, jsnum
from ghg.calc.protocol import ProtocolCalculation, calculate_protocol
from ghg.config import entry_config

GOLDEN_DIR = os.environ.get("GOLDEN_DIR")
EXPECTED = {"match_current": 29_424, "match_saved": 2_466}
EXPECTED_UNREPLAYABLE = 1
SPLIT_FIELDS = ("mc_composition_string", "mc_ef_string")

pytestmark = [
    pytest.mark.skipif(not GOLDEN_DIR, reason="GOLDEN_DIR (the golden export) not set"),
    pytest.mark.django_db,
]


class AnyKey(Mapping[str, Any]):
    """One level of B2's proxy: the same value under every key."""

    def __init__(self, value: Any) -> None:
        self._value = value

    def __getitem__(self, key: str) -> Any:
        return self._value

    def __iter__(self) -> Iterator[str]:
        return iter(("saved",))

    def __len__(self) -> int:
        return 1


def saved_factors(info: Mapping[str, Any]) -> AnyKey:
    """`savedFactors(info)`: context, year and unit all lead to the saved factor."""
    source = jsnum.nullish(jsnum.get(info, "source"), jsnum.get(info, "emissionSource"), "saved")
    entry: dict[str, Any] = {}
    if "unitLabel" in info:
        entry["label"] = info["unitLabel"]
    factor = {"factor": info["emissionFactor"]}
    if "emissionSourceLabel" in info:
        factor["name"] = info["emissionSourceLabel"]
    entry["source"] = {jsnum.js_string(source): factor}
    return AnyKey(AnyKey(AnyKey(entry)))


def protocol_run() -> Path:
    runs = sorted(
        p for p in Path(GOLDEN_DIR or "").glob("protocol-run-*") if (p / "complete.json").is_file()
    )
    assert runs, "no complete protocol-run-* folder in GOLDEN_DIR"
    return runs[-1]


def rows() -> Iterator[dict[str, Any]]:
    with (protocol_run() / "entries-protocol.jsonl").open(encoding="utf-8") as lines:
        for line in lines:
            yield json.loads(line, parse_float=Decimal)


@pytest.fixture(scope="module")
def published(django_db_setup: Any, django_db_blocker: Any) -> Iterator[None]:
    """The B1 export (the committed seed) imported as published sets, rolled back at the end."""
    with django_db_blocker.unblock(), transaction.atomic():
        import_export(export_dir())
        connection.check_constraints()
        yield
        transaction.set_rollback(True)


@cache
def current_config(code: str, year: int, month: int | None) -> dict[str, Any]:
    config, _ = entry_config(code, year, month, False, method=Method.GHGP)
    return config


def replay(row: Mapping[str, Any]) -> ProtocolCalculation | str:
    code, year, info = row["question"], int(row["entry_year"]), row["inputs"]
    month = int(row["entry_month"]) if row["entry_month"] else None
    config = current_config(code, year, month)
    if row["class"] == "match_saved":
        config = {**config, "emissionFactors": saved_factors(info)}
    try:
        return calculate_protocol(code, year, dict(info), config)
    except CalculationError as err:
        return f"error: {err}"


def unreplayable(row: Mapping[str, Any]) -> bool:
    """C12's composition split over a hashed string (the percentage fields take precedence)."""
    info = row["inputs"]
    if row["question"] != "C12" or info.get("methodology") != "material_composition_method":
        return False
    if "mc_plastic_perc" in info or "mc_paper_perc" in info:
        return False
    return any(str(info.get(k, "")).startswith("h_") for k in SPLIT_FIELDS)


def stored_matches(row: Mapping[str, Any], got: ProtocolCalculation) -> bool:
    stored = row["stored_emission"]
    if row["table"] == "entries":  # varchar, compared as text
        return bool(stored == jsnum.to_string(float(got.emission_js)))
    return Decimal(stored) == got.column


def _replay_key(kind: str) -> str:
    return "replay_current" if kind == "match_current" else "replay_saved"


def test_every_matching_protocol_row_is_reproduced_exactly(published: None) -> None:
    checked: Counter[str] = Counter()
    skipped = 0
    failures: Counter[str] = Counter()
    column_misfits: list[str] = []
    first: list[str] = []

    for row in rows():
        kind = row["class"]
        if kind not in EXPECTED:
            continue
        checked[kind] += 1
        if unreplayable(row):
            skipped += 1
            continue
        got = replay(row)
        expected = row["inputs"]["emissions"]
        label = f"{kind} {row['question']} {row['methodology']} {row['entry']}"
        if isinstance(got, str) or Decimal(expected) != got.emission_js:
            failures[f"{kind} {row['question']} {row['methodology']}"] += 1
            if len(first) < 30:
                text = got if isinstance(got, str) else jsnum.to_string(float(got.emission_js))
                first.append(f"{label}: stored {expected}, got {text}")
            continue
        if jsnum.to_string(float(got.emission_js)) != row[_replay_key(kind)]["emissionsText"]:
            failures[f"{kind} text"] += 1
        if not stored_matches(row, got):
            column_misfits.append(row["entry"])

    assert dict(checked) == EXPECTED
    assert skipped == EXPECTED_UNREPLAYABLE
    assert not failures, f"{dict(failures)}\n" + "\n".join(first)
    assert not column_misfits, column_misfits[:20]
