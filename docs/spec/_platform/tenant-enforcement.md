# Tenant enforcement trace

## Purpose

Per-route trace of who may call each inventoried API route and server action, and what keeps the data inside one organization. Supplements [multi-tenancy](multi-tenancy.md), which sampled about ten routes. Concordance of raw matches: [tenant-scope-index](tenant-scope-index.md). Roles and staff grants: [auth-and-permissions](auth-and-permissions.md). Static source reading only. No request, test, database or build was run against the product. Findings describe what the code does on paper and were not exploited.

## Method and limits

- Scope: every `api` and `action` entry in [inventory](../inventory.md) (301 route files, 17 action files, `tools/owners.json`, regenerated from main-dev d4a35ffd2). Pages are not traced route by route. Page access is covered by the client layout described in auth-and-permissions.
- `python tools/enforcement.py` splits each file into its exported handlers, finds identity, guard and organization evidence in the handler, in file-local helpers and in imported application code two levels deep, ports the staff permission map from `src/lib/admin-access/routes.ts:3`, and classifies each handler. `--write` regenerates the appendix below. The script still reads the older checkout `D:/esgtech-main-dev`. The current appendix was produced with its source root pointed at the main-dev snapshot `D:/esgtech-maindev`.
- Rows corrected by hand after independent review (see reviews/platform-tenant-enforcement.md): `update_status` and `entries/insert` (dual client and staff), `question-structure`, `organization-feature-access`, `cleanup-reports` and `status-check`, plus `auth/session-status` and the three KPI report routes added on main-dev. A later `--write` overwrites them unless `tools/enforcement.py` is updated.
- The classifier is a heuristic. A match shows that code is present, not that every query is covered. Classes marked UNREVIEWED are heuristic only. Classes without that mark were confirmed by reading the file or its guard. Files confirmed by reading are listed in `REVIEWED` in the script.
- Uncertainty is stated per finding. "Observed" means the line was read. "Plausible" means the code allows it but a runtime condition (database mode, environment value, framework behavior) was not checked.

## Classes

|Class|Meaning|
|---|---|
|ORG|Identity from session, organization from session in each query or in an ownership read that precedes the write|
|ORG-ADMIN|Guard returns the session organization and requires role `org_admin` (materiality, supplier org-side)|
|ORG-VIA-HELPER|Handler holds the session and passes it to a model or service that applies the organization. Decarbonisation targets go through `authorizeTarget`|
|ORG-UNREVIEWED|Fewer organization conditions than queries. Not read individually|
|ORG-RAW-SQL, ORG-ROLE-GAP|Organization is applied but a defect weakens it, see findings|
|STAFF|Platform staff by permission, cross-organization by design. Proxy permission shown, route check where seen|
|STAFF-RAW-ROLE|Raw stored role `admin` only, outside the staff permission model|
|SUPPLIER|Supplier identity, reach by assessment reference rather than organization|
|TOKEN|Path token, no session|
|WORKER, WORKER-FAIL-OPEN|Shared secret. FAIL-OPEN means the check is skipped or weak when the variable is unset|
|ACTION-CALLER-ORG|Server action whose organization is a parameter, no session read|
|REFERENCE|Shared lookup data, no organization column|
|OPEN|No identity check|
|DEVELOPER|Developer cookie actions|
|SESSION-NO-DATA, NONE-NO-DATA|Session read with no tenant query, or no identity and no data access (static download, pass-through)|

## Enforcement layers in order

1. **Proxy**, every path except static assets. `src/proxy.tsx:209`.
   - Read-only impersonation write block. `src/proxy.tsx:29`.
   - Staff permission for mapped `/api` paths: cookie present, non-impersonated staff context, permission held. Impersonation is read from the session user's `is_impersonate` flag, which the session callback sets from the session's `impersonatedBy`. `src/proxy.tsx:40`, `src/proxy.tsx:52`, `src/proxy.tsx:60`, `src/lib/auth.ts:448`.
   - Org-self-service bypass: non-staff users pass for `/api/site/(insert|update|delete)`, `/api/user/(insert|update|delete)`, `/api/organization/update` and `/api/site/lock`, and the route must decide. `src/proxy.tsx:57`.
   - Feature gate for feature-mapped paths: session organization must have the feature enabled, decarbonisation, BRSR and org-admin dashboards additionally require stored role `org_admin`. Decarbonisation covers the parent key and every `decarbonization.*` tab key. The plan-feature check is skipped when the session role is the raw string `admin`, except for the parent `decarbonization` key. `src/proxy.tsx:73`, `src/proxy.tsx:141`, `src/proxy.tsx:144`, `src/proxy.tsx:145`, `src/proxy.tsx:156`, `src/proxy.tsx:162`.
   - Developer pages need a `developer_session` cookie, matched on paths starting `/developer` only. `src/proxy.tsx:180`.
   - Unauthenticated redirect for four page prefixes. Nothing else is gated by default. `src/proxy.tsx:191`.
2. **Route or action**: identity (`getAuthUser`, guards below), role, then organization in every query. Nothing downstream adds an organization filter automatically.
3. **Model or service**: some models take `orgId` as their first parameter. Others trust the caller.

## Guard and helper cross-check

|Helper|What it enforces|Observed gaps|Evidence|
|---|---|---|---|
|`getAuthUser`|Session identity, cached per request|None beyond [auth-and-permissions](auth-and-permissions.md)|`src/models/user-models/AuthUser.ts:73`|
|`readAuthSession`|Same session read, uncached, and throws on a lookup failure instead of returning null. Used by `auth/session-status`|The caller turns a throw into `active: true`, see E16|`src/models/user-models/AuthUser.ts:13`, `src/app/api/auth/session-status/route.ts:7`|
|`requireOrgAdmin` (materiality, supplier)|Session user, role exactly `org_admin`, non-empty `org_id`, returns numeric org|None. Compares the stored role|`src/lib/materiality-assessment/routeAuth.ts:25`, `src/lib/supplier-assessment/routeAuth.ts:31`|
|`requireAdmin` (materiality), `requireGrowlityAdmin` (supplier)|Staff permission `.view` for GET and `.manage` otherwise (materiality). `supplier_assessment.manage` for every method (supplier)|Supplier staff guard demands `manage` even for reads, stricter than the proxy map. Org taken from URL by design|`src/lib/materiality-assessment/routeAuth.ts:32`, `src/lib/supplier-assessment/routeAuth.ts:45`, `src/lib/admin-access/routes.ts:31`|
|`requireSupplier`|Supplier session|Reach by reference. `getSupplierUser` was not located by export name, not read|`src/lib/supplier-assessment/routeAuth.ts:39`|
|`getOrgAuditViewer`|Session user, role `org_admin` or `owner`, numeric org|None|`src/models/log-models/auditAccess.ts:5`, `src/models/log-models/auditAccess.ts:11`|
|`authorizeAdminPermission`, `getAdminAccessContext`|Staff context and permission|`getAdminAccessContext` alone proves only that some staff context exists. Nine `/api/admin` route files carry the proxy `super_admin` marker. Seven test `platformRole` themselves. `question-structure` and `organization-feature-access` call `authorizeAdminPermission` with a named permission instead (`question_builder.view`, and `organizations.create` or `organizations.update`)|`src/models/user-models/AdminAccess.ts:92`, `src/proxy.tsx:62`, `src/lib/admin-access/routes.ts:43`, `src/app/api/admin/change-requests/route.ts:8`, `src/app/api/admin/notifications/route.ts:13`, `src/app/api/admin/question-structure/route.tsx:8`, `src/app/api/admin/organization-feature-access/route.ts:8`|
|`hasValidWorkerSecret`, `hasValidCronSecret`|Bearer secret, fails closed when the variable is unset, constant-time compare|None. The other cron routes do not use it, see E5|`src/lib/brsr-xbrl/workerAuth.ts:3`|
|`authorizeTarget` (decarbonisation)|Loads target by org and id, then resolves the target's site token for the user. Writes such as the new baseline refresh go through `authorizeTargetChange`, which also refuses locked-site targets|None seen|`src/models/decarbonisation-models/target.service.ts:123`, `src/models/decarbonisation-models/target.service.ts:132`|
|`applySiteFilter` and site helpers|Site assignment only, no organization|Callers must add the organization. Site IDs are global|`src/utils/site-filter.ts:36`|
|`getOwnedSite`, `getOwnedMetric`|Load by org and id|None|`src/models/operational-metrics-models/create.ts:68`|
|`getJob` (BRSR XBRL jobs)|Loads a job by id. The organization condition is added only when the optional `orgId` argument is passed|A caller that omits it reads across organizations. The session route passes it, the worker routes are secret-gated|`src/lib/brsr-xbrl/jobRepository.ts:142`, `src/lib/brsr-xbrl/jobRepository.ts:146`, `src/app/api/brsr/xbrl/jobs/[jobId]/route.ts:24`|
|Assistant table scoping|Query text from the model is rewritten onto per-table wrappers carrying the session org and site limits, with an allowlist and keyword block. On main-dev the KPI tables (`kpi_custom`, `kpi_tracking`, `kpi_custom_values`) resolve to no rows unless the user sees all sites, and the decarbonisation tables are registered only for stored role `org_admin`, with soft-deleted plan rows excluded|Depends on a text parser, see E7|`src/services/assistant/securityScoping.ts:98`, `src/services/assistant/securityScoping.ts:144`, `src/services/assistant/securityScoping.ts:168`, `src/services/assistant/dbMiddleware.ts:54`|
|KPI report request (`reportRequest`)|Session user with an org, role `org_admin` or raw `admin`, feature `reports.kpi.preview` or `reports.kpi.download`, a signed site token or `organization`, site in the user's allowed list. The data adapter then loads the site by id and session org|Raw `admin` skips the feature check (E11). Organization level needs all-sites access|`src/server/reports/kpi-roadmap/response.ts:64`, `src/server/reports/kpi-roadmap/response.ts:70`, `src/server/reports/kpi-roadmap/response.ts:75`, `src/server/reports/kpi-roadmap/response.ts:103`, `src/services/kpi-monitoring/kpi-report-data-adapter.ts:173`|
|Not read|`requireReportSession`, `getOrgAdmin`, materiality survey token model|Open question 3||

