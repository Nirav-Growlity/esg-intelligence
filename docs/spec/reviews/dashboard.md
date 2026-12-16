# Review: dashboard.md

Reviewer: independent, fresh. Selection method: claims enumerated in document order across Actors, Data, Operations, Calculations and Edge cases, covering model, page, API route, export route and client; 15 logged as the sample plus extras 16-20. All read at source in D:/esgtech-main-dev (read only). No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Entry query filters: is_deleted, org_id, site and org not deleted, year list|src/models/summary-models/GetGHGDashboardData.ts:82-102|CONFIRMED|
|2|Protocol query: left join questions, no org join|GetGHGDashboardData.ts:105-115|CONFIRMED|
|3|approval_status not filtered|GetGHGDashboardData.ts:82-115|CONFIRMED (admin totals do filter, note added)|
|4|Unauthenticated throws unless org id passed|GetGHGDashboardData.ts:43-46|CONFIRMED, side effect missing (fixed)|
|5|Period window formula, inclusive|GetGHGDashboardData.ts:130-139|CONFIRMED; example re-derived 24303/24314|
|6|Month parsing and empty year list = -1|GetGHGDashboardData.ts:77-79,122-128|CONFIRMED|
|7|Q19 excluded from totals; scope 3-ghg skipped; synthetic row; sort|GetGHGDashboardData.ts:220-222,340-359|CONFIRMED|
|8|Parse rule: unparsable counts as 0|GetGHGDashboardData.ts:211-213|CONFIRMED, negatives case added (fixed)|
|9|Minimum per site-month, zero ignored, example 16.0|src/utils/ghgProtocolServerCalculator.ts:31-56|CONFIRMED; example re-derived|
|10|GHG Protocol total = s1+s2+protocol scope 3|GetGHGDashboardData.ts:337|CONFIRMED|
|11|Chart cells only Q1-3, Q4/Q5/Q19|GetGHGDashboardData.ts:161-162,248-265|CONFIRMED|
|12|Baseline: FY to next April-March, else full calendar year|GetGHGDashboardData.ts:442-462|CONFIRMED|
|13|Period type, from/to year, month defaults, CUSTOM collapse|src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:89-155|CONFIRMED|
|14|Slug rules: single-site redirect, 404 to allsites, 403 box|page.tsx:29-68|CONFIRMED|
|15|No-site-in-org check uses all org sites|page.tsx:72-82|CONFIRMED|
|16|API route unfiltered by user sites, plain protocol sum, baseline shifts years|src/app/api/ghg-dashboard/route.ts:33-42,193-199,261-273|CONFIRMED|
|17|Scope 1/2 chart totals exclude Q19|src/app/(user)/dashboard/Dashboard.tsx:561,566|CONFIRMED|
|18|KPI share two decimals, 0 shown for non-positive|Dashboard.tsx:715,740|CONFIRMED|
|19|Export POST order, 401/400/403 messages|src/app/api/export-dashboard-pdf/route.ts:130-199|CONFIRMED, KPI-only branch noted (fixed)|
|20|Poll GET hides job from other org or disabled feature|route.ts:217-256|CONFIRMED, missing-features case added (fixed)|

## Corrections applied to dashboard.md

1. Site scope: `-1`/`NaN`/blank assignment means none, bad ids dropped, outside-site request gives empty (site-filter.ts:8,11,44-47).
2. Org-id-only model call has no site restriction (GetGHGDashboardData.ts:57; site-filter.ts:62).
3. Export step 6: KPI URLs check one key and refuse numeric site id; GHG unaffected (route.ts:165-199).
4. Poll: non-KPI job without required features list reads as not found (route.ts:239-243).
5. Calculations: negative values are summed; validity flags only (GetGHGDashboardData.ts:211-213,276).
6. Approval decision now cross-references the admin dashboard which counts approved only (GetTotalDetail.tsx:93).

## Residual gaps

- Client chart behaviors (C6, C9 lookup tables) and print-mode layout (S2) were not individually re-read; open questions 1, 3, 5 need data or deployment config.
- src/utils/date-boundary-validator.ts and dashboard-enrichment.ts claims not re-read.

## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev`. Drift list: 15 of 33 cited files changed. Diffs read against the old branch tip 344299c81 (the GHG summary PDF commit does not touch this module).

Claims re-verified against main-dev:
- `src/models/summary-models/GetGHGDashboardData.ts` (+11 lines, `nameClash`): every cite from line 170 on moved (+2 to +9) and was re-pointed; the period window, DEFRA totals, Q19 exclusion, scope rows, `3-ghg` skip, GHG Protocol minimum rule call, monthly cells, baseline window, result shape and error shape all read again and still hold.
- `src/app/(user)/dashboard/Dashboard.tsx`: one line removed at 709, so cites from 710 on shift by -1 (KPI cards, filters, charts, print mode, loading state); behaviour re-checked at the shifted lines, unchanged (dark-mode classes, chart margins only).
- `src/components/ExportPDFButton.tsx`: new `downloadName` prop, KPI `location` parameter, authorized-site lookup; GHG path (CUSTOM/FY/CY overrides, baseline, site, view modes, polling, alerts) unchanged but every cite moved by +1 to +5.
- `src/app/api/export-dashboard-pdf/route.ts`: cites moved; rules re-read (401/400/403, job id, status poll, 404 rules, 1400×1080 viewport, 1440 px page, upload and 3600 s link).
- `src/lib/feature-access/routes.ts`: `/api/ghg-dashboard`, `/ghg-emission/dashboard`, `/dashboard`, required-keys cites moved to 154, 210, 231, 267.
- `PieChartWithLabels.tsx`, `EmptyDashboard.tsx`, the `ghg-emission` page: styling-only changes, no line shifts, cites kept.
- `reporting-periods.ts` (FY note now `:22`-`:27`), `dashboard-enrichment.ts` (`normalizeEmissionSourceName` now `:55`-`:77`), `target-baseline.ts` (skip/placeholder helpers now `:18`-`:38`): cites moved, claims hold.

