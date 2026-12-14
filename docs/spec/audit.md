# Audit

## Purpose

Append-only activity evidence for the whole product, plus the screens that read it. One table (`audit_logs`) holds every recorded change, export, sign-in event and "login as" event. Three screens read it with different visibility: the organization **Audit Logs** page, the Growlity **Audit Logs** page and the Growlity **Admin Logs** page. Rows older than three financial years move to R2 files and are still readable through the same screens. Separate from this, `login_logs` feeds the "recent login activity" table and Excel export on the Growlity dashboard. All paths are relative to `D:/esgtech-main-dev`. Rule tags D1, D2, D3 are the codebase's own labels.

## Actors and permissions

Platform rules: `_platform/auth-and-permissions.md:116`, `_platform/multi-tenancy.md`. Observed behavior:

|Operation|Org side|Growlity staff|Source|
|---|---|---|---|
|View org Audit Logs (list, detail, filter options, actor summary, export)|Roles `org_admin` and `owner` only (compared case-insensitively), with a numeric non-zero `org_id` (D1). `manager`, `user` get 403 "You don't have access to audit logs". No session gives 401 "Unauthorized".|Not available. Role `admin` is redirected to `/admin/audit-logs`.|`src/models/log-models/auditAccess.ts:4`, `src/models/log-models/auditAccess.ts:7`, `src/models/log-models/auditAccess.ts:11`, `src/app/(user)/audit-logs/page.tsx:16`|
|View Growlity Audit Logs (list, detail, filter options, actor summary, export, archive download)|—|Permission `audit_logs.view`. Default for the `admin` platform role. `admin_user` lacks it. `super_admin` holds every key.|`src/app/api/admin/audit-logs/route.ts:9`, `src/types/admin-access.ts:49`, `src/types/admin-access.ts:65`|
|View Admin Logs (list, detail, filter options)|—|Permission `admin_logs.view`. Not in either default role, so in practice Super Admin unless granted per user. Platform doc table: `_platform/auth-and-permissions.md:39`.|`src/app/api/admin/admin-logs/route.ts:9`, `src/types/admin-access.ts:21`, `src/app/admin/admin-logs/layout.tsx:4`|
|Admin page gate|—|Layout redirects to `/login` (401) or `/admin/access-denied`.|`src/models/user-models/AdminAccess.ts:106`|
|View login activity (dashboard table and export)|—|Permission `dashboard.view`.|`src/app/api/admin/dashboard/login-activity/route.ts:33`|
|Create / edit / delete audit rows|Nobody through the UI. No route edits or deletes a row. MySQL triggers reject UPDATE for every user and DELETE for every user except `root`.|Same. Only the archive script (root connection) deletes.|`src/scripts/migrate/run-audit-log-migrations.ts:26`, `src/scripts/archive-audit-logs.ts:7`|
|Approve|Not applicable.|Not applicable.|—|

- Four overlapping views, no row is ever visible to the org that is staff-made or impersonated (D2). Matrix of who sees a row:

|Row|Org Audit Logs|Growlity Audit Logs|Admin Logs (non-super)|Admin Logs (super_admin)|
|---|---|---|---|---|
|Org user acts normally|yes|yes|no|no|
|Staff user acts (`action_by` has `admin_role_id`)|no|no|yes|yes|
|Staff "logs in as" org user and acts (`impersonated_by` = staff)|no|no|no|yes|
|Platform row (`org_id` NULL) by non-staff|no|yes|no|no|

  Sources: `src/models/log-models/queryAuditLogs.ts:70`, `src/models/log-models/queryAuditLogs.ts:82`, `src/models/log-models/queryAuditLogs.ts:129`, `src/app/api/admin/admin-logs/route.ts:20`.
- Org scope also excludes `action_role` in `super_admin, admin, admin_user`, any row with `impersonated_by`, and any `action_by` whose `users.role = 'admin'`, because older code labelled some staff actions with an org role. `src/models/log-models/queryAuditLogs.ts:11`, `src/models/log-models/queryAuditLogs.ts:74`.
- Org routes ignore the `org_id` and `platform_only` query params. The org id always comes from the session. `src/app/api/user/audit-logs/route.ts:17`.
- Raw archive files hold every row including Growlity's, so only the Growlity route downloads them. `src/app/api/admin/audit-logs/archives/[archiveId]/route.ts:9`.
- IP address, request id column in export, raw stored JSON tab are Growlity-only (see Screens and Exports).

## Data

Platform schema: `_platform/data-model.md:353` (`audit_logs`), `_platform/data-model.md:325` (`audit_log_archives`), `_platform/data-model.md:615` (`login_logs`). Types: `src/db/db-types.ts:293`, `src/db/db-types.ts:307`, `src/db/db-types.ts:1386`.

### `audit_logs`

