# operations

The operation layer: every write in the platform is one `Operation`. The API, the frontend and, from M10, AI agents all call operations and nothing else.

## Owns

- `core.py`: `Actor`, `Context`, `Operation`, `OperationError`, `run_operation`.
- `registry.py`: `@register` marks an operation as reachable over the API.
- `http.py`: `build_api` mounts each registered operation as `POST /api/v1/<module>/<action>?dryRun=` and maps errors to problem+json.

## Writing an operation

1. Put it in `<app>/operations.py` (autodiscovered by `config/api.py`). Name it `"<module>.<action>"` in snake_case.
2. Subclass `Operation[Input, Output]`; both schemas extend `core.schema.Schema` (camelCase on the wire).
3. Override `authorize`. The default denies, so forgetting it fails closed. Checks that need loaded rows (org, site lock) raise `PermissionDenied` from `execute`.
4. Business-rule refusals raise `OperationError(status, type, detail)`.
5. Decorate with `@register`.

## Invariants

- `run_operation` runs authorize and execute in one transaction. A dry run executes for real, then rolls back, and sets a short `lock_timeout` so a preview never stalls a save.
- **Side effects only after commit.** Emails, file writes and job enqueues go through `transaction.on_commit` (Procrastinate jobs through the Django connector on the same connection), so a dry run or a refusal never triggers them. Never call R2, Gotenberg or any HTTP service directly inside `execute`.
- A dry run's output must not contain ids generated inside the rolled-back transaction (return `None`).
- An agent actor can only dry-run. `run_operation` refuses a save from an agent, so no entry point can bypass it.
- The active org and the request id live on `Context`, not `Actor`: a user can belong to several orgs.
- Transaction-scoped Postgres settings go through `SELECT set_config(name, %s, true)` with a parameter, never an f-string. M1 sets the RLS org and the audit actor the same way.
- Every write route checks CSRF. (M1 moves this into Ninja `auth=`, which runs before body validation.)

## Tests

`tests/test_run_operation.py` (the runner against real Postgres) and `tests/test_operation_http.py` (status codes, problem+json, CSRF, `dryRun`, camelCase).
