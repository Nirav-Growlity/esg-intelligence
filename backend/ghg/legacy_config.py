"""Today's merged form config (getFormConfig / getGhgFormConfig output, the B1 export) split into
what the rebuild keeps apart: form structure (git), choice lists and factors (year sets).

`split` and `join` are inverses for everything except factors: `join(split(c))` equals `c`
without `emissionFactors`, `id` and `version`. The form-file generator, the importer and the
round-trip test all use these two functions, so the three can't disagree.

Parse the config with `load_config` so factor digits stay exactly as today's JSON printed them.
"""

import copy
import json
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

FIELD_LIST = "field:"
RESOLVER_LIST = "resolver:"
# Per-year identifiers that were never real changes (proposal 5.1).
DROPPED_KEYS = ("emissionFactors", "id", "version")


def load_config(path: Path) -> Any:
    """A B1 file with floats as `Decimal`, so a factor keeps the digits JavaScript printed."""
    return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)


@dataclass(frozen=True)
class ChoiceListData:
    name: str  # "field:<field id>" or "resolver:<resolver name>"
    path: tuple[str, ...]  # keys from the resolver's root down to this list; () for a field
    options: list[dict[str, Any]]


@dataclass(frozen=True)
class SourceData:
    key: str
    name: str
    factor: Decimal | None
    attrs: dict[str, Any] = field(default_factory=dict)  # e.g. applicableMonths (CEA bulk)


@dataclass(frozen=True)
class UnitData:
    context_key: str
    unit_key: str
    label: str
    sources: list[SourceData]


@dataclass(frozen=True)
class SplitConfig:
    structure: dict[str, Any]
    choice_lists: list[ChoiceListData]
    # Resolver entries that are not option trees, kept whole (today's C2 factor buckets).
    resolver_data: dict[str, Any]
    # The requested year's bucket only: the calculator never reads another year.
    units: list[UnitData]


def plain(value: Any) -> Any:
    """Structure and options as ordinary JSON values (Decimal back to the same float)."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    return value


def _is_option_tree(tree: Any) -> bool:
    if isinstance(tree, list):
        return all(isinstance(o, dict) and "value" in o for o in tree)
    if isinstance(tree, dict):
        return bool(tree) and all(_is_option_tree(v) for v in tree.values())
    return False


def _tree_lists(tree: Any, path: tuple[str, ...]) -> list[tuple[tuple[str, ...], list[Any]]]:
    if isinstance(tree, list):
        return [(path, tree)]
    out: list[tuple[tuple[str, ...], list[Any]]] = []
    for key, sub in tree.items():
        out.extend(_tree_lists(sub, (*path, key)))
    return out


def _factor(value: Any) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, bool):  # bool is an int; today's Number(true) is 1, keep it visible
        raise TypeError(f"boolean factor: {value!r}")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    raise TypeError(f"non-numeric factor: {value!r}")


def split(config: dict[str, Any], year: int) -> SplitConfig:
    structure = {k: v for k, v in config.items() if k not in DROPPED_KEYS}
    choice_lists: list[ChoiceListData] = []

    fields = []
    for f in structure.get("fields", []):
        options = f.get("options")
        if isinstance(options, dict) and isinstance(options.get("static"), list):
            name = FIELD_LIST + f["id"]
            choice_lists.append(ChoiceListData(name, (), plain(options["static"])))
            f = {**f, "options": {**options, "static": {"choiceList": name}}}
        fields.append(f)
    if "fields" in structure:
        structure["fields"] = fields

    resolver_data: dict[str, Any] = {}
    if isinstance(structure.get("resolver"), dict):
        resolver = {}
        for rname, tree in structure["resolver"].items():
            if _is_option_tree(tree):
                list_name = RESOLVER_LIST + rname
                for path, options in _tree_lists(tree, ()):
                    choice_lists.append(ChoiceListData(list_name, path, plain(options)))
                resolver[rname] = {"choiceList": list_name}
            else:
                resolver_data[rname] = plain(tree)
                resolver[rname] = {"resolverData": rname}
        structure["resolver"] = resolver

    units: list[UnitData] = []
    for ctx, years in (config.get("emissionFactors") or {}).items():
        bucket = years.get(str(year)) if isinstance(years, dict) else None
        if not bucket:
            continue
        for unit_key, unit in bucket.items():
            sources = [
                SourceData(
                    key=key,
                    name=src["name"],
                    factor=_factor(src.get("factor")),
                    attrs=plain({k: v for k, v in src.items() if k not in ("name", "factor")}),
                )
                for key, src in unit["source"].items()
            ]
            units.append(UnitData(ctx, unit_key, unit["label"], sources))

    return SplitConfig(plain(structure), choice_lists, resolver_data, units)


class MissingFormData(LookupError):
    """A form file refers to a choice list or resolver data the published set doesn't hold."""

    def __init__(self, reference: str) -> None:
        super().__init__(f"No published data for {reference}")
        self.reference = reference


def join(
    structure: dict[str, Any],
    choice_lists: list[ChoiceListData],
    resolver_data: dict[str, Any],
) -> dict[str, Any]:
    """The form as today's config shows it, minus factors, `id` and `version`.

    Raises `MissingFormData` for a reference the set doesn't supply: a half-published set must
    not pass for one whose lists are empty."""
    by_name: dict[str, list[ChoiceListData]] = {}
    for cl in choice_lists:
        by_name.setdefault(cl.name, []).append(cl)

    out = dict(structure)
    if "fields" in out:
        fields = []
        for f in out["fields"]:
            options = f.get("options")
            static = options.get("static") if isinstance(options, dict) else None
            if isinstance(static, dict) and "choiceList" in static:
                lists = by_name.get(static["choiceList"])
                if not lists:
                    raise MissingFormData(static["choiceList"])
                f = {**f, "options": {**options, "static": copy.deepcopy(lists[0].options)}}
            fields.append(f)
        out["fields"] = fields

    if isinstance(out.get("resolver"), dict):
        resolver: dict[str, Any] = {}
        for rname, ref in out["resolver"].items():
            if "resolverData" in ref:
                if ref["resolverData"] not in resolver_data:
                    raise MissingFormData(ref["resolverData"])
                resolver[rname] = copy.deepcopy(resolver_data[ref["resolverData"]])
                continue
            if ref["choiceList"] not in by_name:
                raise MissingFormData(ref["choiceList"])
            tree: Any = {}
            for cl in by_name[ref["choiceList"]]:
                # Copies: published sets are cached and shared between requests (factors.lookup).
                if not cl.path:
                    tree = copy.deepcopy(cl.options)
                    continue
                node = tree
                for key in cl.path[:-1]:
                    node = node.setdefault(key, {})
                node[cl.path[-1]] = copy.deepcopy(cl.options)
            resolver[rname] = tree
        out["resolver"] = resolver
    return out
