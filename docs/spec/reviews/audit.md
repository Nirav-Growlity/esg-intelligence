# Review: audit.md

Reviewer: independent, fresh. Selection method: all distinct factual claims in the spec were enumerated by section (Actors, Data, O1-O12, Calculations, Edge cases) and every third claim, then the remainder by order, was read at source in D:/esgtech-main-dev (read only) until 25 were checked. Claims 1-15 are the logged sample, 16-25 extra. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Org log needs role `org_admin` or `owner` and numeric non-zero `org_id`|src/models/log-models/auditAccess.ts:4-9|CONFIRMED, role compare is case-insensitive (added)|
|2|401 "Unauthorized", 403 "You don't have access to audit logs"|src/models/log-models/auditAccess.ts:14, :20|CONFIRMED|
|3|`update` with zero changed fields writes no row|src/models/log-models/recordAudit.ts:38|CONFIRMED|
|4|`changed_fields` only when both snapshots exist and changed|src/models/log-models/recordAudit.ts:53|CONFIRMED|
|5|Summary cut to 500, no catch so audit failure fails the business write|src/models/log-models/recordAudit.ts:30, :51|CONFIRMED|
|6|Snapshot cap 256 KB, `changed` fallback, then size-only|src/models/log-models/recordAudit.ts:16-28, src/utils/audit-log.ts:5|CONFIRMED, read-time measures pretty-printed JSON (added)|
|7|Redaction keys exact lowercase match at every depth|src/utils/redaction.ts:1-55|CONFIRMED|
|8|List params ranges and messages|src/utils/audit/params.ts:14-58|CONFIRMED|
|9|`from`/`to` plain dates mean IST day; `actor_id=me` becomes viewer|src/utils/audit/params.ts:3-6, :73|CONFIRMED|
|10|Org scope excludes platform roles, impersonated rows and `users.role='admin'` actors|src/models/log-models/queryAuditLogs.ts:11, :73-81|CONFIRMED|
|11|Admin Logs hides impersonated rows from non-super admins, staff-actor filter|src/app/api/admin/admin-logs/route.ts:19-20, src/models/log-models/queryAuditLogs.ts:129-132|CONFIRMED|
|12|Org routes ignore `org_id`/`platform_only`|src/app/api/user/audit-logs/route.ts:15-19|CONFIRMED|
|13|Search: digits to `object_id`, operators stripped, 3+ char FULLTEXT prefix, shorter LIKE|src/models/log-models/queryAuditLogs.ts:93-145|CONFIRMED|
|14|FY window, hot window start = `fyOf(now) - 2`, archive key|src/utils/audit/archive.ts:5-33|CONFIRMED|
|15|Archive notice rules, cutoff, 366-day cap, FY overlap|src/models/log-models/queryAuditLogs.ts:316-350|CONFIRMED|
|16|Page assembly formula|src/models/log-models/queryAuditLogs.ts:512-514|CONFIRMED|
|17|Export 5/min, range and date messages, 366 days|src/app/api/user/audit-logs/export/route.ts:16-25, src/models/log-models/exportAuditLogs.ts:9, :24-28|CONFIRMED|
|18|Export audited before streaming, CSV BOM, headers, filename, Growlity-only columns|src/app/api/user/audit-logs/export/route.ts:27-37, src/models/log-models/exportAuditLogs.ts:10-15, :46-104|CONFIRMED, XLSX content type added|
|19|Export walks keyset 1000/page to 100,000, then appends archived rows|src/models/log-models/queryAuditLogs.ts:528-543, src/models/log-models/exportAuditLogs.ts:7-8|CONFIRMED, conditions added|
|20|CSV formula guard and quoting|src/utils/audit/csv.ts:2-8|CONFIRMED|
|21|Archive script validations, oldest-first, verify, delete 5000 with 200 ms, ANALYZE|src/scripts/archive-audit-logs.ts:36-200|CONFIRMED, per-org failure and exit code missing (fixed)|
|22|Rate limits are in process memory|src/utils/rate-limit.ts:9|CONFIRMED|
|23|Org detail: 400 / 429 180 per minute / 404, IP nulled, download names|src/app/api/user/audit-logs/[id]/route.ts:22-56|CONFIRMED|
|24|Actor builders (IP from `x-real-ip`, user 0 cases)|src/models/log-models/getAuditActor.ts:13, :58, :75, :89|CONFIRMED|
|25|Platform defaults: `admin` has `audit_logs.view`, `admin_user` lacks it; "login as" needs `organizations.context_switch`|src/types/admin-access.ts:56-75, src/lib/auth.ts:208-216|CONFIRMED|
|26|Login log written detached, device text, IP rule|src/lib/auth.ts:352-388|CONFIRMED, "undefined" model quirk added|
|27|Archive file cache keeps last 8 parsed files keyed by key and sha256|src/models/log-models/readArchivedAuditLogs.ts:12, :24|CONFIRMED|
|28|`logLoginAttempt` has no caller|src/utils/login-logger.ts:12|CONFIRMED (only definition found)|

