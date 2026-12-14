# Review: kpi.md

Reviewer: fresh independent reviewer. Date 2026-12-12. Source root `D:/esgtech-main-dev`. No live requests.

Selection method: spec lines 13-275 that carry a `.ts`/`.tsx:line` citation (90 lines), `random.seed(20261212)`, `random.sample(pool, 15)`. Selected spec lines: 15, 27, 32, 43, 47, 80, 85, 87, 109, 201, 228, 264, 267, 268, 274.

## Claims checked (15)

|#|Spec line|Claim|Citation read|Verdict|
|---|---|---|---|---|
|1|15|`getAllowedSiteIds(user)` null for all sites, restricts reads|`src/app/(kpi)/kpi-monitoring/actions.ts:198`|Confirmed. Empty allowed list returns empty success (`:200`).|
|2|27|Custom-KPI actual save: site scope admin roles only, corporate uses corporate-access check, viewer blocked|`src/app/(kpi)/kpi-monitoring/insert-data/actions.ts:627`, `:648`, `:664`|Confirmed.|
|3|32|Maker-checker flag and on-for-non-`org_admin` site data|`src/lib/maker-checker/setting.ts:10`, `src/app/(kpi)/kpi-monitoring/insert-data/actions.ts:1184`|Confirmed (`maker_checker_enabled === 1`; `!corporate && role !== org_admin`).|
|4|43|Target UI only writes `Active`|`src/app/(kpi)/kpi-monitoring/actions.ts:1562`|Confirmed for save. Create path not re-read.|
|5|47|Financial year April to March, months 1-3 belong to previous start year|`src/app/(kpi)/kpi-monitoring/insert-data/actions.ts:260`, `src/kpi-monitoring/kpi-insert-data.ts:499`, `src/services/kpi-monitoring/kpi-latest-actual-service.ts:45`|Confirmed, but `:260` is only the label builder (`2024-25`) and `:499` is `sourceCalendarPeriod` (month < 4 gives year+1). Citation wording tightened.|
|6|80|Framework aliases: sfrs/sfrls/slfrs to slfrs|`src/kpi-monitoring/kpi-framework-applicability.ts:17`|Partly wrong. Also `slfrss1s2`, `sfrss1s2` map to `slfrs` (`:25-26`). Corrected.|
|7|85|Reporting year: integer 2000-2100 else config default else current FY|`src/app/(kpi)/kpi-monitoring/actions.ts:1021`, `:1028`-`:1039`|Confirmed (year clamp then `resolveKpiViewYear`).|
|8|87|Custom KPI actual is the active historical row for kpi, site, FY|`src/app/(kpi)/kpi-monitoring/actions.ts:1314`|Confirmed. Query also requires `is_deleted = 0`, `is_superseded = 0`, `reporting_year_type = 'FY'`, key `kpi:site|corporate`. Detail added.|
|9|109|Historical source years: site baseline to 2026, corporate baseline or 2020|`src/kpi-monitoring/kpi-historical-source-questions.ts:355`, `:368`, `:390`, `:415`|Confirmed. Missing: site baseline above 2026 is ineligible with reason `Baseline year (N) is after the target historical horizon (FY 2026)`; corporate baseline outside 2000-2050 falls back to 2020. Added.|
|10|201|Current actual searches later years from newest with submissions|`src/services/kpi-monitoring/kpi-latest-actual-service.ts:12`, `:33`, `:92`|Confirmed. Missing: null `reporting_year_type` counts as FY; snapshots read `site_id` in (site, 0) with `period_type = 'FY'`; years below the reporting year are dropped, the reporting year itself skipped. Added.|
|11|228|Report units cleaned to dash, `% or BDU` becomes `%`|`src/services/kpi-monitoring/kpi-report-data-adapter.ts:45`|Confirmed. Missing: `-`, em dash and `not specified` also become dash. Added.|
|12|264|Setup save is not transactional|`src/services/kpi-monitoring/kpi-configuration-service.ts:339`-`:429`|Confirmed (sequential create/update/soft-delete calls, no transaction).|
|13|267|`customDef` undefined in `fetchKpiInsertDataAction`|`src/app/(kpi)/kpi-monitoring/insert-data/actions.ts:176`, `:76`|Confirmed but imprecise. The variable in that function is `customKpi` (`:76`); `customDef` exists only in the save action (`:632`). The read at `:176` is evaluated only when the recorded actual's unit is empty (`||` short circuit). Corrected.|
|14|268|Custom actuals bypass maker-checker|`src/app/(kpi)/kpi-monitoring/insert-data/actions.ts:741`|Confirmed (custom branch writes `saveHistoricalActual` directly; no `getMakerCheckerEnabled` call). Wording fixed: the claim was about the save branch, not a "corporate query".|
|15|274|Rounding inconsistent: 2 decimals, 5 for ENV-159, none for preserve list|`src/kpi-monitoring/kpi-value-resolver.ts:1930`, `:2329`|Confirmed. Preserve list is ENV-167, ENV-168, ENV-169 (`:328`). Added.|