|Field|Type|Required|Rule|Source|
|---|---|---|---|---|
|`id`|int, auto|yes|Tie-break for ordering|`src/db/db-types.ts:315`|
|`action`|string|yes|Free text, not an enum. Known values seen: `insert`, `create`, `update`, `delete`, `restore`, `export`, `logout`, `login_failed`, `password_reset_request`, `password_reset`, `impersonate_start`, `impersonate_stop`. Revision history filters on exact strings, so existing ones must not be renamed.|`src/types/audit.ts:21`, `src/services/kpi-monitoring/kpi-tracking-repository.ts:47`, `src/lib/auth.ts:199`, `src/lib/auth.ts:274`, `src/lib/auth.ts:290`, `src/lib/auth.ts:309`, `src/lib/auth.ts:327`, `src/lib/auth.ts:343`|
|`action_at`|datetime (stored UTC)|yes, DB default|Shown in IST|`src/models/log-models/queryAuditLogs.ts:650`|
|`action_by`|int|yes|Actor user id. `0` for survey respondents, scheduled jobs, unknown email on failed sign-in|`src/models/log-models/getAuditActor.ts:62`, `src/models/log-models/getAuditActor.ts:77`, `src/models/log-models/getAuditActor.ts:91`|
|`action_role`|string|yes|Role at the time. Staff rows carry the platform role key. `system`, `stakeholder`, `unknown` also occur|`src/models/log-models/getAuditActor.ts:37`, `src/models/log-models/getAuditActor.ts:66`|
|`actor_name`, `actor_email`|string, null|no|Copied at write time. Old rows without a name fall back to the user's current name, then `User #id`|`src/models/log-models/recordAudit.ts:54`, `src/models/log-models/queryAuditLogs.ts:268`|
|`impersonated_by`|int, null|no|Staff user id when the actor was a "login as" session|`src/models/log-models/getAuditActor.ts:24`|
|`module`|string, null|no|`ghg, esg_dm, esg_score, approvals, materiality, emission_factors, organization, platform_users, admin, operational_metrics, org_users, roles, ai_knowledge, auth, supplier_assessment, kpi_monitoring` (the last is new on main-dev; label "KPI Monitoring")|`src/types/audit.ts:1`, `src/utils/audit/labels.ts:70`|
|`object_type`, `object_id`|string, int|yes|The record changed. `object_id` 0 for exports and unknown accounts|`src/app/api/admin/audit-logs/export/route.ts:35`|
|`org_id`|int, null|no|NULL means a platform row|`src/models/log-models/queryAuditLogs.ts:88`|
|`site_id`, `ques_code`, `period_start`|int, string, date|no|Reporting context. `period_start` is the reporting month or FY start, not the change time|`src/types/audit.ts:27`|
|`summary`|string|no|Cut to 500 characters at write. Rows with `source = legacy` or no summary get a generated sentence|`src/models/log-models/recordAudit.ts:51`, `src/models/log-models/queryAuditLogs.ts:273`|
|`changed_fields`|JSON array, null|no|Only stored when both `before` and `after` exist and something changed. `_meta` is never listed|`src/models/log-models/recordAudit.ts:10`, `src/models/log-models/recordAudit.ts:53`|
|`old_data`, `new_data`|JSON text, null|no|Redacted, size-capped snapshots|`src/models/log-models/recordAudit.ts:16`|
|`source`|string, null|no|Writer default `web`. Allowed on write: `web, bulk_import, system, script`. UI also knows `legacy`|`src/types/audit.ts:7`, `src/models/log-models/recordAudit.ts:57`, `src/components/audit-logs/AuditLogFilters.tsx:58`|
|`request_id`|string(36), null|no|One id per request. Rows saved together share it|`src/models/log-models/getAuditActor.ts:41`|
|`ip_address`, `user_agent`|string, null|no|IP cut to 45, user agent cut to 255. IP from `x-real-ip`, else first `x-forwarded-for`|`src/models/log-models/getAuditActor.ts:13`|

### `audit_log_archives`

One row per org (or `platform` when `org_id` NULL) per FY: `org_id`, `fy_start` (1 April of start year), `fy_label` (`FY2023-24`), `r2_key`, `row_count`, `min_id`, `max_id`, `size_bytes`, `sha256`, `archived_at`. Unique on `(org_id, fy_start)`. `src/scripts/archive-audit-logs.ts:163`, `_platform/data-model.md:350`. Archive file: gzip JSON lines, one line per `audit_logs` row with every column, `period_start` as `YYYY-MM-DD`. Key `<env>/audit-archive/<orgId|platform>/<FY label>.jsonl.gz`. `src/scripts/archive-audit-logs.ts:97`, `src/utils/audit/archive.ts:31`.

### `login_logs`

`id`, `user_id`, `device`, `browser`, `ip_address`, `ip_check` (JSON from an IP lookup), `created_at`, `updated_at`. No org column and no delete code. `src/db/db-types.ts:1386`, `_platform/data-model.md:621`.

## Operations

All list, detail, summary and options routes are GET. Responses use `commonResponse` unless noted. Failure inside `catch` returns a generic message with no status code set, and `commonResponse` turns an error without a status code into HTTP 500 (`src/utils/response-format.tsx:26`, `src/utils/response-format.tsx:30`), e.g. "Failed to load audit logs" (`src/app/api/user/audit-logs/route.ts:25`), "Failed to export audit logs" (`src/app/api/user/audit-logs/export/route.ts:40`), "Failed to load audit log details" (`src/app/api/user/audit-logs/[id]/route.ts:59`).

### O1. Write an audit row (`recordAudit`)

- Trigger: every module's business write. Called with the same DB executor as the business write.
- Inputs: actor (`userId, role, name, email, impersonatedBy, requestId, ip, userAgent`), one or many entries (`action, module, objectType, objectId, orgId, siteId?, quesCode?, periodStart?, summary, before?, after?, source?`). `src/types/audit.ts:9`.
- Ordered rules:
  1. Changed fields are diffed before redaction, so a changed email still shows. `src/models/log-models/recordAudit.ts:35`.
  2. An `update` with zero changed fields writes nothing. `src/models/log-models/recordAudit.ts:38`.
  3. `changed_fields` is NULL unless both snapshots exist and something changed. `src/models/log-models/recordAudit.ts:53`.
  4. Snapshots are redacted (see Redaction), then serialized. Over 256 KB: `{_truncated:true,size,changed:{only changed keys}}`. If that is still over 256 KB: `{_truncated:true,size}`. `src/models/log-models/recordAudit.ts:19`, `src/models/log-models/recordAudit.ts:22`, `src/utils/audit-log.ts:5`.
  5. Rows insert in one statement. No catch: a failed audit write fails the business transaction. `src/models/log-models/recordAudit.ts:30`.
- KPI Monitoring writers (new on main-dev) use module `kpi_monitoring` with object types `kpi_scope_settings` (monitoring setup, "KPI monitoring setup"), `kpi_tracking` (KPI selected, restored or deselected, "KPI"), `kpi_custom` (create, update, delete, "Custom KPI") and `kpi_custom_values` ("Custom KPI value"), written through the same `recordAudit`. `src/services/kpi-monitoring/kpi-configuration-service.ts:492`, `src/services/kpi-monitoring/kpi-custom-repository.ts:142`, `src/services/kpi-monitoring/kpi-custom-values-repository.ts:129`, `src/services/kpi-monitoring/kpi-scope-settings-repository.ts:113`, `src/services/kpi-monitoring/kpi-tracking-repository.ts:47`, `src/utils/audit/labels.ts:105`.
- Actor builders: signed-in user (reads impersonation from session, falls back to the session row) `src/models/log-models/getAuditActor.ts:17`; admin context `:47`; sign-in/reset events (user 0, role `unknown`, typed email when no account) `:58`; scheduled jobs (user 0, role `system`) `:75`; survey respondents (user 0, role `stakeholder`, email "Anonymous respondent" when none) `:89`.

