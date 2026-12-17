# audit

The append-only audit log and the sign-in log, and the three screens that read them (audit.md).

## Owns

- `models.py`: `AuditLog` (`audit_log`, kind `org`, `append_only`), `LoginLog` (`audit_login_log`, kind `identity`).
- `migrations/0002_row_security.py`: the trigger that fills actor, actor kind, impersonator, org and request id from the scope, the trigger that refuses UPDATE, DELETE and TRUNCATE, and the RLS policies.
- `writer.py`: `record` (inside the caller's transaction; redacts secrets; caps snapshots at 256 KB; an update that changed nothing writes nothing) and `record_auth_event` (sign-in events; a failure is logged, never raised).
- Reads (`api.py`, under `/api/v1/audit/`): `org/…` (org_admin and owner, own org), `growlity/…` (staff `audit_logs.view`), `admin/…` (staff `admin_logs.view`): list, detail, filter options, and the actor summary on the first two. `visibility.py` holds the D2 visibility rules, `filters.py` the filters and search, `reading.py` the response shapes, `labels.py` the fallback summary words.

## Invariants

- No code sets the actor or org on a row; the trigger does, from the scope. A row can't be changed or removed by anyone, the owner role included.
- Every operation's save writes at least one row (`operations.run_operation` enforces it).
- Staff reads run in platform scope only after the grant check. The D2 rules live only in `visibility.py`: an org never sees staff work or work done through login as; impersonated work is visible only to Super Admin, on Admin Logs. Upload bookkeeping (`module` files, `object_type` uploads) and, later, inbox marks are left off the org screen (ADR 0024); Growlity's log screens show them.
- Snapshots are redacted on write and again on read.
- Rows name their site (`site_name`, deleted and locked sites included). Not yet built: export and archives (M9); question labels arrive with forms (M3).

## Tests

`tests/test_audit_logs.py` (visibility matrix, permissions, filters, detail), and the audit assertions in the operation and sign-in tests.
