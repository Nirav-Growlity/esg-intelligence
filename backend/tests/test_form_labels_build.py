"""`manage.py build_form_labels` on a made-up B3 export and catalog, and the guard that every
committed translation belongs to a form text (no client data, ADR 0024)."""

import json
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command

from factors.seed import export_dir
from ghg import labels
from ghg.labels.build import corpus, text_hash


@cache
def form_corpus() -> frozenset[str]:
    return frozenset(corpus(export_dir()))


def write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def inputs(tmp_path: Path) -> dict[str, Path]:
    golden = tmp_path / "golden"
    export = golden / "translations"
    write(
        export / "ui_translations_v2/de.json",
        [
            {"id": 1, "source_text": "Quantity", "translated_text": "Menge"},
            {"id": 2, "source_text": "Remarks", "translated_text": "Bemerkungen zur Prüfung"},
            {"id": 3, "source_text": "Acme Steel Ltd", "translated_text": "Acme Stahl"},
            {"id": 4, "source_text": "Unit", "translated_text": "Einheit (unbekannt)"},
        ],
    )
    write(
        export / "ui_translations/de.json",
        [
            {
                "id": "a",
                "source_hash": text_hash("Unit"),
                "source_text": "Unit",
                "translated_text": "Einheit",
            }
        ],
    )
    write(
        export / "manifest.json",
        {"sourceNotInCode": {"ui_translations_v2": [4]}, "check": {"droppedRows": []}},
    )
    write(export / "questions/en.json", {"Q1": {"name": "Stationary", "title": "T", "label": "x"}})
    write(export / "questions/de.json", {"Q1": {"name": "Stationär", "title": None}})
    old = tmp_path / "old-messages"
    write(old / "de/ghg.json", {"excelHeaders": {"Consumption": "Verbrauch"}})
    write(
        old / "de/sites.json",
        {"form": {"engine": {"enterPlaceholder": "{label} eingeben"}}},
    )
    return {
        "golden": golden,
        "old": old,
        "out": tmp_path / "out",
        "gaps": tmp_path / "gaps",
        "fill": tmp_path / "fill",
    }


def build(inputs: dict[str, Path], *extra: str) -> dict[str, str]:
    call_command(
        "build_form_labels",
        "--golden",
        str(inputs["golden"]),
        "--old-messages",
        str(inputs["old"]),
        "--out",
        str(inputs["out"]),
        "--gaps",
        str(inputs["gaps"]),
        *extra,
    )
    data: dict[str, str] = json.loads((inputs["out"] / "de.json").read_text(encoding="utf-8"))
    return data


def test_only_form_texts_are_written_in_todays_order(inputs: dict[str, Path]) -> None:
    out = build(inputs)

    assert out["Quantity"] == "Menge"
    assert out["Consumption"] == "Verbrauch"
    assert out["Enter Consumption"] == "Verbrauch eingeben"
    assert "Acme Steel Ltd" not in out
    assert set(out) <= form_corpus()


def test_rows_of_unknown_source_are_never_used(inputs: dict[str, Path]) -> None:
    assert build(inputs)["Unit"] == "Einheit"


def test_gaps_are_listed_and_fills_are_merged_and_kept(inputs: dict[str, Path]) -> None:
    build(inputs)
    gaps = json.loads((inputs["gaps"] / "de.json").read_text(encoding="utf-8"))
    assert "Quantity" not in gaps
    assert set(gaps.values()) == {""}
    missing = sorted(gaps)[0]
    write(inputs["fill"] / "de.json", {missing: "Gefüllt", "Acme Steel Ltd": "Acme Stahl"})

    filled = build(inputs, "--fill", str(inputs["fill"]))
    rebuilt = build(inputs)

    assert filled[missing] == rebuilt[missing] == "Gefüllt"
    assert "Acme Steel Ltd" not in filled
    assert missing not in json.loads((inputs["gaps"] / "de.json").read_text(encoding="utf-8"))


def test_files_are_sorted_utf8_with_lf(inputs: dict[str, Path]) -> None:
    build(inputs)
    raw = (inputs["out"] / "de.json").read_bytes()

    assert b"\r\n" not in raw
    assert list(json.loads(raw)) == sorted(json.loads(raw))
    assert json.loads(raw)["Remarks"] == "Bemerkungen zur Prüfung"
    assert "Prüfung".encode() in raw
    assert b"\\u" not in raw


def test_question_names_and_titles_are_written_per_locale(inputs: dict[str, Path]) -> None:
    build(inputs)

    data = json.loads((inputs["out"] / "questions.json").read_text(encoding="utf-8"))

    assert data["en"] == {"Q1": {"name": "Stationary", "title": "T"}}
    assert data["de"] == {"Q1": {"name": "Stationär", "title": None}}
    assert data["nl"] == {}


# The committed files


@pytest.mark.parametrize("locale", labels.LOCALES)
def test_every_committed_text_is_a_form_text(locale: str) -> None:
    data = labels.load(locale)

    assert data, f"{locale}.json is missing or empty"
    assert set(data) <= form_corpus()
    assert all(isinstance(v, str) and v for v in data.values())


def test_question_texts_fall_back_to_english() -> None:
    assert labels.question_text("Q1", "title", "de") != labels.question_text("Q1", "title")
    assert labels.question_text("q1", "name") == "Stationary Combustion"
    assert labels.question_text("C15", "title", "xx") == "Investments"
    assert labels.question_text("Q99", "title", "de") is None
