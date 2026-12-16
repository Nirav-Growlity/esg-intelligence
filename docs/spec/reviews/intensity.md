# Review: intensity.md

Reviewer: independent, fresh. Selection method: every distinct factual claim in the formula, denominator, rounding, route and permission sections was enumerated; the first 22 spread across Operations, Calculations, Data and Edge cases were read at source in D:/esgtech-main-dev (read only). Claims 1-15 are the logged sample, 16-22 are extra. All worked examples were recomputed by hand. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Metric value is null when denominator is null or 0 or numerator null; `hasData = value !== null`|src/services/intensity-calculator/index.ts:55-62, :82|CONFIRMED|
|2|Coverage = with data ÷ total × 100, 0 if none; 26 metrics (GHG 9, Energy 6, Water 6, Waste 5)|index.ts:593-863, :888-891|CONFIRMED (counted)|
|3|Date range uses year and month only, day ignored|index.ts:86-111|CONFIRMED|
|4|S12 query filters (scope 1 and 2, not Q19, not deleted, emission not null), null when no rows|index.ts:189-232, :526-533|CONFIRMED|
|5|Scope 3 GHG Protocol picks lowest non-zero method per site-month per category, sums; returns 0 with no rows|index.ts:133-187; src/utils/ghgProtocolServerCalculator.ts:35-57, :67-96|CONFIRMED (example 3 re-derived: 30 + 40 = 70)|
|6|Energy query Q1, Q2, Q4, Q19; engine counts Q1, Q4, Q5, Q19; Q2 skipped|index.ts:263; src/models/energy-models/calculateEntriesEnergy.ts:70, :236|CONFIRMED|
|7|kWh to GJ 0.0036, per entry 3 decimals, total 3 decimals, null if not above 0|calculateEntriesEnergy.ts:67, :136, :263; index.ts:320|CONFIRMED, unit-ignored and Q1 rounding detail missing (fixed)|
|8|Water numerator is SUM(emission) for Q6|index.ts:567-573|CONFIRMED|
|9|Waste from C5 `info` fields by method; 0 becomes null|index.ts:427-501|CONFIRMED|
|10|Org denominator: one row for start year and month, newest `updated_at`, limit 1|index.ts:338-351|CONFIRMED|
|11|Aggregation: sums null if not above 0; employees and area averaged; currency first non-empty|index.ts:369-424|CONFIRMED|
|12|Period: CY Jan-Dec, FY Apr of year-1 to Mar of year; option "2025-26" has value 2026|src/utils/measurement-year.ts:15-36; src/utils/get-year-options.tsx:3-8|CONFIRMED|
|13|Page rules: OA only, redirects, year, period type, scope 3 forcing|src/app/(user)/intensity-metrics/page.tsx:12-43|CONFIRMED|
|14|API messages and order|src/app/api/intensity-metrics/calculate/route.ts:20-82|CONFIRMED, HTTP 500 and timezone gap added (fixed)|
|15|Org create schema (year 2000-2100, month 1 or 4, non-negative numbers)|src/app/api/org-intensity-metrics/create/route.ts:8-20|CONFIRMED|
|16|Create upserts by (org, year, month), values stored as strings|src/models/org-intensity-metrics-models/create.ts:24, :33-73|CONFIRMED|
|17|Update: ownership check, undefined fields dropped, no validation, "No record found to update"|src/app/api/org-intensity-metrics/update/route.ts:18-35; src/models/org-intensity-metrics-models/update.ts:19-45|CONFIRMED|
|18|Settings page defaults "USD" and "Unit", stored 0 shown empty|src/app/(user)/setting/[tab]/page.tsx:54-57, :76-83|CONFIRMED|
|19|Site form year type and FY and CY range|EsgFormEngine.tsx:63, :75-79, :400-406|CONFIRMED|
|20|C9 snapshot recompute: denominators, 5-decimal rounding, ratio keys|src/services/snapshot-service.ts:482-552|CONFIRMED (example: 1,200.5 ÷ 450 = 2.66778; 3,600 ÷ 450 = 8)|
|21|Site area read from `site_operational_metrics` (open question 3)|index.ts:401; src/db/db-types.ts:2732-2853, :2870; migrations/2025_03_refine_operational_metrics_simple.sql:41|CONFIRMED and closed: column gone, site area metrics never have data|
|22|Feature gate and permissions citation in sources|src/lib/feature-access/routes.ts:144, :189; catalog.ts:75; _platform/auth-and-permissions.md|CONFIRMED, platform line number wrong (:103-:104 should be :108, fixed)|