## Findings

Severity is exposure as read from code. Confirmation is observed or plausible.

|ID|Severity|Finding|Confirmation|Evidence|
|---|---|---|---|---|
|E1|High|Developer API routes have no identity check. `GET` and `POST /api/developer/mappings` read and upsert the mappings table, creating it if absent. `POST /api/developer/mappings/sync` with action `db-to-files` rewrites JSON files whose paths come from rows in that table, joined onto the working directory without a containment check, so the open sibling route controls which file is rewritten. The proxy protects paths beginning `/developer`, which does not match `/api/developer`|Observed. Bounds: `db-to-files` only touches existing files that parse as JSON, adds `framework_mappings` keys and rewrites the whole file with two-space indentation. Both routes run table DDL on every call (`src/app/api/developer/mappings/route.ts:10`, `src/app/api/developer/mappings/sync/route.ts:30`). Whether the files are writable in deployment is unknown|`src/app/api/developer/mappings/route.ts:7`, `src/app/api/developer/mappings/route.ts:34`, `src/app/api/developer/mappings/sync/route.ts:24`, `src/app/api/developer/mappings/sync/route.ts:142`, `src/app/api/developer/mappings/sync/route.ts:170`, `src/proxy.tsx:180`|
|E2|High|Server actions that take the organization as a parameter and never read the session. Their previous-method and previous-unit lookups, default-value fetch, assessment quarter list, ESG site list and corporate submission check return another organization's data for any supplied id: submission-derived values and units, source site names, complete site rows (`selectAll`) and which quarters already have an assessment. No encoded site token is produced in the cited files. The unit lookup also has an entries fallback filtered by site alone. On main-dev the method and unit lookups also accept an optional memo context from the KPI value resolver, which caches the same org-keyed queries; the session is still not read|Observed in source. Reachability of an exported server action by a caller outside the UI was not tested|`src/app/(user)/ESG_Data_Management/actions/getmethod.ts:120`, `src/app/(user)/ESG_Data_Management/actions/getpreviousunit.ts:239`, `src/app/(user)/ESG_Data_Management/actions/getpreviousunit.ts:473`, `src/app/(user)/ESG_Data_Management/actions/submit-validation-corporate.ts:43`, `src/app/(user)/ESG_Data_Management/actions/submit-validation-autofetch.ts:82`, `src/models/esg-assessment-models/GetEditAssessmentQuarterList.tsx:15`, `src/models/organization-models/GetESGsites.tsx:10`|
|E3|High|User list builds SQL by concatenation. The organization condition and the search text share one string, search text escapes only the single quote, and the string is run raw. A backslash before the doubled quote ends the string early, so the rest of the search text is parsed as SQL and a trailing OR is no longer bound by the organization condition (derived by reading the string assembly, not run). Callers are `org_admin`, `owner` and raw `admin`. The staff user list uses the same pattern and also interpolates `org_id` unquoted|Plausible. Depends on the database not running in no-backslash-escapes mode|`src/app/api/(user)/org-users/list/route.tsx:23`, `src/app/api/(user)/org-users/list/route.tsx:26`, `src/app/api/(user)/org-users/list/route.tsx:31`, `src/models/user-models/GetUsers.tsx:26`, `src/models/user-models/GetUsers.tsx:30`|
|E4|High|Client user create, update and delete: for a caller without a staff context the route denies only four roles (`super_admin`, `admin`, `admin_user`, `supplier`). Any other client role passes, and the proxy lets non-staff through. On create the role is any non-empty string and the new user takes the caller's organization, so a client `manager` can create a user with the raw role `admin`. Update refuses a role change from a non-staff caller, so the free role is a create problem only. Update and delete let such a caller deactivate or delete other users of the same organization, except the org admin. Raw `admin` is trusted by the E11 routes (report insert takes any `org_id` from the body, the site facility-area read drops the organization filter) and skips the proxy plan-feature check, which makes this a plausible cross-organization path. The org-side sibling routes require `org_admin` and a role of `manager` or `owner`, so the two paths disagree|Observed for each step. The end-to-end chain was not run. Whether the UI hides the screen from non-admins was not checked|`src/proxy.tsx:57`, `src/app/api/(admin)/user/insert/route.tsx:23`, `src/app/api/(admin)/user/update/route.tsx:20`, `src/app/api/(admin)/user/delete/route.tsx:20`, `src/app/admin/user/Validation.tsx:16`, `src/app/api/(admin)/user/insert/route.tsx:29`, `src/proxy.tsx:162`, `src/app/api/(user)/org-users/insert/route.tsx:16`, `src/app/api/(user)/org-users/insert/route.tsx:27`|
|E5|Medium|Cron routes fail open or weak. `cleanup-pdfs` and `report-jobs-cleanup` check the secret only when the variable is set. `growlity-sync` compares to the string `Bearer ` plus the variable, so an unset variable accepts the literal `Bearer undefined`. These compare with plain equality, unlike the BRSR helper. All three are scheduled in `vercel.json`, so production behaviour depends on `CRON_SECRET` being set|Observed. Impact depends on the variable being set in production|`src/app/api/cleanup-pdfs/route.ts:11`, `src/app/api/cron/report-jobs-cleanup/route.ts:12`, `src/app/api/growlity-sync/route.ts:9`, `src/lib/brsr-xbrl/workerAuth.ts:7`, `vercel.json:16`, `vercel.json:24`, `vercel.json:28`|
|E6|Medium|Structural. Every `/api/admin` path not explicitly mapped gets the proxy marker `super_admin`, and the proxy accepts any staff context for that marker. Each such route must repeat its own test. Of the nine files carrying the marker, seven test `platformRole` for Super Admin and two (`question-structure`, `organization-feature-access`) test a named permission. A new route that forgets any test is open to every staff role|Observed|`src/lib/admin-access/routes.ts:43`, `src/proxy.tsx:62`|
|E7|Medium|The assistant runs model-written SQL after a text rewrite onto org-scoped wrappers. Safety rests on the table extractor and allowlist, plus a substring blocklist. The wrapper map itself carries the session org. Comments, semicolons and non-read statements are rejected outright (`src/services/assistant/securityScoping.ts:227`, `src/services/assistant/securityScoping.ts:235`, `src/services/assistant/securityScoping.ts:244`) and the result is clamped to 500 rows (`src/services/assistant/dbMiddleware.ts:66`). The extractor was not verified against nested queries or quoting|Plausible|`src/services/assistant/securityScoping.ts:98`, `src/services/assistant/securityScoping.ts:215`, `src/services/assistant/dbMiddleware.ts:54`, `src/services/assistant/dbMiddleware.ts:69`|
|E8|Medium|Structural, restates multi-tenancy T4 with evidence: 401 handlers each repeat the organization rule by hand, with no model-level enforcement. See counts below|Observed|`src/utils/site-filter.ts:36`|
|E9|Low|Write by id after a scoped read. The scoped read and the update are separate statements and the update has no organization condition. Org-intensity update then goes through a model that takes the id alone|Observed. No cross-tenant path seen because the read gates it|`src/app/api/assessment/v2/delete/route.ts:85`, `src/app/api/assessment/v2/bulk-delete/route.ts:117`, `src/app/api/assessment/v2/update/route.ts:381`, `src/app/api/org-intensity-metrics/update/route.ts:31`|
|E10|Low|Help request reads no identity at all, trusts the form's `user_id`, `user_name` and `org_id`, names the R2 upload path from the supplied user id, and is outside every gate (restates T1). Test and sample routes are open and return no tenant data (restates T2)|Observed|`src/app/api/(user)/help/insert/route.tsx:18`, `src/app/api/test-schema/route.ts:4`, `src/app/api/test/route.ts:4`|
|E11|Low|Raw stored role `admin` is used as a staff test in routes that never consult the staff permission model: PDF and report routes, report insert and update, and the site facility-area read, which drops the organization filter for it. On main-dev the KPI report routes and the KPI Monitoring actions also admit raw `admin` beside `org_admin` and skip the plan-feature check for it, within the session organization. Two authority models coexist|Observed|`src/app/api/(user)/pdf/generate/route.tsx:9`, `src/app/api/(user)/report-pdf/route.tsx:9`, `src/app/api/(user)/esg/report/insert/route.tsx:42`, `src/app/api/site/get/route.ts:43`, `src/server/reports/kpi-roadmap/response.ts:70`, `src/server/reports/kpi-roadmap/response.ts:75`, `src/app/(user)/kpi-monitoring/actions.ts:32`|
|E12|Low|Revision history by question reads entries by organization but not by site assignment, so a site-limited user in the organization can read revision history of other sites. The GHG dashboard does the same: it lists every site of the organization and applies no assignment filter. Intra-organization|Observed|`src/app/api/assessment/v2/revisions/question/route.ts:63`, `src/app/api/ghg-dashboard/route.ts:33`|
|E13|Low|`GET /api/admin/cron/cleanup-reports` runs the same deleting logic as `POST`. The route accepts a cron secret in `Authorization` or `x-cron-secret`, but the proxy marks the path `super_admin` and answers 401 to a request without a session cookie, so the secret branch is unreachable through the proxy. The path is not among the `vercel.json` crons|Observed|`src/app/api/admin/cron/cleanup-reports/route.ts:15`, `src/app/api/admin/cron/cleanup-reports/route.ts:70`, `src/proxy.tsx:41`|
|E14|Low|The proxy maps assistant `corrections`, `fine-tune`, `eval` and `status-check` to `ai_settings.view` for every method. `POST /api/assistant/status-check` has no check of its own, reads running fine-tune jobs of all organizations, updates their status and can register a model as active, so a view-only staff role can trigger it|Observed|`src/lib/admin-access/routes.ts:38`, `src/app/api/assistant/status-check/route.ts:98`, `src/app/api/assistant/status-check/route.ts:127`|
|E15|Low|`GET /api/admin/question-structure` builds a file path from the `year` and `ques_code` query values with no containment and a `.json` suffix. Staff with `question_builder.view` only, and only `factor` and `units` are returned|Observed|`src/app/api/admin/question-structure/route.tsx:27`, `src/app/api/admin/question-structure/route.tsx:43`|
|E16|Low|`GET /api/auth/session-status`, the poll that signs out deleted, inactive or expired users, now reads the session with `readAuthSession`, which throws on a lookup failure. The catch answers `active: true`, so a failed session or database read keeps the client signed in instead of reporting no session. Data routes still resolve identity themselves, so this affects forced sign-out only|Observed on main-dev. Before, `getAuthSession` swallowed the error and the route answered `no_session`|`src/app/api/auth/session-status/route.ts:7`, `src/app/api/auth/session-status/route.ts:42`, `src/app/api/auth/session-status/route.ts:44`|

