"""Backend messages in the request's locale with English behind them (translations.md, "Load UI
messages"; a key missing from a locale is filled from English: M9 build notes)."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from django.test import override_settings

from core.messages import has, message


def write(root: Path, locale: str, namespace: str, content: dict[str, Any]) -> None:
    folder = root / locale
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{namespace}.json").write_text(json.dumps(content), encoding="utf-8")


@pytest.fixture
def messages(tmp_path: Path) -> Iterator[Path]:
    write(tmp_path, "en", "reports", {"title": "Report", "scope": "Scope {scope}", "only": "Only"})
    write(tmp_path, "en", "ghg", {"name": "Fuels"})
    write(tmp_path, "de", "reports", {"title": "Bericht", "scope": "Bereich {scope}"})
    with override_settings(MESSAGES_DIR=tmp_path):
        yield tmp_path


def test_the_locale_file_wins(messages: Path) -> None:
    assert message("reports.title", locale="de") == "Bericht"
    assert message("reports.scope", {"scope": "1"}, locale="de") == "Bereich 1"


def test_a_key_missing_from_the_locale_is_english(messages: Path) -> None:
    assert message("reports.only", locale="de") == "Only"


def test_a_namespace_missing_from_the_locale_is_english(messages: Path) -> None:
    assert message("ghg.name", locale="de") == "Fuels"


@pytest.mark.parametrize("locale", ["xx", "DE", "../en", "", "en/../de"])
def test_an_unsupported_locale_reads_english(messages: Path, locale: str) -> None:
    assert message("reports.title", locale=locale) == "Report"


def test_a_key_english_lacks_is_a_key_error(messages: Path) -> None:
    with pytest.raises(KeyError):
        message("reports.nothing", locale="de")
    with pytest.raises(KeyError):
        message("reports.title.deeper")


def test_has_looks_in_the_locale_only(messages: Path) -> None:
    assert has("reports.title", "de")
    assert not has("reports.only", "de")
    assert not has("ghg.name", "de")
    assert not has("reports.title", "xx")
    assert has("reports.only", "en")
