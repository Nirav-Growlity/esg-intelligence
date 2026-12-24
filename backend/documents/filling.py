"""Filling one line's form with the model, a step at a time. No database: the form is loaded
before, so lines can be filled side by side."""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Final

from documents.model import DocumentModel
from documents.models import LineProblem
from documents.prompts import FILL, FILL_SCHEMA
from documents.units import differ, named_in, other_size
from ghg.brief import brief
from ghg.validation import is_empty

# The deepest 2026 form takes six answers in turn; a search costs a step of its own.
MAX_STEPS: Final = 10
# No bill prints a longer one, and writing 1e1000000 out in full would hold the worker for minutes.
MAX_DIGITS: Final = 15
# Text on the form, but the calculation multiplies it (C14, ghg.calc.protocol).
NUMBERS_AS_TEXT: Final = frozenset({"ad_floor_area"})
NOT_ON_DOCUMENT: Final = "Use a number from the line, unchanged."
OTHER_UNIT: Final = "The amount is in another unit."


@dataclass
class Filled:
    payload: dict[str, Any] = field(default_factory=dict)
    problem: str = ""
    errors: dict[str, str] = field(default_factory=dict)
    input_tokens: int = 0
    output_tokens: int = 0


def number(text: Any) -> Decimal | None:
    try:
        found = Decimal(str(text).strip())
    except InvalidOperation:
        return None
    return found if found.is_finite() and abs(found.adjusted()) <= MAX_DIGITS else None


def _printed(line: Mapping[str, Any]) -> set[Decimal]:
    """The numbers of the first reading. They are the model's own, so this keeps a filled form
    true to what the person sees beside the bill, not to the bill itself."""
    texts = [line["quantity"], line["amount"], *(fact["value"] for fact in line["facts"])]
    return {found for text in texts if (found := number(text)) is not None}


def _unit_field(name: str, shown: Mapping[str, Mapping[str, Any]]) -> str | None:
    """`consumption` is counted in `unit`, `ad_quantity` in `ad_unit`."""
    units = [n for n, f in shown.items() if f["type"] == "select" and f"_{n}".endswith("_unit")]
    own = [n for n in units if n.startswith(f"{name.partition('_')[0]}_")]
    return next(iter(own), "unit" if "unit" in units else None)


def _in_other_units(
    line: Mapping[str, Any], shown: Mapping[str, Mapping[str, Any]], values: Mapping[str, Any]
) -> set[str]:
    """The answers that give an amount another unit than the line does: the unit chosen for it,
    or the amount itself when the field's label names the unit."""
    written = [(line["quantity"], line["unit"])]
    written += [(fact["value"], fact["unit"]) for fact in line["facts"]]
    wrong = set()
    for name, field_ in shown.items():
        amount = number(values.get(name)) if field_["type"] == "number" else None
        units = [unit for text, unit in written if amount is not None and number(text) == amount]
        if not units:
            continue
        if fixed := named_in(field_["label"]):
            if all(differ(unit, fixed) for unit in units):
                wrong.add(name)
            continue
        by = _unit_field(name, shown)
        chosen = values.get(by) if by else None
        if by is None or not chosen:
            continue
        options = shown[by].get("options") or []
        label = next((o.get("label", chosen) for o in options if o["value"] == chosen), chosen)
        # A form may hold more numbers than the one its unit is for (a weight beside a distance).
        against = differ if name == "consumption" else other_size
        if all(against(unit, label) for unit in units):
            wrong.add(by)
    return wrong


def _as_sent(value: Decimal) -> int | float:
    """As the entry form sends it: a JSON number."""
    return int(value) if value == value.to_integral_value() else float(value)


def _take(
    answers: list[dict[str, str]],
    shown: Mapping[str, Mapping[str, Any]],
    line: Mapping[str, Any],
    values: dict[str, Any],
) -> dict[str, str]:
    """Puts the model's answers into `values`; returns the ones refused, with the reason."""
    refused: dict[str, str] = {}
    printed = _printed(line)
    for answer in answers:
        name, text = answer["id"], answer["value"].strip()
        found = shown.get(name)
        if found is None:
            continue
        if not text:
            values.pop(name, None)
        elif found["type"] == "number" or name in NUMBERS_AS_TEXT:
            value = number(text)
            # A bill is never converted or prorated: only what was read goes in, also for a
            # calculated field, whose sum nothing on the server checks (ADR 0037).
            if value is None or value not in printed:
                values.pop(name, None)
                refused[name] = NOT_ON_DOCUMENT
            else:
                values[name] = text if name in NUMBERS_AS_TEXT else _as_sent(value)
        else:
            values[name] = text
    for name in _in_other_units(line, shown, values):
        values.pop(name)
        refused[name] = OTHER_UNIT
    return refused


def fill(
    model: DocumentModel, config: Mapping[str, Any], line: Mapping[str, Any], *, year: int
) -> Filled:
    out = Filled()
    values = out.payload
    search: dict[str, str] = {}
    refused: dict[str, str] = {}
    corrected = False
    for _ in range(MAX_STEPS):
        form = brief(config, values, year=year, search=search)
        shown = {f["id"]: f for f in form["fields"]}
        if "origin_airport" in shown:
            out.problem = LineProblem.FLIGHT
            return out
        request = {
            "line": line,
            "answers": values,
            "fields": form["fields"],
            "stillWrong": form["errors"] | refused,
        }
        answer = model.ask(
            system=FILL,
            content=[{"type": "text", "text": json.dumps(request, ensure_ascii=False)}],
            schema=FILL_SCHEMA,
            effort="low",
        )
        out.input_tokens += answer.input_tokens
        out.output_tokens += answer.output_tokens
        refused = _take(answer.data["values"], shown, line, values)
        search = {s["id"]: s["words"] for s in answer.data["search"]}
        if not answer.data["finished"]:
            continue
        if not refused and not brief(config, values, year=year)["errors"]:
            break
        if corrected:
            break
        corrected = True
    form = brief(config, values, year=year)
    shown = {f["id"]: f for f in form["fields"]}
    out.errors = form["errors"] | refused
    if "origin_airport" in shown:
        out.problem = LineProblem.FLIGHT
    elif out.errors:
        out.problem = LineProblem.VALUES
    # Answers to fields a later answer hid, and refused ones, are not part of the entry.
    out.payload = {
        k: v
        for k, v in values.items()
        if k in shown and k not in form["errors"] and not is_empty(v)
    }
    return out
