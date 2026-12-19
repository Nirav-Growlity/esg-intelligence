# legacy

The one-time move from today's app (MySQL, R2) into this one at cut-over (M11, ADR 0025). The export it reads is described in `docs/legacy-export-format.md`.

## Owns

- `models.py`: `IdMap` (`legacy_id_map`, kind `global`): today's table and id to the new UUIDv7, one row per imported or referenced row.
- `ids.py`: deterministic ids. The 48-bit time comes from the row's `created_at` (2015-01-01 UTC when it has none), the rest from SHA-256 of the table and old id, so a re-run gives every row the same id.
- `export.py`: reads and verifies an export folder. `convert.py`: today's text to typed values, as today's readers read them (dual-read JSON, month names, `'null'` emissions, ISO country and state codes); `Refused` when a value can't be carried over.
- `sql.py`: raw `INSERT … ON CONFLICT (id) DO NOTHING`, so `auto_now` fields keep today's times.
- `importer.py` and `import_legacy`: staff and platform rows, then each org in its own transaction (refused whole when any of its rows is refused), then platform history. Writes a report: what came in, what was refused and why, and notes.
- `reconcile.py` and `reconcile_legacy`: each imported row against the export, and the totals engine against today's totals files (ADR 0019 tolerance), with an exceptions file the owner signs off.
- `objects.py` and `copy_legacy_objects`: with `LEGACY_STORAGE_*` unset (the cut-over, ADR 0025 item 8), checks every entry file and logo key is in the app's bucket; set, copies them from that bucket under the same keys, read back and compared.

## Invariants

- `import_legacy` runs only as the schema owner. It writes audit history in the `import` scope, the one scope in which the audit trigger keeps the row's own actor, org and time; the trigger honours it only for the table owner (`audit/migrations/0004_import_scope.py`). RLS still applies: each org's rows are written in that org's scope.
- Entries keep their stored `emission` text, period, approval state, deletion and `info` exactly; `reconcile_legacy` checks each one.
- Passwords are never stored as today's raw values: bcrypt is kept under `legacy_bcrypt$`, SHA-256 hex is wrapped in PBKDF2 (`accounts/hashers.py`); Django re-hashes with Argon2id at the next sign-in.
- Re-running the import adds nothing and changes nothing already imported.
- No export, golden file or report is ever written inside a repository.

## Tests

`tests/test_legacy_import.py`, `tests/test_legacy_reconcile.py`, `tests/test_legacy_objects.py`, `tests/test_legacy_passwords.py`, `tests/test_audit_import_scope.py`, all on the made-up export in `tests/legacy_export.py`.
