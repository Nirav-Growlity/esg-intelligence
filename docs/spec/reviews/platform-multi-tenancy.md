# Review: _platform/multi-tenancy.md

Method: 38 factual claims numbered in spec order (list below), then `python random.Random(20261212).sample(range(1, 39), 15)` gave claims 1, 3, 5, 7, 8, 11, 12, 15, 16, 18, 19, 20, 24, 28, 32. Each cited line was read in D:/esgtech-main-dev (read only, static). Reconciled against `_platform/tenant-enforcement.md`.

## Sampled claims

|#|Claim (spec line)|Citation|Verdict|
|---|---|---|---|
|1|User row carries `org_id`, identity exposes it (9)|src/lib/auth.ts:430, src/lib/auth.ts:439|Wrong citation: :430 is the `admin_role_id` lookup. `org_id` is used at :439. Also the org lookup has no `is_deleted` filter (:435-440). Fixed|
|3|`getAuthUser`/`getAuthSession` cached per request (11)|src/models/user-models/AuthUser.ts:12, src/models/user-models/AuthUser.ts:68|Confirmed. `getAuthSession` is wrapped in `cache`; `getAuthUser` reads it|
|5|1005 org-condition lines/303 files, 119 comparisons/84 files, 323 principal calls/263 files (17)|_platform/tenant-scope-index.md:9, :1709, :1381|Confirmed as stated in the index. Counts not recomputed; index is a heuristic scan|
|7|Inline condition examples (23)|src/models/organization-models/GetSites.tsx:13, src/models/decarbonisation-models/target.repository.ts:13, src/models/log-models/queryAuditLogs.ts:77|Confirmed. Nuance: `getSites` takes the org as a caller parameter, not from session. Wording fixed|
|8|Guards return org, require `org_admin` and non-empty `org_id` (24)|src/lib/materiality-assessment/routeAuth.ts:25, src/lib/supplier-assessment/routeAuth.ts:31, src/app/api/supplier-assessment/suppliers/[ref]/route.ts:15, :21|Confirmed. Role is read from the session user, `orgId` is `Number(user.org_id)`, handler passes it to `getOrgSupplier(orgId, id)`|
|11|`esg/report/generate` compares body `org_id` before use, no finding (25, 68)|src/app/api/(user)/esg/report/generate/route.ts:41|Incomplete: comparison is correct (:40-42), but for published reports (non-preview) raw role `admin` is let through without it (:44) and the report is then read by the supplied `org_id` (:55). Added as T7|
|12|`organization/update` rejects supplied `org_id` unless equal to session org (25)|src/app/api/(admin)/organization/update/route.tsx:138|Confirmed for non-platform callers (:134-140). Platform callers must match the selected org (:141-142)|
|15|User update scopes target lookup to caller org unless staff context (28)|src/app/api/(admin)/user/update/route.tsx:29, :30|Confirmed. Gap: the writes at :67 and :79 are by id only, safe only because the scoped read at :31-32 precedes them. Added to T4|
|16|Raw role `admin`/`org_admin`/`is_super_admin = 1` sees all sites; blank/`-1`/`NaN` none (32)|src/utils/site-filter.ts:3, :5, :8, :11|Confirmed. Detail: `-1`, `NaN` and blank are tested on the whole string (:8); tokens inside a list are dropped when `NaN` or not positive (:11)|
|18|`applySiteFilter` used in 67 places across 28 files; 22 ESG dashboard routes (34)|src/utils/site-filter.ts:36, repo-wide search|Wrong count: 67 matches include the definition at src/utils/site-filter.ts:36. Call sites are 66 in 27 files. 22 ESG dashboard route files all call it (confirmed). Fixed|
|19|Social dashboard route carries org conditions with the filter (34)|src/app/api/esg-dashboard/social/route.ts:34, :43, :64|Confirmed (:34 sites, :43 count, :64 submissions)|
|20|Corporate disclosures limited to all-sites identity (35)|src/utils/site-filter.ts:31|Confirmed (:31-34)|
|24|Worker jobs cross organizations by design, each job carries `orgId` (41)|src/app/api/internal/brsr-xbrl/next-job/route.ts:8, :18|Confirmed. Secret check at :8, `claimNextQueuedJob` takes no org, response carries `orgId` at :18|
|28|Feature-mapped paths checked against the session user's organization (50)|src/proxy.tsx:74, :142, :162|Incomplete: raw role `admin` skips the org feature check unless the feature is `decarbonization` (:161). Fixed|
|32|T3: option lookup by id only; table appears shared reference data (63)|src/app/api/(user)/esg/assessment/fetch/route.tsx:12, :33, :36|Confirmed and closed: `EsgOptions` has no org column (src/db/db-types.ts:1353-1373, generated file)|