### O2. Record sign-in events

- Events and summaries: `logout` "Signed out" (logged before the session is deleted); `login_failed` "Failed sign-in for <email>" with `after:{reason}`; `password_reset_request` ("Requested a password reset link" or "Password reset requested for unknown email <email>"); `password_reset` "Reset password from the emailed link" (user looked up before the token is deleted); `impersonate_start`, `impersonate_stop` ("Stopped "login as" <name>"). Module `auth`, object type `users`. `src/lib/auth.ts:187`, `src/lib/auth.ts:264`, `src/lib/auth.ts:326`, `src/lib/auth.ts:342`.
- Unlike O1, a failure is caught and logged, never blocking sign-in or sign-out. `src/lib/auth.ts:33`.
- "Login as" start is refused with 403 "You are not allowed to log in as this user" unless the caller is not already impersonating and holds `organizations.context_switch`. `src/lib/auth.ts:208`.
- No lockout or attempt counter exists; failures are only audited. `_platform/auth-and-permissions.md:64`.

### O3. List audit rows

- Routes: `GET /api/user/audit-logs`, `GET /api/admin/audit-logs`, `GET /api/admin/admin-logs`. `src/app/api/user/audit-logs/route.ts:7`, `src/app/api/admin/audit-logs/route.ts:7`, `src/app/api/admin/admin-logs/route.ts:7`.
- Inputs (query string, all optional): `page` (1..100000, default 1), `limit` (1..100, default 20), repeated `module`, `action`, `source`, `ques_code` (each item 1..60 chars after trim, max 50 items), repeated `site_id` (positive ints, max 50), repeated `actor_id` (`me`, or int ≥ 0, max 50), `object_type` (≤60), `object_id` (positive int), `from`, `to`, `period_from`, `period_to`, `changed_field` (≤100), `q` (≤200), `request_id` (≤36), `org_id` (positive int, platform routes only), `platform_only=1`. `src/utils/audit/params.ts:17`.
- Validations and messages: first schema issue returns 400 `Invalid <field path>: <zod message>`; `from` later than `to` returns 400 "from must be before to". `src/utils/audit/params.ts:54`, `src/utils/audit/params.ts:58`.
- Date rules: `from`/`to` accept `YYYY-MM-DD` (IST day: `from` = 00:00:00+05:30, `to` = 23:59:59+05:30, both inclusive) or a full ISO datetime with offset. `period_from/to` are plain dates compared to `period_start` as local dates. `actor_id=me` becomes the viewer's id. `src/utils/audit/params.ts:3`, `src/utils/audit/params.ts:9`, `src/utils/audit/params.ts:73`.
- Ordered rules:
  1. Authorize (see Actors). 
  2. Scope: org scope or platform scope (matrix above). `platform_only=1` keeps `org_id IS NULL`; else `org_id` narrows; else all orgs. `src/models/log-models/queryAuditLogs.ts:88`.
  3. Apply filters: `IN` for module, action, source, ques_code, site; actor matches `action_by`, and on Admin Logs also `impersonated_by`; `action_at >= from`, `<= to`; `request_id`, `object_type`, `object_id` equal; `period_start` bounds; `changed_field` via `JSON_CONTAINS(changed_fields, JSON_QUOTE(x))`. `src/models/log-models/queryAuditLogs.ts:105`.
  4. Search `q`: all digits means `object_id = q`. Else operator characters `+ - < > ( ) ~ * " @` are replaced by spaces; words of 3+ characters become FULLTEXT prefix terms (`+word*`) over `summary, actor_name` in boolean mode, all required; shorter words match `summary LIKE %word%` with `\ % _` escaped. `src/models/log-models/queryAuditLogs.ts:93`, `src/models/log-models/queryAuditLogs.ts:137`.
  5. Order `action_at DESC, id DESC`, `LIMIT/OFFSET` from page. `src/models/log-models/queryAuditLogs.ts:186`.
  6. Archived years are appended after live rows (see Calculations, Archive).
  7. Label rows: question name per record type (GHG `questions`, ESG score `esg_questions`, ESG-DM `esg_data_management_sections`; falls back to a humanized code), actor name fallback, impersonator name and role, summary fallback. `src/models/log-models/queryAuditLogs.ts:257`.
- Result: `{rows[], total, archive:{years[{id,label,start_year}], showing[], notice}}`, message "Audit logs loaded" or "Admin logs loaded". Row fields: id, action, action_at (ISO), module, object_type, object_id, org_id, site_id, site_name, org_name, summary, changed_fields, actor_id, actor_name, actor_role, impersonated_by, impersonator_name, impersonator_role, source, request_id, ques_code, ques_label, period_start, archive_id. No IP in list rows. `src/models/log-models/queryAuditLogs.ts:283`.
- No rate limit on list.

### O4. Row detail