Worked examples recomputed: org example 1 (2.401 shown 2.40; 4.802 shown 4.80), example 2 (3,600; 0.30; 14.40), example 3 (70), example 4 (0.0015 shown 0.00), example 5 (21 ÷ 26 = 80.769, shown 80.77; needed an assumption about numerators, added), site example (revenue 30, employees 110, area 5,000, 66 ÷ 30 = 2.20), C9 (2.66778, 8.00000). All arithmetic is correct.

## Corrections applied to intensity.md

1. Site denominators and Q3: site `facility_area_sqm` is not on site metric rows, so Energy, Water and Waste per Floor Area never have data at site level; value lives in `sites` and is edited through `update-facility-area`. New edge E20, open question 3 closed.
2. Energy: Q4 and Q19 ignore the entry unit (always kWh); Q1 per-entry rounding; custom CV conversion by unit; fuel table kWh factors.
3. O1: all errors return HTTP 500 (`src/utils/response-format.tsx:30`); date-only strings parse as UTC but month extraction is local-time, so server timezone can shift the period (E22).
4. O3 and O4: route-level rejections are wrapped in `Response.json(commonResponse(...))` and most likely serialize to `{}` with HTTP 200 (plain `Response` checked at runtime; the `NextResponse` subclass was not exercised); the UI shows its fallback text (E21).
5. Worked example 5: stated the numerator assumption behind 21 of 26.
6. C9: rounding of `w_consumed`, `ws_consumed`, totals; which ratios divide by revenue.
7. Sources: platform citation corrected to `_platform/auth-and-permissions.md:108`.

## Residual gaps

- The empty-body behaviour of the wrapped responses (E21) is inferred; it needs one run against the real app to confirm.
- `catalog/Q6-2026.md` and `catalog/Q19-2026.md` citations (E1, S12 note) were not re-read.
- Screens S1 to S3 (labels, translations, counters) and the BRSR and ESG report consumers were not re-read beyond the lines cited above.
- Question 1 (what Q6 should measure) needs a product decision.


## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev` (origin/main-dev). Drift list `tmp/drift/intensity.md` (13 files). Diffs taken against the old branch tip `344299c81`.

**Re-verified:** every claim citing the 13 listed files. Styling-only (normalized diff empty, citations unchanged): `IntensityDashboardView.tsx`, `IntensityMetricsClient.tsx`, `OrgIntensityMetricsDashboard.tsx`, `UpdateOrganization.tsx`. The calculator, both org-intensity routes, the three org-intensity models, `measurement-year.ts` and the intensity dashboard components did not change, so O1 to O5, C1 to C8 and S1 to S3 stand.

**Behaviour changed:**
- C9: `scope_3_intensity` no longer goes through `setRatio`; it is stored as `S3 ÷ revenue` to 6 significant digits (`snapshot-service.ts:542-543`). The recomputation is explicitly corporate-level only (`:486`).
- Pre-fill: the same totals now also load for the fossil-energy and climate-target questions, not only `esg_intensity` (`GetESG_Data_ManagementDefaultValues.ts:222`).
- Revenue units: four code locations now say revenue and turnover are millions of the chosen currency, so open question 4 is closed from source (`GetESGReportData.ts:63`, `action-supplemental-evidence.server.ts:473-474`, `snapshot-service.ts:545`, UI label "(in Mn.)").
- New readers of `org_intensity_metrics`: decarbonisation action evidence (`action-supplemental-evidence.server.ts:243-248,471-488`), generation staleness check (`generation-orchestration.server.ts:456-457`), and `getReportingCurrency.ts:36-45`.

**Removed:** the SBTi readiness reader (`sbti/company-evidence-readiness-compatibility.ts`, deleted on main-dev); the Reports bullet now cites the new readers.

**Line numbers fixed:** `EsgFormEngine.tsx` (66, 78-82, 406-446, 53, 596), `useAssessmentFormLogic.ts` (1089-1090), `routes.ts` (153, 203), `db-types.ts` (site operational table 2113-2234, `sites.facility_area_sqm` 2251), `GetESGReportData.ts` (54-65), `GetESG_Data_ManagementDefaultValues.ts` (35, 186-218, 222, 494-528, 676-704, 707-742), `snapshot-service.ts` (483-559).

**Gaps:** E1, E2, E6, E20 and the other defects were not re-run in a browser; E20 still holds (the calculator still reads `facility_area_sqm` from site rows, `src/services/intensity-calculator/index.ts` unchanged). No KPI-module reader of `org_intensity_metrics` or `site_operational_metrics` was found.


## M7 build corrections (code is the truth)

Found while rebuilding the calculator against `src/services/intensity-calculator/index.ts`, `src/models/energy-models/*` and `src/app/api/operational-metrics/*` (main-dev d4a35ffd2).