### main-dev status (d4a35ffd2)

|ID|Status|Note|
|---|---|---|
|E1|Holds, moved|Proxy developer check now `src/proxy.tsx:180`|
|E2|Holds, moved|Lookups gained an optional KPI memo context. Still no session read|
|E3|Holds|Unchanged|
|E4|Holds, moved|Raw `admin` feature skip now `src/proxy.tsx:162`|
|E5|Holds|Unchanged|
|E6|Holds|Unchanged|
|E7|Holds, moved|Wrapper map changed for KPI and decarbonisation tables. Parser unchanged|
|E8|Holds|401 handlers|
|E9|Holds|Unchanged|
|E10|Holds|Unchanged|
|E11|Holds, widened|KPI report routes and KPI Monitoring actions also accept raw `admin`|
|E12|Holds|Unchanged|
|E13|Holds|Unchanged|
|E14|Holds|Unchanged|
|E15|Holds|Unchanged|
|E16|New|Session status fails open on a lookup error|

Cross-check of multi-tenancy.md: T1 confirmed (E10). T2 confirmed. T3 consistent: the option fetch reads a shared table by id (`src/app/api/(user)/esg/assessment/fetch/route.tsx:36`). Its open question 6 (route files with data access and no recognized auth call) is resolved in the counts below: the unguarded set is small and listed in Open surface.

## Open surface

Handlers with no identity check: `/api/developer/mappings` (GET, POST), `/api/developer/mappings/sync` (POST), `/api/(user)/help/insert`, test and sample routes, two static downloads (the nine OPEN handlers). The countries and states lookups are classed REFERENCE. Server actions with no session read: the six files in E2 (nine exported functions), plus `getCountries` and `getResourcesCategory`, which are reference data.

## Cross-tenant by design

- Staff routes under `/api/admin` and mapped staff paths. Organization comes from the URL or body, checked against staff permission, not against any organization.
- Cron and worker routes: `/api/cron/*`, `/api/cleanup-pdfs`, `/api/growlity-sync`, `/api/assistant/eval-weekly`, `/api/internal/brsr-xbrl/*`.
- Supplier portal: reach by assessment reference. Supplier identity is separate from organization users.
- Materiality survey answers: reach by path token. `src/app/api/materiality-survey/[token]/answers/route.ts`.

## Edge cases and quirks

- Staff-or-client dual routes (user, site, organization write): organization from the body when a staff context exists, else from the session. KEEP, and FIX the role-gap in E4.
- Organization id is a string on some tables, a number on others, so comparisons mix `Number` and `String`. FIX with one type.
- Write by id after read (E9). FIX by adding the organization to the write.
- Staff identity split between raw role and permission model (E11). DECIDE one. FIX: reject on create any role outside the client role list (E4).

## Open questions

1. Is `/api/developer/*` still used? Is anything in front of the deployment blocking it (E1)?
2. Are server action endpoints reachable without a UI session in the deployment (E2)?
3. Not read: `requireReportSession`, `getOrgAdmin`, `getSupplierUser`, the materiality survey token model. Confirm they enforce reference ownership.
4. Which `sql_mode` does production MySQL use (E3)?
5. Is the Users screen reachable by `manager` and `owner` roles (E4)?
6. Are `CRON_SECRET` and the BRSR secrets set in every environment (E5)?
7. The ORG-UNREVIEWED handlers need an individual query read. List is in the appendix.
8. Can a client-organization user with the stored role `admin` log in and act, and does anything outside the proxy and the E11 routes treat that role as staff (E4)?

## Sources

`src/proxy.tsx`, `src/lib/admin-access/routes.ts`, `src/lib/materiality-assessment/routeAuth.ts`, `src/lib/supplier-assessment/routeAuth.ts`, `src/lib/brsr-xbrl/workerAuth.ts`, `src/models/log-models/auditAccess.ts`, `src/models/decarbonisation-models/target.service.ts`, `src/services/assistant/securityScoping.ts`, `src/services/assistant/dbMiddleware.ts`, the route and action files cited inline. Inventory and ownership: [inventory](../inventory.md). Script: `tools/enforcement.py`.

## Appendix: per-route trace

Generated by `python tools/enforcement.py --write`. Actor and org columns list the evidence kinds found (heuristic). Evidence cites the first guard line or the reviewed line.

<!-- APPENDIX START -->

Class counts (handlers, after the hand-reviewed rows): ORG 143, STAFF 114, ORG-ADMIN 54, ORG-VIA-HELPER 17, ORG-UNREVIEWED 12, SUPPLIER 12, OPEN 9, ACTION-CALLER-ORG 9, WORKER 7, REFERENCE 5, SESSION-NO-DATA 4, NONE-NO-DATA 3, ORG-ROLE-GAP 3, WORKER-FAIL-OPEN 3, STAFF-RAW-ROLE 2, DEVELOPER 2, TOKEN 1, ORG-RAW-SQL 1. Total 401 handlers in 301 route files and 17 action files. The two dual client-and-staff rows count as STAFF.


### accounts

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/user/change-name` |POST |session, staff_perm |org_session |STAFF |`src/app/api/(admin)/user/change-name/route.tsx:13`|
|`/api/user/change-password` |POST |session, staff_perm |org_session |STAFF |`src/app/api/(admin)/user/change-password/route.tsx:16`|
|`/api/admin/exit-impersonation` |GET |none seen |none seen |NONE-NO-DATA |`src/app/api/admin/exit-impersonation/route.ts`|
|`/api/auth/[...all]` |(module) |none seen |none seen |NONE-NO-DATA |`src/app/api/auth/[...all]/route.ts`|
|`/api/auth/session-status` |GET |session (`readAuthSession`, uncached, throws on failure) |org_session, org_where |ORG |`src/app/api/auth/session-status/route.ts:7`|

### approvals

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/admin/change-requests/[id]/decision` |POST |staff_perm (proxy super_admin) |none seen |STAFF |`src/app/api/admin/change-requests/[id]/decision/route.ts:18`|
|`/api/admin/change-requests/[id]` |GET |staff_perm (proxy super_admin) |none seen |STAFF |`src/app/api/admin/change-requests/[id]/route.ts:9`|
|`/api/admin/change-requests` |GET |staff_perm (proxy super_admin) |none seen |STAFF |`src/app/api/admin/change-requests/route.ts:7`|
|`/api/approvals/esg-data-management/[packetId]` |GET |session |org_session, owned |ORG |`src/app/api/approvals/esg-data-management/[packetId]/route.ts:17`|
|`/api/approvals/esg-data-management/decision` |POST |session |org_session, org_where, owned |ORG-UNREVIEWED |`src/app/api/approvals/esg-data-management/decision/route.ts:39`|
|`/api/approvals/esg-data-management` |GET |session |org_session, owned |ORG |`src/app/api/approvals/esg-data-management/route.ts:25`|
|`/api/approvals/ghg-emissions/decision` |POST |session |org_session, org_where, owned |ORG-UNREVIEWED |`src/app/api/approvals/ghg-emissions/decision/route.ts:35`|
|`/api/approvals/ghg-emissions` |GET |session |org_session, org_where, owned |ORG-UNREVIEWED |`src/app/api/approvals/ghg-emissions/route.ts:209`|

