import json
import os
import tempfile
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from factors.seed import export_dir
from ghg.labels import LABELS_DIR, LOCALES
from ghg.labels.build import (
    Sources,
    cache_rows,
    corpus,
    excluded_ids,
    offline_catalog,
    resolve,
)


def _read(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _write(path: Path, data: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dict(sorted(data.items())), indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


class Command(BaseCommand):
    help = (
        "Rebuild ghg/labels/<locale>.json: the form texts the rebuild serves, translated in "
        "today's order from the B3 export and today's message files, plus reviewed fills."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--golden", type=Path, default=os.environ.get("GOLDEN_DIR"))
        # Today's message files (`src/messages` of the old app): the offline catalog.
        parser.add_argument("--old-messages", type=Path, required=True)
        # Reviewed translations of gap texts, `<locale>.json` as {English: translation}.
        parser.add_argument("--fill", type=Path)
        parser.add_argument("--out", type=Path, default=LABELS_DIR)
        parser.add_argument("--gaps", type=Path, default=Path(tempfile.gettempdir()) / "b3-gaps")

    def handle(self, *args: Any, **options: Any) -> None:
        if options["golden"] is None:
            raise CommandError("Pass --golden or set GOLDEN_DIR.")
        export = Path(options["golden"]) / "translations"
        manifest = _read(export / "manifest.json")
        if not manifest:
            raise CommandError(f"{export}: no manifest.json")
        excluded = excluded_ids(manifest)
        texts = corpus(export_dir())
        out_dir: Path = options["out"]
        gaps_dir: Path = options["gaps"]
        fill_dir: Path | None = options["fill"]
        self.stdout.write(f"{len(texts)} form texts")

        for locale in LOCALES:
            v2, legacy = cache_rows(export, locale, excluded)
            catalog, enter, select = offline_catalog(options["old_messages"] / locale)
            sources = Sources(v2, legacy, catalog, enter, select)
            found = {text: f.text for text, f in resolve(texts, sources).items()}
            # Reviewed fills from earlier runs stay; a new fill replaces them. Neither overrides
            # what today's own sources translate, and nothing outside the form texts is kept.
            kept = _read(out_dir / f"{locale}.json")
            fills = _read(fill_dir / f"{locale}.json") if fill_dir else {}
            labels = dict(found)
            for text in texts - found.keys():
                value = fills.get(text) or kept.get(text)
                if isinstance(value, str) and value.strip():
                    labels[text] = value
            _write(out_dir / f"{locale}.json", labels)
            gaps = {text: "" for text in texts - labels.keys()}
            _write(gaps_dir / f"{locale}.json", gaps)
            self.stdout.write(
                f"{locale}: {len(found)} from today's sources, "
                f"{len(labels) - len(found)} filled, {len(gaps)} gaps"
            )

        # Today's `questions.name` and `title` per locale, as jsonLocale reads them.
        questions: dict[str, Any] = {}
        for locale in ("en", *LOCALES):
            rows = _read(export / "questions" / f"{locale}.json")
            questions[locale] = {
                code: {"name": row.get("name"), "title": row.get("title")}
                for code, row in sorted(rows.items())
            }
        path = out_dir / "questions.json"
        path.write_text(
            json.dumps(questions, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