## Corrections applied to audit.md

1. Actors: role comparison is case-insensitive (auditAccess.ts:8).
2. Operations preface and open question 9: errors without a status code return HTTP 500 (src/utils/response-format.tsx:26-30); generic messages listed. Question closed.
3. O4: the read-time size is measured on pretty-printed JSON, the write-time cap on compact JSON; non-JSON text returned as is (src/utils/audit-log.ts:7-33).
4. O8: archived rows are appended only when the live rows did not reach the cap; XLSX content type; XLSX stream error behavior (queryAuditLogs.ts:540-542, exportAuditLogs.ts:80, :97).
5. O10: orgs processed without `--org`, per-org try/catch continues, process exits 0 even when an org failed (archive-audit-logs.ts:66, :190-202).
6. O11: `device` is `<vendor> <model>`, so a vendor without model stores "undefined" (auth.ts:357-359).

## Residual gaps

- Open questions 2, 7 and 8 (label catalog, drawer Advanced tab, per-module before/after payloads) are source-answerable but outside the files checked; still open.
- Admin route variants (`retry_after`, `{error}` JSON, download names) and filter-options count details were not re-read.
- Screen copy in src/components/audit-logs/* was not re-read.

## main-dev update (d4a35ffd2)

Re-verified against D:/esgtech-maindev: all 10 drifted cited files. The five `src/components/audit-logs/*` files, `Dashboard.tsx` and the materiality activity page changed only in dark-mode classes or field-label wording (all cited lines stay put). `src/db/db-types.ts` cites renumbered: `audit_log_archives` :293, `audit_logs` :307 (id :315), `login_logs` :1386.

Changed:
- `src/types/audit.ts`: new module `kpi_monitoring` (line 5); cites after it moved by one (:7, :9, :21, :27). `src/utils/audit/labels.ts`: module label "KPI Monitoring" (:70) and four KPI object type labels (:105-108).
- KPI Monitoring writers found and documented (setup, selection, custom KPI and custom KPI values) with the `restore` action name.
- The materiality activity page is now traced: org_admin only, locked to module `materiality`; open question 6 closed. Two stale references into `_platform/auth-and-permissions.md` (:111, :61) repointed to :116 and :64.

Removed: none. Added: open question 11 (whether KPI actual saves write their own audit row).

Gaps: the label catalog (`labels.ts`) and the KPI value-save path are not fully traced; open questions 2, 7 and 8 remain.

## M9 export notes

- **Built inside the request.** Today streams the file. The rebuild builds it in memory before answering, because the RLS scope lives in the request's transaction. Up to 100,000 rows, the same cap.
- **Rate limit** in the shared database cache, so every server process counts together (edge case 7, FIX). Same rule: 5 per person per minute from the first export, separate counts for the org and Growlity routes, a refused try not counted.
- **Order.** Today parses the filters after the rate limit; Ninja parses them first, so a malformed filter answers 422 (as the list does) without using up an export.
- **Labels** are today's export maps (`labels.ts`), not the screen's message files, so the file reads as today's. A row with no actor gives an empty Actor cell where today prints `User #null`; record ids are UUIDs.
- **Picked org.** A Growlity export with an org picked writes its audit row on that org, as today; with Platform picked, on none.
- **POST, not GET.** Today exports on a GET. The rebuild takes a POST so the session's CSRF check applies: the export writes an audit row and uses up the rate limit, which a cross-site GET could trigger.
- **The audit row is written by the route, not an operation.** An export changes no data; its only write is its own audit row, which the shared `record()` call makes inside the request's transaction. The routes take session sign-in only, so agent tokens can't reach them.
- **Stored filters.** The export's audit row stores `after.filters` under the rebuild's query names with defaults left out (`module`, `q`, `from`), where today stores its parsed object (`modules`, `search`, `actorIds`, …) and `objectId: 0`; the rebuild's row has no record id.
- **Archived rows** join the export with M11.