- Routes: `GET /api/user/audit-logs/[id]`, `GET /api/admin/audit-logs/[id]`, `GET /api/admin/admin-logs/[id]`. Optional `archive_id` reads the row from that archive file. `src/app/api/user/audit-logs/[id]/route.ts:10`, `src/app/api/admin/audit-logs/[id]/route.ts:11`, `src/app/api/admin/admin-logs/[id]/route.ts:8`.
- Validations: org route 400 "Invalid audit log ID" for non-positive id or bad `archive_id`. Admin routes return `{error}` JSON, 400 "Invalid id" (and "download must be either 'old' or 'new'"). Rate limit 180 per 60 s per user: 429 "Too many requests" (admin variants add `retry_after`). `src/app/api/user/audit-logs/[id]/route.ts:22`, `src/app/api/user/audit-logs/[id]/route.ts:26`, `src/app/api/admin/audit-logs/[id]/route.ts:38`, `src/app/api/admin/audit-logs/[id]/route.ts:44`.
- Rules: the row must be inside the caller's scope, otherwise 404 "Audit log not found" (same for another org's id, so ids do not leak). Archived row: org caller reaches only archives with its `org_id` and the same visibility filter. Admin Logs additionally requires the actor or the impersonator to hold a platform role, else 404 "Admin log not found". Live rows before the archive cutoff are ignored. `src/models/log-models/queryAuditLogs.ts:462`, `src/models/log-models/queryAuditLogs.ts:488`, `src/app/api/admin/admin-logs/[id]/route.ts:32`.
- Result: row with actor, impersonator, `ip_address`, `user_agent`, `old_data` and `new_data` snapshots (`{data, preview, truncated, size}`), plus `form_labels` for GHG forms (org and Growlity audit routes only). The org route sets `ip_address` to null. `src/utils/audit-log.ts:58`, `src/app/api/user/audit-logs/[id]/route.ts:55`.
- Snapshot read rule: parse, redact again, pretty-print; over 256 KB returns `data:null` and a 256 KB `preview` with `truncated:true`. The read-time size is measured on the pretty-printed (2-space indent) JSON, while the write-time cap measures compact JSON, so a snapshot stored whole can still be shown truncated. A stored value that is not valid JSON is returned as plain text. `src/utils/audit-log.ts:7`, `src/utils/audit-log.ts:28`, `src/utils/audit-log.ts:30`, `src/utils/audit-log.ts:33`.

### O5. Download snapshot

- Same routes with `download=old|new`. Returns the redacted pretty JSON as an attachment (`activity-log-<id>-<old|new>.json` for org, `audit-log-<id>-…` for Growlity audit, `admin-log-<id>-…` for admin logs). 404 "No <old|new> snapshot available" (org) or "Snapshot not available for download" (admin) when empty. Full size, not the 256 KB preview. `src/utils/audit-log.ts:102`, `src/app/api/user/audit-logs/[id]/route.ts:37`.

### O6. Filter options

- Routes: `GET /api/user/audit-logs/filter-options`, `GET /api/admin/audit-logs/filter-options`, `GET /api/admin/admin-logs/filter-options`. Inputs: `from`, `to`, `object_type`, `module`, `org_id`, `platform_only`. Same scope rules as the list (Admin Logs passes `platformActorsOnly`). `src/app/api/admin/audit-logs/filter-options/route.ts:17`, `src/app/api/admin/admin-logs/filter-options/route.ts:17`.
- Result: `modules`, `actions`, `actors`, `sites`, `questions`, `organizations`, each with counts, built from live MySQL rows only. The module list ignores the picked module; the others narrow to it. `src/models/log-models/queryAuditLogs.ts:546`.
- Rules: for a platform viewer with no org picked, no platform-only, no object type, the actor, site and question lists are empty (the admin must pick an org first). Organizations list is every org with activity regardless of the pick. Actor name `Survey respondents` for id 0, `User #id` as last fallback; an impersonating staff member is added as an actor. Questions are merged per module and sorted GHG, ESG-DM, ESG score then count. `src/models/log-models/queryAuditLogs.ts:555`, `src/models/log-models/queryAuditLogs.ts:599`, `src/models/log-models/queryAuditLogs.ts:631`.

### O7. Actor activity summary

- Routes: `GET /api/user/audit-logs/actors/[userId]/summary`, `GET /api/admin/audit-logs/actors/[userId]/summary`. `userId` is an int ≥ 0 or `me`; otherwise 400 "Invalid user". Uses `from`, `to`, `module`. No rows gives 404 "No activity for this person". Not offered for Admin Logs (screen sets `canViewPeople` false). `src/app/api/user/audit-logs/actors/[userId]/summary/route.ts:14`, `src/app/api/admin/audit-logs/actors/[userId]/summary/route.ts:16`.
- Result: `actor{id,name,role,last_active_at}`, `totals[{module,action,count}]`, `by_day[{day,count}]`, `top_sites` (5, by count). Days are counted in IST. When the latest row was made while impersonating, the name and role come from the staff member. `src/models/log-models/queryAuditLogs.ts:646`.

### O8. Export

- Routes: `GET /api/user/audit-logs/export`, `GET /api/admin/audit-logs/export`. No export route exists for Admin Logs. `format=csv|xlsx` (default csv) plus every list filter.
- Validations: rate limit 5 exports per 60 s per user, 429 "Too many exports, try again in a minute". Filter errors as O3. 400 "Pick a from and to date to export" when either is missing; 400 "Export at most 1 year at a time" when `to - from` exceeds 366 days. `src/app/api/user/audit-logs/export/route.ts:16`, `src/models/log-models/exportAuditLogs.ts:24`.
- Ordered rules: authorize, rate limit, parse, range check, write an audit row (`action:export`, `module:admin`, `objectType:audit_logs`, `objectId:0`, summary "Exported the audit log as CSV|XLSX", `after:{format, filters[, platformOnly]}`, `orgId` = viewer org, or the picked org / NULL for Growlity), then stream. The export row is written before streaming starts. `src/app/api/user/audit-logs/export/route.ts:27`, `src/app/api/admin/audit-logs/export/route.ts:32`.
- Walks the table with a keyset cursor (`action_at`, `id`), 1000 rows per page, stops at 100,000 rows, then appends archived rows up to the same cap (archived rows are added only when the live rows did not already reach the cap and the range overlaps an archived year; a failure mid-stream destroys the XLSX stream). XLSX responds with `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`. `src/models/log-models/queryAuditLogs.ts:528`, `src/models/log-models/queryAuditLogs.ts:540`, `src/models/log-models/queryAuditLogs.ts:542`, `src/models/log-models/exportAuditLogs.ts:7`, `src/models/log-models/exportAuditLogs.ts:80`, `src/models/log-models/exportAuditLogs.ts:97`.
- Format details under Reports and exports.

### O9. Download an archive file (Growlity only)

