# core

Cross-cutting pieces with no domain meaning.

## Owns

- `api.py`: `GET /api/v1/health` (runs `SELECT 1`; 503 when the database is unreachable) and `GET /api/v1/csrf` (sets the `csrftoken` cookie the SPA echoes in `X-CSRFToken`).
- `problems.py`: RFC 9457 `problem_response` and the `Problem` schema. Every API error uses it.
- `middleware.py`: rewrites Django and Ninja 404/405 responses under `/api/` to problem+json.
- `schema.py`: the base `Schema`, snake_case in Python and camelCase on the wire.
- `db.py`: `UUIDv7` (PostgreSQL 18 `uuidv7()`) and `uuidv7_pk()` for primary keys.

## Invariants

- Every model's primary key is `uuidv7_pk()`.
- Every API schema extends `core.schema.Schema`; routers set `by_alias=True`.
