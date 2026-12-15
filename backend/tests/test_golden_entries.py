"""Every Q1 to Q19 entry that today's calculator reproduces (the golden export, outside the repo)
must come out with the exact text it was stored with (ADR 0016: 26,389 of 26,389).

The config is built as the golden `tools/recompute.mjs` replay builds it: the form structure in
force for the year, and the entry's saved factor under its unit and saved source for whatever
context key the question asks for."""

import json
import os
import re
from collections import Counter
from collections.abc import Iterator, Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from ghg.calc import CalculationError, calculate, jsnum
from ghg.forms import load_form

GOLDEN_DIR = os.environ.get("GOLDEN_DIR")
Q_CODE = re.compile(r"^Q([1-9]|1[0-9])$")
EXPECTED_MATCHES = 26_389

pytestmark = pytest.mark.skipif(not GOLDEN_DIR, reason="GOLDEN_DIR (the golden export) not set")


class AnyContext(Mapping[str, Any]):
    """`emissionFactors` with the one saved factor under every context key."""

    def __init__(self, years: dict[str, Any]) -> None:
        self._years = years

    def __getitem__(self, key: str) -> Any:
        return self._years

    def __iter__(self) -> Iterator[str]:
        return iter(())

    def __len__(self) -> int:
        return 0


def latest_run() -> Path:
    runs = sorted(
        p for p in Path(GOLDEN_DIR or "").glob("run-*") if (p / "complete.json").is_file()
    )
    assert runs, "no complete golden run"
    return runs[-1]


def rows() -> Iterator[dict[str, Any]]:
    with (latest_run() / "entries.jsonl").open(encoding="utf-8") as lines:
        for line in lines:
            yield json.loads(line, parse_float=Decimal)


def config_for(code: str, year: int, info: Mapping[str, Any]) -> dict[str, Any]:
    form = load_form("defra", code, year)
    assert form is not None
    unit = "hotel_stay" if code == "Q14" else info.get("unit")
    preferred = info.get("source") if code == "Q16" else info.get("emissionSource")
    source = jsnum.or_(preferred, info.get("source"), "saved")
    # The replay stores Number(info.emissionFactor); a Decimal of its text is the same double.
    factor = Decimal(jsnum.to_string(jsnum.number(jsnum.get(info, "emissionFactor"))))
    bucket = {str(unit): {"source": {str(source): {"factor": factor}}}}
    return {"fields": form["fields"], "emissionFactors": AnyContext({str(year): bucket})}


def emission_text(row: Mapping[str, Any]) -> str:
    code, year, info = row["question"], int(row["entry_year"]), row["inputs"]
    try:
        result = calculate(code, year, dict(info), config_for(code, year, info))
    except CalculationError as err:
        return f"error: {err}"
    return jsnum.to_string(float(result.emission))


def test_every_matching_golden_entry_is_reproduced_exactly() -> None:
    checked = 0
    failures: Counter[str] = Counter()
    first_failures: list[str] = []
    others: Counter[str] = Counter()
    mismatches: list[str] = []

    for index, row in enumerate(rows()):
        if row.get("table") != "entries" or not Q_CODE.match(str(row.get("question"))):
            continue
        code = row["question"]
        if row.get("match") is not True:
            others[f"{row.get('match')}:{row.get('reason')}"] += 1
            if row.get("match") is False:
                mismatches.append(
                    f"{code} row {index}: stored {row['stored_emission']},"
                    f" today {row['recomputed_emission']}, rebuild {emission_text(row)}"
                )
            continue
        checked += 1
        text = emission_text(row)
        if text != row["stored_emission"]:
            failures[code] += 1
            if len(first_failures) < 20:
                first_failures.append(
                    f"{code} row {index}: stored {row['stored_emission']}, got {text}"
                )

    # Reported, not asserted: today's known exceptions (golden README, "Mismatch summary").
    print(f"\nnot compared: {dict(others)}")
    print("\n".join(mismatches))
    assert checked == EXPECTED_MATCHES
    assert not failures, f"{dict(failures)}\n" + "\n".join(first_failures)