1. **E5 is wrong: a waste total of 0 is data, not null.** `calculateWasteTotalsScope3` returns `result?.waste_type_specific ? Number(...) : null` (`index.ts:497-499`), but mysql2 runs with its defaults (`src/db/database.tsx:17-25`, no `decimalNumbers`), so `SUM(CAST(... AS DECIMAL(20,4)))` arrives as the string `"0.0000"`, which is truthy. A sum of 0 gives 0 and the waste metrics have data (value 0). Only a method with no contributing row is null. Built that way (`intensity/numerators.py`, `test_waste_of_zero_is_data`).
2. **C3 waste detail.** Each value is cast with MySQL rules before summing: `NULLIF(<text>, '')` drops only the empty string; a key holding JSON `null`, `true` or non-numeric text casts to 0 (it still makes the total non-null); text takes its numeric prefix (`" 12abc"` is 12); every value is rounded half away from zero to 4 decimals. The waste query has no `emission IS NOT NULL` filter, unlike the other sums.
3. **C3 energy detail.** Q1 and electricity rows read consumption with `parseFloat(String(info.consumption || 0))` (`calculateEntriesEnergy.ts:79`, `:127`), not `Number()`: `"12.5kg"` is 12.5. A NaN consumption passes the `<= 0` check, makes the row NaN and the whole total NaN, so energy is null. The energy query does not filter on `emission`.
4. **E3 order.** The merged override map is built from the sites in the order their first energy row came back (no `ORDER BY`); the rebuild orders rows by entry id (UUIDv7, creation order), so the site whose first row is newest wins a collision.
5. **CV override lookups are exact.** Today's `site_fuel_cv_overrides` uses `utf8mb4_unicode_ci`, so the entry-save lookup (`getCVOverrideForFuel`) matches fuel and unit case-insensitively, while the intensity batch (`Map` keyed by `fuel:unit`) is case-sensitive. The rebuild matches exactly in both; form option keys are lower-case, so no saved entry is affected.
6. **CV override `grossCV` of 0.** `getSiteCVOverrides` maps `row.gross_cv_value ? parseFloat(...) : null`; the driver's `"0.000000"` is truthy, so a stored 0 stays 0 (only SQL NULL becomes null).
7. **CV settings access (not in this spec; `src/app/(user)/assessment/energy/actions/cv-settings-actions.ts:19-34`).** Any client user of the org, with features `ghg` and `dashboards.environment.energy` enabled, on any live site of the org; no role and no site assignment check; every failure answers "Unauthorized access to site".
8. **Site operational metrics (today's `/api/operational-metrics`, owned by the operations module).** Create, update and delete check `userHasSiteAccess` only (no role, no feature gate). Verify (`PATCH`, `update/route.ts:86-145`) is org-admin only ("Only an org admin can verify operational metrics."), sets `verified`, `verified_by`, `verified_at`, audits action `verify`; an edit afterwards leaves it verified. Built as `intensity.verify_site_metrics`. A row created without `revenue_currency` stores the column default `"USD"`. Create refuses a second live row for the month ("Operational metrics already exist for this site for {year}-{month}"); delete is soft.
9. **O1 status codes.** Built with the kept messages and corrected statuses: 401 (no session), 403 "Feature unavailable" (gate first), 403 "Forbidden: Only org_admin can view intensity metrics", 400 for the three parameter messages.
10. **Clearing a calorific value that isn't there succeeds.** `deleteCVOverride` is a plain `DELETE ... WHERE`, so `removeFuelCVOverride` answers success whether or not a row existed (`cv-settings-actions.ts:123-138`). Kept: 200 and no audit row.
11. **"Save and recalculate" recalculates nothing.** `saveAndRecalculate` (`cv-settings-actions.ts:140-181`) only saves and deletes each change in order; its cache invalidation is disabled. Saved Q1 entries keep their stored `info.energy` until they are saved again; only new saves and energy intensity (which reads the overrides at query time) use the new values. Built that way (`intensity.save_fuel_cv_settings`). Each change commits on its own, as today, so a failure part way keeps the earlier ones (the screen reloads its list after a failure to show them). The rebuild takes the actor from the session instead of the client's `userId` (security).
12. **CV settings list (`getFuelCVSettingsForSite`).** Undeleted Q1 entries of the site, approved or not, grouped by `info.type` and `info.unit` and ordered by count; rows with an energy unit, a fuel the table doesn't know, or no table net value for the unit are dropped. Today's ties come back in no set order; the rebuild breaks them by fuel and unit.
13. **Site intensity on the GHG dashboard (ADR 0019).** `GET /intensity/site` takes today's site-form parameters: `year` as the FY start year (E18) and `yearType` FY (default) or CY, `wasteMethodology`; Scope 3 is always GHG Protocol. Gated like the dashboard (`ghg`, `dashboards.ghg`) and the site must be live, of the org and reachable (E15); otherwise 404 "Site not found". The BRSR-only force to FY arrives with BRSR.
