from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from factors.importer import ImportRefused, import_export
from factors.seed import export_dir


class Command(BaseCommand):
    help = "Load the B1 form and factor export into published year sets (empty database only)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("export", nargs="?", type=Path)
        parser.add_argument("--report", type=Path, help="also write the report to this file")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["export"] or export_dir()
        try:
            report = import_export(folder)
        except (ImportRefused, ValueError) as refused:
            raise CommandError(str(refused)) from refused
        text = report.text()
        self.stdout.write(text, ending="")
        if options["report"]:
            options["report"].write_text(text, encoding="utf-8", newline="\n")
