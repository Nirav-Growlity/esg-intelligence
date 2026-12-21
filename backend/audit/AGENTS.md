# audit

The append-only audit log and the sign-in log, and the three screens that read them (audit.md).

## Owns

- `models.py`: `AuditLog` (`audit_log`, kind `org`, `append_only`), `ArchivedAuditLog` (`audit_log_archived`, the same columns plus its archive), `AuditArchive` (`audit_log_archive`, one org's archived financial year), `LoginLog` (`audit_login_log`, kind `identity`).
- Archives (ADR 0027): `years.py` (financial years in Indian time, the three-year hot window), `archiving.py` and `archive_audit_log` (the owner-only move of one org's year), `archived.py` (which archived years a screen reads, the cutoff, the notice), `migrations/0007_archives.py` (the two archive tables) , `migrations/0008_archive_security.py` (the `archive` scope's delete exception and the archive tables' policies) and `0009_archived_agent_client.py` (the agent client column, so archived rows keep every live column).
- `migrations/0002_row_security.py`: the trigger that fills actor, actor kind, impersonator, org and request id from the scope (`0005_agent_client_trigger.py` adds the agent's client id, ADR 0025; `0006_import_scope.py` keeps it), the trigger that refuses UPDATE, DELETE and TRUNCATE, and the RLS policies.
- `writer.py`: `record` (inside the caller's transaction; redacts secrets; caps snapshots at 256 KB; an update that changed nothing writes nothing) and `record_auth_event` (sign-in events; a failure is logged, never raised).
- Reads (`api.py`, under `/api/v1/audit/`): `org/…` (org_admin and owner, own org), `growlity/…` (staff `audit_logs.view`), `admin/…` (staff `admin_logs.view`): list, detail, filter options, and the actor summary on the first two. `visibility.py` holds the D2 visibility rules, `filters.py` the filters and search, `reading.py` the response shapes, `labels.py` the fallback summary words and the export's labels. `export.py`: the CSV and Excel export of Audit Logs and Growlity Audit Logs (`…/export`); Admin Logs has none.

## Invariants

- No code sets the actor or org on a row; the trigger does, from the scope. A row can't be changed or removed by anyone, the owner role included. The one exception to the first rule is the legacy import: in the `import` scope, and only as the table's owner, the trigger keeps the row's own actor, org and time (`migrations/0006_import_scope.py`, ADR 0026).
- Every operation's save writes at least one row (`operations.run_operation` enforces it).
- Staff reads run in platform scope only after the grant check. The D2 rules live only in `visibility.py`: an org never sees staff work or work done through login as; impersonated work is visible only to Super Admin, on Admin Logs. Upload bookkeeping (`module` files, `object_type` uploads) and inbox marks are left off the org screen (ADR 0024); Growlity's log screens show them.
- Snapshots are redacted on write and again on read.
- Rows name their site (`site_name`, deleted and locked sites included).
- A row written for an outside agent carries its OAuth client id (`agent_client_id`): the agent's proposal, or the person's confirm of it (then `request_id` is the proposal id). The screens show the client's name as "via <agent>"; the export's columns are unchanged.
- An export is rate limited (5 a minute per person, in the shared database cache), needs a range of at most 366 days, is a POST (CSRF), writes its own audit row before reading (from the route through `record()`, the one write outside an operation, since an export changes no data and the route takes session sign-in only), and reads at most 100,000 rows through the screen's own visibility and filters. The file is built inside the request: a streamed body would outlive the transaction that holds the RLS scope.
- A row leaves `audit_log` only through `archive_audit_log`: as the schema owner, in the `archive` scope, once its copy sits in `audit_log_archived` under a register row of its org and year. Archived rows and the register are never updated or deleted. Live rows before the viewed org's newest archived year are skipped in every read; archived rows follow live ones in lists and exports under the same visibility and filters. Only Growlity Audit Logs downloads the raw file.
- Question labels arrive with forms (M3).

## Tests

`tests/test_audit_logs.py` (visibility matrix, permissions, filters, detail), `tests/test_audit_export.py` (files, limits, the export's audit row), `tests/test_audit_archiving.py` (the move, its guards, archive isolation), `tests/test_audit_archive_reads.py` (screens, detail, export and download of archived years), and the audit assertions in the operation and sign-in tests.
