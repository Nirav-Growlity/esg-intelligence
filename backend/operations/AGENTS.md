# operations

The operation layer: every write in the platform is one `Operation`. The API, the frontend and, from M10, AI agents all call operations and nothing else.

## Owns

- `core.py`: `Actor`, `Context`, `Operation`, `OperationError`, `run_operation`.
- `registry.py`: `@register` marks an operation as reachable over the API.
- `http.py`: `build_api` mounts each registered operation as `POST /api/v1/<module>/<action>?dryRun=` and maps errors to problem+json.

## Writing an operation

1. Put it in `<app>/operations.py`, or an `<app>/operations/` package whose `__init__` imports its modules (autodiscovered by `config/api.py`). Name it `"<module>.<action>"` in snake_case.
2. Subclass `Operation[Input, Output]`; both schemas extend `core.schema.Schema` (camelCase on the wire).
3. Override `authorize`. The default denies, so forgetting it fails closed. Checks that need loaded rows (org, site lock) raise `PermissionDenied` from `execute`.
4. Business-rule refusals raise `OperationError(status, type, detail)`.
5. Decorate with `@register`.
6. An operation whose input is one uploaded file sets `upload = True` and `max_upload_bytes`; `http.py` mounts it as multipart `file` with no JSON route, refuses a declared length over the cap before CSRF parses the body, and builds the input from `file_name` and `content` (`factors.import_workbook`).
7. An operation whose JSON input also carries one optional file sets `form_file = "<field>"` (a `core.FileIn` field) and `max_upload_bytes`; `http.py` mounts it as multipart `payload` (the JSON object as text) plus an optional `file`. The JSON can never set the file field (`orgs.create`, `orgs.update`).
8. Set `auth = "public"` for the few operations nobody is signed in for (accepting an invitation); they are still CSRF-checked. Set `allowed_while_impersonating = True` only for writes login as may make (stop login as).

## Changing the caller's session

Some saves change the session itself: a password change keeps this session valid, login as switches who it belongs to. They do it in `Operation.after_save(ctx, data, result)`, never in `execute`:

- `run_operation` calls `after_save` after the operation's transaction block succeeded, and never for a dry run. A refused, failed or previewed operation leaves the session exactly as it was.
- An operation that overrides `after_save` can only be saved over HTTP: `run_operation` refuses the save with `PermissionDenied` before `authorize` when `ctx.request` is `None` (a job, an agent), so nothing is written. A dry run is still allowed. `ctx.http_request()` gives the request. `Context.request` is set only by `http.py`.
- `execute` keeps what `after_save` needs on `self` (one operation instance per call).
- `after_save` writes nothing to the database except the session; audit rows belong in `execute`.

## Invariants

- `run_operation` runs authorize and execute in one transaction. A dry run executes for real, then rolls back, and sets a short `lock_timeout` so a preview never stalls a save.
- **Side effects only after commit.** Emails, file writes and job enqueues go through `transaction.on_commit` (Procrastinate jobs through the Django connector on the same connection), so a dry run or a refusal never triggers them. Never call Gotenberg or any other HTTP service directly inside `execute`, except to draw an uploaded SVG logo for its check (`orgs.logo`), since today refuses a bad logo in the same request. Object storage is the one exception, and only for reads: `execute` may sign a link or read an object's details and first bytes (an upload claim checks them before the write keeps the file), never put or delete an object. The one write is local only: with `DEBUG` on, the first signed link creates the RustFS bucket and its CORS rule (`files.storage`).
- A dry run's output must not contain ids generated inside the rolled-back transaction (return `None`).
- An agent can only dry-run. `run_operation` refuses a save when the actor is an agent or the scope's `actor_kind` is `agent` (a bearer token), so no entry point can bypass it. The one exception is an operation with `agent_may_save = True`: only `agents.propose`, which stores a proposal and changes nothing else; `tests/test_agents_tokens.py` pins that set. The block keys on operations, never on the HTTP method.
- `agent_proposable = True` lets an agent propose the operation for a person to confirm (`agents`, ADR 0025). Set it only on an operation whose dry run previews the whole change and whose input carries no file.
- The org and actor come from the scope the HTTP auth set (`tenancy.scope.current()`), not from the input. Staff operations check their grant in `authorize`, then act in one named org with `scoped(current().acting_in(org_id))`.
- Every save writes at least one audit record (`audit.writer.record`); `run_operation` raises if it wrote none.
- Login as is read-only: a save from an impersonated session gets 403 `impersonation_read_only`, unless the operation allows it, the impersonator is Super Admin, or the impersonator holds an active edit-access grant for that org (judged when the request came in, `accounts.principal`).
- A staff write that needs Super Admin approval sets `may_hold = True` and raises `Held` from `execute` (`approvals.holds`). The change request and its audit row commit, nothing else changes, and the route answers 202 `{pending, changeRequestId, detail}`.
- An `OperationError(..., keep_writes=True)` commits what `execute` wrote before raising it; every other error rolls back. A failed approve uses it to put its request back to pending; a batch whose changes each commit on their own today uses it to keep the ones before the failure (`intensity.save_fuel_cv_settings`). Raise it only after `execute` recorded audit, or the runner refuses the save.
- `success_status = 201` for an operation whose save creates what the caller asked for (an access request); the default is 200.
- Transaction-scoped Postgres settings go through `SELECT set_config(name, %s, true)` with a parameter, never an f-string (`tenancy.scope`).
- Every write route checks CSRF, in Ninja `auth=` (`accounts.http_auth`), which runs before body validation.

## Tests

`tests/test_run_operation.py` (the runner against real Postgres, as the app role) and `tests/test_operation_http.py` (status codes, problem+json, CSRF, `dryRun`, camelCase, live session checks), both over the test-only operations in `tests/ops.py`.
