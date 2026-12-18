# 0025 Data migration: export route, ids, the import scope, passwords, staff grants

- Status: accepted
- Date: 2026-12-18
- Decided by: the owner, before M11
- Settles: the M11 plan's questions and the items carried forward to M11 in `docs/adr/README.md`. Amends ADR 0011 (an `import` scope the audit trigger honours for the schema owner). Overrides ADR 0013's default for migrated staff (see 5).

## Context

- M11 moves every organization from today's MySQL database into Postgres. Entries must keep their stored values, and totals must reconcile per org and period with today's app (`docs/build-plan.md`).
- Every table here has UUIDv7 keys; today's have integers. Audit history names actors, orgs and objects by today's ids.
- The audit trigger fills actor, org and time from the request's scope and refuses UPDATE and DELETE for every role (ADR 0011). Imported history must keep its own actor and time.
- Today stores bcrypt hashes and, for older users, unsalted SHA-256 hex (`src/lib/auth.ts:114-149`). bcryptjs reads only the first 72 bytes of a password; an upper-case SHA-256 value never matched.
- ADR 0013 split `emission_factors.view` from `.manage` and `.approve`. Today `view` alone lets staff write factors.

## Options

| Choice | Option | Trade-off |
|---|---|---|
| Export route | **A bridge script in the old repository writes JSON lines (B4)** | Today's own driver reads today's text exactly; one more bridge task |
| | Read MySQL from Django | One tool; a MySQL driver in the stack and type quirks to copy |
| Ids | **Deterministic UUIDv7 from the row's time and a SHA-256 of table and id, kept in `legacy_id_map`** | Re-runs give the same ids; nothing secret is needed |
| | Random ids, map only | A failed run leaves ids that a re-run can't match |
| Audit history | **An `import` scope the trigger honours only for the table owner** | History keeps actor and time; the app role can't use it |
| | Write history through the app's own scope | Every imported row would show the import as its actor |
| New password hashes | **Argon2id (`argon2-cffi`)** | Django's recommended hasher, memory-hard |
| | PBKDF2 (Django default) | No new library; weaker against GPU guessing |
| Legacy hashes | **Verify bcrypt with `bcrypt`, wrap SHA-256 hex in PBKDF2, re-hash at sign-in** | Old passwords keep working; no raw SHA-256 is stored |
| | Force a reset for every user | No legacy code; every user must reset |
| Staff with factor `view` | **Also get `.manage` and `.approve`** | Same reach as today |
| | `view` only | Staff lose writes they have today |

## Decision

1. **Export.** B4 writes the export described in `docs/legacy-export-format.md`, outside every repository, with a manifest of row counts and SHA-256 per table and today's totals in the golden format. Against production it needs the owner's consent and a SELECT-only account.
2. **Ids.** Every imported row gets a UUIDv7 made from its `created_at` (2015-01-01 UTC when missing) and SHA-256 of `esgtech-legacy-id/1`, the table and the old id. `legacy_id_map` keeps the pairs. Rows go in with `ON CONFLICT (id) DO NOTHING`, so a re-run adds nothing.
3. **Import scope.** `app.scope = 'import'` makes the audit trigger keep the row's own actor, actor kind, org, time and request, but only when the current role owns the audited table. `import_legacy` refuses to run as any other role. RLS still applies.
4. **Passwords.** New hashes are Argon2id. A stored bcrypt value is kept as `legacy_bcrypt$<value>` and checked with `bcrypt` on the first 72 bytes, as bcryptjs does. A 64-hex lower-case SHA-256 value is stored wrapped in PBKDF2 and checked by hashing the password with SHA-256 first. Anything else becomes an unusable password (the user resets it). Django re-hashes with Argon2id at the next sign-in.
5. **Staff grants.** Migrated staff with `emission_factors.view` also get `emission_factors.manage` and `emission_factors.approve`. Unknown permission keys are left out and listed.
6. **Cut-over.** One window: writes frozen in the old app, change requests still waiting decided there first (their payloads hold today's ids), then export, import, object copy and reconcile. Each org is imported in its own transaction and refused whole when any row can't be carried over; the report says why, and `--names` maps country and state names the catalog doesn't know.
7. **Reconcile.** `reconcile_legacy` compares each imported entry with its exported row exactly, and the totals engine with today's totals files within ADR 0019's tolerance. Differences the owner accepts go in an exceptions file; an org is done when nothing else is left.
8. **Stored files** keep their keys. `copy_legacy_objects` copies entry files and logos from today's bucket (`LEGACY_STORAGE_*`), reads each copy back and compares its SHA-256.

## Consequences

- `argon2-cffi` and `bcrypt` join the stack table in `AGENTS.md`.
- Imported logo keys must start with the export's environment prefix; another prefix refuses the org.
- Audit archives, and today's archived years in the export, are settled in ADR 0026.
- An imported entry's factor snapshot is today's `info`, copied exactly with `emission`. The separate factor columns (`factor_unit`, `factor_context_key` and the factor-set references) stay empty, because today's rows don't record them. Edits and totals read `info`, so no stored value changes.
