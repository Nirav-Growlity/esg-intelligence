"""A GHG Protocol row stores `info.emissions` (the JavaScript text) and the `emission` column; the
column is that text rounded half up to 10 decimals (ADR 0019). Checked on every golden protocol
row with both values; B2's protocol run (`column_vs_info_consistent`, its own rounding of the same
pair) must flag the same rows. The arithmetic is replayed in tests/test_golden_protocol.py.

The 13 rows that don't fit were written by other paths (their `info.emissions` is not the value
the column was rounded from); they are listed by their entry pseudonym only."""

import json
import os
from decimal import Decimal
from pathlib import Path

import pytest

from ghg.calc import column_value

GOLDEN_DIR = os.environ.get("GOLDEN_DIR")
EXPECTED_ROWS = 41_468

KNOWN_EXCEPTIONS = {
    # C4
    "h_408e7bdb1b29eb2791695768f2245a9a9af007fdfdaf97b71b5b75f8b5e757d0",
    "h_2eab9482d60d6d6386b02b688ab76a260485636010c64f3b0b337f1fb5880665",
    "h_ba698043091c4302b9cd045e5a6b8364db233e6b8de050360a1b3d1d7d612e5c",
    "h_5e75eafd104f41daab54934e3c670714c62714979303f2817e29dbe2b1fb3282",
    "h_410f895a47c94b9f2aba55af8523e4c790bb47588155e451191bff1cf77d63cd",
    "h_650855d8284c34f05b53283265aa490cadf8e41f6c863a5e3a9f92f8b8249cb4",
    # C11
    "h_dd51f438cb781098cd2365dcfe9e78c4dccc52bd23accb405f4676ab7fa91be0",
    "h_a645de719c00219058f43698089b4d8a6ab4a21218da5b86f60d0c9fee690586",
    "h_0718bd7578a6c2d83426f3c89cee868a34ab874c5f56e1e73fbecfcb4bb47f7a",
    "h_9806f7fc68cd3a4d503c688c6b0650e9eb97ef2e82274d20c7be136d097b062c",
    "h_d51ca864db2d6ff987e71a1780beee736acd76c523977b71a48522f189247e5c",
    "h_57e28ddc85cbaec0353c4b676146d23c2e716a42ddd556e1d45507071ed9e85e",
    "h_f9884e81192cbb82b632d00b7e66c2c3c732c7c42647912fab8bff7569af2a41",
}

pytestmark = pytest.mark.skipif(not GOLDEN_DIR, reason="GOLDEN_DIR (the golden export) not set")


def _latest_protocol_run() -> Path:
    runs = sorted(
        p for p in Path(GOLDEN_DIR or "").glob("protocol-run-*") if (p / "complete.json").is_file()
    )
    assert runs, "no complete protocol-run-* folder in GOLDEN_DIR"
    return runs[-1]


def _latest_run() -> Path:
    runs = sorted(Path(GOLDEN_DIR or "").glob("run-*"))
    assert runs, "no run-* folder in GOLDEN_DIR"
    return runs[-1]


def test_column_is_the_stored_text_rounded_to_10_places() -> None:
    rows = 0
    misfits: set[str] = set()
    with (_latest_run() / "entries.jsonl").open(encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line, parse_float=Decimal)
            if row.get("table") != "ghg_protocol_entries":
                continue
            stored = row.get("stored_emission")
            emissions = (row.get("inputs") or {}).get("emissions")
            if stored is None or emissions is None:
                continue
            rows += 1
            if column_value(Decimal(emissions)) != Decimal(stored):
                misfits.add(row["entry"])

    assert rows == EXPECTED_ROWS
    assert misfits == KNOWN_EXCEPTIONS


def test_b2_flags_the_same_rows() -> None:
    flagged: set[str] = set()
    with (_latest_protocol_run() / "entries-protocol.jsonl").open(encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line)
            if row["table"] == "ghg_protocol_entries" and row["column_vs_info_consistent"] is False:
                flagged.add(row["entry"])

    assert flagged == KNOWN_EXCEPTIONS