- `GET /api/admin/audit-logs/archives/[archiveId]`, permission `audit_logs.view`. 400 "Invalid archive ID" for non-positive integer, 404 "Archive not found". Writes an audit row (`export`, module `admin`, object type `audit_log_archives`, summary "Downloaded archived audit log <FY> (<org name | platform | org #id>)"). Returns `{url, sha256}` where `url` is a 15-minute signed R2 link with attachment name `audit-log-<orgId|platform>-<FY>.jsonl.gz`. Message "Download ready". `src/app/api/admin/audit-logs/archives/[archiveId]/route.ts:17`, `src/app/api/admin/audit-logs/archives/[archiveId]/route.ts:31`, `src/app/api/admin/audit-logs/archives/[archiveId]/route.ts:41`.

### O10. Archive a financial year (operator script)

- Trigger: manual run, not scheduled. `bun run src/scripts/archive-audit-logs.ts --fy <startYear> [--org <id>|platform] [--dry-run]`. `src/scripts/archive-audit-logs.ts:13`, `_platform/jobs-and-schedules.md`.
- Validations: `--fy` must be an integer ("Pass the FY start year…"); FY must be older than the 3 hot FYs; outside the local environment the process timezone must be UTC; `--org` must be a positive id or `platform`. `src/scripts/archive-audit-logs.ts:37`, `src/scripts/archive-audit-logs.ts:42`, `src/scripts/archive-audit-logs.ts:47`, `src/scripts/archive-audit-logs.ts:53`.
- Ordered rules per org: skip with "archive <FY> first" when an older FY of that org still has rows (oldest first); if no register row for the FY, read rows with `action_at` in the FY window in batches of 5000 by id, build the gzip file, upload, download it again and compare sha256 and line count, insert the register row; then delete rows of that org and window, between the register's `min_id` and `max_id`, 5000 at a time with a 200 ms pause; log how many remain. Rerunning after a crash skips the upload when the register row exists and only finishes the delete. Dry run writes the file to a temp folder, verifies it, changes nothing. After any delete it runs `ANALYZE TABLE audit_logs`. `src/scripts/archive-audit-logs.ts:72`, `src/scripts/archive-audit-logs.ts:134`, `src/scripts/archive-audit-logs.ts:119`, `src/scripts/archive-audit-logs.ts:198`.
- Without `--org` the orgs processed are every distinct `org_id` (including NULL = `platform`) with rows in the FY window. Each org runs in its own try/catch: a failure is logged as "org <id|platform>: failed" and the loop continues, and the process always exits 0, so a partly failed run is not visible from the exit code. Output "Done. Run OPTIMIZE TABLE audit_logs off-peak" follows the `ANALYZE TABLE`. `src/scripts/archive-audit-logs.ts:66`, `src/scripts/archive-audit-logs.ts:190`, `src/scripts/archive-audit-logs.ts:196`, `src/scripts/archive-audit-logs.ts:200`, `src/scripts/archive-audit-logs.ts:202`.
- Delete needs a root DB connection (`AUDIT_ARCHIVE_DATABASE_URL`, kept on the operator machine). With the app DB user it stops at the delete, which the trigger blocks. `src/scripts/archive-audit-logs.ts:7`.

### O11. Record a login (`login_logs`)

- Trigger: after any new session except "login as" start and stop. Runs detached from the response; any error is only logged. Stores `user_id`, `device` (`<vendor> <model>` when the user agent has a vendor, else empty; a vendor without a model stores the text "<vendor> undefined", `src/lib/auth.ts:357`), `browser` (validated `x-client-browser` header, else parsed user agent name), `ip_address`, `ip_check` (JSON of an IP details lookup, `null` serialized when no IP). `src/lib/auth.ts:352`, `src/lib/auth.ts:371`.
- IP rule: trimmed; empty or all zeros after removing `.` and `:` becomes NULL; in development a missing IP becomes `127.0.0.1`. `src/lib/auth.ts:17`, `src/lib/auth.ts:365`.

### O12. List and export login activity

- Dashboard table: `getRecentCreatedDetail` returns the five newest organizations, ten newest sites, ten newest users and a login page. Login page size default 10, clamped 1..100; page below 1 becomes 1 and a page past the last becomes the last. Rows ordered `created_at DESC, id DESC`, left-joined to users (name, email, deleted flag). `src/models/admin-models/GetRecentCreatedDetail.tsx:3`, `src/models/admin-models/GetRecentCreatedDetail.tsx:56`, `src/models/admin-models/GetRecentCreatedDetail.tsx:155`.
- Export route `GET /api/admin/dashboard/login-activity?from&to`: dates must be `YYYY-MM-DD` and real calendar dates (else 400 "Invalid from date" / "Invalid to date"); `from` after `to` gives 400 "From date must be before or equal to To date". The range is `created_at >= from 00:00 UTC` and `< to + 1 day` (UTC). Returns every matching row, no paging or cap. `src/app/api/admin/dashboard/login-activity/route.ts:8`, `src/app/api/admin/dashboard/login-activity/route.ts:43`, `src/app/api/admin/dashboard/login-activity/route.ts:76`, `src/models/admin-models/GetRecentCreatedDetail.tsx:19`.

## Calculations

### Redaction

A key is replaced by the string `[REDACTED]` when its lowercase form equals one of `password`, `token`, `otp`, `secret`, `file_url_signed`, `email`. Exact match only, applied at every depth of objects and arrays. `src/utils/redaction.ts:1`, `src/utils/redaction.ts:18`, `src/utils/redaction.ts:22`. Applied when writing a snapshot (`src/models/log-models/recordAudit.ts:19`) and again when reading or downloading one (`src/utils/audit-log.ts:29`, `src/utils/audit-log.ts:108`).
Example: `{"email":"a@x.com","accessToken":"t1","token":"t2","nested":{"OTP":"123456"}}` becomes `{"email":"[REDACTED]","accessToken":"t1","token":"[REDACTED]","nested":{"OTP":"[REDACTED]"}}`. `accessToken` is not masked.

### Snapshot size cap

Limit 256 KB = 262,144 bytes of the JSON string. Example: a redacted `after` of 300,000 bytes with changed field `consumption` (40 bytes) is stored as `{"_truncated":true,"size":300000,"changed":{"consumption":…}}`. If `changed` itself exceeds the limit: `{"_truncated":true,"size":300000}`. `src/models/log-models/recordAudit.ts:16`.

### Financial year window and hot window

