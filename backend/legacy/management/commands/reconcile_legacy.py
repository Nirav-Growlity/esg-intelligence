from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from legacy.export import Export, ExportInvalid
from legacy.reconcile import Reconciler, read_exceptions


class Command(BaseCommand):
    help = "Check each imported org's rows and totals against today's app (ADR 0025)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("export", type=Path)
        parser.add_argument("--org", action="append", help="today's org id; repeat for several")
        parser.add_argument("--exceptions", type=Path, help="differences the owner signed off")
        parser.add_argument("--report", type=Path, help="also write the report to this file")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            export = Export(options["export"])
            export.verify()
            with transaction.atomic():
                result = Reconciler(export, read_exceptions(options["exceptions"])).run(
                    options["org"]
                )
        except ExportInvalid as invalid:
            raise CommandError(str(invalid)) from invalid
        text = result.text()
        self.stdout.write(text, ending="")
        if options["report"]:
            options["report"].write_text(text, encoding="utf-8", newline="\n")
        if not result.reconciled:
            raise CommandError("Some orgs do not reconcile; see the report")
