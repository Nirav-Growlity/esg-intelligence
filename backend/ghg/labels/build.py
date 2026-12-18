"""Today's lookup order for a form text (translations.md, "Translate a form schema"), applied once
by `manage.py build_form_labels` to the B3 cache export and today's offline catalog.

1. The cache: `ui_translations_v2` by text, the table today's environment reads
   (`ENABLE_I18N_V2=true`). HTML entities are decoded.
2. The offline catalog: today's `ghg.json` `excelHeaders` and top-level strings, `sites.json`
   `form` and `esg.json` top-level strings, later files winning.
3. "Enter X" / "Select X": X from the catalog only, in the locale's `enterPlaceholder` or
   `selectPlaceholder` template (`sites.json` `form.engine`).
4. Today the text stays in English here. The rebuild first tries the legacy `ui_translations`
   row of the same `sha256(text)`: today's own older translation, used only where today showed
   English, so nothing today translates changes."""

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from ghg.forms import load_form
from ghg.labels import form_texts
from ghg.legacy_config import join, load_config, split

_ENTER = re.compile(r"^enter\s+", re.IGNORECASE)
_SELECT = re.compile(r"^select\s+", re.IGNORECASE)


@dataclass(frozen=True)
class Sources:
    v2: Mapping[str, str]  # source text to translation
    legacy: Mapping[str, str]  # source_hash to translation
    catalog: Mapping[str, str]  # trimmed English key to trimmed translation
    enter: str | None
    select: str | None


@dataclass(frozen=True)
class Found:
    text: str
    origin: str  # v2, legacy, catalog or template


def text_hash(text: str) -> str:
    return hashlib.sha256(text.strip().encode()).hexdigest()


def decode_entities(text: str) -> str:
    # In today's order, so "&amp;#39;" ends as "'" as it does there.
    for entity, char in (("&amp;", "&"), ("&#39;", "'"), ("&quot;", '"'), ("&lt;", "<")):
        text = text.replace(entity, char)
    return text.replace("&gt;", ">")


def _template(template: str | None, sub: str | None) -> str | None:
    # JavaScript's String.replace with a string pattern replaces the first occurrence only.
    return template.replace("{label}", sub, 1) if template and sub else None


def _cached(value: str | None) -> str | None:
    return decode_entities(value) or None if value else None


def resolve(texts: Iterable[str], src: Sources) -> dict[str, Found]:
    """The texts that get a translation, with where each one came from."""
    out: dict[str, Found] = {}
    for text in texts:
        if cached := _cached(src.v2.get(text)):
            out[text] = Found(cached, "v2")
            continue
        if src.catalog.get(text):
            out[text] = Found(src.catalog[text], "catalog")
            continue
        found = None
        if _ENTER.match(text):
            sub = src.catalog.get(_ENTER.sub("", text, count=1).strip())
            found = _template(src.enter, sub)
        elif _SELECT.match(text):
            sub = src.catalog.get(_SELECT.sub("", text, count=1).strip())
            found = _template(src.select, sub)
        if found:
            out[text] = Found(found, "template")
        elif legacy := _cached(src.legacy.get(text_hash(text))):
            out[text] = Found(legacy, "legacy")
    return out


def offline_catalog(messages_dir: Path) -> tuple[dict[str, str], str | None, str | None]:
    """Today's getOfflineCatalog for one locale folder of the old app's message files."""
    catalog: dict[str, str] = {}

    def add(items: Mapping[str, Any]) -> None:
        for key, value in items.items():
            if isinstance(value, str):
                catalog[key.strip()] = value.strip()

    def read(name: str) -> dict[str, Any] | None:
        path = messages_dir / name
        if not path.exists():
            return None
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return data

    enter = select = None
    if (ghg := read("ghg.json")) is not None:
        if isinstance(ghg.get("excelHeaders"), dict):
            add(ghg["excelHeaders"])
        add(ghg)
    if (sites := read("sites.json")) is not None:
        form = sites.get("form")
        if isinstance(form, dict):
            add(form)
            engine = form.get("engine")
            if isinstance(engine, dict):
                enter, select = engine.get("enterPlaceholder"), engine.get("selectPlaceholder")
    if (esg := read("esg.json")) is not None:
        add(esg)
    return catalog, enter, select


def cache_rows(
    export: Path, locale: str, excluded: Mapping[str, set[Any]]
) -> tuple[dict[str, str], dict[str, str]]:
    """The B3 rows of one locale, v2 by text and legacy by hash, without the rows the manifest
    lists as dropped or of unknown source."""

    def rows(table: str) -> list[dict[str, Any]]:
        path = export / table / f"{locale}.json"
        if not path.exists():
            return []
        data: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
        return [r for r in data if r["id"] not in excluded.get(table, set())]

    v2 = {r["source_text"]: r["translated_text"] for r in rows("ui_translations_v2")}
    legacy = {r["source_hash"]: r["translated_text"] for r in rows("ui_translations")}
    return v2, legacy


FORM_YEARS: Final = {"defra": range(2015, 2027), "ghgp": range(2020, 2027)}
EXPORT_FOLDER: Final = {"defra": "defra", "ghgp": "ghg-protocol"}
CODES: Final = {"defra": [f"Q{n}" for n in range(1, 20)], "ghgp": [f"C{n}" for n in range(1, 16)]}


def corpus(export_root: Path) -> set[str]:
    """Every form text the rebuild serves: each form file in force joined with the choice lists
    and resolver data its published set imports from the B1 export (`factors.importer`). DEFRA
    2027 serves the 2026 form and set, so the imported years cover it."""
    texts: set[str] = set()
    for method, years in FORM_YEARS.items():
        for code in CODES[method]:
            for year in years:
                config = load_config(export_root / EXPORT_FOLDER[method] / code / f"{year}.json")
                structure = load_form(method, code, year)
                if config is None or structure is None:
                    continue
                parts = split(config, year)
                form_texts(join(structure, parts.choice_lists, parts.resolver_data), texts)
    return texts


def excluded_ids(manifest: Mapping[str, Any]) -> dict[str, set[Any]]:
    out: dict[str, set[Any]] = {}
    for table, ids in (manifest.get("sourceNotInCode") or {}).items():
        out.setdefault(table, set()).update(ids)
    for row in (manifest.get("check") or {}).get("droppedRows") or []:
        out.setdefault(row["table"], set()).add(row["id"])
    return out