FY runs 1 April to 31 March in IST: `start = <Y>-04-01T00:00:00+05:30`, `end = <Y+1>-04-01T00:00:00+05:30`, label `FY<Y>-<yy of Y+1>`. `fyOf(date)` = IST year if IST month ≥ April, else year − 1. Hot window start year = `fyOf(now) − 2` (3 FYs kept in MySQL, D3). `src/utils/audit/archive.ts:5`, `src/utils/audit/archive.ts:9`, `src/utils/audit/archive.ts:18`, `src/utils/audit/archive.ts:23`.
Example, today 2026-12-12: `fyOf` = 2026, hot start = 2024. FY2023-24 (`--fy 2023`) may be archived. `--fy 2024` is refused. `src/scripts/archive-audit-logs.ts:42`.

### Archive cutoff and paging

- Archives of the viewed org (or `platform`) are read from the register, newest FY first. Cutoff = end of the newest archived FY. Live rows with `action_at` before the cutoff are skipped in every query, so rows left by a crashed run never show twice. `src/models/log-models/queryAuditLogs.ts:316`, `src/models/log-models/queryAuditLogs.ts:325`, `src/models/log-models/queryAuditLogs.ts:128`.
- Archive files are read only when `from` is set and earlier than the cutoff, and the span `to − from` (`to` defaults to now) is at most 366 days; otherwise `notice` is `range`. A platform viewer with no org or platform-only pick gets `notice = org` when `from` is older than the hot window and any archive exists. Only archives whose FY window overlaps `[from, to]` are read. `src/models/log-models/queryAuditLogs.ts:330`.
- Archived lines get the same visibility rules and filters in memory (including the search rule), sorted `action_at DESC, id DESC`. The last 8 parsed files are cached per server instance, keyed by R2 key and sha256. `src/models/log-models/queryAuditLogs.ts:379`, `src/models/log-models/readArchivedAuditLogs.ts:12`.
- Page assembly: `liveTotal` = count of live rows after filters; `start = max(0, (page−1)·limit − liveTotal)`; rows = live page rows + `archived.slice(start, start + limit − liveRows)`; `total = liveTotal + archived.length`. `src/models/log-models/queryAuditLogs.ts:512`.
  Example: `liveTotal=45`, `limit=20`. Page 3: 5 live rows (offset 40) + archived `slice(0,15)`. Page 4: 0 live rows, `start=15`, archived `slice(15,35)`.

### Day grouping

Actor summary day = `DATE_FORMAT(action_at + 330 minutes, '%Y-%m-%d')`. Example: `2026-12-11 19:00 UTC` counts on `2026-12-12`. `src/models/log-models/queryAuditLogs.ts:650`.

## Screens

Shared explorer component for all three audit screens. `src/components/audit-logs/AuditLogExplorer.tsx:62`.

|Screen|Route|Access|Differences|Source|
|---|---|---|---|---|
|Org Audit Logs|`/audit-logs`|Signed-in org user. Role `admin` is redirected to `/admin/audit-logs`. Others without D1 roles see a single text message "Only organization admins and owners can see the audit log." (no explorer).|Page title and subtitle, API base `/api/user/audit-logs`. No organization column, no IP, no raw tab, no archive download.|`src/app/(user)/audit-logs/page.tsx:7`|
|Growlity Audit Logs|`/admin/audit-logs`|`audit_logs.view`|Organization column and filter, IP and Advanced tab, archive download links, export, person panel.|`src/app/admin/audit-logs/page.tsx:5`, `src/app/admin/audit-logs/layout.tsx:4`|
|Admin Logs|`/admin/admin-logs`|`admin_logs.view`|Same explorer with export off and person panel off. Organization column, IP and Advanced tab on.|`src/app/admin/admin-logs/page.tsx:5`|
|Dashboard login activity|`/admin/dashboard`|`dashboard.view`|Paged recent-logins table with from/to date range and Excel export.|`src/app/admin/dashboard/layout.tsx:4`, `src/app/admin/dashboard/Dashboard.tsx:179`|

Explorer content:

- Quick views (tabs): All activity (clears all filters except dates), My activity (`actor_id=me`), Deletes (`action=delete`), Approvals & rejections (`module=approvals`), Bulk imports (`source=bulk_import`). Hidden when the module is locked. `src/components/audit-logs/AuditLogExplorer.tsx:21`.
- Filters (URL equals API names, so a filtered view is a shareable link): search box (300 ms debounce), date range presets, Organization (single pick, Growlity only), Person (hidden for Growlity until an org is picked), Module, Action (old and new action strings with the same label are merged into one option), Site (only when sites exist), More filters (Question grouped by module, Reporting period month pickers mapped to the first of the month, Changed field, Source, Record type with record id), Export menu (CSV file, Excel file). Active filters show as removable chips with "Clear all". `src/components/audit-logs/AuditLogFilters.tsx:15`, `src/components/audit-logs/AuditLogFilters.tsx:190`, `src/components/audit-logs/AuditLogFilters.tsx:370`.
- Table columns: When (relative, full IST time on hover), Who (name, role, "via Growlity support", or the staff member plus "as <org user> in <org>"), Action (colored dot plus label), Summary (2 lines) with module, question and Auto or Bulk import tags, Organization (Growlity), Site, Changed (up to 4 field links, then "+N more"). Clicking a tag adds that filter. Rows saved by the same adjacent `request_id` fold into one expandable line, labelled "Bulk import · N entries" or "<first summary> and N more"; expanding the last group on a page loads up to 100 rows of that request. Page size 20 with pagination. `src/components/audit-logs/AuditLogTable.tsx:94`, `src/components/audit-logs/AuditLogTable.tsx:123`, `src/components/audit-logs/AuditLogExplorer.tsx:18`, `src/components/audit-logs/AuditLogExplorer.tsx:204`.
- Archive note: shows "Older years are archived. Pick an organization to see them." (notice `org`), "Archived years can be viewed 1 year at a time. Pick one:" with FY links that set `from` and `to` to the FY dates (notice `range`), "Showing archived data (<FYs>). It may take a few seconds to load." with a "Download raw file <FY>" link for Growlity views, or "Earlier history may be archived. View <FYs>" when filtering by `object_id` with no `from`. `src/components/audit-logs/ArchivedNote.tsx:49`.
- Detail drawer: opens on row click and loads O4. Shows old and new snapshots with copy and download, truncation notice "Preview truncated at 256 KB (download full JSON)", "show the whole record" (clears filters, sets `object_type`/`object_id`) and "show saved together" (sets `request_id`). Growlity views add the IP address and an Advanced tab. `src/components/audit-logs/AuditLogDetailDrawer.tsx:78`, `src/components/audit-logs/AuditLogDetailDrawer.tsx:273`, `src/components/audit-logs/AuditLogDetailDrawer.tsx:388`, `src/components/audit-logs/AuditLogExplorer.tsx:397`.
- Person panel: opens from the Who link, loads O7, offers "show all" and per-module filters. When disabled (Admin Logs) the Who link just adds an actor filter. `src/components/audit-logs/AuditLogExplorer.tsx:376`, `src/components/audit-logs/AuditLogExplorer.tsx:412`.
- Empty state: "No activity for these filters" with "Remove <last filter>" and "Clear filters". Error state: red message with the API message. Loading: skeleton rows, dimmed rows while reloading. Export without both dates shows the toast "Pick a date range of up to 1 year to export". `src/components/audit-logs/AuditLogExplorer.tsx:264`, `src/components/audit-logs/AuditLogExplorer.tsx:338`, `src/components/audit-logs/AuditLogExplorer.tsx:348`.
- A `fixedModule` prop locks the module and hides the module filter, quick views and Site column; it is sent to the API and kept out of the URL. Its caller is the materiality activity page, which sends module `materiality` to the organization API and is limited to org_admin (anyone else is redirected to `/`) (`src/app/(user)/materiality-assessment/activity/page.tsx:12`, `src/app/(user)/materiality-assessment/_ui/orgAdmin.ts:10`). `src/components/audit-logs/AuditLogExplorer.tsx:58`.

