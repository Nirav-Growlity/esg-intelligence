"""A form as an agent reads it: the fields the answers so far make visible, their options cut to
a searchable page, and what is still wrong. No factors, and nothing a person's form hides.

The whole config with its factors is up to 496 KB (C1), more than a model's context budget
(ADR 0037). The rules are the form engine's own (`ghg.validation`). Two things the entry form
does in the browser are left to the agent and said here: a flight's distance and calculated
totals.
"""

from collections.abc import Mapping
from typing import Any, Final

from ghg.validation import (
    get_available_sources,
    get_field_options,
    is_empty,
    is_field_required,
    is_field_visible,
    resolve_depends_on,
    validate,
)

MAX_OPTIONS: Final = 40
# Agents can't attach files (ADR 0025) nor point at one: the entry list makes a link of an
# address. Hidden fields and widgets hold nothing to answer.
_LEFT_OUT: Final = frozenset({"file", "url", "hidden", "widget"})
_TRAVEL: Final = "travel"


def _options(
    config: Mapping[str, Any], field: Mapping[str, Any], values: Mapping[str, Any], year: int
) -> list[dict[str, Any]]:
    """What the entry form lists (form-engine.ts, fieldOptions): sources come from the factors."""
    options = field.get("options") or {}
    if "static" not in options and options.get("resolver") == "getAvailableSources":
        return get_available_sources(
            config, values, year=year, depends_on=options.get("dependsOn") or []
        )
    return get_field_options(config, field, values, year=year)


def _search(options: list[dict[str, Any]], text: str) -> list[dict[str, Any]]:
    """The options holding the most of the searched words, in form order within a tie."""
    words = text.lower().split()

    def hits(option: Mapping[str, Any]) -> int:
        haystack = f"{option.get('label', '')} {option.get('group', '')} {option['value']}".lower()
        return sum(word in haystack for word in words)

    found = [(hits(option), option) for option in options]
    best = max((count for count, _ in found), default=0)
    return [option for count, option in found if count == best] if best else []


def _field(
    config: Mapping[str, Any],
    field: Mapping[str, Any],
    values: Mapping[str, Any],
    year: int,
    search: str | None,
    shown: set[str],
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": field["id"],
        "label": field.get("label") or field["id"],
        "type": field.get("type"),
        "required": is_field_required(config, field, values, year=year),
    }
    calculate = field.get("calculate")
    if calculate:
        out["calculate"] = {
            key: calculate[key] for key in ("operator", "fields", "formula") if key in calculate
        }
    if field.get("type") != "select":
        return out
    depends_on = resolve_depends_on((field.get("options") or {}).get("dependsOn") or [], values)
    # A dependency can be hidden for this answer (no class for a motorbike): nothing to wait for.
    waiting = [dep for dep in depends_on if dep in shown and is_empty(values.get(dep))]
    if waiting:
        out["waitingFor"] = waiting
    options = _options(config, field, values, year)
    if search and search.strip():
        options = _search(options, search)
    out["options"] = [
        {key: option[key] for key in ("value", "label", "group") if option.get(key)}
        for option in options[:MAX_OPTIONS]
    ]
    out["optionCount"] = len(options)
    return out


def answered(
    config: Mapping[str, Any], values: Mapping[str, Any], *, year: int, listed_only: bool = False
) -> list[dict[str, Any]]:
    """The visible answers as the form words them: each field's label and, for a select, its
    option's. A select's value that is none of its options is given as it is, or left out with
    `listed_only`: it may be any text."""
    out = []
    for field in config.get("fields") or []:
        value = values.get(field["id"])
        if (
            field.get("type") in _LEFT_OUT
            or is_empty(value)
            or not is_field_visible(config, field, values, year=year)
        ):
            continue
        text = str(value)
        if field.get("type") == "select":
            options = _options(config, field, values, year)
            label = next((o["label"] for o in options if o["value"] == value), None)
            if label is None and listed_only:
                continue
            text = label or text
        out.append({"id": field["id"], "label": field.get("label") or field["id"], "value": text})
    return out


def brief(
    config: Mapping[str, Any],
    values: Mapping[str, Any],
    *,
    year: int,
    search: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """`values` are the answers so far; send them again with each new one, as answering a field
    can show others. `search` narrows a long list: {field id: words}."""
    fields = [f for f in config.get("fields") or [] if f.get("type") not in _LEFT_OUT]
    visible = [f for f in fields if is_field_visible(config, f, values, year=year)]
    shown = {f["id"] for f in visible}
    errors = validate(config, values, year=year)
    out = [
        _field(config, field, values, year, (search or {}).get(field["id"]), shown)
        for field in visible
    ]
    travel = next((f for f in fields if f["id"] == _TRAVEL), None)
    if travel and "origin_airport" in shown and _TRAVEL not in shown:
        # The entry form hides the distance and fills it from the airports
        # (use-airport-travel.ts). The server has no airport distances, and a flight without one
        # passes every check and saves as no emission.
        label = travel.get("label") or _TRAVEL
        out.append({"id": _TRAVEL, "label": label, "type": travel["type"], "required": True})
        if is_empty(values.get(_TRAVEL)):
            errors[_TRAVEL] = f"{label} is required"
    return {"fields": out, "errors": errors}
