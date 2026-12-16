"""Every line of B2's synthetic GHG Protocol corpus (the golden `fuzz/protocol-corpus.jsonl`,
outside the repo) comes out of `calculate_protocol` as it came out of today's
`calculateEmissionForGhg`: the same result object, the same emissions text, the same error.

The corpus has no client data: payloads are built from the B1 configs, a list of awkward values
and a seeded PRNG. Each line ran with `factor-export/ghg-protocol/<code>/<year>.json` as its
config, so this replays it with the same file.

Two deliberate differences are mapped, not counted: a result JavaScript would store as NaN or
±Infinity is refused with the not-finite error (ADR 0016), and `JSON.stringify` writes such a
number inside the result as null (the corpus spells it as a string, the saved row holds null)."""

import json
import os
from collections import Counter
from collections.abc import Iterator, Mapping
from decimal import Decimal
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from ghg.calc import NOT_FINITE, CalculationError, jsnum
from ghg.calc.protocol import calculate_protocol
from ghg.legacy_config import load_config

GOLDEN_DIR = os.environ.get("GOLDEN_DIR")
EXPECTED_LINES = 109_200
NOT_FINITE_TEXT = {"NaN", "Infinity", "-Infinity"}
# What today's calculator did with the lines (fuzz/summary.json): a number, a non-finite result,
# or one of its three errors.
EXPECTED_OUTCOMES = {
    "number": 82_178,
    "not finite": 2_439,
    "Emission factor not found for key": 21_057,
    "Unit must be selected for emission calculation": 3_033,
    "Required fields for emission factor key are missing": 493,
}

pytestmark = pytest.mark.skipif(not GOLDEN_DIR, reason="GOLDEN_DIR (the golden export) not set")


def _protocol_run() -> Path:
    runs = sorted(
        p
        for p in Path(GOLDEN_DIR or "").glob("protocol-run-*")
        if (p / "fuzz" / "protocol-corpus.jsonl").is_file()
    )
    assert runs, "no protocol-run-* folder with a corpus in GOLDEN_DIR"
    return runs[-1]


@cache
def _config(code: str, year: str) -> Any:
    path = Path(GOLDEN_DIR or "") / "factor-export" / "ghg-protocol" / code / f"{year}.json"
    return load_config(path)


def _lines() -> Iterator[dict[str, Any]]:
    with (_protocol_run() / "fuzz" / "protocol-corpus.jsonl").open(encoding="utf-8") as lines:
        for line in lines:
            yield json.loads(line, parse_float=Decimal)


def _same_value(expected: Any, got: Any) -> bool:
    if isinstance(expected, str) and expected in NOT_FINITE_TEXT:
        return got is None
    if isinstance(expected, bool) or isinstance(got, bool):
        return type(expected) is type(got) and expected == got
    if isinstance(expected, (int, Decimal)) and isinstance(got, (int, Decimal)):
        return Decimal(expected) == Decimal(got)
    return bool(type(expected) is type(got) and expected == got)


def _result_differences(expected: Mapping[str, Any], got: Mapping[str, Any]) -> list[str]:
    """Keys whose values differ; an undefined value is a null in the corpus and absent here."""
    out = []
    for key in sorted(set(expected) | set(got)):
        if key not in got and expected.get(key) is None:
            continue
        if key not in expected or not _same_value(expected[key], got.get(key)):
            out.append(f"{key}: {expected.get(key, '(absent)')!r} != {got.get(key, '(absent)')!r}")
    return out


def _outcome(line: Mapping[str, Any]) -> str:
    if line["error"] is not None:
        return str(line["error"]).split(":")[0]
    return "not finite" if line["emissionsText"] in NOT_FINITE_TEXT else "number"


def _difference(line: Mapping[str, Any]) -> str | None:
    code, year, payload = line["code"], line["year"], line["payload"]
    try:
        got = calculate_protocol(code, int(year), dict(payload), _config(code, year))
    except CalculationError as err:
        message = str(err)
        expected_error = line["error"]
        if expected_error is None and line["emissionsText"] in NOT_FINITE_TEXT:
            expected_error = NOT_FINITE
        return None if message == expected_error else f"error {message!r}, today {line['error']!r}"
    except Exception as err:  # every crash is a difference to report
        return f"crash {type(err).__name__}: {err}"
    if line["error"] is not None:
        return f"no error, today {line['error']!r}"
    text = jsnum.to_string(float(got.emission_js))
    if text != line["emissionsText"]:
        return f"emissions {text}, today {line['emissionsText']}"
    diffs = _result_differences(line["result"], got.result)
    return "; ".join(diffs) if diffs else None


def test_every_corpus_line_matches_today() -> None:
    lines = 0
    outcomes: Counter[str] = Counter()
    differences: Counter[str] = Counter()
    first: list[str] = []
    for index, line in enumerate(_lines()):
        lines += 1
        outcomes[_outcome(line)] += 1
        difference = _difference(line)
        if difference is None:
            continue
        key = f"{line['code']} {line['payload'].get('methodology')}"
        differences[key] += 1
        if len(first) < 30:
            first.append(f"line {index} {key} {line['year']}: {difference}")

    assert lines == EXPECTED_LINES
    assert outcomes == EXPECTED_OUTCOMES
    assert not differences, f"{dict(differences)}\n" + "\n".join(first)
