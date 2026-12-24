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
from ghg.brief import brief
from ghg.validation import is_empty

# The deepest 2026 form takes six answers in turn; a search costs a step of its own.
MAX_STEPS: Final = 10
# No bill prints a longer one, and writing 1e1000000 out in full would hold the worker for minutes.
MAX_DIGITS: Final = 15
# Text on the form, but the calculation multiplies it (C14, ghg.calc.protocol).
NUMBERS_AS_TEXT: Final = frozenset({"ad_floor_area"})
NOT_ON_DOCUMENT: Final = "Use a number from the line, unchanged."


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


def _as_sent(value: Decimal) -> int | float:
    """As the entry form sends it: a JSON number."""
    return int(value) if value == value.to_integral_value() else float(value)


def _take(
    answers: list[dict[str, str]],
    shown: Mapping[str, Mapping[str, Any]],
    printed: set[Decimal],
    values: dict[str, Any],
) -> dict[str, str]:
    """Puts the model's answers into `values`; returns the ones refused, with the reason."""
    refused: dict[str, str] = {}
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
    return refused


def fill(
    model: DocumentModel, config: Mapping[str, Any], line: Mapping[str, Any], *, year: int
) -> Filled:
    out = Filled()
    values = out.payload
    printed = _printed(line)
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
        refused = _take(answer.data["values"], shown, printed, values)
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