## Also verified (not in the sample)

- Proxy admin-API gate: cookie 401 at src/proxy.tsx:42-47, impersonated sessions get no staff context at :52, org-self-service regex at :57-59. Site lock is open to every role (:59), not only non-staff as tenant-enforcement.md says for the bypass list.
- Unmapped `/api/developer`: `adminPermissionForPath` only maps `/api/admin/` (src/lib/admin-access/routes.ts:43) and the developer cookie check matches `/developer` only (src/proxy.tsx:179). Routes read at src/app/api/developer/mappings/route.ts:7 and :34 have no identity call.
- `GET /api/test-schema` has no identity call and returns the BRSR schema (src/app/api/test-schema/route.ts:4-7).
- T1: help route reads `user_id`, `user_name`, `org_id` from the form (src/app/api/(user)/help/insert/route.tsx:18-20), uploads before validating (:23-40 vs :47), inserts `user_id` (:50, :55-58) and looks the org up by supplied id (:60) with `getOrganization`, which has no session or `is_deleted` condition (src/models/organization-models/GetOrganization.tsx:7-11).
- Cron secrets: materiality auto-close fails closed but uses plain equality on `CRON_SECRET` (src/app/api/cron/materiality-auto-close/route.ts:6-7). BRSR helper fails closed with constant-time compare on `BRSR_XBRL_WORKER_SECRET` and `BRSR_CRON_SECRET` (src/lib/brsr-xbrl/workerAuth.ts:7, :15, :22, :27). tenant-enforcement E5 confirmed: src/app/api/cleanup-pdfs/route.ts:11, src/app/api/cron/report-jobs-cleanup/route.ts:12 skip the check when unset; src/app/api/growlity-sync/route.ts:9 compares to `Bearer undefined` when unset.
- Staff `/api/admin` marker: unmapped paths get `super_admin` (src/lib/admin-access/routes.ts:43), accepted for any staff context (src/proxy.tsx:63); route check read at src/app/api/admin/change-requests/[id]/route.ts:10.
- Feature access route re-checks principal by id and org (src/app/api/feature-access/route.ts:12-14), then reads states by org (src/lib/feature-access/server.ts:52).
- Impersonation bypasses: src/app/(user)/layout.tsx:41 (inactive), :46 (`isSuperAdmin` includes `isImpersonated`), :96 (org deleted), :100 (expiry), :106 (site limit). Spec cited :78, which is the comment above the org read.
- Org comparisons in `getEntrySummary`: org is taken from the site row loaded by id (src/models/entries-models/get.ts:38-42, :65), not from the session. Callers' page gate is `getUserSiteDetails`, which scopes by org except for raw role `admin` (src/models/site-models/get.ts:17-18).
- `v1/report` passes no `userSiteIds` to `getESGReportData` (src/app/api/ESG_Data_Management/v1/report/route.ts:30; parameter at src/models/ESG_Data_Management-models/GetESGReportData.ts:75, used at :88-93), so site-limited users get every org site. Intra-org. Added as T8.
- `assessment/download` returns a hardcoded sample workbook (src/app/api/(user)/assessment/download/route.tsx:22).

