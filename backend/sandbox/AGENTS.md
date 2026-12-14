# sandbox

Exists only to prove the operation layer end to end in M0: `sandbox.create_note` writes a `Note`, and its dry run shows the would-be result without saving.

**Delete this app** (model, migration, operation, frontend page and tests) when M1 ships its first real operation.

## Owns

- `Note` (`id`, `text` up to 200 characters, `created_at`).
- `sandbox.create_note(text)` returns `{id, text, createdAt, noteCount}`. `id` is null on a dry run. M0 has no users, so anyone may call it, but only where `DEV_ENDPOINTS` is on (development); deployments refuse it.
