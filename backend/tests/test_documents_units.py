"""An amount goes into a form in the unit the bill prints it in (ADR 0040)."""

from typing import Any

import pytest

from documents.filling import _in_other_units


def line(quantity: str, unit: str, *facts: tuple[str, str]) -> dict[str, Any]:
    return {
        "quantity": quantity,
        "unit": unit,
        "facts": [{"name": "", "value": value, "unit": of} for value, of in facts],
    }


def field(label: str, *options: str) -> dict[str, Any]:
    if not options:
        return {"label": label, "type": "number"}
    return {
        "label": label,
        "type": "select",
        "options": [{"value": o.lower(), "label": o} for o in options],
    }


C3 = {"ad_quantity": field("Quantity"), "ad_unit": field("Unit", "kWh", "MWh")}
C14 = {"energy": field("Energy used [kWh]")}
Q13 = {
    "unit": field("Unit", "km", "miles"),
    "consumption": field("Distance"),
    "no_of_tonne": field("Tonnes"),
}


@pytest.mark.parametrize(
    ("shown", "read", "values", "wrong"),
    [
        (C3, line("12", "MWh"), {"ad_quantity": 12, "ad_unit": "kwh"}, {"ad_unit"}),
        (C3, line("12", "MWh"), {"ad_quantity": 12, "ad_unit": "mwh"}, set()),
        (C3, line("12", "'000 units"), {"ad_quantity": 12, "ad_unit": "kwh"}, {"ad_unit"}),
        (C3, line("12", "units"), {"ad_quantity": 12, "ad_unit": "kwh"}, set()),
        (C14, line("12", "MWh"), {"energy": 12}, {"energy"}),
        # The label says tonnes, so the amount itself is the wrong answer.
        (Q13, line("2500", "kg"), {"no_of_tonne": 2500}, {"no_of_tonne"}),
        (
            Q13,
            line("2.5", "MT", ("300", "km")),
            {"no_of_tonne": 2.5, "consumption": 300, "unit": "km"},
            set(),
        ),
        (Q13, line("300", "km"), {"consumption": 300, "unit": "miles"}, {"unit"}),
        # The same number printed in both units is right in either.
        (Q13, line("5", "kg", ("5", "tonnes")), {"no_of_tonne": 5}, set()),
        (Q13, line("5", "boxes"), {"no_of_tonne": 5}, set()),
        (Q13, line("5", "km"), {}, set()),
    ],
)
def test_an_amount_in_another_unit_is_found(
    shown: dict[str, Any], read: dict[str, Any], values: dict[str, Any], wrong: set[str]
) -> None:
    assert _in_other_units(read, shown, values) == wrong