## Claim list used for sampling

1 auth org_id; 2 org status merged; 3 getAuthUser cache; 4 login-as; 5 counts; 6 get.ts:65 inline; 7 other inline; 8 guards; 9 v1/report; 10 submissions/save; 11 report/generate; 12 organization/update; 13 owned fetch; 14 site lock; 15 user update; 16 allowed site ids; 17 applySiteFilter semantics; 18 filter usage counts; 19 social route; 20 corporate disclosures; 21 requireSupplier; 22 survey token; 23 materiality cron; 24 next-job; 25 change-requests; 26 feature access; 27 proxy admin API; 28 proxy feature check; 29 page prefixes; 30 T1; 31 T2; 32 T3; 33 T5; 34 T6; 35 assessment/download; 36 impersonation bypass; 37 string/number org ids; 38 proxy matcher.

## Corrections applied to the spec

- Tenant model: citation for `org_id` fixed, org lookup noted as having no `is_deleted` filter.
- Pattern table: `get.ts:65` moved out of "inline session org" into a new "org derived from the resource" row; `getSites` described as caller-supplied org; owned-metric ownership noted as via site join.
- Site lock wording tightened (supplied `org_id` only with `organizations.update`, one site at a time, approval hold).
- `applySiteFilter` count fixed to 66 call sites in 27 files.
- Shared gate: raw `admin` feature-check exemption, open site lock, unmapped `/api/developer`.
- Findings: T1 extended, T3 closed, T4 extended, T7 to T10 added, cross-check paragraph corrected.
- Edge cases: impersonation citations fixed, cron secret names added.
- Added a reconciliation section against tenant-enforcement.md and closed open questions 3 and 6.

## tenant-enforcement.md discrepancies (not edited, other owner)

- Line 39: lists `/api/site/lock` among bypasses for non-staff only. The proxy regex at src/proxy.tsx:59 has no staff condition, so lock passes for every role.
- Line 40: says feature gate checks the session organization. Raw role `admin` is exempt except for `decarbonization` (src/proxy.tsx:161).
- Guard table row `hasValidWorkerSecret`, `hasValidCronSecret`: `hasValidCronSecret` reads `BRSR_CRON_SECRET`, not `CRON_SECRET`; the materiality cron uses plain equality on `CRON_SECRET` (src/app/api/cron/materiality-auto-close/route.ts:7). Fails closed either way.
- E9 omits user update: src/app/api/(admin)/user/update/route.tsx:67, :79 write by id after a scoped read.
- Appendix class list: `esg/report/generate` and `v1/report` are classed ORG without noting T7 and T8.

## Residual

- Counts in tenant-scope-index.md were not recomputed.
- tenant-enforcement E2, E3, E7, E9, E11, E12, E13 and the per-route appendix were not re-read here.
- Server action reachability, production `sql_mode` and secret presence per environment cannot be answered from source.

## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev`. Diffs against `344299c81`.

- Re-verified every claim citing the 10 drifted files. All behaviour holds, with line moves only: `(user)/layout.tsx` -1, `GetESGReportData.ts` +1, `submissions/save` +3, `organization/update` +2, `feature-access/server.ts` 52→59, `AuthUser.ts` (getAuthSession 57, getAuthUser 73), proxy lines 145 and later +1. `db-types.ts` `EsgOptions` is cited at 1047.
- Changed: login-as detection in the proxy uses `is_impersonate`. The decarbonisation org-admin gate covers `decarbonization.*` keys. `readAuthSession` was documented. Concordance counts were taken from the regenerated index: 1016/306, 81/72, 313/260.
- Added: main-dev status note under the findings. Submission save now also checks the Scope 3 method and linked options against the session org. Raw `admin` widening on the KPI routes added to the edge cases. E16 added to the reconciliation row.
- T1 to T10 hold. `applySiteFilter` count unchanged (67 matches in 28 files, 22 ESG dashboard routes).
- Gaps: same deployment-only questions as before.
