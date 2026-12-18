from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from legacy.objects import copy


class Command(BaseCommand):
    help = "Copy entry files and logos from today's bucket under the same keys (ADR 0025)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--dry-run", action="store_true", help="count, copy nothing")

    def handle(self, *args: Any, **options: Any) -> None:
        done = copy(dry_run=options["dry_run"])
        self.stdout.write(f"{done.copied} copied, {done.present} already here")
        for problem in done.problems:
            self.stdout.write(f"- {problem}")
        if done.problems:
            raise CommandError(f"{len(done.problems)} objects need a look")
