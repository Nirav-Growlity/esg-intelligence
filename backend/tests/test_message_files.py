"""Every message file present matches English: no key English lacks, every value parses as ICU,
and the same arguments, selects and tags as the English value. Plurals may use the locale's own
CLDR categories but always keep `other`. A missing key is allowed: it falls back to English."""

import json
from pathlib import Path
from typing import Any

import pytest
from django.conf import settings
from icu_messageformat import IcuMessageFormat

from core.locale import SUPPORTED_LOCALES

PLURAL_CATEGORIES = {"zero", "one", "two", "few", "many", "other"}
# Node types of the formatjs AST.
LITERAL, ARGUMENT, NUMBER, SELECT, PLURAL, POUND, TAG = 0, 1, 2, 5, 6, 7, 8


def _shape(
    nodes: list[dict[str, Any]], out: dict[str, Any], problems: list[str], where: str
) -> None:
    for node in nodes:
        kind = node["type"]
        if kind in (LITERAL, POUND):
            continue
        name = node["value"]
        if kind == TAG:
            out["tags"].add(name)
            _shape(node["children"], out, problems, where)
            continue
        out["args"].add((kind, name))
        if kind == SELECT:
            out["selects"].setdefault(name, set()).update(node["options"])
        if kind == PLURAL:
            # The parser itself refuses a plural without `other`.
            odd = {
                c for c in node["options"] if c not in PLURAL_CATEGORIES and not c.startswith("=")
            }
            if odd:
                problems.append(f"{where}: plural {name!r} has {sorted(odd)}")
        for option in node.get("options", {}).values():
            _shape(option["value"], out, problems, where)


def shape(text: str, locale: str, where: str, problems: list[str]) -> dict[str, Any] | None:
    try:
        ast = IcuMessageFormat(text, locale=locale).get_ast()
    except ValueError as error:
        problems.append(f"{where}: not ICU ({error})")
        return None
    out: dict[str, Any] = {"args": set(), "selects": {}, "tags": set()}
    _shape(ast, out, problems, where)
    return out


def compare(english: Any, other: Any, locale: str, where: str = "") -> list[str]:
    """What is wrong with `other` (one locale's file) against `english`."""
    problems: list[str] = []
    if isinstance(english, dict) != isinstance(other, dict):
        return [f"{where}: a {'group' if isinstance(english, dict) else 'text'} in English"]
    if isinstance(other, dict):
        for key, value in other.items():
            path = f"{where}.{key}" if where else key
            if "." in key:
                problems.append(f"{path}: a key can't hold a dot")
            elif key not in english:
                problems.append(f"{path}: not in English")
            else:
                problems += compare(english[key], value, locale, path)
        return problems
    if not isinstance(other, str):
        return [f"{where}: not text"]
    theirs = shape(other, locale, where, problems)
    ours = shape(english, "en", f"{where} (English)", problems)
    if theirs is None or ours is None:
        return problems
    # A locale may count an English plain or number argument with a plural, as today's files do.
    counted = {
        (kind, name)
        for kind, name in ours["args"]
        if kind in (ARGUMENT, NUMBER) and (PLURAL, name) in theirs["args"]
    }
    theirs["args"] = (theirs["args"] - {(PLURAL, n) for _, n in counted}) | counted
    if theirs["args"] != ours["args"]:
        problems.append(
            f"{where}: arguments {sorted(theirs['args'])}, English {sorted(ours['args'])}"
        )
    if theirs["tags"] != ours["tags"]:
        problems.append(f"{where}: tags {sorted(theirs['tags'])}, English {sorted(ours['tags'])}")
    if theirs["selects"] != ours["selects"]:
        problems.append(f"{where}: the branches of a choice differ from English")
    return problems


# The checker


def test_a_matching_translation_passes() -> None:
    english = {
        "a": "Hello {name}",
        "b": {"c": "{count, plural, one {# row} other {# rows}}"},
        "d": "{kind, select, site {Site <b>{name}</b>} other {Other}}",
    }
    german = {
        "a": "Hallo {name}",
        "b": {"c": "{count, plural, one {# Zeile} other {# Zeilen}}"},
        "d": "{kind, select, site {Standort <b>{name}</b>} other {Andere}}",
    }

    assert compare(english, german, "de") == []


def test_a_plural_may_stand_for_a_plain_or_number_argument() -> None:
    english = {"a": "{days, number} days", "b": "{count} more"}
    german = {
        "a": "{days, plural, one {# Tag} other {# Tage}}",
        "b": "{count, plural, one {# weiterer} other {# weitere}}",
    }
    assert compare(english, german, "de") == []
    [problem] = compare({"a": "{when, date}"}, {"a": "{when, plural, other {#}}"}, "de")
    assert problem.startswith("a: arguments")


def test_missing_keys_pass() -> None:
    assert compare({"a": "A", "b": {"c": "C"}}, {"b": {}}, "de") == []


def test_plural_categories_may_differ_but_keep_other() -> None:
    english = {"n": "{n, plural, one {# day} other {# days}}"}

    assert compare(english, {"n": "{n, plural, one {#} few {#} many {#} other {#}}"}, "pl") == []
    assert compare(english, {"n": "{n, plural, other {# 日}}"}, "ja") == []
    [missing_other] = compare(english, {"n": "{n, plural, one {# dzień} few {# dni}}"}, "pl")
    assert "MISSING_OTHER_CLAUSE" in missing_other
    assert compare(english, {"n": "{n, plural, lots {#} other {#}}"}, "pl") == [
        "n: plural 'n' has ['lots']"
    ]


@pytest.mark.parametrize(
    ("translation", "problem"),
    [
        ({"extra": "x"}, "extra: not in English"),
        ({"a": "Hallo {nme}"}, "a: arguments"),
        ({"a": "Hallo"}, "a: arguments"),
        ({"a": "Hallo {name"}, "a: not ICU"),
        ({"a": {"x": "y"}}, "a: a text in English"),
        ({"g": "text"}, "g: a group in English"),
        ({"t": "<i>fett</i>"}, "t: tags"),
        ({"s": "{k, select, b {B} other {O}}"}, "s: the branches of a choice differ"),
        ({"g": {"x.y": "z"}}, "g.x.y: a key can't hold a dot"),
        ({"a": 3}, "a: not text"),
    ],
)
def test_a_wrong_translation_is_named(translation: dict[str, Any], problem: str) -> None:
    english = {
        "a": "Hello {name}",
        "g": {"x": "X"},
        "t": "<b>bold</b>",
        "s": "{k, select, a {A} other {O}}",
    }

    problems = compare(english, translation, "de")

    assert len(problems) == 1
    assert problems[0].startswith(problem)


# The real files


def _files() -> dict[str, dict[str, Any]]:
    root = Path(settings.MESSAGES_DIR)
    out: dict[str, dict[str, Any]] = {}
    for path in sorted(root.glob("*/*.json")):
        out.setdefault(path.parent.name, {})[path.stem] = json.loads(
            path.read_text(encoding="utf-8")
        )
    return out


FILES = _files()


def test_only_the_fourteen_locales_have_folders() -> None:
    assert set(FILES) <= set(SUPPORTED_LOCALES)
    assert "en" in FILES


@pytest.mark.parametrize("locale", sorted(FILES))
def test_every_file_matches_english(locale: str) -> None:
    english = FILES["en"]
    problems: list[str] = []
    for namespace, content in FILES[locale].items():
        if namespace not in english:
            problems.append(f"{namespace}.json: no English file")
            continue
        problems += compare(english[namespace], content, locale, namespace)

    assert problems == []