### assistant

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/admin/knowledge/presigned-url` |GET |staff_perm (proxy ai_settings.view) |none seen |STAFF |`src/app/api/admin/knowledge/presigned-url/route.ts:7`|
|`/api/admin/knowledge` |GET,POST,DELETE |session, staff_perm (proxy ai_settings.view) |none seen |STAFF |`src/app/api/admin/knowledge/route.ts:19`|
|`/api/assistant/chat` |POST |session |org_compare, org_session, org_value |ORG |`src/app/api/assistant/chat/route.ts:92`|
|`/api/assistant/chat/sessions` |GET,DELETE |session |org_session, org_where |ORG |`src/app/api/assistant/chat/sessions/route.ts:8`|
|`/api/assistant/context/esg-summary` |GET |session |org_session, org_value |ORG |`src/app/api/assistant/context/esg-summary/route.ts:9`|
|`/api/assistant/context/ghg-summary` |GET |session |org_session, org_value |ORG |`src/app/api/assistant/context/ghg-summary/route.ts:9`|
|`/api/assistant/context/scopes` |GET |session |org_session, org_value |ORG |`src/app/api/assistant/context/scopes/route.ts:9`|
|`/api/assistant/corrections` |GET,PATCH,DELETE |session, staff_perm (proxy ai_settings.view) |org_session |STAFF |`src/app/api/assistant/corrections/route.ts:13`|
|`/api/assistant/eval/results` |GET |session (proxy ai_settings.view) |org_session |STAFF |`src/app/api/assistant/eval/results/route.ts:7`|
|`/api/assistant/eval/run` |POST |session (proxy ai_settings.view) |org_session |STAFF |`src/app/api/assistant/eval/run/route.ts:7`|
|`/api/assistant/eval-weekly` |GET |secret |org_where |WORKER |`src/app/api/assistant/eval-weekly/route.ts:7`|
|`/api/assistant/feedback` |POST |session |org_session |ORG |`src/app/api/assistant/feedback/route.ts:12`|
|`/api/assistant/fine-tune` |POST |session, staff_perm (proxy ai_settings.view) |org_session, org_where |STAFF |`src/app/api/assistant/fine-tune/route.ts:12`|
|`/api/assistant/status-check` |POST |none seen in route, proxy ai_settings.view only (E14) |org_compare, org_value, org_where |STAFF |`src/app/api/assistant/status-check/route.ts`|

### audit

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/admin/admin-logs/[id]` |GET |staff_perm (proxy admin_logs.view) |none seen |STAFF |`src/app/api/admin/admin-logs/[id]/route.ts:13`|
|`/api/admin/admin-logs/filter-options` |GET |staff_perm (proxy admin_logs.view) |none seen |STAFF |`src/app/api/admin/admin-logs/filter-options/route.ts:9`|
|`/api/admin/admin-logs` |GET |staff_perm (proxy admin_logs.view) |none seen |STAFF |`src/app/api/admin/admin-logs/route.ts:9`|
|`/api/admin/audit-logs/[id]` |GET |staff_perm (proxy audit_logs.view) |none seen |STAFF |`src/app/api/admin/audit-logs/[id]/route.ts:18`|
|`/api/admin/audit-logs/actors/[userId]/summary` |GET |staff_perm (proxy audit_logs.view) |none seen |STAFF |`src/app/api/admin/audit-logs/actors/[userId]/summary/route.ts:9`|
|`/api/admin/audit-logs/archives/[archiveId]` |GET |staff_perm (proxy audit_logs.view) |org_compare, org_where |STAFF |`src/app/api/admin/audit-logs/archives/[archiveId]/route.ts:12`|
|`/api/admin/audit-logs/export` |GET |session, staff_perm (proxy audit_logs.view) |none seen |STAFF |`src/app/api/admin/audit-logs/export/route.ts:14`|
|`/api/admin/audit-logs/filter-options` |GET |staff_perm (proxy audit_logs.view) |none seen |STAFF |`src/app/api/admin/audit-logs/filter-options/route.ts:9`|
|`/api/admin/audit-logs` |GET |staff_perm (proxy audit_logs.view) |none seen |STAFF |`src/app/api/admin/audit-logs/route.ts:9`|
|`/api/admin/dashboard/login-activity` |GET |staff_perm (proxy dashboard.view) |none seen |STAFF |`src/app/api/admin/dashboard/login-activity/route.ts:33`|
|`/api/user/audit-logs/[id]` |GET |audit_viewer |org_session |ORG |`src/app/api/user/audit-logs/[id]/route.ts:15`|
|`/api/user/audit-logs/actors/[userId]/summary` |GET |audit_viewer |org_session |ORG |`src/app/api/user/audit-logs/actors/[userId]/summary/route.ts:9`|
|`/api/user/audit-logs/export` |GET |audit_viewer |org_session |ORG |`src/app/api/user/audit-logs/export/route.ts:13`|
|`/api/user/audit-logs/filter-options` |GET |audit_viewer |org_session |ORG |`src/app/api/user/audit-logs/filter-options/route.ts:9`|
|`/api/user/audit-logs` |GET |audit_viewer |org_session |ORG |`src/app/api/user/audit-logs/route.ts:9`|

### brsr

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/brsr/comparison` |GET |session |org_session |ORG |`src/app/api/brsr/comparison/route.ts:10`|
|`/api/brsr/empty` |POST |session |org_session, org_where |ORG |`src/app/api/brsr/empty/route.ts:11`|
|`/api/brsr/get` |GET |session |org_session |ORG |`src/app/api/brsr/get/route.ts:9`|
|`/api/brsr/report/generate` |POST,GET |session |org_compare, org_session |ORG |`src/app/api/brsr/report/generate/route.ts:13`|
|`/api/brsr/save` |POST |session |org_session |ORG |`src/app/api/brsr/save/route.ts:9`|
|`/api/brsr/upload` |POST |session |org_session |ORG |`src/app/api/brsr/upload/route.ts:12`|
|`/api/brsr/xbrl/jobs/[jobId]/download` |GET |session |org_session |ORG |`src/app/api/brsr/xbrl/jobs/[jobId]/download/route.ts:13`|
|`/api/brsr/xbrl/jobs/[jobId]` |GET |session |org_session |ORG |`src/app/api/brsr/xbrl/jobs/[jobId]/route.ts:12`|
|`/api/brsr/xbrl/jobs` |POST |session |org_session |ORG |`src/app/api/brsr/xbrl/jobs/route.ts:11`|
|`/api/internal/brsr-xbrl/jobs/[jobId]/complete` |POST |secret |none seen |WORKER |`src/app/api/internal/brsr-xbrl/jobs/[jobId]/complete/route.ts:21`|
|`/api/internal/brsr-xbrl/jobs/[jobId]/fail` |POST |secret |none seen |WORKER |`src/app/api/internal/brsr-xbrl/jobs/[jobId]/fail/route.ts:12`|
|`/api/internal/brsr-xbrl/next-job` |GET |secret |none seen |WORKER |`src/app/api/internal/brsr-xbrl/next-job/route.ts:8`|
|`/api/internal/brsr-xbrl/reconcile` |POST |secret |none seen |WORKER |`src/app/api/internal/brsr-xbrl/reconcile/route.ts:8`|

### calculation

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`app/(user)/assessment/energy/actions/cv-settings-actions.ts` |getFuelCVSettingsForSite, saveFuelCVOverride, removeFuelCVOverride, saveAndRecalculate |session |org_session, org_where |ORG |`src/app/(user)/assessment/energy/actions/cv-settings-actions.ts (helper)`|
|`/api/assessment/energy` |GET |session |org_session, org_where, owned |ORG |`src/app/api/(user)/assessment/energy/route.tsx:15`|
|`/api/admin/duckdb-visual` |GET,POST |session, staff_perm (proxy duckdb_analytics.view) |org_session, org_value, org_where |STAFF |`src/app/api/admin/duckdb-visual/route.ts:27`|

### dashboard

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/ghg-dashboard` |GET |session |org_session, org_where |ORG |`src/app/api/ghg-dashboard/route.ts:9`|

### decarbonisation

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`app/(user)/decarbonisation/targets/actions.ts` |loadDecarbonisationTab |session |org_session |ORG |`src/app/(user)/decarbonisation/targets/actions.ts:12`|
|`/api/user/decarbonisation/management-summary/export` |POST |session |org_session, org_where |ORG |`src/app/api/user/decarbonisation/management-summary/export/route.ts:77`|
|`/api/user/decarbonisation/management-summary` |GET |session |org_session |ORG |`src/app/api/user/decarbonisation/management-summary/route.ts:17`|
|`/api/user/decarbonisation/targets/[id]/action-plan` |GET,POST |session |org_session |ORG |`src/app/api/user/decarbonisation/targets/[id]/action-plan/route.ts:179`|
|`/api/user/decarbonisation/targets/[id]/action-plan/translations` |POST |session |org_session |ORG |`src/app/api/user/decarbonisation/targets/[id]/action-plan/translations/route.ts:179`|
|`/api/user/decarbonisation/targets/[id]/activate` |POST |session |none seen |ORG-VIA-HELPER |`src/app/api/user/decarbonisation/targets/[id]/activate/route.ts:12`|
|`/api/user/decarbonisation/targets/[id]/baseline/finalize` |POST |session |none seen |ORG-VIA-HELPER |`src/app/api/user/decarbonisation/targets/[id]/baseline/finalize/route.ts:12`|
|`/api/user/decarbonisation/targets/[id]/baseline` |GET,POST |session |none seen |ORG-VIA-HELPER |`src/app/api/user/decarbonisation/targets/[id]/baseline/route.ts:12`|
|`/api/user/decarbonisation/targets/[id]/monthly-inventory` |GET |session |org_session |ORG |`src/app/api/user/decarbonisation/targets/[id]/monthly-inventory/route.ts:15`|
|`/api/user/decarbonisation/targets/[id]/personal-checklist` |GET,PUT |session |none seen |ORG-VIA-HELPER |`src/app/api/user/decarbonisation/targets/[id]/personal-checklist/route.ts:18`|
|`/api/user/decarbonisation/targets/[id]/revisions` |GET |session |none seen |ORG-VIA-HELPER |`src/app/api/user/decarbonisation/targets/[id]/revisions/route.ts:9`|
|`/api/user/decarbonisation/targets/[id]` |GET,PATCH,DELETE |session |none seen |ORG-VIA-HELPER |`src/app/api/user/decarbonisation/targets/[id]/route.ts:12`|
|`/api/user/decarbonisation/targets/baseline` |GET |session |none seen |ORG-VIA-HELPER |`src/app/api/user/decarbonisation/targets/baseline/route.ts:10`|
|`/api/user/decarbonisation/targets/minimum-reference` |GET |session |org_session |ORG |`src/app/api/user/decarbonisation/targets/minimum-reference/route.ts:11`|
|`/api/user/decarbonisation/targets/physical-activity` |GET |session |none seen |ORG-VIA-HELPER |`src/app/api/user/decarbonisation/targets/physical-activity/route.ts:10`|
|`/api/user/decarbonisation/targets` |GET,POST |session |none seen |ORG-VIA-HELPER |`src/app/api/user/decarbonisation/targets/route.ts:10`|