Changed or removed:
- Removed: the statement that decarbonisation targets, the management report and the monthly inventory call `GetGHGDashboardData`. On main-dev they read their own inventory (`monthly-inventory.server.ts`) with their own copy of the minimum rule; only the two dashboard pages call the model.
- Export for KPI pages now uses `location` and `kpi_monitoring.*` keys, an optional `downloadName` (not used by the GHG dashboard), a different readiness wait, and closes the browser in `finally`. GHG export behaviour is unchanged.
- Corrected a stale cite: per-year chart cells are `GetGHGDashboardData.ts:194`-`:208` (old text said `:177`).

Added: `sourceBreakdown.nameClash` in the result table; cleanup answer for `reports/jobs/` (daily `/api/cleanup-pdfs`, `vercel.json:16`), which closes open question 3; open question 8 on the two copies of the minimum rule; open question 5 notes the new flag.

Gaps: equivalence of the decarbonisation copy of the minimum rule with the dashboard's was not checked line by line; chart drawing details (margins, no animation on the donut) were judged not behavioural.

## Correction after GHG v1 triage (2026-12-12)

The approval claim was wrong: the dashboard reads through the default connection, whose maker-checker plugin returns only approved rows for organizations with maker-checker on (`src/db/database.tsx:42`, `src/lib/maker-checker/predicate.ts:11`-`:17`). The platform admin totals use the same predicate (`src/models/admin-models/GetTotalDetail.tsx:93`). Data section, edge case (DECIDE → KEEP) and open question 2 (closed) corrected.

## Corrections found while building M7

- **Which scopes add up.** The screen's model adds every non-Q19 row to `totalEmission` whatever its scope (`GetGHGDashboardData.ts:223`); the report path adds only scopes `1`, `2`, `3` and leaves out `4`, `Avoided` and `3-ghg` rows (`GetReportSummary.tsx:418-420`). A10 makes the report path the reference, so the rebuild's DEFRA total is S1 + S2 + S3 DEFRA. In today's data every Q row has scope 1, 2 or 3 (golden export), so the two agree. Open question 1 is settled by ADR 0019: C rows share the table as `3-ghg` and are split by code, never added to the DEFRA total.
- **Negatives in the GHG Protocol rule.** The dashboard sums negative rows into their method before the pick (`ghgProtocolServerCalculator.ts:41`); the report path drops rows at or below 0 first (`GetReportSummary.tsx:386-387`). The rebuild follows the dashboard (A9). A method total at or below 0 is never picked.
- **Method name.** `info.methodology` when JavaScript-truthy, else `Default` (`GetGHGDashboardData.ts:288-294`): an empty string, null, 0 or a missing key are all one method, `Default`. The golden `reports.mjs` grouped by the SQL value (`COALESCE(..., 'Default')`), which would keep `""` apart; every golden protocol site-month matched group for group, so the data holds no such split.
- **Ties.** On equal lowest sums the first method seen wins (strict `<`, `:50`). Today "first seen" is the database's row order; the rebuild reads rows ordered by site, question, month and method name, so a tie picks the alphabetically first method. Only the `picked` flag can differ; totals cannot.
- **Category keys.** Today both category lists are keyed by English name (`:235-243`, `:338-340`), so two codes with one name would merge or overwrite. Every name is distinct per code (messages `questions.*.name`), so the rebuild keys by code and the screen names them; the result is the same. Lists come in question order rather than database order, which only changes chart colour order.
- **Skipped rows.** Today a null emission parses to 0 and still creates its category entry with 0 (`:213-215`); the rebuild leaves skipped rows out of the sums, so a category holding only skipped rows is absent instead of 0. The screen drops items at or below 0 (C9), so nothing shown changes.
- **The golden protocol totals are wrong.** `tools/reports.mjs:34` groups protocol rows by `r.ques_code`, but detail rows carry `question`, so every C1 to C15 category lands in one key and the lowest-method rule runs across categories. 121 of 229 monthly rows and 11 of 22 yearly rows differ in `scope3GhgProtocol`. `tests/test_golden_totals.py` checks the protocol figures against the rule rebuilt from the detail file's own protocol rows (all match) and marks the file's own values xfail until B2 reruns the reports.
- **API.** `GET /api/v1/dashboard/ghg` takes a site id (not an `st-` token) and numeric months; an id outside the org or a locked site is 404 "Site not found in your organization", a malformed one 404 "Invalid or malformed site token", a site outside the assignment 403 with today's fallback message. A start after the end collapses to the end month on the server too (O1 rule 8). Unshown model fields (`sourceBreakdown`, `monthlySourceBreakdown`, `scope3GhgProtocolTotalByReportingYear`) and `/api/ghg-dashboard` are not built (A10).
