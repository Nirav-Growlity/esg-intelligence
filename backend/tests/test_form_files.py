import json
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command

from factors.seed import export_dir
from ghg.forms import FORMS_DIR, ConditionalDependencies, Form, form_schema, load_form
from ghg.legacy_config import (
    DROPPED_KEYS,
    ChoiceListData,
    MissingFormData,
    join,
    load_config,
    plain,
    split,
)


def test_schema_matches_model() -> None:
    assert json.loads((FORMS_DIR / "schema/form.schema.json").read_bytes()) == form_schema()


# B1 resets these absent fields. Keep the exceptions specific to each version and trigger.
Q13_RESETS = {key: {"source"} for key in ("type", "fuel_type", "class", "air_type", "unit")}
KNOWN_RESETS = {
    "Q12/2015": {"type": {"passengerCount", "distance"}, "unit": {"passengerCount", "distance"}},
    "Q13/2015": Q13_RESETS,
    "Q13/2025": Q13_RESETS,
    "Q14/2015": {"type": {"unit"}},
    "Q16/2015": {"unit": {"source"}},
    "Q16/2025": {"unit": {"source"}},
    "Q17/2015": {"type": {"source"}, "unit": {"source"}},
    "C1/2020": {"methodology": {"source", "currency", "sb_currency"}},
    "C1/2026": {"methodology": {"source", "currency", "sb_currency"}},
    "C6/2020": {"travel_category": {"land_passengers", "land_travel"}},
    "C6/2021": {"travel_category": {"land_passengers", "land_travel"}},
    "C7/2020": {"db_unit": {"source"}},
    "C7/2021": {"db_unit": {"source"}},
}


def test_form_models_and_field_references() -> None:
    dangling: dict[str, dict[str, set[str]]] = {}
    for path in FORMS_DIR.glob("*/*/*.json"):
        form = Form.model_validate_json(path.read_bytes())
        ids = {field.id for field in form.fields}
        for field in form.fields:
            deps = field.options.depends_on if field.options else None
            if isinstance(deps, ConditionalDependencies):
                condition = deps.conditional
                assert condition.field in ids, path
                for targets in condition.cases.values():
                    assert set(targets) <= ids, path
            else:
                assert set(deps or []) <= ids, path
            if missing := set(field.reset_on_change or []) - ids:
                version = f"{path.parent.name}/{path.stem}"
                dangling.setdefault(version, {}).setdefault(field.id, set()).update(missing)
    assert dangling == KNOWN_RESETS


def test_before_first_version() -> None:
    assert load_form("defra", "Q1", 2014) is None
    assert load_form("ghgp", "C1", 2019) is None


def _check_refs(value: Any, choices: set[str], resolvers: set[str]) -> None:
    if isinstance(value, dict):
        if "choiceList" in value:
            assert value["choiceList"] in choices
        if "resolverData" in value:
            assert value["resolverData"] in resolvers
        for child in value.values():
            _check_refs(child, choices, resolvers)
    elif isinstance(value, list):
        for child in value:
            _check_refs(child, choices, resolvers)


@pytest.mark.parametrize(
    ("method", "folder", "code", "year"),
    [("defra", "defra", f"Q{n}", year) for n in range(1, 20) for year in range(2015, 2028)]
    + [("ghgp", "ghg-protocol", f"C{n}", year) for n in range(1, 16) for year in range(2020, 2027)],
)
def test_b1_round_trip_and_catalogue_refs(method: str, folder: str, code: str, year: int) -> None:
    config = load_config(export_dir() / folder / code / f"{year}.json")
    parts = split(config, year)
    form = load_form(method, code, year)
    assert form is not None
    _check_refs(form, {choice.name for choice in parts.choice_lists}, set(parts.resolver_data))
    expected = plain({key: value for key, value in config.items() if key not in DROPPED_KEYS})
    assert json.dumps(join(form, parts.choice_lists, parts.resolver_data)) == json.dumps(expected)


@pytest.mark.parametrize(
    ("structure", "reference"),
    [
        ({"fields": [{"id": "t", "options": {"static": {"choiceList": "field:t"}}}]}, "field:t"),
        ({"resolver": {"r": {"choiceList": "resolver:r"}}}, "resolver:r"),
        ({"resolver": {"r": {"resolverData": "r"}}}, "r"),
    ],
)
def test_join_names_a_reference_with_no_published_data(
    structure: dict[str, Any], reference: str
) -> None:
    with pytest.raises(MissingFormData, match=reference) as raised:
        join(structure, [], {})
    assert raised.value.reference == reference


def test_join_keeps_an_empty_published_list() -> None:
    structure = {"fields": [{"id": "t", "options": {"static": {"choiceList": "field:t"}}}]}

    joined = join(structure, [ChoiceListData("field:t", (), [])], {})

    assert joined["fields"][0]["options"]["static"] == []


def test_rebuild_is_byte_identical(tmp_path: Path) -> None:
    call_command("build_form_files", str(export_dir()), out=tmp_path)
    expected = {p.relative_to(FORMS_DIR) for p in FORMS_DIR.rglob("*.json")}
    assert {p.relative_to(tmp_path) for p in tmp_path.rglob("*.json")} == expected
    for path in expected:
        assert (tmp_path / path).read_bytes() == (FORMS_DIR / path).read_bytes(), path


def test_rebuild_leaves_exactly_the_files_it_wrote(tmp_path: Path) -> None:
    call_command("build_form_files", str(export_dir()), out=tmp_path)
    written = {p.relative_to(tmp_path) for p in tmp_path.rglob("*.json")}
    stale = [tmp_path / "defra/Q1/2099.json", tmp_path / "ghgp/C3/2099.json"]
    # Not form versions, or not folders the command manages: left alone.
    kept = [
        tmp_path / "defra/Q1/notes.txt",
        tmp_path / "defra/Q1/readme.json",
        tmp_path / "defra/Q99/2020.json",
        tmp_path / "schema/other.json",
    ]
    (tmp_path / "defra/Q99").mkdir()
    for path in [*stale, *kept]:
        path.write_text("x", encoding="utf-8")

    call_command("build_form_files", str(export_dir()), out=tmp_path)

    assert not any(path.exists() for path in stale)
    assert all(path.exists() for path in kept)
    assert {p.relative_to(tmp_path) for p in tmp_path.rglob("*.json")} == written | {
        path.relative_to(tmp_path) for path in kept if path.suffix == ".json"
    }


def test_join_leaves_the_published_lists_untouched() -> None:
    # Published sets are cached and shared between requests (factors.lookup), so join must copy.
    child = ChoiceListData("resolver:tree", ("a",), [{"value": "b"}])
    field = ChoiceListData("field:type", (), [{"value": "x"}])
    structure = {
        "fields": [{"id": "type", "options": {"static": {"choiceList": "field:type"}}}],
        "resolver": {"tree": {"choiceList": "resolver:tree"}},
    }
    first = join(structure, [child, field], {})
    first["fields"][0]["options"]["static"].append({"value": "y"})
    first["resolver"]["tree"]["a"].append({"value": "z"})
    assert child.options == [{"value": "b"}]
    assert field.options == [{"value": "x"}]