### entries

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`app/(user)/sites/[siteId]/assessment/_form/server/get.ts` |getFormConfig |none seen |none seen |NONE-NO-DATA |`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts`|
|`/api/assessment/delete` |POST |session |org_session, org_where |ORG-UNREVIEWED |`src/app/api/(user)/assessment/delete/route.tsx:15`|
|`/api/assessment/download` |GET |none seen |none seen |OPEN |`src/app/api/(user)/assessment/download/route.tsx`|
|`/api/assessment/skip` |POST |session |org_session, org_value, org_where, owned |ORG |`src/app/api/(user)/assessment/skip/route.tsx:14`|
|`/api/download-template` |GET |none seen |none seen |OPEN |`src/app/api/(user)/download-template/route.ts`|
|`/api/assessment/v2/bulk-delete` |POST |session |org_compare, org_session, org_where, owned |ORG |`src/app/api/assessment/v2/bulk-delete/route.ts:117`|
|`/api/assessment/v2/bulk-insert` |POST |session |org_session, org_value, org_where, owned |ORG-UNREVIEWED |`src/app/api/assessment/v2/bulk-insert/route.ts:34`|
|`/api/assessment/v2/delete` |POST |session |org_compare, org_session, org_where, owned |ORG |`src/app/api/assessment/v2/delete/route.ts:85`|
|`/api/assessment/v2/insert` |POST |session |org_session, org_value, org_where, owned |ORG-UNREVIEWED |`src/app/api/assessment/v2/insert/route.ts:24`|
|`/api/assessment/v2/revisions/[entryId]` |GET |session |org_compare, org_session, org_where |ORG |`src/app/api/assessment/v2/revisions/[entryId]/route.ts:48`|
|`/api/assessment/v2/revisions/question` |GET |session |org_session, org_where |ORG |`src/app/api/assessment/v2/revisions/question/route.ts:63`|
|`/api/assessment/v2/skip` |POST |session |org_session, org_value, org_where, owned |ORG-UNREVIEWED |`src/app/api/assessment/v2/skip/route.ts:16`|
|`/api/assessment/v2/update` |POST |session |org_compare, org_session, org_where, owned |ORG |`src/app/api/assessment/v2/update/route.ts:381`|
|`/api/ghg-protocol/metadata` |GET |session |none seen |SESSION-NO-DATA |`src/app/api/ghg-protocol/metadata/route.ts:9`|
|`/api/questions/by-scope` |GET |session |org_session, org_where |ORG |`src/app/api/questions/by-scope/route.ts:45`|

### esg

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`app/(user)/ESG_Data_Management/actions/getActiveSubmissionKeys.ts` |getActiveSubmissionKeys |session |org_session, org_where |ORG-UNREVIEWED |`src/app/(user)/ESG_Data_Management/actions/getActiveSubmissionKeys.ts:16`|
|`app/(user)/ESG_Data_Management/actions/getmethod.ts` |getPreviousMethodDetail, getPreviousMethod |none seen |org_compare, org_where |ACTION-CALLER-ORG |`src/app/(user)/ESG_Data_Management/actions/getmethod.ts:117`|
|`app/(user)/ESG_Data_Management/actions/getPillarRedirect.ts` |getPillarRedirectPath, getNewRoutePillarRedirectPath, getCorporateDisclosuresRedirectPath |session |org_session |ORG |`src/app/(user)/ESG_Data_Management/actions/getPillarRedirect.ts (helper)`|
|`app/(user)/ESG_Data_Management/actions/getpreviousunit.ts` |getPreviousUnitDetail, getPreviousAirQualityUnits, getPreviousUnit |none seen |org_compare, org_where |ACTION-CALLER-ORG |`src/app/(user)/ESG_Data_Management/actions/getpreviousunit.ts:460`|
|`app/(user)/ESG_Data_Management/actions/previewWorkforceImpact.ts` |previewWorkforceImpact |session |org_session, org_where, owned |ORG-UNREVIEWED |`src/app/(user)/ESG_Data_Management/actions/previewWorkforceImpact.ts:37`|
|`app/(user)/ESG_Data_Management/actions/submit-validation-autofetch.ts` |validateSiteAutoFetchSubmit |none seen |none seen |ACTION-CALLER-ORG |`src/app/(user)/ESG_Data_Management/actions/submit-validation-autofetch.ts:82`|
|`app/(user)/ESG_Data_Management/actions/submit-validation-corporate.ts` |validateCorporateSubmit |none seen |org_where |ACTION-CALLER-ORG |`src/app/(user)/ESG_Data_Management/actions/submit-validation-corporate.ts:40`|
|`/api/esg-dashboard/environmental/decarbonization` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/environmental/decarbonization/route.ts:10`|
|`/api/esg-dashboard/environmental/energy` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/environmental/energy/route.ts:12`|
|`/api/esg-dashboard/environmental/environment` |GET |session |org_session, org_where, owned, site_filter |ORG-UNREVIEWED |`src/app/api/esg-dashboard/environmental/environment/route.ts:21`|
|`/api/esg-dashboard/environmental/ghg-air-emissions` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/environmental/ghg-air-emissions/route.ts:29`|
|`/api/esg-dashboard/environmental/materials` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/environmental/materials/route.ts:10`|
|`/api/esg-dashboard/environmental/waste` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/environmental/waste/route.ts:10`|
|`/api/esg-dashboard/environmental/water` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/environmental/water/route.ts:10`|
|`/api/esg-dashboard/governance/board-governance` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/governance/board-governance/route.ts:12`|
|`/api/esg-dashboard/governance/economic` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/governance/economic/route.ts:12`|
|`/api/esg-dashboard/governance/fair-ethical` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/governance/fair-ethical/route.ts:12`|
|`/api/esg-dashboard/governance/privacy-data-security` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/governance/privacy-data-security/route.ts:12`|
|`/api/esg-dashboard/governance` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/governance/route.ts:12`|
|`/api/esg-dashboard/governance/stakeholder-engagement` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/governance/stakeholder-engagement/route.ts:12`|
|`/api/esg-dashboard/social/csr-local` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/social/csr-local/route.ts:12`|
|`/api/esg-dashboard/social/diversity` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/social/diversity/route.ts:12`|
|`/api/esg-dashboard/social/employment` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/social/employment/route.ts:12`|
|`/api/esg-dashboard/social/human-rights` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/social/human-rights/route.ts:12`|
|`/api/esg-dashboard/social/labour-mgmt` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/social/labour-mgmt/route.ts:12`|
|`/api/esg-dashboard/social/learning-dev` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/social/learning-dev/route.ts:12`|
|`/api/esg-dashboard/social/OccHealthSafety` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/social/OccHealthSafety/route.ts:12`|
|`/api/esg-dashboard/social` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/social/route.ts:12`|
|`/api/esg-data-report-docx` |POST,GET |session |org_session, org_value, org_where |ORG |`src/app/api/esg-data-report-docx/route.ts (helper)`|
|`/api/ESG_Data_Management/v1/revisions/question` |GET |session |org_session, org_where |ORG |`src/app/api/ESG_Data_Management/v1/revisions/question/route.ts:102`|
|`/api/ESG_Data_Management/v1/schema` |GET |session |org_session |ORG |`src/app/api/ESG_Data_Management/v1/schema/route.ts:10`|
|`/api/ESG_Data_Management/v1/submissions/[submissionId]/revisions` |GET |session |org_compare, org_session, org_where |ORG-UNREVIEWED |`src/app/api/ESG_Data_Management/v1/submissions/[submissionId]/revisions/route.ts:102`|
|`/api/ESG_Data_Management/v1/submissions/delete` |POST |session |org_compare, org_session, org_where, owned |ORG |`src/app/api/ESG_Data_Management/v1/submissions/delete/route.ts:13`|
|`/api/ESG_Data_Management/v1/submissions/detail` |GET |session |org_compare, org_session, org_where |ORG |`src/app/api/ESG_Data_Management/v1/submissions/detail/route.ts:39`|
|`/api/ESG_Data_Management/v1/submissions/list` |GET |session |org_session, org_value, owned |ORG |`src/app/api/ESG_Data_Management/v1/submissions/list/route.ts:10`|
|`/api/ESG_Data_Management/v1/submissions/save` |POST |session |org_compare, org_session, org_value, org_where, owned |ORG |`src/app/api/ESG_Data_Management/v1/submissions/save/route.ts:25`|

### factors

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/exceptional-factors/[id]` |GET,PUT,DELETE |staff_perm (proxy emission_factors.view) |none seen |STAFF |`src/app/api/(admin)/exceptional-factors/[id]/route.ts:20`|
|`/api/exceptional-factors` |GET,POST |staff_perm (proxy emission_factors.view) |none seen |STAFF |`src/app/api/(admin)/exceptional-factors/route.ts:19`|
|`/api/admin/emission-factor-values/[id]` |PUT |staff_perm (proxy emission_factors.view) |none seen |STAFF |`src/app/api/admin/emission-factor-values/[id]/route.ts:40`|
|`/api/admin/emission-factors/bulk-clone` |POST |session, staff_perm (proxy emission_factors.view) |none seen |STAFF |`src/app/api/admin/emission-factors/bulk-clone/route.ts:12`|
|`/api/admin/emission-factors/bulk-import` |POST |session, staff_perm (proxy emission_factors.view) |none seen |STAFF |`src/app/api/admin/emission-factors/bulk-import/route.ts:22`|
|`/api/admin/emission-factors/template` |GET |staff_perm (proxy emission_factors.view) |none seen |STAFF |`src/app/api/admin/emission-factors/template/route.ts:8`|

### files

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/attachments/download` |GET |session |org_session, org_where |ORG |`src/app/api/attachments/download/route.ts:28`|
|`/api/document/download` |GET |session |org_session, org_where |ORG |`src/app/api/document/download/route.ts:15`|
|`/api/pdf/extract-text` |POST |session |none seen |SESSION-NO-DATA |`src/app/api/pdf/extract-text/route.ts:10`|