Additional details verified while checking: calculateKpiProgress rules (`src/services/kpi-monitoring/kpi-progress.ts:176`-`:237`) match spec lines 154-162; `validateMonitoringYears` bounds 2000-2050 (`src/services/kpi-monitoring/kpi-configuration-service.ts:203`); report-pagination constants and total page formula (`src/app/(kpi)/kpi-monitoring/report-deck/report-pagination.ts:3`, `:77`).

## Corrections applied to kpi.md

1. Framework alias list completed (claim 6).
2. `customDef` quirk rewritten with the correct variable and trigger (claim 13).
3. Resolver step 3 source set made exact: site data for site-resolvable KPIs plus SOC-139/140/148/149 and 13 listed GOV ids; corporate data when corporate-needed, not site-needed, or SOC-114/116/117/133/134/139/140/148/149 (`src/kpi-monitoring/kpi-value-resolver.ts:1857`, `:1886`).
4. Derived formula table completed from `src/kpi-monitoring/kpi-value-resolver.ts:79`-`:269`: ENV-105 null rule, ENV-115, ENV-152, ENV-159, SOC-133, SOC-134, SOC-139, SOC-140, GOV-079, plus dependency resolution order, aliases, ENV-152 no-rows rule, ENV-159 zero-revenue rule. Worked examples added.
5. Historical year range, latest-actual, report-unit and rounding details added (claims 8-11, 15).
6. Deck section contents added per page (cover, overview, pillar, trend, dividers, register, actions) from `src/app/(kpi)/kpi-monitoring/report-deck/KpiMonitoringReportPages.tsx`, with the selection rules for trend KPI, gap text, action priorities and the screen toolbar from `ReportDeckView.tsx`.
7. Open questions 4 and 5 narrowed (lists now documented; deck copy documented).

## Residual gaps

- `_components/*` copy, filters and empty states still not read line by line.
- Full catalogue table (312 rows) still to be copied as golden data.
- Body of `calculateSocialData` (`p5_female_wage_pct`) belongs to `calculation.md`.
- `isRowRelevantToReportingPeriod`, `sourceNeedsSite`, `sourceNeedsCorporate` internals and the snapshot refresh path not traced.

## main-dev update (d4a35ffd2)

Diff base `344299c81..origin/main-dev`: 133 KPI-related files changed. `kpi.md` rewritten against `D:/esgtech-maindev`; every `path:line` re-cited there.

Re-verified (still true, new cites): permission gate (now `isKpiMonitoringFeatureAllowed`, org_admin/admin only), setup year rules, custom horizon removal, target value/year rules, custom KPI validations, progress formula and thresholds, resolver derived specs and special KPIs, read-only total KPIs, Add Data append-only, cross-field check, conflict handling, maker-checker branch, FY month mapping.

Changed:
- Routes moved from `(kpi)` to `(user)/kpi-monitoring` with `library` and `my-kpis/[[...location]]`; old `?section=` links redirect.
- Tables replaced by `kpi_scope_settings`, `kpi_tracking` (baseline and targets JSON), `kpi_custom`, `kpi_custom_values`; Organization level (`site_id` NULL) replaces All-sites.
- Catalogue actuals read from `esg_site_snapshots.kpi_values` (compiled or refreshed on read).
- Progress baseline is the stored baseline, else the baseline-year actual (old always-0% quirk gone); baseline past target is a threshold.
- Setup save is transactional; Add Data custom branch uses `customKpi.unit` (old reference error gone).
- Predictive Lookout is a forecasting tournament with intervals and confidence; custom KPIs can be projected.
- Module and report are dev/local only.

Removed: manual historical actuals, supersession, `NO_FY_VALUE`/Manual Entry source, All-sites aggregation and roster, report deck (PPT/PDF deck) export.

Added: batch add, Organization-level selections, paused check, custom KPI locations, unit conversion in resolver, new aliases and KPIs (ENV-104, ENV-152, GOV-080, ENV-159, SOC-139/140), DOCX ESG KPI Roadmap with PDF via docx-preview, stored reports (R2 + `kpi_monitoring_reports`), `/reports/kpi` workspace with live preview.

New quirks logged: pages open for any role while actions refuse; write-on-read snapshots; no baseline writer; single select needs a site; stale target years after horizon edits; dead role checks; paused check never fires; legacy `corporate` report link invalid; report projection differs from lookout.

Gaps:
- `_components` copy, charts and filters not read line by line.
- DOCX section internals (narrative, glance, KPI table) summarised, not traced per line.
- 310-row catalogue and SDG keyword rules not copied.
- Snapshot service internals and `kpi1.` cipher not traced.
- Whether non-admin roles should be fully blocked (open question 1).
