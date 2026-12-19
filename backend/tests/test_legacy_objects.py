"""copy_legacy_objects: entry files and logos keep their keys and bytes (ADR 0026)."""

from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from files.storage import MemoryStorage
from legacy import objects
from tests.legacy_export import tables, write_export

LOGO = "development/organizations/ACME/images/1_a_logo.png"
FILE = "development/organizations/ACME/entries/100/bill.pdf"


@pytest.fixture
def today(monkeypatch: pytest.MonkeyPatch) -> MemoryStorage:
    old = MemoryStorage()
    monkeypatch.setattr(objects, "source", lambda: old)
    return old


@pytest.fixture
def imported(owner_transaction: None, tmp_path: Path) -> None:
    data = tables()
    data["entries"][0]["file_url"] = FILE
    with pytest.raises(CommandError, match="1 refused"):
        call_command("import_legacy", str(write_export(tmp_path / "x", data)), stdout=StringIO())


def copy(*args: str) -> str:
    out = StringIO()
    try:
        call_command("copy_legacy_objects", *args, stdout=out)
    except CommandError as failed:
        return out.getvalue() + f"\nCommandError: {failed}"
    return out.getvalue()


@pytest.mark.usefixtures("imported")
def test_files_and_logos_are_copied_under_the_same_keys(
    today: MemoryStorage, memory_storage: MemoryStorage
) -> None:
    today.put(LOGO, b"png", "image/png")
    today.put(FILE, b"%PDF", "application/pdf")

    out = copy()

    assert "2 copied, 0 already here" in out
    assert memory_storage.objects[LOGO][:2] == (b"png", "image/png")
    assert memory_storage.objects[FILE][:2] == (b"%PDF", "application/pdf")
    assert "0 copied, 2 already here" in copy()


@pytest.mark.usefixtures("imported")
def test_a_missing_object_or_a_clash_is_listed_and_fails_the_run(
    today: MemoryStorage, memory_storage: MemoryStorage
) -> None:
    today.put(LOGO, b"png", "image/png")
    memory_storage.put(LOGO, b"other", "image/png")

    out = copy()

    assert f"{FILE}: not in today's bucket" in out
    assert f"{LOGO}: already here with other content" in out
    assert "CommandError: 2 objects need a look" in out
    assert memory_storage.objects[LOGO][0] == b"other"


@pytest.mark.usefixtures("imported")
def test_a_dry_run_copies_nothing(today: MemoryStorage, memory_storage: MemoryStorage) -> None:
    today.put(LOGO, b"png", "image/png")
    today.put(FILE, b"%PDF", "application/pdf")

    assert "2 copied" in copy("--dry-run")
    assert memory_storage.objects == {}


@pytest.mark.usefixtures("imported")
def test_with_no_old_bucket_it_only_checks_the_apps(
    monkeypatch: pytest.MonkeyPatch, memory_storage: MemoryStorage
) -> None:
    monkeypatch.setattr(objects, "source", lambda: None)
    memory_storage.put(LOGO, b"png", "image/png")

    out = copy()

    assert "0 copied, 1 already here" in out
    assert f"{FILE}: missing" in out


def test_a_logo_kept_as_a_full_url_is_not_copied(
    owner_transaction: None, tmp_path: Path, today: MemoryStorage, memory_storage: MemoryStorage
) -> None:
    data = tables()
    data["organizations"][0]["company_image"] = "https://cdn.example/acme.png"
    with pytest.raises(CommandError, match="1 refused"):
        call_command("import_legacy", str(write_export(tmp_path / "x", data)), stdout=StringIO())

    out = copy()

    assert "acme.png" not in out
    assert "0 copied, 0 already here" in out
    assert "CommandError" not in out


@pytest.mark.usefixtures("as_owner", "today")
def test_the_command_runs_on_its_own_outside_any_transaction() -> None:
    # As at cut-over: no test transaction around it. An empty database, so nothing to undo.
    assert copy() == "0 copied, 0 already here\n"