### intensity

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/intensity-metrics/calculate` |GET |session |org_session, org_value |ORG |`src/app/api/intensity-metrics/calculate/route.ts:18`|
|`/api/org-intensity-metrics/create` |POST |session |org_compare, org_session, org_value, org_where |ORG |`src/app/api/org-intensity-metrics/create/route.ts:24`|
|`/api/org-intensity-metrics/update` |PUT |session |org_compare, org_session |ORG |`src/app/api/org-intensity-metrics/update/route.ts:31`|

### kpi

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`app/(user)/kpi-monitoring/actions.ts` |fetchUserSitesAction, fetchKpiReportUserSitesAction, fetchKpiSiteSummariesAction, fetchTargetsMonitoringSetupAction, saveMonitoringSetupAction, removeCustomTargetHorizonAction, fetchKpiLibraryScopeAction, isAuthorizedToManageKpis, isAuthorizedToRemoveKpi, toggleKpiSelectionAction, batchAddKpiSelectionsAction, fetchKpiDashboardAction, fetchMyKpisPageAction, fetchConfiguredMyKpisAction, saveKpiTargetAction, createKpiTargetAction, createCustomKpiAction, fetchCustomKpisAction, fetchCustomKpiAction, updateCustomKpiAction, deleteCustomKpiAction, fetchPredictiveLookoutAction, fetchKpiHistoricalActualsAction |session |org_session, org_where, owned |ORG |`src/app/(user)/kpi-monitoring/actions.ts:195`|
|`app/(user)/kpi-monitoring/insert-data/actions.ts` |fetchKpiInsertDataAction, saveKpiInsertDataAction |session |org_session, org_value, org_where, owned |ORG |`src/app/(user)/kpi-monitoring/insert-data/actions.ts:64`|
|`/api/export-kpi-report-docx` |GET |session in helper, role `org_admin` or raw `admin`, feature `reports.kpi.download` (raw `admin` skips it) |org_session in helper, site checked against org in the adapter |ORG-VIA-HELPER |`src/server/reports/kpi-roadmap/response.ts:65`|
|`/api/kpi-report-preview/file` |GET |session in helper, as preview |org_session in helper, stored file looked up by session org, site, year, locale |ORG-VIA-HELPER |`src/server/reports/kpi-roadmap/storedReport.ts:35`|
|`/api/kpi-report-preview` |GET |session in helper, role `org_admin` or raw `admin`, feature `reports.kpi.preview` (raw `admin` skips it) |org_session in helper, stored report row keyed by session org |ORG-VIA-HELPER |`src/server/reports/kpi-roadmap/response.ts:188`|

### materiality

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/admin/materiality-assessment/classifications/[code]/restore` |POST |growlity_admin_guard (proxy materiality_assessment.manage) |none seen |STAFF |`src/app/api/admin/materiality-assessment/classifications/[code]/restore/route.ts:7`|
|`/api/admin/materiality-assessment/classifications/[code]` |GET,PATCH,DELETE |growlity_admin_guard (proxy materiality_assessment.manage, materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/classifications/[code]/route.ts:20`|
|`/api/admin/materiality-assessment/classifications` |GET |growlity_admin_guard (proxy materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/classifications/route.ts:15`|
|`/api/admin/materiality-assessment/frameworks/[code]/restore` |POST |growlity_admin_guard (proxy materiality_assessment.manage) |none seen |STAFF |`src/app/api/admin/materiality-assessment/frameworks/[code]/restore/route.ts:7`|
|`/api/admin/materiality-assessment/frameworks/[code]` |GET,PATCH,DELETE |growlity_admin_guard (proxy materiality_assessment.manage, materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/frameworks/[code]/route.ts:10`|
|`/api/admin/materiality-assessment/frameworks` |GET,POST |growlity_admin_guard (proxy materiality_assessment.manage, materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/frameworks/route.ts:9`|
|`/api/admin/materiality-assessment/org-questions/[id]/copy` |POST |growlity_admin_guard (proxy materiality_assessment.manage) |none seen |STAFF |`src/app/api/admin/materiality-assessment/org-questions/[id]/copy/route.ts:17`|
|`/api/admin/materiality-assessment/org-questions` |GET |growlity_admin_guard (proxy materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/org-questions/route.ts:17`|
|`/api/admin/materiality-assessment/questions/[id]/restore` |POST |growlity_admin_guard (proxy materiality_assessment.manage) |none seen |STAFF |`src/app/api/admin/materiality-assessment/questions/[id]/restore/route.ts:7`|
|`/api/admin/materiality-assessment/questions/[id]` |GET,PATCH,DELETE |growlity_admin_guard (proxy materiality_assessment.manage, materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/questions/[id]/route.ts:11`|
|`/api/admin/materiality-assessment/questions/import` |POST |growlity_admin_guard (proxy materiality_assessment.manage) |none seen |STAFF |`src/app/api/admin/materiality-assessment/questions/import/route.ts:12`|
|`/api/admin/materiality-assessment/questions` |GET,POST |growlity_admin_guard (proxy materiality_assessment.manage, materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/questions/route.ts:22`|
|`/api/admin/materiality-assessment/stakeholder-groups` |GET |growlity_admin_guard (proxy materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/stakeholder-groups/route.ts:8`|
|`/api/admin/materiality-assessment/topics/[id]/restore` |POST |growlity_admin_guard (proxy materiality_assessment.manage) |none seen |STAFF |`src/app/api/admin/materiality-assessment/topics/[id]/restore/route.ts:7`|
|`/api/admin/materiality-assessment/topics/[id]` |GET,PATCH,DELETE |growlity_admin_guard (proxy materiality_assessment.manage, materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/topics/[id]/route.ts:11`|
|`/api/admin/materiality-assessment/topics` |GET,POST |growlity_admin_guard (proxy materiality_assessment.manage, materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/topics/route.ts:10`|
|`/api/admin/materiality-assessment/translations/[table]/[id]` |PUT |growlity_admin_guard (proxy materiality_assessment.manage) |none seen |STAFF |`src/app/api/admin/materiality-assessment/translations/[table]/[id]/route.ts:32`|
|`/api/admin/materiality-assessment/translations` |GET |growlity_admin_guard (proxy materiality_assessment.view) |none seen |STAFF |`src/app/api/admin/materiality-assessment/translations/route.ts:23`|
|`/api/cron/materiality-auto-close` |GET |secret |none seen |WORKER |`src/app/api/cron/materiality-auto-close/route.ts:6`|
|`/api/materiality-assessment/assessments/[id]/close` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/close/route.ts:7`|
|`/api/materiality-assessment/assessments/[id]/invitations/remind` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/invitations/remind/route.ts:15`|
|`/api/materiality-assessment/assessments/[id]/invitations` |GET,POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/invitations/route.ts:26`|
|`/api/materiality-assessment/assessments/[id]/launch` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/launch/route.ts:9`|
|`/api/materiality-assessment/assessments/[id]/questions` |PUT |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/questions/route.ts:13`|
|`/api/materiality-assessment/assessments/[id]/recalculate` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/recalculate/route.ts:7`|
|`/api/materiality-assessment/assessments/[id]/reopen` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/reopen/route.ts:7`|
|`/api/materiality-assessment/assessments/[id]/report/pdf` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/report/pdf/route.ts:33`|
|`/api/materiality-assessment/assessments/[id]/report` |GET |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/report/route.ts:26`|
|`/api/materiality-assessment/assessments/[id]/restore` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/restore/route.ts:7`|
|`/api/materiality-assessment/assessments/[id]/results` |GET |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/results/route.ts:7`|
|`/api/materiality-assessment/assessments/[id]` |GET,PATCH,DELETE |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/[id]/route.ts:10`|
|`/api/materiality-assessment/assessments` |GET,POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/assessments/route.ts:14`|
|`/api/materiality-assessment/classifications` |GET |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/classifications/route.ts:11`|
|`/api/materiality-assessment/frameworks` |GET |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/frameworks/route.ts:6`|
|`/api/materiality-assessment/invitations/[id]/resend` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/invitations/[id]/resend/route.ts:8`|
|`/api/materiality-assessment/invitations/[id]` |DELETE |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/invitations/[id]/route.ts:7`|
|`/api/materiality-assessment/questions/[id]/restore` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/questions/[id]/restore/route.ts:7`|
|`/api/materiality-assessment/questions/[id]` |PATCH,DELETE |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/questions/[id]/route.ts:12`|
|`/api/materiality-assessment/questions/import` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/questions/import/route.ts:9`|
|`/api/materiality-assessment/questions` |GET,POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/questions/route.ts:24`|
|`/api/materiality-assessment/stakeholder-groups` |GET |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/stakeholder-groups/route.ts:8`|
|`/api/materiality-assessment/stakeholders/[id]/restore` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/stakeholders/[id]/restore/route.ts:7`|
|`/api/materiality-assessment/stakeholders/[id]` |PATCH,DELETE |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/stakeholders/[id]/route.ts:10`|
|`/api/materiality-assessment/stakeholders/import` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/stakeholders/import/route.ts:7`|
|`/api/materiality-assessment/stakeholders` |GET,POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/stakeholders/route.ts:15`|
|`/api/materiality-assessment/topics` |GET |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/materiality-assessment/topics/route.ts:7`|
|`/api/materiality-survey/[token]/answers` |PUT |none seen |none seen |TOKEN |`src/app/api/materiality-survey/[token]/answers/route.ts`|

### notifications

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/admin/notifications/[notificationId]/read` |POST |staff_perm (proxy super_admin) |none seen |STAFF |`src/app/api/admin/notifications/[notificationId]/read/route.ts:9`|
|`/api/admin/notifications` |GET,DELETE |staff_perm (proxy super_admin) |none seen |STAFF |`src/app/api/admin/notifications/route.ts:12`|
|`/api/notifications/[notificationId]/read` |POST |session |org_session |ORG |`src/app/api/notifications/[notificationId]/read/route.ts:12`|
|`/api/notifications` |GET,DELETE |session |org_session |ORG |`src/app/api/notifications/route.ts:18`|

### operations

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/operational-metrics/create` |POST |session |org_session, owned |ORG |`src/app/api/operational-metrics/create/route.ts:12`|
|`/api/operational-metrics/delete` |DELETE |session |org_session, owned |ORG |`src/app/api/operational-metrics/delete/route.ts:13`|
|`/api/operational-metrics/get` |GET |session |org_session, org_value, org_where, owned |ORG |`src/app/api/operational-metrics/get/route.ts:15`|
|`/api/operational-metrics/update` |PUT,PATCH |session |org_session, owned |ORG |`src/app/api/operational-metrics/update/route.ts:31`|

### organizations

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/organization/delete` |POST |staff_perm (proxy organizations.delete) |org_where |STAFF |`src/app/api/(admin)/organization/delete/route.tsx:14`|
|`/api/organization/framework` |POST |session, staff_perm |org_compare, org_session, org_value, org_where |STAFF |`src/app/api/(admin)/organization/framework/route.ts:22`|
|`/api/organization/image` |GET |none seen (proxy organizations.update) |none seen |STAFF |`src/app/api/(admin)/organization/image/route.ts`|
|`/api/organization/insert` |POST |staff_perm (proxy organizations.create) |org_value |STAFF |`src/app/api/(admin)/organization/insert/route.tsx:34`|
|`/api/organization/update` |POST |session, staff_perm (proxy organizations.update) |org_compare, org_value, org_where |STAFF |`src/app/api/(admin)/organization/update/route.tsx:71`|
|`/api/organization/validate-logo` |POST |session |none seen |SESSION-NO-DATA |`src/app/api/(admin)/organization/validate-logo/route.ts:9`|
|`/api/countries` |POST |none seen |none seen |REFERENCE |`src/app/api/(utils)/countries/route.tsx`|
|`/api/states` |POST |none seen |none seen |REFERENCE |`src/app/api/(utils)/states/route.tsx`|
|`/api/organization/logo` |POST |session |org_session, org_where |ORG |`src/app/api/organization/logo/route.ts:18`|
|`/api/organization/measurement-year` |POST |session |org_session, org_where |ORG |`src/app/api/organization/measurement-year/route.ts:15`|
|`models/organization-models/GetCountries.tsx` |getCountries |none seen |none seen |REFERENCE |`src/models/organization-models/GetCountries.tsx`|

### permissions

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/user/delete` |POST |session, staff_perm (proxy users.delete) |org_where |ORG-ROLE-GAP |`src/app/api/(admin)/user/delete/route.tsx:20`|
|`/api/user/insert` |POST |session, staff_perm (proxy users.create) |org_value, org_where |ORG-ROLE-GAP |`src/app/api/(admin)/user/insert/route.tsx:23`|
|`/api/user/update` |POST |session, staff_perm (proxy users.update) |org_session, org_where |ORG-ROLE-GAP |`src/app/api/(admin)/user/update/route.tsx:20`|
|`/api/org-users/insert` |POST |session |org_session, org_where |ORG-UNREVIEWED |`src/app/api/(user)/org-users/insert/route.tsx:15`|
|`/api/org-users/list` |GET |session |org_session, org_where |ORG-RAW-SQL |`src/app/api/(user)/org-users/list/route.tsx:23`|
|`/api/org-users/update` |POST |session |org_compare, org_session, org_where |ORG |`src/app/api/(user)/org-users/update/route.tsx:11`|
|`/api/admin/get-org-user` |GET |staff_perm (proxy organizations.context_switch) |org_where |STAFF |`src/app/api/admin/get-org-user/route.ts:7`|
|`/api/admin/org-access-requests/[id]/cancel` |POST |staff_perm (proxy organizations.context_switch) |none seen |STAFF |`src/app/api/admin/org-access-requests/[id]/cancel/route.ts:9`|
|`/api/admin/org-access-requests/[id]/decision` |POST |staff_perm (proxy super_admin) |none seen |STAFF |`src/app/api/admin/org-access-requests/[id]/decision/route.ts:28`|
|`/api/admin/org-access-requests` |GET,POST |staff_perm (proxy organizations.context_switch) |org_value |STAFF |`src/app/api/admin/org-access-requests/route.ts:17`|
|`/api/admin/organization-feature-access` |GET |staff_perm organizations.create or organizations.update (proxy super_admin) |org_where |STAFF |`src/app/api/admin/organization-feature-access/route.ts:8`|
|`/api/admin/role-management/staff` |GET |staff_perm (proxy role_management.view) |none seen |STAFF |`src/app/api/admin/role-management/staff/route.ts:7`|
|`/api/admin/role-management/users/[userId]/permissions` |PUT |staff_perm (proxy role_management.manage) |none seen |STAFF |`src/app/api/admin/role-management/users/[userId]/permissions/route.ts:20`|
|`/api/admin/role-management/users/[userId]` |GET,PUT,DELETE |staff_perm (proxy role_management.manage, role_management.view) |none seen |STAFF |`src/app/api/admin/role-management/users/[userId]/route.ts:11`|
|`/api/admin/role-management/users` |GET,POST |staff_perm (proxy role_management.manage, role_management.view) |none seen |STAFF |`src/app/api/admin/role-management/users/route.ts:12`|
|`/api/feature-access` |GET |session |org_session, org_where |ORG |`src/app/api/feature-access/route.ts:9`|
|`/api/user/organization-members` |GET |session |org_session, org_where |ORG |`src/app/api/user/organization-members/route.ts:18`|

### question-builder

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/admin/form-versions` |GET,POST |staff_perm (proxy question_builder.view) |none seen |STAFF |`src/app/api/admin/form-versions/route.ts:19`|
|`/api/admin/question-structure` |GET |staff_perm question_builder.view (proxy super_admin) |none seen |STAFF |`src/app/api/admin/question-structure/route.tsx:8`|

### remove

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/sentry-example-api` |GET |none seen |none seen |OPEN |`src/app/api/sentry-example-api/route.ts`|
|`/api/test` |GET |none seen |none seen |OPEN |`src/app/api/test/route.ts`|
|`/api/test-schema` |GET |none seen |none seen |OPEN |`src/app/api/test-schema/route.ts`|

### reports

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/pdf/generate` |POST |session |none seen |STAFF-RAW-ROLE |`src/app/api/(user)/pdf/generate/route.tsx:9`|
|`/api/report/client-ready/generate` |POST |session |org_session, org_value, owned |ORG |`src/app/api/(user)/report/client-ready/generate/route.ts:74`|
|`/api/report/client-ready/options` |GET |session |org_session |ORG |`src/app/api/(user)/report/client-ready/options/route.ts:23`|
|`/api/report/export` |POST |session |org_session, org_value, owned |ORG |`src/app/api/(user)/report/export/route.tsx:59`|
|`/api/report/export-excel` |GET,POST |session |org_session, org_value, owned |ORG |`src/app/api/(user)/report/export-excel/route.tsx:165`|
|`/api/report/generate` |POST |session |org_session, org_value, owned |ORG |`src/app/api/(user)/report/generate/route.tsx:77`|
|`/api/report-pdf` |GET |session |none seen |STAFF-RAW-ROLE |`src/app/api/(user)/report-pdf/route.tsx:9`|
|`/api/admin/cron/cleanup-reports` |POST,GET |super_admin session (secret branch unreachable through proxy, E13) |none seen |STAFF |`src/app/api/admin/cron/cleanup-reports/route.ts:20`|
|`/api/cleanup-pdfs` |GET |secret |none seen |WORKER-FAIL-OPEN |`src/app/api/cleanup-pdfs/route.ts:11`|
|`/api/cron/report-jobs-cleanup` |GET |secret |none seen |WORKER-FAIL-OPEN |`src/app/api/cron/report-jobs-cleanup/route.ts:12`|
|`/api/ESG_Data_Management/v1/report` |GET |session |org_compare, org_session, org_where |ORG |`src/app/api/ESG_Data_Management/v1/report/route.ts:9`|
|`/api/export-dashboard-pdf` |POST,GET |session |org_compare, org_session |ORG |`src/app/api/export-dashboard-pdf/route.ts:134`|
|`/api/reports/download` |GET |session |org_session, org_where, owned |ORG |`src/app/api/reports/download/route.ts:14`|

### resources

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/help/insert` |POST |none seen |org_value |OPEN |`src/app/api/(user)/help/insert/route.tsx:18`|
|`models/resource-models/GetResourcesCategory.tsx` |getResourcesCategory |none seen |none seen |REFERENCE |`src/models/resource-models/GetResourcesCategory.tsx`|

### score

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/esg/assessment/delete` |POST |session |org_where |ORG |`src/app/api/(user)/esg/assessment/delete/route.tsx:10`|
|`/api/esg/assessment/edit` |POST |session |org_where |ORG |`src/app/api/(user)/esg/assessment/edit/route.tsx:9`|
|`/api/esg/assessment/fetch` |POST |session |none seen |REFERENCE |`src/app/api/(user)/esg/assessment/fetch/route.tsx:36`|
|`/api/esg/assessment/insert` |POST |session |org_session, org_value, org_where, owned |ORG |`src/app/api/(user)/esg/assessment/insert/route.tsx:10`|
|`/api/esg/assessment/update` |POST |session |org_where |ORG |`src/app/api/(user)/esg/assessment/update/route.tsx:9`|
|`/api/esg/assessment/update_status` |POST |session, staff_perm |org_compare, org_session, org_where, owned |ORG/STAFF (client submit pinned to org and site, publish needs staff) |`src/app/api/(user)/esg/assessment/update_status/route.tsx:13`|
|`/api/esg/entries/insert` |POST |session, staff_perm |org_compare, org_session, org_where, owned |ORG/STAFF (client pinned to org and site, reviewer skips both) |`src/app/api/(user)/esg/entries/insert/route.tsx:27`|
|`/api/esg/report/generate` |POST |session |org_compare, org_session, org_value, org_where, owned |ORG |`src/app/api/(user)/esg/report/generate/route.ts:23`|
|`/api/esg/report/insert` |POST |session |org_value, org_where |ORG |`src/app/api/(user)/esg/report/insert/route.tsx:40`|
|`/api/esg/report/organization/insert` |POST |session |org_value, org_where |ORG |`src/app/api/(user)/esg/report/organization/insert/route.tsx:15`|
|`/api/esg/report/preview` |POST |session |org_value, org_where |ORG |`src/app/api/(user)/esg/report/preview/route.tsx:11`|
|`/api/esg/report/update` |POST |session |org_value, org_where |ORG |`src/app/api/(user)/esg/report/update/route.tsx:15`|
|`/api/esg-framework-pillars` |GET |session |org_session |ORG |`src/app/api/esg-framework-pillars/route.ts:8`|
|`models/esg-assessment-models/GetEditAssessmentQuarterList.tsx` |getEditAssessmentQuarterList |none seen |org_where |ACTION-CALLER-ORG |`src/models/esg-assessment-models/GetEditAssessmentQuarterList.tsx:15`|
|`models/organization-models/GetESGsites.tsx` |getESGSites |none seen |org_where |ACTION-CALLER-ORG |`src/models/organization-models/GetESGsites.tsx:10`|

### sites

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/site/delete` |POST |session, staff_perm (proxy organizations.delete) |org_where |STAFF |`src/app/api/(admin)/site/delete/route.tsx:18`|
|`/api/site/insert` |POST |session, staff_perm (proxy organizations.create) |org_value, org_where |STAFF |`src/app/api/(admin)/site/insert/route.tsx:14`|
|`/api/site/lock` |POST |session, staff_perm (proxy organizations.update) |org_compare, org_session, org_value, org_where |STAFF |`src/app/api/(admin)/site/lock/route.tsx:23`|
|`/api/site/unlock` |POST |session, staff_perm (proxy organizations.update) |org_value, org_where |STAFF |`src/app/api/(admin)/site/unlock/route.tsx:24`|
|`/api/site/update` |POST |session, staff_perm (proxy organizations.update) |org_session, org_where |STAFF |`src/app/api/(admin)/site/update/route.tsx:16`|
|`/api/site/get` |GET |session |org_session, org_where, owned |ORG |`src/app/api/site/get/route.ts:10`|
|`/api/site/update-facility-area` |POST |session |org_session, org_where, owned |ORG |`src/app/api/site/update-facility-area/route.ts:9`|

### suppliers

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/admin/supplier-assessment/client-questions/[ref]/copy` |POST |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/client-questions/[ref]/copy/route.ts:19`|
|`/api/admin/supplier-assessment/orgs/[orgId]/questions/[ref]` |PATCH |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/orgs/[orgId]/questions/[ref]/route.ts:10`|
|`/api/admin/supplier-assessment/orgs/[orgId]/questions/import` |POST |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/orgs/[orgId]/questions/import/route.ts:6`|
|`/api/admin/supplier-assessment/orgs/[orgId]/questions` |POST |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/orgs/[orgId]/questions/route.ts:6`|
|`/api/admin/supplier-assessment/pillars/[ref]` |PATCH |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/pillars/[ref]/route.ts:14`|
|`/api/admin/supplier-assessment/questionnaires/[ref]/duplicate` |POST |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/questionnaires/[ref]/duplicate/route.ts:9`|
|`/api/admin/supplier-assessment/questionnaires/[ref]` |PATCH |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/questionnaires/[ref]/route.ts:10`|
|`/api/admin/supplier-assessment/questionnaires` |POST |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/questionnaires/route.ts:7`|
|`/api/admin/supplier-assessment/questions/[ref]` |PATCH |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/questions/[ref]/route.ts:10`|
|`/api/admin/supplier-assessment/questions/import` |POST |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/questions/import/route.ts:7`|
|`/api/admin/supplier-assessment/questions` |POST |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/questions/route.ts:7`|
|`/api/admin/supplier-assessment/themes/[ref]` |PATCH |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/themes/[ref]/route.ts:17`|
|`/api/admin/supplier-assessment/themes` |POST |growlity_admin_guard (proxy supplier_assessment.manage) |none seen |STAFF |`src/app/api/admin/supplier-assessment/themes/route.ts:11`|
|`/api/cron/supplier-translations` |GET |secret |none seen |WORKER |`src/app/api/cron/supplier-translations/route.ts:6`|
|`/api/esg-dashboard/environmental/supplier-env` |GET |session |org_session, org_where, owned, site_filter |ORG |`src/app/api/esg-dashboard/environmental/supplier-env/route.ts:10`|
|`/api/supplier-assessment/actions/[ref]/close` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/actions/[ref]/close/route.ts:18`|
|`/api/supplier-assessment/actions/[ref]/extension` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/actions/[ref]/extension/route.ts:16`|
|`/api/supplier-assessment/actions/[ref]/reopen` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/actions/[ref]/reopen/route.ts:17`|
|`/api/supplier-assessment/assessments/[ref]/accept-evidenced` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/assessments/[ref]/accept-evidenced/route.ts:11`|
|`/api/supplier-assessment/assessments/[ref]/actions` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/assessments/[ref]/actions/route.ts:28`|
|`/api/supplier-assessment/assessments/[ref]/approve` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/assessments/[ref]/approve/route.ts:11`|
|`/api/supplier-assessment/assessments/[ref]/verdicts` |PATCH |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/assessments/[ref]/verdicts/route.ts:19`|
|`/api/supplier-assessment/campaigns/[ref]/remind` |POST |org_admin_guard |org_where |ORG-ADMIN |`src/app/api/supplier-assessment/campaigns/[ref]/remind/route.ts:10`|
|`/api/supplier-assessment/campaigns` |POST |org_admin_guard |org_where |ORG-ADMIN |`src/app/api/supplier-assessment/campaigns/route.ts:22`|
|`/api/supplier-assessment/files/[ref]` |GET |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/files/[ref]/route.ts:10`|
|`/api/supplier-assessment/questionnaires/[ref]/duplicate` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/questionnaires/[ref]/duplicate/route.ts:8`|
|`/api/supplier-assessment/questionnaires/[ref]` |PATCH |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/questionnaires/[ref]/route.ts:9`|
|`/api/supplier-assessment/questionnaires` |POST |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/questionnaires/route.ts:6`|
|`/api/supplier-assessment/suppliers/[ref]/resend-login` |POST |org_admin_guard |org_where |ORG-ADMIN |`src/app/api/supplier-assessment/suppliers/[ref]/resend-login/route.ts:12`|
|`/api/supplier-assessment/suppliers/[ref]` |PATCH,DELETE |org_admin_guard |owned |ORG-ADMIN |`src/app/api/supplier-assessment/suppliers/[ref]/route.ts:13`|
|`/api/supplier-assessment/suppliers/bulk` |POST |org_admin_guard |org_where |ORG-ADMIN |`src/app/api/supplier-assessment/suppliers/bulk/route.ts:30`|
|`/api/supplier-assessment/suppliers/lookup` |GET |org_admin_guard |none seen |ORG-ADMIN |`src/app/api/supplier-assessment/suppliers/lookup/route.ts:6`|
|`/api/supplier-assessment/suppliers` |POST |org_admin_guard |org_where |ORG-ADMIN |`src/app/api/supplier-assessment/suppliers/route.ts:11`|
|`/api/supplier-portal/actions/[ref]/extension` |POST |supplier_guard |none seen |SUPPLIER |`src/app/api/supplier-portal/actions/[ref]/extension/route.ts:20`|
|`/api/supplier-portal/actions/[ref]/respond` |POST |supplier_guard |none seen |SUPPLIER |`src/app/api/supplier-portal/actions/[ref]/respond/route.ts:22`|
|`/api/supplier-portal/actions/[ref]/upload-url` |POST |supplier_guard |none seen |SUPPLIER |`src/app/api/supplier-portal/actions/[ref]/upload-url/route.ts:10`|
|`/api/supplier-portal/assessments/[ref]/answers` |PUT |supplier_guard |none seen |SUPPLIER |`src/app/api/supplier-portal/assessments/[ref]/answers/route.ts:21`|
|`/api/supplier-portal/assessments/[ref]/files` |POST |supplier_guard |none seen |SUPPLIER |`src/app/api/supplier-portal/assessments/[ref]/files/route.ts:16`|
|`/api/supplier-portal/assessments/[ref]/files/upload-url` |POST |supplier_guard |none seen |SUPPLIER |`src/app/api/supplier-portal/assessments/[ref]/files/upload-url/route.ts:10`|
|`/api/supplier-portal/assessments/[ref]/submit` |POST |supplier_guard |org_where |SUPPLIER |`src/app/api/supplier-portal/assessments/[ref]/submit/route.ts:14`|
|`/api/supplier-portal/consent` |POST |supplier_guard |none seen |SUPPLIER |`src/app/api/supplier-portal/consent/route.ts:12`|
|`/api/supplier-portal/files/[ref]` |GET,DELETE |supplier_guard |none seen |SUPPLIER |`src/app/api/supplier-portal/files/[ref]/route.ts:10`|
|`/api/supplier-portal/locale` |POST |supplier_guard |none seen |SUPPLIER |`src/app/api/supplier-portal/locale/route.ts:11`|
|`/api/supplier-portal/password` |POST |supplier_guard |none seen |SUPPLIER |`src/app/api/supplier-portal/password/route.ts:12`|

### sync

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/admin/growlity-sync` |POST,GET |staff_perm (proxy ai_settings.view) |none seen |STAFF |`src/app/api/admin/growlity-sync/route.ts:12`|
|`/api/developer/mappings` |GET,POST |none seen |none seen |OPEN |`src/proxy.tsx:179`|
|`/api/developer/mappings/sync` |POST |none seen |none seen |OPEN |`src/app/api/developer/mappings/sync/route.ts:142`|
|`/api/growlity-sync` |GET |secret |none seen |WORKER-FAIL-OPEN |`src/app/api/growlity-sync/route.ts:9`|
|`app/developer/login/actions.ts` |loginDeveloper, logoutDeveloper |developer |none seen |DEVELOPER |`src/app/developer/login/actions.ts:47`|

### translations

|Route or action|Methods|Actor and guard|Org boundary|Class|Evidence|
|---|---|---|---|---|---|
|`/api/user/locale` |POST |session |none seen |SESSION-NO-DATA |`src/app/api/user/locale/route.ts:25`|
<!-- APPENDIX END -->