Dashboard login activity: table columns date, user name, email, IP, browser; date range with reset to page 1 and 10 rows; Excel button; error "Unable to export login activity." `src/app/admin/dashboard/Dashboard.tsx:25`, `src/app/admin/dashboard/Dashboard.tsx:171`, `src/app/admin/dashboard/Dashboard.tsx:218`.

## Reports and exports

|Format|Trigger|Contents|Source|
|---|---|---|---|
|CSV|Export, `format=csv`|UTF-8 with BOM (so Excel shows ₂ and ₹). Header row then one line per audit row. `Content-Type: text/csv; charset=utf-8`, `Cache-Control: no-store`, name `audit-log-<from IST day>-to-<to IST day>.csv`. CRLF line ends. A cell starting with `= + - @` tab or CR gets a leading `'`. Cells with `, " CR LF` are quoted with doubled quotes.|`src/models/log-models/exportAuditLogs.ts:46`, `src/models/log-models/exportAuditLogs.ts:89`, `src/utils/audit/csv.ts:1`|
|XLSX|Export, `format=xlsx`|Streaming workbook, one sheet "Audit log", same columns. Strings are not escaped.|`src/models/log-models/exportAuditLogs.ts:68`|
|Snapshot JSON|Drawer download|Redacted pretty JSON of `old_data` or `new_data`.|`src/utils/audit-log.ts:102`|
|Raw archive|Growlity archive link|gzip JSON lines of every column, including unredacted-at-read `old_data`/`new_data` text exactly as stored.|`src/scripts/archive-audit-logs.ts:97`|
|Login activity Excel|Dashboard button|Client-built workbook "Login Activity", file `recent-login-activity`; columns Date, User Name, Email, IP Address, Browser. Blank or all-zero IP prints "Not detected". Missing user prints "Unknown user" and "Unknown email". Deleted user prints "<name> (Deleted)".|`src/app/admin/dashboard/Dashboard.tsx:40`, `src/app/admin/dashboard/Dashboard.tsx:204`|

Audit CSV/XLSX columns. Org export: Time (IST), Actor, Role, Action, Module, Site, Summary, Changed fields, Record type, Record ID. Growlity export adds Organization (`Platform` when no org), IP, Request ID. Values: time as `YYYY-MM-DD HH:mm:ss` in Asia/Kolkata (sv-SE format); actor `User #id` when unnamed; role, action, module, record type and field names through label maps; changed fields joined with `, `. IP and request id are Growlity-only. `src/models/log-models/exportAuditLogs.ts:10`, `src/models/log-models/exportAuditLogs.ts:30`. Row sources and caps in O8. Every export is itself audited.

## Edge cases and quirks

