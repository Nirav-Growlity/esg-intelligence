# Review: _platform/tenant-enforcement.md and _platform/tenant-scope-index.md

Reviewer: independent, fresh. Selection method: every finding rated High or Medium (E1 to E7) was read at source with its called helpers, the proxy and the permission map, then the Low findings (E8 to E13), then 10 handlers marked as scoped (ORG or ORG-ADMIN class) picked across the appendix groups (approvals, files, brsr, esg, audit, entries, dashboard, intensity, score, sites). The index was checked by recounting its sections and spot-reading four indexed lines. 41 claims were checked. D:/esgtech-main-dev was read only. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|E1: `GET /api/developer/mappings` has no identity check and creates the table if absent|src/app/api/developer/mappings/route.ts:7-31|CONFIRMED|
|2|E1: `POST` upserts caller-supplied mapping rows with no identity check|src/app/api/developer/mappings/route.ts:34-55|CONFIRMED|
|3|E1: `db-to-files` joins stored `file_path` onto the working directory with no containment and rewrites the file|src/app/api/developer/mappings/sync/route.ts:142-170|CONFIRMED, bounds missing (fixed): only existing JSON-parsable files, only `framework_mappings` keys added, whole file reformatted. DDL runs on every call (:30)|
|4|E1: proxy protects `/developer` only, not `/api/developer`; no permission or feature mapping covers it|src/proxy.tsx:179; src/lib/admin-access/routes.ts:3-63; src/lib/feature-access (no match for "developer")|CONFIRMED|
|5|E2: `getPreviousMethod*` takes `orgId` as a parameter and reads no session|src/app/(user)/ESG_Data_Management/actions/getmethod.ts:1,10,117,162|CONFIRMED|
|6|E2: `getPreviousUnit*` same, and an entries fallback filtered by site only|src/app/(user)/ESG_Data_Management/actions/getpreviousunit.ts:236,281,460-467|CONFIRMED|
|7|E2: corporate submit check filters by the supplied organization|src/app/(user)/ESG_Data_Management/actions/submit-validation-corporate.ts:25-43,132,192|CONFIRMED|
|8|E2: auto-fetch check passes the supplied `orgId` to the default-value fetch|src/app/(user)/ESG_Data_Management/actions/submit-validation-autofetch.ts:21-88|CONFIRMED|
|9|E2: assessment quarter list returns another organization's data|src/models/esg-assessment-models/GetEditAssessmentQuarterList.tsx:12-35|PARTLY WRONG: returns only quarter option names minus quarters already used, so it leaks which quarters have an assessment. Wording narrowed (fixed)|
|10|E2: ESG site list returns site names and encoded site tokens|src/models/organization-models/GetESGsites.tsx:7-50|CORRECTED: returns complete `sites` rows (`selectAll`) minus sites with an unpublished assessment. No token is encoded here (fixed)|
|11|E3: organization condition and search text share one SQL string, only `'` doubled, run raw|src/app/api/(user)/org-users/list/route.tsx:23-31|CONFIRMED. Mechanism written out: backslash plus doubled quote closes the string, trailing OR escapes the AND chain|
|12|E3: callers are `org_admin`, `owner`, raw `admin`|src/app/api/(user)/org-users/list/route.tsx:10|CONFIRMED|
|13|E3: staff list uses the same pattern|src/models/user-models/GetUsers.tsx:25-34|CONFIRMED, plus `org_id` is interpolated unquoted (:26) (added)|
|14|E4: non-staff caller is denied only `super_admin`, `admin`, `admin_user`, `supplier`|src/app/api/(admin)/user/insert/route.tsx:23; update/route.tsx:20; delete/route.tsx:20|CONFIRMED|
|15|E4: role field is any string|src/app/admin/user/Validation.tsx:16,30|CONFIRMED for create. For update the route refuses a role change from non-staff (src/app/api/(admin)/user/update/route.tsx:35-37), so the claim is narrowed to create (fixed)|
|16|E4: non-staff caller's organization comes from the session|src/app/api/(admin)/user/insert/route.tsx:29; delete/route.tsx:26,33|CONFIRMED. A client manager can therefore create a raw-`admin` user in its own organization (added)|
|17|E4: proxy lets non-staff through for user and site writes|src/proxy.tsx:57-59|CONFIRMED|
|18|E4: org-side sibling requires `org_admin` and role `manager` or `owner`|src/app/api/(user)/org-users/insert/route.tsx:16,27|CONFIRMED|
|19|E5: `cleanup-pdfs` checks the secret only when set|src/app/api/cleanup-pdfs/route.ts:10-15|CONFIRMED|
|20|E5: `report-jobs-cleanup` same|src/app/api/cron/report-jobs-cleanup/route.ts:10-13|CONFIRMED|
|21|E5: `growlity-sync` accepts the literal `Bearer undefined` when unset|src/app/api/growlity-sync/route.ts:9|CONFIRMED|
|22|E5/helper table: BRSR helper fails closed and compares in constant time|src/lib/brsr-xbrl/workerAuth.ts:7,15|CONFIRMED|
|23|E5: impact depends on production secret; all three are scheduled|vercel.json:16,24,28|CONFIRMED, scheduling added|
|24|E6: unmapped `/api/admin` paths get the `super_admin` marker, proxy accepts any staff context for it|src/lib/admin-access/routes.ts:43; src/proxy.tsx:62-64|CONFIRMED|
|25|E6: "all eight read" routes test `platformRole`|src/app/api/admin (nine files carry the marker)|CONTRADICTED: seven test `platformRole`; `question-structure` (route.tsx:8) and `organization-feature-access` (route.ts:8-13) use named permissions. None is open (fixed)|
|26|E7: assistant SQL is rewritten onto session-org wrappers and checked|src/services/assistant/securityScoping.ts:98,221-254; src/services/assistant/dbMiddleware.ts:54,66,69|CONFIRMED, plus semicolons, comments and non-read statements rejected and 500-row clamp (added). Nested-query handling not read|
|27|E8: 406 handlers, no model-level enforcement|class counts in tenant-enforcement.md appendix header|CONFIRMED arithmetic: counts sum to 406|
|28|E9: update by id after a scoped read|src/app/api/assessment/v2/delete/route.ts:60,85-88; src/app/api/org-intensity-metrics/update/route.ts:25-37|CONFIRMED (read gates it)|
|29|E10: help request trusts caller user and organization|src/app/api/(user)/help/insert/route.tsx:12-40|CONFIRMED, stronger: no identity read at all, upload path uses supplied `user_id` (fixed)|
|30|E10: test routes return no tenant data|src/app/api/test/route.ts:4-6; src/app/api/test-schema/route.ts:4-7|CONFIRMED (test-schema returns the static BRSR form schema)|
|31|E11: raw `admin` role used as staff test in PDF and report routes|src/app/api/(user)/pdf/generate/route.tsx:9; src/app/api/(user)/esg/report/insert/route.tsx:42|CONFIRMED; report insert takes `org_id` from the body (:46-87)|
|32|E11: site read drops organization filter for raw `admin`|src/app/api/site/get/route.ts:43-45|CONFIRMED|
|33|E12: revision history by question has no site assignment check|src/app/api/assessment/v2/revisions/question/route.ts:14-64|CONFIRMED. Same gap in src/app/api/ghg-dashboard/route.ts:33-38 (added)|
|34|E13: `GET` runs the same deleting logic as `POST`|src/app/api/admin/cron/cleanup-reports/route.ts:70-73|CONFIRMED. Extra: secret branch unreachable through the proxy (src/proxy.tsx:41-47) and not in vercel.json (added)|
|35|Proxy layer: feature gate applies to every session|src/proxy.tsx:161|CONTRADICTED: skipped when session role is raw `admin` except decarbonisation (fixed)|
|36|Sample ORG: approvals packet|src/app/api/approvals/esg-data-management/[packetId]/route.ts:16-37; src/models/ESG_Data_Management-models/ApprovalPackets.ts:39-46|CONFIRMED (org and site-assignment in shared query)|
|37|Sample ORG: attachments download|src/app/api/attachments/download/route.ts:48-72|CONFIRMED|
|38|Sample ORG: document download|src/app/api/document/download/route.ts:18-34|CONFIRMED|
|39|Sample ORG: BRSR job by id|src/app/api/brsr/xbrl/jobs/[jobId]/route.ts:24; src/lib/brsr-xbrl/jobRepository.ts:142-148|CONFIRMED. The model's org filter is optional (added to helper table)|
|40|Sample ORG: ESG submission detail, user audit export, entry revisions by id, GHG dashboard, v2 delete, org intensity update, esg update_status, esg entries insert|src/app/api/ESG_Data_Management/v1/submissions/detail/route.ts:31-45; src/app/api/user/audit-logs/export/route.ts:13-37; src/app/api/assessment/v2/revisions/[entryId]/route.ts:44-68; src/app/api/ghg-dashboard/route.ts:33-56; src/app/api/(user)/esg/assessment/update_status/route.tsx:31-51; src/app/api/(user)/esg/entries/insert/route.tsx:64-73|CONFIRMED. Last two are dual client and staff routes, mislabelled STAFF in the appendix (fixed)|
|41|Index: five sections hold 1005, 191, 161, 323, 119 matches in 303, 83, 121, 263, 84 files; four indexed lines match|src/lib/auth.ts:247; src/app/api/organization/logo/route.ts:53; src/app/api/feature-access/route.ts:13; src/app/api/operational-metrics/get/route.ts:60|CONFIRMED (counts recomputed from the file, lines read at source)|

