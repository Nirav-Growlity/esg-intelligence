import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from factors.seed import export_dir
from ghg.forms import FORMS_DIR, Form, form_schema
from ghg.legacy_config import load_config, split


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content + "\n", encoding="utf-8", newline="\n")


class Command(BaseCommand):
    help = "Generate versioned GHG forms and their JSON Schema from the B1 export."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("export", nargs="?", type=Path)
        parser.add_argument("--out", type=Path, default=FORMS_DIR)

    def handle(self, *args: Any, **options: Any) -> None:
        root: Path = options["export"] or export_dir()
        out: Path = options["out"]
        for method, folder, prefix, count, first, last in (
            ("defra", "defra", "Q", 19, 2015, 2027),
            ("ghgp", "ghg-protocol", "C", 15, 2020, 2026),
        ):
            for number in range(1, count + 1):
                code = f"{prefix}{number}"
                previous = None
                written: set[Path] = set()
                for year in range(first, last + 1):
                    path = root / folder / code / f"{year}.json"
                    structure = split(load_config(path), year).structure
                    # Dict equality would hide changes in the order of resolver entries.
                    content = json.dumps(structure, indent=2, ensure_ascii=False)
                    if content == previous:
                        continue
                    if year == 2027:
                        raise CommandError(f"{path}: DEFRA structure differs from 2026")
                    Form.model_validate(structure)
                    target = out / method / code / path.name
                    _write(target, content)
                    written.add(target)
                    previous = content
                # A version the export no longer produces must not linger and be loaded.
                for old in (out / method / code).glob("*.json"):
                    if old.stem.isdigit() and old not in written:
                        old.unlink()

        _write(
            out / "schema/form.schema.json", json.dumps(form_schema(), indent=2, ensure_ascii=False)
        )
