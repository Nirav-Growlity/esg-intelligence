"""Guards from ADR 0008: every migration reverses, and none breaks the previous release's code."""

import shutil
import subprocess

import pytest
from django.conf import settings
from django.core.management import call_command
from django.db.migrations.loader import MigrationLoader


def apps_with_migrations() -> list[str]:
    migrated = MigrationLoader(None, ignore_no_migrations=True).migrated_apps
    return [label for label in settings.LOCAL_APPS if label in migrated]


def latest_release_tag() -> str | None:
    git = shutil.which("git")
    if git is None:
        return None
    result = subprocess.run(  # noqa: S603  # fixed arguments
        [git, "describe", "--tags", "--abbrev=0", "--match", "v*"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() or None


# Not a django_db test: its teardown would TRUNCATE every table, which the audit trigger refuses.
@pytest.mark.usefixtures("as_owner")
def test_every_migration_reverses_and_reapplies() -> None:
    for label in reversed(apps_with_migrations()):
        call_command("migrate", label, "zero", verbosity=0)
    call_command("migrate", verbosity=0)


# Checked by hand: the linter flags every change of a column's type, and these only widen a
# varchar, which Postgres does without rewriting the table and the previous release reads as before.
WIDENED = ["0005_isic_name_lengths"]


@pytest.mark.django_db
def test_unreleased_migrations_are_backward_compatible() -> None:
    options: dict[str, object] = {
        "include_apps": apps_with_migrations(),
        "no_cache": True,
        "ignore_name": WIDENED,
    }
    if tag := latest_release_tag():
        options["git_commit_id"] = tag
    try:
        call_command("lintmigrations", **options)
    except SystemExit as failed:
        pytest.fail(f"lintmigrations found backward-incompatible migrations (exit {failed.code})")