## Findings after review

|ID|Original|Result|
|---|---|---|
|E1|High|Confirmed, High kept, bounds added|
|E2|High|Confirmed, High kept, impact wording corrected (items 9 and 10)|
|E3|High|Confirmed as plausible, High kept, exploit mechanism written out|
|E4|Medium|Confirmed and raised to High: create accepts any role string, so a client manager can mint a raw `admin` user that the E11 routes and the proxy feature gate trust. Chain not run|
|E5|Medium|Confirmed, scheduling added|
|E6|Medium|Confirmed, but the "all eight test Super Admin" statement was false (25)|
|E7|Medium|Confirmed as plausible, partial guards documented|
|E8 to E12|Low|Confirmed. E12 widened to the GHG dashboard|
|E13|Low|Confirmed, unreachable cron branch added|
|none removed|||
|E14, E15|new Low|Added: view-only permission reaches a write on assistant status-check; unconstrained path in question-structure|

## Corrections applied

Only in tenant-enforcement.md: proxy layer (raw `admin` skips the feature check), guard table (E6 count, `getJob` optional organization filter), E1 bounds, E2 impact, E3 mechanism, E4 severity and chain, E5 scheduling, E6 text, E7 guards, E10, E12, E13, new E14 and E15, Open surface wording (REFERENCE versus OPEN), Edge cases bullet, new open question 8, hand-corrected appendix rows (update_status, entries/insert, question-structure, organization-feature-access, cleanup-reports, status-check) with a note that `--write` overwrites them. tenant-scope-index.md needed no change.

