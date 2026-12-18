# core

Cross-cutting pieces with no domain meaning.

## Owns

- `api.py`: `GET /api/v1/health` (runs `SELECT 1`; 503 when the database is unreachable) and `GET /api/v1/csrf` (sets the `csrftoken` cookie the SPA echoes in `X-CSRFToken`).
- `problems.py`: RFC 9457 `problem_response` and the `Problem` schema. Every API error uses it.
- `middleware.py`: rewrites Django and Ninja 404/405 responses under `/api/` to problem+json.
- `schema.py`: the base `Schema`, snake_case in Python and camelCase on the wire.
- `db.py`: `UUIDv7` (PostgreSQL 18 `uuidv7()`) and `uuidv7_pk()` for primary keys.
- `locale.py`: the 14 locales, `normalize_locale`, and `request_locale(request)`: the `NEXT_LOCALE` cookie, then `app_locale`, then `en` (translations.md); Accept-Language and the profile are never read.
- `messages.py`: `message(key, values, locale=)` formats `messages/<locale>/<namespace>.json` with icu-messageformat. A key or a whole file the locale lacks is read from English; a key English lacks is a `KeyError`. `has(key, locale)` asks the locale's own files only.

## Invariants

- Every model's primary key is `uuidv7_pk()`.
- Every API schema extends `core.schema.Schema`; routers set `by_alias=True`.
- Only the 14 locales are ever turned into a path under `MESSAGES_DIR`; any other locale reads English.
- `tests/test_message_files.py` checks every message file present: no key English lacks, no dot in a key, valid ICU, and the same arguments, choice branches and tags as English (plurals may use the locale's own categories).