|#|Observation|Verdict|Source|
|---|---|---|---|
|1|Redaction is exact key match. `accessToken`, `new_password`, `api_secret` are stored in full. The `email` key is masked in snapshots, but `actor_email` and `summary` ("Failed sign-in for <email>") hold emails unmasked.|DECIDE which keys and whether substring or pattern matching|`src/utils/redaction.ts:18`, `src/lib/auth.ts:278`|
|2|Redaction runs at write and again at read, so rows written before the key list grew are still masked on screen and in downloads, while the raw archive file and the database keep them as stored.|KEEP read-time masking (inference, see open questions)|`src/utils/audit-log.ts:29`|
|3|Org detail nulls the IP but still returns `user_agent` and the `request_id`.|DECIDE|`src/app/api/user/audit-logs/[id]/route.ts:56`, `src/utils/audit-log.ts:94`|
|4|Admin Logs screen enables the archive download link (Growlity view) but no `/api/admin/admin-logs/archives/*` route exists.|FIX (link 404s)|`src/components/audit-logs/ArchivedNote.tsx:33`, `src/components/audit-logs/ArchivedNote.tsx:59`, `inventory.md:83`|
|5|A staff member's work while impersonating is visible only to Super Admin, in Admin Logs. Not to the org, not on Growlity Audit Logs, not to other staff.|KEEP|`src/models/log-models/queryAuditLogs.ts:85`, `src/app/api/admin/admin-logs/route.ts:20`|
|6|Business audit write failure rolls the business write back. Auth event and login-log failures are swallowed.|KEEP|`src/models/log-models/recordAudit.ts:30`, `src/lib/auth.ts:33`, `src/lib/auth.ts:386`|
|7|Rate limits (5 exports/min, 180 details/min) are per server process memory; list, options and summary have none.|FIX for multi-instance, DECIDE on list limits|`src/utils/rate-limit.ts:9`|
|8|Admin detail route returns `error.message` of any exception with status 500, and uses `{error}` JSON where the rest use `commonResponse`.|FIX|`src/app/api/admin/audit-logs/[id]/route.ts:87`|
|9|Admin detail accepts any parsed integer id, including zero or negative; result is 404.|KEEP|`src/app/api/admin/audit-logs/[id]/route.ts:38`|
|10|`q` made only of digits searches `object_id`, never the summary.|KEEP|`src/models/log-models/queryAuditLogs.ts:138`|
|11|Group expand loads at most 100 rows of a request; a bigger bulk import shows only 100.|DECIDE|`src/components/audit-logs/AuditLogExplorer.tsx:208`|
|12|Filter option lists count live MySQL rows only; archived years never appear in actors, sites, questions.|DECIDE|`src/models/log-models/queryAuditLogs.ts:551`|
|13|Platform viewer with no org picked cannot see archived years; with a picked org the range is capped at 1 year.|KEEP (performance bound)|`src/models/log-models/queryAuditLogs.ts:312`|
|14|`login_logs` dashboard dates are UTC days; audit date filters are IST days.|DECIDE|`src/app/api/admin/dashboard/login-activity/route.ts:12`, `src/utils/audit/params.ts:3`|
|15|Login export has no row cap, and `login_logs` is never purged.|FIX|`src/models/admin-models/GetRecentCreatedDetail.tsx:50`, `_platform/data-model.md:621`|
|16|A failed login for an unknown email is stored with `action_by = 0`, role `unknown`, org NULL, so it shows only to Growlity (Audit Logs, as non-staff platform row).|KEEP|`src/models/log-models/getAuditActor.ts:58`|
|17|Audit time is stored UTC, always displayed and exported in IST. Archive writing requires `TZ=UTC` outside local, otherwise stored times would be off by 5:30.|KEEP|`src/scripts/archive-audit-logs.ts:10`, `src/components/audit-logs/AuditLogTable.tsx:30`|
|18|Archiving is manual, one FY at a time, oldest first per org. No schedule exists.|DECIDE (automation)|`src/scripts/archive-audit-logs.ts:72`, `inventory.md:796`|
|19|`logLoginAttempt` in `src/utils/login-logger.ts:12` is a second login writer that nothing calls.|Ignore (dead)|`src/utils/login-logger.ts:12`|

## Open questions

1. Retention: is the 3-FY hot window (D3) a contractual period? Nothing deletes archived R2 files or `login_logs`, and no maximum age exists. (`src/utils/audit/archive.ts:4`.)
2. Full action, module and object-type label catalog lives in `src/utils/audit/labels.ts` (ACTION_LABELS, MODULE_LABELS, OBJECT_TYPE_LABELS, ROLE_LABELS, FIELD_LABELS, legacy summary text). Not traced here; needed for a complete list of action strings per module.
3. Does read-time redaction exist because earlier rows were stored unredacted? Nothing in the code states it. (`src/utils/audit-log.ts:29`.)
4. `ip_check` is filled from an external IP lookup (`src/utils/get-ip-details`). Provider and failure behavior not traced; see `_platform/integrations.md`.
5. Whether `admin_user` should ever hold `admin_logs.view`; defaults grant it to nobody. (`src/types/admin-access.ts:56`.)
6. (Closed) The materiality activity page is org_admin only and locks the explorer to module `materiality`. The organization API still applies its own org_admin/owner rule, so the page's narrower gate is the only difference. (`src/app/(user)/materiality-assessment/_ui/orgAdmin.ts:10`, `src/models/log-models/auditAccess.ts:5`.)
11. Do KPI actual (value) saves in the insert-data flow write an audit row under module KPI Monitoring, other than through the ESG and GHG writers they call? Only the setup, selection and custom-KPI writers were traced. (`src/services/kpi-monitoring/kpi-tracking-repository.ts:468`, `src/app/(user)/kpi-monitoring/insert-data/actions.ts:597`.)
7. Detail drawer's Advanced tab contents and `ghgFormLabels` mapping were not traced (`src/components/audit-logs/AuditLogDetailDrawer.tsx:273`, `src/models/log-models/ghgFormLabels.ts`).
8. `esgDmAudit.ts`, `ghgAudit.ts` and the per-module audit writers decide `before`/`after` payload shape per module; only the shared writer is documented here.
9. (Closed) `commonResponse` answers errors without `statusCode` with HTTP 500, `src/utils/response-format.tsx:26`, `src/utils/response-format.tsx:30`.
10. Are the dashboard recent organizations, sites and users lists part of this module? They come from the same model as login activity. (`src/models/admin-models/GetRecentCreatedDetail.tsx:92`.)

## Sources

`src/models/log-models/auditAccess.ts`, `recordAudit.ts`, `queryAuditLogs.ts`, `exportAuditLogs.ts`, `getAuditActor.ts`, `readArchivedAuditLogs.ts`; `src/utils/audit/params.ts`, `archive.ts`, `csv.ts`; `src/utils/audit-log.ts`; `src/utils/redaction.ts`; `src/utils/rate-limit.ts`; `src/types/audit.ts`; `src/types/admin-access.ts`; `src/models/user-models/AdminAccess.ts`; `src/lib/auth.ts`; `src/app/api/user/audit-logs/**`; `src/app/api/admin/audit-logs/**`; `src/app/api/admin/admin-logs/**`; `src/app/api/admin/dashboard/login-activity/route.ts`; `src/app/(user)/audit-logs/page.tsx`; `src/app/admin/audit-logs/*`; `src/app/admin/admin-logs/*`; `src/app/admin/dashboard/Dashboard.tsx`; `src/components/audit-logs/*`; `src/models/admin-models/GetRecentCreatedDetail.tsx`; `src/scripts/archive-audit-logs.ts`; `src/scripts/migrate/run-audit-log-migrations.ts`; `src/db/db-types.ts`. Platform docs: `_platform/data-model.md`, `_platform/auth-and-permissions.md`, `_platform/jobs-and-schedules.md`, `inventory.md`.
