"""Archiving one financial year of audit rows (audit.md O10), run by hand as the schema owner.

Per org, oldest year first: write every row of the year to a gzip JSON-lines file, store it,
read it back and compare; then, in one transaction, register the year and copy its rows into
`audit_log_archived`; then delete them from `audit_log` in batches. A rerun after a crash finds
the register row and only finishes the delete. The register and the copy commit together, so
the screens never hide part of a year (audit.md, "Archive cutoff and paging").
"""

import gzip
import hashlib
import io
import json
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Final
from uuid import UUID

from django.db import connection, transaction
from psycopg import sql

from audit import years
from audit.models import ArchivedAuditLog, AuditArchive, AuditLog
from files.storage import store
from tenancy.scope import Scope, scoped

BATCH: Final = 5000
CONTENT_TYPE: Final = "application/gzip"
ARCHIVING: Final = Scope(kind="archive", actor_kind="system")
COLUMNS: Final = [str(f.column) for f in AuditLog._meta.concrete_fields]

Org = UUID | None


@dataclass
class Run:
    lines: list[str] = field(default_factory=list)
    deleted: int = 0

    def say(self, org: Org, text: str) -> None:
        self.lines.append(f"org {org or 'platform'}: {text}")


def storage_key(org: Org, year: int) -> str:
    return f"audit-archive/{org or 'platform'}/{years.label(year)}.jsonl.gz"


def _line(row: AuditLog) -> str:
    def value(v: Any) -> Any:
        if isinstance(v, UUID):
            return str(v)
        if isinstance(v, datetime):
            return v.isoformat()
        if isinstance(v, date):
            return v.isoformat()
        return v

    return json.dumps(
        {f.attname: value(getattr(row, f.attname)) for f in AuditLog._meta.concrete_fields},
        ensure_ascii=False,
        separators=(",", ":"),
    )


def _file(rows: Any) -> tuple[bytes, int]:
    """The year's rows, oldest first, streamed through a temporary file: a year can hold far
    more snapshots than memory. Only the compressed file is held whole, for the upload."""
    count = 0
    with tempfile.TemporaryFile() as spool:
        # No time in the header, so the same rows always give the same bytes.
        with gzip.GzipFile(fileobj=spool, mode="wb", mtime=0) as out:
            for row in rows.order_by("action_at", "id").iterator(chunk_size=BATCH):
                out.write((_line(row) + "\n").encode())
                count += 1
        spool.seek(0)
        return spool.read(), count


def _lines_in(body: bytes) -> int:
    with gzip.GzipFile(fileobj=io.BytesIO(body)) as lines:
        return sum(1 for line in lines if line.strip())


def _in_year(org: Org, year: int) -> Any:
    start, end = years.window(year)
    return AuditLog.objects.filter(org_id=org, action_at__gte=start, action_at__lt=end)


def orgs_with_rows(year: int) -> list[Org]:
    start, end = years.window(year)
    with transaction.atomic(), scoped(ARCHIVING):
        found = (
            AuditLog.objects.filter(action_at__gte=start, action_at__lt=end)
            .values_list("org_id", flat=True)
            .distinct()
        )
        return sorted(found, key=lambda o: str(o or ""))


def archive(org: Org, year: int, run: Run, *, dry_run: bool = False) -> None:
    label = years.label(year)
    with transaction.atomic(), scoped(ARCHIVING):
        older = AuditLog.objects.filter(org_id=org, action_at__lt=years.start_of(year))
        oldest = older.order_by("action_at").values_list("action_at", flat=True).first()
        if oldest is not None:
            run.say(org, f"archive {years.label(years.year_of(oldest))} first")
            return
        register = AuditArchive.objects.filter(org_id=org, fy_start=year).first()
        if register is None:
            if not _in_year(org, year).exists():
                run.say(org, f"{label}: nothing to archive")
                return
            register = _write(org, year, run, dry_run=dry_run)
            if register is None:
                return
        elif dry_run:
            left = _in_year(org, year).count()
            run.say(org, f"{label}: already archived, {left} rows left to delete; nothing changed")
            return
    _move(org, register, run)


def _write(org: Org, year: int, run: Run, *, dry_run: bool) -> AuditArchive | None:
    body, count = _file(_in_year(org, year))
    digest = hashlib.sha256(body).hexdigest()
    key = storage_key(org, year)
    if dry_run:
        folder = Path(tempfile.mkdtemp(prefix="audit-archive-"))
        path = folder / Path(key).name
        path.write_bytes(body)
        back = path.read_bytes()
    else:
        store().put(key, body, CONTENT_TYPE)
        back = store().get(key) or b""
    if hashlib.sha256(back).hexdigest() != digest or _lines_in(back) != count:
        run.say(org, f"{years.label(year)}: the stored file reads back different; nothing changed")
        return None
    if dry_run:
        run.say(org, f"{years.label(year)}: {count} rows, file {path}, verified; nothing changed")
        return None
    start, end = years.window(year)
    register = AuditArchive.objects.create(
        org_id=org,
        fy_start=year,
        label=years.label(year),
        window_start=start,
        window_end=end,
        storage_key=key,
        row_count=count,
        size_bytes=len(body),
        sha256=digest,
    )
    copied = _copy(register)
    if copied != count:
        # Rolls the register back with the copy: rows came or went since they were read.
        raise RuntimeError(f"copied {copied} rows, the file holds {count}")
    run.say(org, f"{register.label}: {copied} rows archived to {key}")
    return register


def _copy(register: AuditArchive) -> int:
    columns = sql.SQL(", ").join([sql.Identifier(c) for c in COLUMNS])
    statement = sql.SQL(
        "INSERT INTO audit_log_archived ({columns}, archive_id) SELECT {columns}, %s"
        " FROM audit_log WHERE org_id IS NOT DISTINCT FROM %s"
        " AND action_at >= %s AND action_at < %s"
    ).format(columns=columns)
    with connection.cursor() as cursor:
        cursor.execute(
            statement.as_string(connection.connection),
            [register.pk, register.org_id, register.window_start, register.window_end],
        )
        return int(cursor.rowcount)


def _move(org: Org, register: AuditArchive, run: Run) -> None:
    while True:
        with transaction.atomic(), scoped(ARCHIVING), connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM audit_log WHERE id IN (SELECT l.id FROM audit_log l"
                " JOIN audit_log_archived a ON a.id = l.id WHERE a.archive_id = %s LIMIT %s)",
                [register.pk, BATCH],
            )
            gone = cursor.rowcount
        run.deleted += gone
        if gone < BATCH:
            break
    with transaction.atomic(), scoped(ARCHIVING):
        left = _in_year(org, register.fy_start).count()
        kept = ArchivedAuditLog.objects.filter(archive_id=register.pk).count()
    run.say(org, f"{register.label}: {kept} rows in the archive, {left} left in the live log")
