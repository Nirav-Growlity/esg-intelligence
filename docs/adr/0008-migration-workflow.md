# 0008 Migration workflow

- Status: accepted
- Date: 2026-12-14

## Context

The owner wants migrations to be easy to add and remove during a release, and every release to be reversible. Django on its own gives no protection against parallel branches adding conflicting migrations, edits to migrations that have already shipped, irreversible operations, or schema changes that break the previous release's code while a deploy runs.

## Options

- Django's built-in tools plus our own scripts only.
- Add `django-linear-migrations` (2.19.0, MIT). It records each app's latest migration in `max_migration.txt` and provides a `rebase_migration` command.
- Add `django-migration-linter` (7.0.0, Apache-2.0). It flags backward-incompatible operations.

## Decision

Use both libraries as development dependencies, and adopt these rules:

1. **A migration is a draft until it ships.** "Released" means it exists at the latest `v*` git tag. Drafts may be changed, dropped or regenerated. Released migrations are never edited or deleted, and CI enforces this.
2. **One migration per app per release.** Before tagging, `just mig-redo` collapses each app's generated drafts into one. Hand-written migrations (data migrations, RLS and other SQL) are kept as they are.
3. **Linear history.** `max_migration.txt` makes parallel migrations a git conflict. `just mig-rebase` resolves it by rebasing, never by writing a merge migration.
4. **Every migration is reversible.** `RunPython` and `RunSQL` always provide reverse code. CI migrates to the latest migration, back to zero, then forward again on a real Postgres.
5. **Backward compatible within a release.** The linter blocks drops, renames, and NOT NULL columns added without a default. Breaking changes are done as expand, then contract, across two releases, so the previous release keeps working during a deploy and a rollback loses no data.
6. **Deploy and rollback.** `migrate` runs as its own deploy step before new code goes live. `just mig-rollback <tag>` migrates every app back to the state at that tag, read from `max_migration.txt` at the tag. The deploy part arrives with staging.

The recipes are `mig-new`, `mig-drop`, `mig-redo`, `mig-rebase` and `mig-rollback` in the `justfile`, backed by `scripts/migrations.py`, which uses only the standard library.

## Why

The rules turn mistakes that would surface late (a merge conflict found at deploy time, an irreversible release, a column the old code still reads) into failures in CI or on a developer's machine. The two libraries are small, maintained, support current Django and Python, and save us writing the conflict and lint logic ourselves.
