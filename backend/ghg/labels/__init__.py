"""Form label translations: today's translateFormSchema (`schema-translator.ts`) over committed
per-locale files instead of the translation cache (ADR 0024, decision 1).

`<locale>.json` maps a form's English text (trimmed) to its translation and `questions.json` holds
today's question names and titles per locale. The generator
(`manage.py build_form_labels`, `ghg/labels/build.py`) applies today's lookup order once, so a
lookup here is a plain dictionary read and nothing is translated at request time."""

import json
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any, Final

LABELS_DIR: Final = Path(__file__).parent

# The 13 targets of today's catalog; `en` is the source and is never looked up.
LOCALES: Final = ("de", "fr", "es", "it", "nl", "pt", "pl", "sv", "da", "fi", "ja", "zh", "hi")

TEXT_KEYS: Final = (
    "title",
    "subTitle",
    "label",
    "description",
    "placeholder",
    "tooltip",
    "helpText",
    "sectionTitle",
    "header",
)
SKIP_KEYS: Final = frozenset(
    {"emissionFactors", "validation", "rules", "formula", "calculation", "dependencies"}
)


@cache
def load(locale: str) -> Mapping[str, str]:
    """The committed translations of one locale; empty for a locale without a file."""
    if locale not in LOCALES:
        return {}
    path = LABELS_DIR / f"{locale}.json"
    if not path.exists():
        return {}
    data: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))
    return data


def form_texts(node: Any, collected: set[str] | None = None) -> set[str]:
    """Every text today's extractTranslatableStrings collects: the text keys of any object, and
    `label` and `text` of the items of an `options` array, trimmed, skipping machine objects."""
    texts = set() if collected is None else collected
    if isinstance(node, list):
        for item in node:
            form_texts(item, texts)
        return texts
    if not isinstance(node, dict):
        return texts
    for key in TEXT_KEYS:
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            texts.add(value.strip())
    if isinstance(node.get("options"), list):
        for option in node["options"]:
            if isinstance(option, dict):
                for key in ("label", "text"):
                    value = option.get(key)
                    if isinstance(value, str) and value.strip():
                        texts.add(value.strip())
    for key, child in node.items():
        if key not in SKIP_KEYS:
            form_texts(child, texts)
    return texts


def _apply(node: Any, translations: Mapping[str, str]) -> Any:
    # Today's applyTranslationsToSchema, step for step: an `options` array is translated first
    # and then walked again like any other child.
    if isinstance(node, list):
        return [_apply(item, translations) for item in node]
    if not isinstance(node, dict):
        return node
    clone = dict(node)
    for key in TEXT_KEYS:
        value = clone.get(key)
        if isinstance(value, str) and translations.get(value.strip()):
            clone[key] = translations[value.strip()]
    if isinstance(clone.get("options"), list):
        clone["options"] = [_option(o, translations) for o in clone["options"]]
    for key, child in clone.items():
        if key not in SKIP_KEYS and isinstance(child, dict | list):
            clone[key] = _apply(child, translations)
    return clone


def _option(option: Any, translations: Mapping[str, str]) -> Any:
    if not isinstance(option, dict):
        return option
    out = dict(option)
    for key in ("label", "text"):
        value = out.get(key)
        if isinstance(value, str) and translations.get(value.strip()):
            out[key] = translations[value.strip()]
    return out


def translate(schema: Any, catalog: Mapping[str, str]) -> Any:
    """A translated copy of `schema`; texts the catalog lacks stay in English."""
    # Today's lookup only holds the schema's own texts, so a translated label is looked up again
    # (the second walk over `options`) only when it is itself one of them.
    translations = {t: catalog[t] for t in form_texts(schema) if catalog.get(t)}
    if not translations:
        return schema
    return _apply(schema, translations)


@cache
def _questions() -> dict[str, dict[str, dict[str, str | None]]]:
    data: dict[str, dict[str, dict[str, str | None]]] = json.loads(
        (LABELS_DIR / "questions.json").read_text(encoding="utf-8")
    )
    return data


def question_text(code: str, field: str, locale: str = "en") -> str | None:
    """Today's `questions.<field>` read through jsonLocale: the locale's value, else English.
    `field` is `name` or `title`; an unknown code has none."""
    by_locale = _questions()
    for loc in (locale, "en"):
        value = by_locale.get(loc, {}).get(code.upper(), {}).get(field)
        if value:
            return value
    return None


def translate_form_schema(schema: Any, locale: str) -> Any:
    """`schema` in `locale`; `en` (or no locale) returns it unchanged, as the same object."""
    if not schema or not locale or locale.lower() == "en":
        return schema
    return translate(schema, load(locale.strip().lower()))
