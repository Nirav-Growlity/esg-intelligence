"""The compact form an agent fills step by step, over the real 2026 forms of the B1 export. No
database: the brief is a pure read of a form config."""

import functools
import json
import tarfile
from decimal import Decimal
from typing import Any

import pytest

from factors.seed import ARCHIVE
from ghg.brief import answered, brief

YEAR = 2026
DEFRA = [f"Q{n}" for n in range(1, 20)]
GHGP = [f"C{n}" for n in range(1, 16)]


@functools.cache
def _configs() -> dict[str, Any]:
    """The year's forms by code, read from the archive: unpacking and checking the whole export
    takes over half a minute, and these tests need 34 of its files."""
    found = {}
    with tarfile.open(ARCHIVE, "r:xz") as tar:
        for member in tar:
            if member.name.endswith(f"/{YEAR}.json") and (file := tar.extractfile(member)):
                found[member.name.split("/")[-2]] = json.loads(file.read(), parse_float=Decimal)
    return found


def config(code: str) -> Any:
    return _configs()[code]


def fields(code: str, values: dict[str, Any], **more: Any) -> dict[str, dict[str, Any]]:
    return {f["id"]: f for f in brief(config(code), values, year=YEAR, **more)["fields"]}


def test_only_the_fields_the_answers_so_far_show() -> None:
    before = fields("C1", {})
    after = fields("C1", {"methodology": "spend_based_method"})

    assert list(before) == ["methodology"]
    assert "sb_country" in after
    assert "hb_supplier_name" not in after


def test_a_field_waits_for_the_answers_its_options_depend_on() -> None:
    before = fields("Q8", {})
    after = fields("Q8", {"type": "other_glass"})

    assert before["loop"]["waitingFor"] == ["type"]
    assert before["loop"]["options"] == []
    assert "waitingFor" not in after["loop"]
    assert [o["value"] for o in after["loop"]["options"]] == [
        "primary_material_production",
        "closed_loop_source",
    ]


def test_a_long_list_is_cut_and_says_how_long_it_is() -> None:
    material = fields("Q8", {})["type"]

    assert len(material["options"]) == 40
    assert material["optionCount"] == 415


def test_search_finds_options_past_the_cut() -> None:
    found = fields("Q8", {}, search={"type": "glass other"})["type"]

    # Its label is only "Glass"; the group tells it from the other glass materials.
    assert {"value": "other_glass", "label": "Glass", "group": "Other"} in found["options"]
    assert found["optionCount"] < 415


def test_a_search_that_matches_nothing_returns_no_options() -> None:
    found = fields("Q8", {}, search={"type": "zzzz"})["type"]

    assert found["options"] == []
    assert found["optionCount"] == 0


def test_answers_read_as_the_form_words_them() -> None:
    copper = fields("Q8", {}, search={"type": "copper"})["type"]["options"][0]

    found = answered(
        config("Q8"), {"type": copper["value"], "consumption": 5, "unknown": "x"}, year=YEAR
    )

    assert [(f["id"], f["value"]) for f in found] == [
        ("type", copper["label"]),
        ("consumption", "5"),
    ]
    assert found[0]["label"] != "type"


def test_the_file_field_is_left_out() -> None:
    assert "supporting_document" not in fields("Q8", {})


def test_what_is_still_wrong_comes_with_the_fields() -> None:
    errors = brief(config("Q8"), {"type": "nope"}, year=YEAR)["errors"]

    assert "type" in errors
    assert "consumption" in errors


def test_a_blank_search_lists_as_usual() -> None:
    assert fields("Q8", {}, search={"type": " "})["type"]["optionCount"] == 415


AIR = {"methodology": "distance_based_method", "travel_category": "air"}


@pytest.mark.parametrize(("code", "values"), [("Q10", {}), ("C6", AIR)])
def test_a_flight_asks_for_its_distance(code: str, values: dict[str, Any]) -> None:
    """The entry form hides `travel` and fills it from the airports in the browser. Without it
    the flight would pass every check and save as no emission."""
    flight = {**values, "origin_airport": "DEL", "destination_airport": "LHR"}
    without = brief(config(code), flight, year=YEAR)
    with_it = brief(config(code), {**flight, "travel": 6732}, year=YEAR)

    assert {f["id"]: f for f in without["fields"]}["travel"]["required"] is True
    assert "travel" in without["errors"]
    assert "travel" not in with_it["errors"]


def test_a_hotel_stay_has_no_flight_distance() -> None:
    hotel = {"methodology": "distance_based_method", "travel_category": "hotel"}

    assert "travel" not in fields("C6", hotel)


def test_a_calculated_field_says_how() -> None:
    found = [f for c in ("C13", "C14", "C15") for m in _methodologies(c) for f in _all(c, m)]
    total = next(f for f in found if f["id"] == "fsm_total_emissions")

    assert total["calculate"] == {
        "operator": "add",
        "fields": ["fsm_scope1_emissions", "fsm_scope2_emissions"],
    }


def _all(code: str, values: dict[str, Any]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = brief(config(code), values, year=YEAR)["fields"]
    return found


def _methodologies(code: str) -> list[dict[str, Any]]:
    return [
        {f["id"]: o["value"]}
        for f in _all(code, {})
        if f["id"] == "methodology"
        for o in f["options"]
    ] or [{}]


@pytest.mark.parametrize("code", DEFRA + GHGP)
def test_every_form_can_be_walked_in_small_steps(code: str) -> None:
    """Answers each select in turn, with its first and then its last option. The whole form with
    its factors is up to 496 KB, past the 100k-token budget alone."""
    for start in _methodologies(code):
        for pick in (0, -1):
            values = dict(start)
            for _ in range(20):
                step = _all(code, values)
                assert len(json.dumps(brief(config(code), values, year=YEAR))) < 8_000
                shown = {f["id"] for f in step}
                for field in step:
                    assert field["type"] != "widget"
                    # A field only waits for something the agent can answer.
                    assert set(field.get("waitingFor", [])) <= shown - set(values)
                unanswered = [f for f in step if f.get("options") and f["id"] not in values]
                if not unanswered:
                    break
                values[unanswered[0]["id"]] = unanswered[0]["options"][pick]["value"]
            else:
                pytest.fail("The walk did not end.")


def test_an_address_is_not_an_agents_to_fill() -> None:
    """The entry list makes a link of it."""
    url = "https://example.com/bill"
    linked = [
        code for code in DEFRA + GHGP if any(f["type"] == "url" for f in config(code)["fields"])
    ]
    assert linked

    for code in linked:
        shown = brief(config(code), {"supporting_document_url": url}, year=YEAR)["fields"]
        assert not [f for f in shown if f["type"] == "url"]
