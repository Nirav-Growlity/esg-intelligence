from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connection
from django.utils import timezone

from audit import archiving, years
from tenancy.rls import runs_as_owner


class Command(BaseCommand):
    help = "Archive one financial year of the audit log, oldest first per org (audit.md O10)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--fy", required=True, help="start year of the financial year")
        parser.add_argument("--org", help="an org id, or platform for rows with no org")
        parser.add_argument("--dry-run", action="store_true", help="write and check the file only")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            year = int(options["fy"])
        except ValueError:
            raise CommandError("Pass the FY start year, for example --fy 2023") from None
        hot = years.hot_start(timezone.now())
        if year >= hot:
            raise CommandError(
                f"{years.label(year)} is one of the last {years.HOT_YEARS} years;"
                f" archive {years.label(hot - 1)} or older"
            )
        if not runs_as_owner():
            raise CommandError("Run as the schema owner (the DATABASE_URL migrate uses).")
        orgs: list[archiving.Org]
        if options["org"] is None:
            orgs = archiving.orgs_with_rows(year)
        elif options["org"] == "platform":
            orgs = [None]
        else:
            try:
                orgs = [UUID(options["org"])]
            except ValueError:
                raise CommandError("--org takes an org id or platform") from None
        run = archiving.Run()
        for org in orgs:
            try:
                archiving.archive(org, year, run, dry_run=options["dry_run"])
            # One org's failure must not stop the others (audit.md O10).
            except Exception as failed:
                run.say(org, f"failed ({failed})")
        for line in run.lines:
            self.stdout.write(line)
        if run.deleted:
            with connection.cursor() as cursor:
                cursor.execute("ANALYZE audit_log")
        self.stdout.write("Done.")