## Residual gaps

- E3 and E4 chains were derived by reading, not run. MySQL `sql_mode` and whether a stored `admin` role with an organization can log in are unknown (open questions 4 and 8).
- 13 ORG-UNREVIEWED handlers and the many ORG-VIA-HELPER decarbonisation routes were not individually read; only `authorizeTarget` was taken from the spec. `requireReportSession`, `getOrgAdmin`, `getSupplierUser` and the survey token model remain unread.
- E7: extractor handling of nested queries, quoting and the allowlist tail (securityScoping.ts after line 254) was not read.
- Appendix class counts were not regenerated after the hand edits; the tool was not run.

## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev`. Diffs: `git -C D:/esgtech-main-dev diff 344299c81 origin/main-dev`.

- Appendix regenerated with a copy of `tools/enforcement.py` whose source root points at `D:/esgtech-maindev`. It now has 318 rows: 301 route files and 17 action files, matching the `api` and `action` rows of `tools/owners.json`. That makes 401 handlers, down from 406.
- Removed rows: `/api/export-kpi-report-deck`, `/api/user/decarbonisation/action-ai-demo`, decarbonisation `action-recommendations`, `restore`, `sbti-readiness-summary`, `submission-preparation`, and the old `(kpi)/kpi-monitoring` action files.
- Added rows, each read: `/api/export-kpi-report-docx`, `/api/kpi-report-preview` and `/api/kpi-report-preview/file` (session, role, feature and site checks in `src/server/reports/kpi-roadmap/response.ts:64`, site against org in the adapter), `/api/user/decarbonisation/targets/[id]/baseline` (`authorizeTarget` and `authorizeTargetChange`), `(user)/decarbonisation/targets/actions.ts` (`org_admin`, feature and site token), and the moved `(user)/kpi-monitoring` action files.
- Changed rows re-verified: `auth/session-status` (now `readAuthSession`, hand-classed ORG, was ORG-UNREVIEWED), `action-plan/translations` (session now found), `minimum-reference` (ORG), and moved guard lines for `approvals/.../[packetId]`, `submissions/save`, `organization/update`, `client-ready/generate`, `management-summary/export`, `monthly-inventory` and `export-dashboard-pdf`.
- Hand-corrected rows re-applied after the regeneration, since their files did not change: `status-check`, `organization-feature-access`, `question-structure`, `cleanup-reports`, `update_status` and `entries/insert`. Class counts now reflect these rows (WORKER 7, STAFF 114).
- Proxy: impersonation is now read from the session user's `is_impersonate` flag (`src/proxy.tsx:52`). The org-admin gate covers `decarbonization.*` tab keys (`src/proxy.tsx:145`). Lines from 145 onward moved by one.
- Guards: `getAuthUser` is now at `AuthUser.ts:73`. `readAuthSession` was added. `authorizeTarget` is now at `target.service.ts:123`. Assistant wrappers changed for the KPI and decarbonisation tables. KPI report request guard added.
- E1 to E15 all hold. E1, E2, E4 and E7 moved. E8 is now 401 handlers. E11 widened to the KPI routes and actions. E16 is new: session-status fails open.
- Gaps: `tools/enforcement.py` itself still points at the old checkout and its `REVIEWED` map lacks the new hand rows (not an assigned file). The 12 ORG-UNREVIEWED handlers are still unread.
