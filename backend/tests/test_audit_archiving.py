"""archive_audit_log: one org's financial year leaves `audit_log` for `audit_log_archived` and a
stored file (audit.md O10). Only the schema owner, in the archive scope, can make a row leave."""

import gzip
import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from io import StringIO
from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, connection, transaction
from django.utils import timezone

from audit import archiving, years
from audit.models import ArchivedAuditLog, AuditArchive, AuditLog
from files.storage import MemoryStorage
from tenancy.scope import Scope, scoped

owner = pytest.mark.usefixtures("owner_transaction")
YEAR = years.hot_start(timezone.now()) - 2
ORG = uuid.uuid4()
OTHER = uuid.uuid4()


def at(year: int, days: int = 10) -> datetime:
    return years.start_of(year).astimezone(UTC) + timedelta(days=days)


def history(org: uuid.UUID | None, when: datetime, summary: str = "") -> uuid.UUID:
    """A row as the import writes it: its own org and time (ADR 0025)."""
    row_id = uuid.uuid7()
    with scoped(Scope(kind="import", org_id=org)), connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO audit_log (id, action, action_at, actor_kind, org_id, request_id,"
            " actor_role, actor_name, actor_email, ip_address, user_agent, module, object_type,"
            " ques_code, summary, source, period_start)"
            " VALUES (%s, 'update', %s, 'user', %s, '', 'org_admin', 'Asha', '', '', '', 'ghg',"
            " 'entries', 'Q4', %s, 'web', '2021-04-01')",
            [row_id, when, org, summary],
        )
    return row_id


def platform(model: Any) -> list[Any]:
    with scoped(Scope(kind="platform")):
        return list(model.objects.all())


def archive(*args: str) -> str:
    out = StringIO()
    try:
        call_command("archive_audit_log", *args, stdout=out)
    except CommandError as refused:
        return out.getvalue() + f"\nCommandError: {refused}"
    return out.getvalue()


@owner
def test_a_year_moves_to_the_archive_table_and_a_stored_file(memory_storage: MemoryStorage) -> None:
    moved = [history(ORG, at(YEAR, d), f"row {d}") for d in (1, 2, 3)]
    kept = [history(ORG, at(YEAR + 1)), history(OTHER, at(YEAR))]

    out = archive("--fy", str(YEAR), "--org", str(ORG))

    label = years.label(YEAR)
    assert f"org {ORG}: {label}: 3 rows archived" in out
    assert f"org {ORG}: {label}: 3 rows in the archive, 0 left in the live log" in out
    assert sorted(r.id for r in platform(AuditLog)) == sorted(kept)
    archived = platform(ArchivedAuditLog)
    assert sorted(r.id for r in archived) == sorted(moved)
    assert {r.summary for r in archived} == {"row 1", "row 2", "row 3"}
    [register] = platform(AuditArchive)
    key = f"audit-archive/{ORG}/{label}.jsonl.gz"
    body = memory_storage.objects[key][0]
    assert (register.storage_key, register.row_count, register.size_bytes) == (key, 3, len(body))
    assert register.sha256 == hashlib.sha256(body).hexdigest()
    lines = [json.loads(line) for line in gzip.decompress(body).splitlines()]
    assert [line["id"] for line in lines] == [str(i) for i in moved]
    assert lines[0]["period_start"] == "2021-04-01"
    assert lines[0]["org_id"] == str(ORG)


@owner
def test_without_an_org_every_org_and_the_platform_rows_are_archived() -> None:
    history(ORG, at(YEAR))
    history(None, at(YEAR))

    out = archive("--fy", str(YEAR))

    assert "org platform:" in out
    assert f"org {ORG}:" in out
    assert platform(AuditLog) == []
    assert len(platform(AuditArchive)) == 2


@owner
def test_an_older_year_with_rows_goes_first() -> None:
    history(ORG, at(YEAR - 1))
    history(ORG, at(YEAR))

    out = archive("--fy", str(YEAR), "--org", str(ORG))

    assert f"org {ORG}: archive {years.label(YEAR - 1)} first" in out
    assert len(platform(AuditLog)) == 2


@owner
def test_the_last_three_years_and_bad_arguments_are_refused() -> None:
    hot = years.hot_start(timezone.now())

    assert f"CommandError: {years.label(hot)} is one of the last 3 years" in archive(
        "--fy", str(hot)
    )
    assert "CommandError: Pass the FY start year" in archive("--fy", "last")
    assert "CommandError: --org takes an org id or platform" in archive(
        "--fy", str(YEAR), "--org", "7"
    )


@owner
def test_a_dry_run_checks_the_file_and_changes_nothing(memory_storage: MemoryStorage) -> None:
    history(ORG, at(YEAR))

    out = archive("--fy", str(YEAR), "--org", str(ORG), "--dry-run")

    assert "1 rows, file" in out
    assert "verified; nothing changed" in out
    assert len(platform(AuditLog)) == 1
    assert platform(AuditArchive) == []
    assert memory_storage.objects == {}


