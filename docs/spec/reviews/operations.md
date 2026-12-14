# Review: operations.md

Reviewer: independent, fresh. Selection method: every distinct factual claim in the Actors, Data, Operations, Calculations and Edge cases sections was enumerated; the first 22 across all four routes were read at source in D:/esgtech-main-dev (read only). Claims 1-15 are the logged sample, 16-22 are extra. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Create: no user gives Unauthorized with status 500|src/app/api/operational-metrics/create/route.ts:14-19; src/utils/response-format.tsx:25-30|CONFIRMED|
|2|Create validation: falsy site or year, month outside 1-12, 400|create/route.ts:26-28|CONFIRMED, integer check missing (fixed)|
|3|Create: no access gives 403 before the transaction|create/route.ts:29-31|CONFIRMED|
|4|Site must exist in org and not be deleted; "Site not found" returned with 500|create/route.ts:36-38, :57-63; src/models/operational-metrics-models/create.ts:68-76|CONFIRMED|
|5|Duplicate live row message, month not zero padded|create.ts:99-110|CONFIRMED|
|6|Audit summary and `after` payload on create|create/route.ts:42-52|CONFIRMED|
|7|Whitelist of 22 client-settable fields|create.ts:52-65|CONFIRMED (counted)|
|8|Column types and units|migrations/2025_03_create_site_operational_metrics.sql:14-57; src/db/db-types.ts:2732-2853|CONFIRMED, turnover and PPP precision unknown (fixed)|
|9|Unique key includes `is_deleted`|migrations/2025_03_create_site_operational_metrics.sql:79|CONFIRMED|
|10|Get: 401, 403, 422, 404 rules and branch order|src/app/api/operational-metrics/get/route.ts:17-102|CONFIRMED|
|11|Get by id joins non-deleted site and allowed ids; empty allowed list gives not found|src/models/operational-metrics-models/get.ts:22-35, :106-112|CONFIRMED|
|12|Update: id check, lock load, access error hidden behind generic 500, 404 only for not found|src/app/api/operational-metrics/update/route.ts:22-27, :43-50, :75-83|CONFIRMED|
|13|Update only supplied fields, empty body bumps `updated_at`; no audit row when nothing changed|src/models/operational-metrics-models/update.ts:4-16; src/models/log-models/recordAudit.ts:38|CONFIRMED|
|14|Verify: OA only 403, sets verified fields, overwrite when already verified, audit shape|update/route.ts:99-131; update.ts:18-32|CONFIRMED|
|15|Delete: soft delete columns, access error hidden, audit `before`|src/app/api/operational-metrics/delete/route.ts:34-70; src/models/operational-metrics-models/delete.ts:5-18|CONFIRMED|
|16|Site access rule (admin, org_admin, super see all; empty, -1, NaN none)|src/utils/site-filter.ts:3-20|CONFIRMED|
|17|Impersonation allow list lacks these routes|src/lib/impersonation/readOnlyRoutes.ts:3-21|CONFIRMED|
|18|Locked site hides rows|src/lib/site-lock/plugin.ts:20-26, :43|CONFIRMED|
|19|Aggregate for intensity: sums, average employees, null rules (worked example re-derived: 150, 15, 0, null)|src/services/intensity-calculator/index.ts:369-424|CONFIRMED|
|20|Target physical activity read filters rows to expected months|src/models/decarbonisation-models/target.service.ts:206-238|CONFIRMED|
|21|Evidence read: 500 per page ordered by id, field list; SBTi last 12 rows with employee candidates|src/models/decarbonisation-models/action-supplemental-evidence.server.ts:243-270; sbti/company-evidence-readiness-compatibility.ts:118-146|CONFIRMED|
|22|No caller of the four routes found in `src` outside the route files|repo-wide search; only src/lib/impersonation/readOnlyRoutes.test.ts:42 names one|CONFIRMED (no UI caller)|

Platform citation: `_platform/auth-and-permissions.md:104` is the approvals row; the operations row is line 109. Fixed.

Worked example recomputed: revenue 100 + 50 = 150, employees (10+20)/2 = 15, 0 and 0 average 0 (not null), all-zero revenue null. Correct; added that a 0 denominator still yields a null metric.

## Corrections applied to operations.md

1. Platform citation corrected to `_platform/auth-and-permissions.md:109`; added that no feature key maps these routes.
2. Data: `turnover` and `ppp_adjusted_revenue` exist in the generated type but not in the create migration; precision unknown.
3. Create rule 2: year and month are not checked for integer values.
4. Update, verify and delete load the row without checking `sites.is_deleted`; get by id does.
5. Calculations: site-level `facility_area_sqm` is always null because the column is gone (cross-reference to intensity E20).
6. Quirk on get models: the route verifies the site for every branch, but the model functions have no org filter and the assessment form calls one directly.
7. Open question 3 narrowed to precision and production schema.

## Residual gaps

- Open questions 1, 2 and 4 are unchanged: the callers and the form's save path are not in the repo, and production schema needs a database.
- The target, evidence and SBTi consumer claims were checked at the cited ranges only, not their downstream use.
- Status-code table in the Operations preface was confirmed for the routes read, not for every error path in the audit helpers.


## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev` (origin/main-dev). Drift list `tmp/drift/operations.md` (6 files). Diffs were taken against the old branch tip `344299c81`.

**Re-verified:** the four routes and the four model files are unchanged on main-dev (no route, model or permission claims changed). `OrgIntensityMetricsDashboard.tsx` differs only in styling. Changed and re-read: `EsgFormEngine.tsx`, `db-types.ts`, `target.service.ts`, `action-supplemental-evidence.server.ts`; `sbti/company-evidence-readiness-compatibility.ts` was deleted.

**Behaviour changed:**
- Action supplemental evidence now reads pages of 2,000 rows (was 500) and no longer has the 10,000-row truncation state; field units and the list of fields come from the new `supplemental-metrics.ts` registry; per-row validity and provenance rules are documented (`action-supplemental-evidence.server.ts:64,193-220,387-434`). The reader also fetches `org_intensity_metrics` (module `ORGANIZATION_OPERATIONS`), documented under intensity.
- Target physical activity query moved (`target.service.ts:223-256`); logic unchanged.
- Form engine loads the operational row and the site's facility area only on the intensity dashboard question (`EsgFormEngine.tsx:399-446`).

**Removed:** the SBTi readiness candidates bullet (the reader was deleted; nothing else reads `full_time_employees` or `part_time_employees` outside this module).
**Added:** `getReportingCurrency` (new consumer of `revenue_currency`, `getReportingCurrency.ts:12-46`) and the decarbonisation generation fingerprint over these rows (`generation-orchestration.server.ts:443-444`).

**Line numbers fixed:** `db-types.ts` table now 2113-2234 (turnover 2216, ppp revenue 2155); `EsgFormEngine.tsx` 13, 399-446, 431-435, 595; `target.service.ts` 223-256.

**Gaps:** still no caller of `/api/operational-metrics/*` anywhere in `src`; production precision of `turnover` and `ppp_adjusted_revenue` unknown; the open questions about `IntensityDashboardFormBody` and migrations are unchanged.
