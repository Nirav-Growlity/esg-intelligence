from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from legacy.export import Export, ExportInvalid
from legacy.importer import Importer, Names, Report
from tenancy.rls import runs_as_owner


class Command(BaseCommand):
    help = "Import a B4 legacy export, platform first, then one org at a time (ADR 0025)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("export", type=Path)
        parser.add_argument("--org", action="append", help="today's org id; repeat for several")
        parser.add_argument(
            "--no-platform", action="store_true", help="skip staff and platform rows"
        )
        parser.add_argument("--names", type=Path, help="country and state names the owner mapped")
        parser.add_argument("--dry-run", action="store_true", help="run everything, keep nothing")
        parser.add_argument("--report", type=Path, help="also write the report to this file")

    def handle(self, *args: Any, **options: Any) -> None:
        if not runs_as_owner():
            raise CommandError("Run as the schema owner (the DATABASE_URL migrate uses).")
        try:
            importer = Importer(Export(options["export"]), Names.read(options["names"]))

            def run() -> Report:
                return importer.run(options["org"], platform=not options["no_platform"])

            if options["dry_run"]:
                with transaction.atomic():
                    report = run()
                    transaction.set_rollback(True)
            else:
                # Each phase and each org commits on its own.
                report = run()
        except ExportInvalid as invalid:
            raise CommandError(str(invalid)) from invalid
        text = report.text()
        self.stdout.write(text, ending="")
        if options["report"]:
            options["report"].write_text(text, encoding="utf-8", newline="\n")
        if report.refused:
            raise CommandError(f"{len(report.refused)} refused; see the report")