@owner
def test_a_run_that_stopped_after_registering_finishes_the_move(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    history(ORG, at(YEAR))

    def crash(*args: Any) -> None:
        raise RuntimeError("connection lost")

    real = archiving._move
    monkeypatch.setattr(archiving, "_move", crash)
    out = archive("--fy", str(YEAR), "--org", str(ORG))
    # The register and the copy committed together, so the screens read the whole year.
    assert "failed (connection lost)" in out
    assert len(platform(ArchivedAuditLog)) == 1
    assert len(platform(AuditLog)) == 1

    monkeypatch.setattr(archiving, "_move", real)
    out = archive("--fy", str(YEAR), "--org", str(ORG))

    assert "1 rows in the archive, 0 left in the live log" in out
    assert platform(AuditLog) == []


@owner
def test_the_owner_cannot_delete_a_row_that_was_not_copied() -> None:
    row = history(ORG, at(YEAR))

    with (
        pytest.raises(DatabaseError, match="audit_log is append-only"),
        transaction.atomic(),
        scoped(archiving.ARCHIVING),
        connection.cursor() as cursor,
    ):
        cursor.execute("DELETE FROM audit_log WHERE id = %s", [row])


@owner
def test_archived_rows_and_the_register_cannot_be_changed() -> None:
    # First, while no write of this transaction waits on a foreign-key check.
    for table in ("audit_log_archived", "audit_log_archive"):
        with (
            pytest.raises(DatabaseError, match="is append-only"),
            transaction.atomic(),
            connection.cursor() as cursor,
        ):
            cursor.execute(f"TRUNCATE {table} CASCADE")
    history(ORG, at(YEAR))
    archive("--fy", str(YEAR), "--org", str(ORG))

    # No policy lets a row be updated or deleted, so these find nothing to touch.
    with scoped(archiving.ARCHIVING), connection.cursor() as cursor:
        for statement in (
            "UPDATE audit_log_archived SET summary = 'x'",
            "DELETE FROM audit_log_archived",
            "DELETE FROM audit_log_archive",
        ):
            cursor.execute(statement)
            assert cursor.rowcount == 0, statement
    assert [r.summary for r in platform(ArchivedAuditLog)] == [""]
    assert len(platform(AuditArchive)) == 1


@pytest.mark.django_db
def test_the_app_role_in_the_archive_scope_can_neither_read_nor_delete() -> None:
    with scoped(Scope(kind="platform")):
        AuditLog.objects.create(action="update", object_type="entries")
    with scoped(Scope(kind="archive")), connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM audit_log")
        assert cursor.fetchone() == (0,)
        with pytest.raises(DatabaseError, match="permission denied"), transaction.atomic():
            cursor.execute("DELETE FROM audit_log")
    with scoped(Scope(kind="platform")):
        assert AuditLog.objects.count() == 1


@pytest.mark.django_db
def test_the_archive_command_needs_the_owner() -> None:
    assert "CommandError: Run as the schema owner" in archive("--fy", str(YEAR))


@owner
def test_another_org_or_no_scope_cannot_read_or_write_archived_rows() -> None:
    history(ORG, at(YEAR))
    archive("--fy", str(YEAR), "--org", str(ORG))
    tables = ("audit_log_archived", "audit_log_archive")

    def counts(scope: Scope) -> list[int]:
        with scoped(scope), connection.cursor() as cursor:
            out = []
            for table in tables:
                cursor.execute(f"SELECT count(*) FROM {table}")  # noqa: S608 - fixed names
                out.append(cursor.fetchone()[0])
            return out

    assert counts(Scope(kind="org", org_id=ORG)) == [1, 1]
    assert counts(Scope(kind="org", org_id=OTHER)) == [0, 0]
    assert counts(Scope()) == [0, 0]
    assert counts(Scope(kind="import", org_id=OTHER)) == [0, 0]
    with scoped(Scope(kind="org", org_id=ORG)), connection.cursor() as cursor:
        cursor.execute("SELECT id FROM audit_log_archive")
        (register,) = cursor.fetchone()
        with pytest.raises(DatabaseError, match="row-level security"), transaction.atomic():
            cursor.execute(
                "INSERT INTO audit_log_archived (id, action, action_at, actor_kind, org_id,"
                " request_id, actor_role, actor_name, actor_email, ip_address, user_agent, module,"
                " object_type, ques_code, summary, source, archive_id) VALUES (%s, 'x', now(),"
                " 'user', %s, '', '', '', '', '', '', '', 'x', '', '', 'web', %s)",
                [uuid.uuid7(), ORG, register],
            )


@owner
def test_a_dry_run_after_a_stopped_run_deletes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    history(ORG, at(YEAR))

    def crash(*args: Any) -> None:
        raise RuntimeError("connection lost")

    real = archiving._move
    monkeypatch.setattr(archiving, "_move", crash)
    archive("--fy", str(YEAR), "--org", str(ORG))
    monkeypatch.setattr(archiving, "_move", real)

    out = archive("--fy", str(YEAR), "--org", str(ORG), "--dry-run")

    assert "already archived, 1 rows left to delete; nothing changed" in out
    assert len(platform(AuditLog)) == 1
