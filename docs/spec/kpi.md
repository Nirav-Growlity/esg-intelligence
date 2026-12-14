# KPI Monitoring

All paths are relative to `D:/esgtech-maindev` (snapshot of origin/main-dev at d4a35ffd2). Platform rules: `_platform/auth-and-permissions.md`, `_platform/data-model.md` (KPI monitoring section), `_platform/multi-tenancy.md`. Related: `sites.md`, `approvals.md`, `question-catalog.md`, `reports.md`.

## Purpose

KPI Monitoring lets an organization choose KPIs from a fixed catalogue (plus its own custom KPIs) for the Organization level or for a location (site), set a baseline year, reporting year and target horizons per scope, set targets, and track actuals against them. Catalogue KPI actuals are never typed into KPI Monitoring: they are read from the ESG snapshot of each scope and year, which is built from ESG Data Management (site data) and Corporate Disclosure (organization data). Custom KPIs have their own yearly values. The module also gives a forecasting Predictive Lookout, an Add Data panel that writes into the source modules, and an "ESG KPI Roadmap" report (Word, with PDF) under Reports.

The whole module is shown only in development and local environments: the KPI Monitoring top-nav item and the KPI report card and page check `isDevOrLocalEnv()`. `src/components/layouts/UserLayout.tsx:361`, `src/app/(user)/reports/kpi/[[...location]]/page.tsx:25`, `src/app/(user)/reports/ReportsDashboardClient.tsx:140`, `src/utils/env-check.ts:14`.

Catalogue: 310 KPIs (155 Environment, 76 Social, 79 Governance; 233 Direct, 55 Calculated, 22 Derived; scope 187 Corporate, 100 Site, 9 "Scope per config", 10 "Scope as defined by supplier screening", 4 "Scope per component fields"). `src/kpi-monitoring/kpi-final-production-catalog.ts:1`, field list `:12`. The Library lists only catalogue KPIs linked to a quantitative master KPI (data type Number, Percentage, Currency, Ratio, Count or an amount). `src/kpi-monitoring/kpi-library-items.ts:8`, `src/kpi-monitoring/kpi-master.ts:36`.

## Actors and permissions

Server actions use `isKpiMonitoringFeatureAllowed`: role `admin` always passes; any role other than `org_admin` fails; `org_admin` passes when the named feature key is enabled. Failure returns `Feature unavailable` (or an empty result). `src/app/(user)/kpi-monitoring/actions.ts:27`. Feature keys: `kpi_monitoring.dashboard`, `.my_kpis`, `.library`, `.targets_baselines`, `.analytics`, `.insert_data`, `.custom_kpi_management`, and `reports.kpi.preview`, `reports.kpi.download`. `src/lib/feature-access/catalog.ts:186`. KPI Monitoring and `reports.kpi` are enabled on Enterprise, set per feature on Custom, hidden otherwise. `src/lib/feature-access/catalog.ts:268`.

Pages check only the feature key (role `admin` bypasses), not the role. `src/app/(user)/kpi-monitoring/page.tsx:40`, `src/app/(user)/kpi-monitoring/library/[[...location]]/page.tsx:11`, `src/app/(user)/kpi-monitoring/my-kpis/[[...location]]/page.tsx:21`. So other roles can open a page but every action fails for them (see DECIDE).

Scope: `getAllowedSiteIds(user)` (null = all sites) limits locations; the Organization level needs `canUserAccessCorporateDisclosures(user)`. See `sites.md` Assignment.

|Operation|Allowed|Source|
|---|---|---|
|View dashboard, My KPIs, lookout, historical actuals|`org_admin` (feature on), `admin`|`src/app/(user)/kpi-monitoring/actions.ts:1317`, `:1401`, `:1891`, `:2120`|
|Site list (My KPIs without a location), Library page data|any signed-in role with the feature; loaded without a role check|`src/app/(user)/kpi-monitoring/site-list-load.ts:11`, `src/app/(user)/kpi-monitoring/library-load.ts:53`|
|Add KPIs, remove KPI, setup, horizons, targets|`org_admin`, `admin`|`src/app/(user)/kpi-monitoring/actions.ts:504`, `:369`, `:431`, `:1520`|
|Create/update/delete custom KPI|`org_admin`, `admin` (checked in action and service)|`src/app/(user)/kpi-monitoring/actions.ts:1610`, `src/services/kpi-monitoring/custom-kpi-service.ts:32`|
|Add Data read and save|`org_admin`, `admin`, feature `kpi_monitoring.insert_data` (no admin bypass of the feature)|`src/app/(user)/kpi-monitoring/insert-data/actions.ts:66`, `:70`, `:604`, `:608`|
|Corporate source data (Add Data)|plus `canUserAccessCorporateDisclosures`|`src/app/(user)/kpi-monitoring/insert-data/actions.ts:222`, `:760`|
|KPI report preview / download|`org_admin`, `admin`; `reports.kpi.preview` / `reports.kpi.download` (admin bypass)|`src/server/reports/kpi-roadmap/response.ts:70`, `:75`|

Write actions are wrapped in `writeAction`, which refuses them with the read-only reason while the organization is in read-only access. `src/lib/impersonation/writeAction.ts:10`.

Maker-checker: with `organizations.maker_checker_enabled = 1`, site source data saved by a non-`org_admin` (in practice role `admin`) goes to review; corporate data never does. `src/lib/maker-checker/setting.ts:13`, `src/app/(user)/kpi-monitoring/insert-data/actions.ts:1170`. Approval lives in `approvals.md`.

## Data

Tables (migration `migrations/2026_11_28_kpi_new_tables.sql`; see `_platform/data-model.md`). `site_id` NULL is the Organization level; a stored column `scope_site_id = coalesce(site_id, 0)` carries the unique keys.

- **Scope settings** `kpi_scope_settings`: one row per org and scope. `baseline_year`, `reporting_year` (int, required), `horizons` JSON array of `{key, label?, year, locked}`; built-in keys `near` and `long` store no label (translated on screen). `migrations/2026_11_28_kpi_new_tables.sql:11`, `src/services/kpi-monitoring/kpi-scope-settings-repository.ts:8`, `:47`.
- **Tracking** `kpi_tracking`: one row per org, scope and `kpi_id`, unique. `baseline_year`, `baseline_value` decimal(30,10), `baseline_notes`, `targets` JSON keyed by horizon key `{year, value, direction, status, notes}`, `is_deleted`. Direction Increase, Decrease, Maintain; status Active or Draft (UI writes Active). `migrations/2026_11_28_kpi_new_tables.sql:30`, `src/services/kpi-monitoring/kpi-tracking-repository.ts:27`.
- **Custom KPI** `kpi_custom`: `kpi_id` `CUSTOM-` + id zero-padded to 4 (`CUSTOM-0001`), `name` (255), `description`, `pillar` enum environment/social/governance (shown capitalised), `category` (100), `unit` (100), `direction`, `location_ids` JSON (list of site ids, `null` entry = Organization level; NULL column = every level), soft delete. `migrations/2026_11_28_kpi_new_tables.sql:53`, `src/services/kpi-monitoring/kpi-custom-repository.ts:23`, `:70`.
- **Custom KPI values** `kpi_custom_values`: one row per org, scope, KPI, year and year type (FY/CY), `value` decimal, `unit`, `notes`. `migrations/2026_11_28_kpi_new_tables.sql:75`.
- **Stored reports** `kpi_monitoring_reports`: per org, site (0 = Organization), year, locale and format, a `fingerprint` and R2 key. `src/server/reports/kpi-roadmap/storedReport.ts:76`.
- **Snapshot KPI values**: `esg_site_snapshots.kpi_values` (JSON `{revision, values}`) and `kpi_values_at` hold every catalogue KPI resolved for that snapshot's org, site (0 = Organization) and period. `src/services/kpi-monitoring/kpi-snapshot-values-repository.ts:21`, `src/kpi-monitoring/kpi-snapshot-values.ts:14`.

Concepts:

- **Catalogue KPI**: id (`ENV-008`, `SOC-001`, `GOV-001` style), name, pillar, category, classification (Direct, Calculated, Derived), unit, scope, applicableFrameworks, masterKpiIds, configId/configFile, fieldPath, schemaFieldId, dataType, sourceStorage, formula. `src/kpi-monitoring/kpi-final-production-catalog.ts:12`.
- **Financial year**: FY `N` is April `N` to March `N+1`; months 1-3 are saved under calendar year `N+1`. `src/kpi-monitoring/kpi-insert-data.ts` (`sourceCalendarPeriod`), `src/app/(user)/kpi-monitoring/insert-data/actions.ts:453`.
- **Actual statuses**: `FOUND`, `DERIVED`, `NO_DATA`, `AMBIGUOUS`. Sources: `ESG Data Management`, `Corporate Disclosure`, `ESG Data Management + Corporate Disclosure`, `Derived from existing ESG values`; custom KPIs show `Custom KPI Entry`. `src/kpi-monitoring/kpi-value-resolver.ts:22`, `src/app/(user)/kpi-monitoring/actions.ts:1196`.
- **Progress statuses**: On Track, At Risk, Off Track, No Data, Actual Available, Not Configured. `src/services/kpi-monitoring/kpi-progress.ts:1`.
- **Framework applicability**: a catalogue KPI applies if any of its frameworks is active for the org; with no active frameworks `gri` is assumed. Selections are kept when a framework is removed but hidden on read. `src/kpi-monitoring/kpi-framework-applicability.ts:51`, `:111`, `src/kpi-monitoring/kpi-selection-applicability.ts:7`. Aliases: sfrs/sfrls/slfrs/slfrss1s2/sfrss1s2 to `slfrs`, ifrss1s2 to `ifrs`, csrd/esrs/csrdesrs to `csrd`. `src/kpi-monitoring/kpi-framework-applicability.ts:23`.

View year default: requested year if integer 2000-2100, else the scope's reporting year, else the current FY start. `src/app/(user)/kpi-monitoring/kpi-reporting-context.ts:13`.

## Operations

Actions return `{ success, data?, error? }` unless stated; first steps are user and `org_id` (`Unauthorized`) and the feature check. Errors are logged and the thrown message (or a fallback) returned.

### Sites (`fetchUserSitesAction`, `fetchKpiSiteSummariesAction`)
Sites list: live sites of the org in allowed ids, oldest first (`created_at asc, id asc`), each with an ESG form token and an encrypted `kpi1.` token; a `kpi1.` query token is decrypted into `resolvedSiteId`; `canViewOrganization` returned. `src/app/(user)/kpi-monitoring/actions.ts:165`, `:190`. Summaries: an "Organization" row first (id 0, token `organization`) when the user may see it, then each site: configured KPI count (applicable, not deleted), setup status `CONFIGURED` if scope settings exist else `REQUIRED`, baseline and reporting year. `src/app/(user)/kpi-monitoring/site-list-load.ts:11`.

### Save monitoring setup (`saveMonitoringSetupAction`)
- Admin only (`Forbidden: Only Organization Admins can configure KPI Monitoring Setup`). Inputs `siteId` (null = Organization), `defaultBaselineYear`, `defaultReportingYear`, `horizons[] {horizonKey, horizonLabel, targetYear, isLocked?, sortOrder?}`.
- Action checks first: baseline earlier than the current FY start (`Baseline year must be strictly earlier than the current financial year (maximum permitted: FY YYYY-YY)`); baseline earlier than reporting year (`Baseline year must be strictly earlier than reporting year`). `src/app/(user)/kpi-monitoring/actions.ts:380`.
- Service, in order: site live in org; baseline integer 2000-2050; baseline before current FY; reporting integer 2000-2050; baseline < reporting; at least one horizon; no duplicate key (case-insensitive) or label (whitespace-collapsed, case-insensitive); key and label non-empty; target year integer 2000-2050 and later than reporting year; `near` and `long` present; near year < long year. `src/services/kpi-monitoring/kpi-configuration-service.ts:261`, `src/kpi-monitoring/kpi-target-creation.ts:12`.
- A locked existing horizon missing from the input aborts (`Locked target horizon cannot be removed: <key>`). Horizons are ordered by `sortOrder` (default input order); `isLocked` keeps the stored value when omitted. Upsert of the settings row and an audit entry run in one transaction. `src/services/kpi-monitoring/kpi-configuration-service.ts:399`, `src/services/kpi-monitoring/kpi-scope-settings-repository.ts:74`.
- Note: saving does not touch targets whose horizon year changed; editing such a target is then refused (see Targets).

### Remove custom horizon (`removeCustomTargetHorizonAction`)
Admin only (`Forbidden: Only Organization Admins can remove target horizons`). In one transaction with the settings row locked: settings must exist (`KPI monitoring setup was not found for this scope`), horizon must exist (`Target horizon was not found for this scope`), key must start `custom_` and be unlocked (`Near-term and long-term target horizons are compulsory`, `Only custom target horizons can be removed`, `Locked target horizons cannot be removed`); that horizon's target is removed from every KPI of the scope, the horizon removed, audit logged. `src/services/kpi-monitoring/kpi-configuration-service.ts:436`, `src/kpi-monitoring/kpi-target-creation.ts:32`, `src/services/kpi-monitoring/kpi-tracking-repository.ts:499`.

### Library scope (`fetchKpiLibraryScopeAction`)
For a site or the Organization: Organization needs corporate access (`Forbidden: Organization level not allowed`); a site must be allowed and live (`Location not found`). Returns the setup and the configured, applicable KPI ids; no settings or no horizons give no ids. `src/app/(user)/kpi-monitoring/actions.ts:456`, `src/app/(user)/kpi-monitoring/library-load.ts:34`.

### Add KPIs (`batchAddKpiSelectionsAction`)
Inputs `{kpiIds[], siteId}` (null = Organization). Order: feature `kpi_monitoring.library`; siteId null or positive integer (`A specific site is required to select KPIs.`); restricted users need an allowed site, so cannot add at Organization level (`Forbidden: site access not allowed`); admin (`Forbidden: Only Organization Admins can configure KPI selections`); trimmed unique ids, none gives `No KPI IDs provided to add`. Per id (failures collected with reasons): not in catalogue; Corporate-scope KPI at a location (`Organization KPIs are added at Organization level, not to a location`); paused (`This KPI is currently paused pending calculation alignment and cannot be selected.` when the monitoring catalogue status is "Not yet built"); not applicable to active frameworks. None valid gives `No valid or applicable KPIs to add`. `src/app/(user)/kpi-monitoring/actions.ts:700`.
Service: scope needs a setup with horizons (`Cannot select Organization KPIs until KPI Monitoring Setup (target horizons) has been configured for the Organization level.` / `... for this site.`); custom KPIs must exist for the org and belong to this location (`This Custom KPI belongs to another location`). In one transaction, inserts in chunks of 100 with upsert reactivating removed rows (which keep their baseline); returns added, already selected and reactivated counts. `src/services/kpi-monitoring/kpi-configuration-service.ts:179`, `src/services/kpi-monitoring/kpi-tracking-repository.ts:105`.

### Select / remove one KPI (`toggleKpiSelectionAction`)
`KPI ID is required` if blank. Remove: admin only (`Forbidden: Only Organization Admins can remove KPI selections`); soft deletes the scope's row and clears its targets, keeping the baseline; missing row still succeeds. Select: site allowed, admin, catalogue, paused and framework checks as above, then `createKpiSelection`, which needs a site (`A specific site is required to select KPIs.`), so single select cannot target the Organization level. `src/app/(user)/kpi-monitoring/actions.ts:527`, `src/services/kpi-monitoring/kpi-configuration-service.ts:117`, `src/services/kpi-monitoring/kpi-tracking-repository.ts:210`. The UI uses this action only for removal (`RemoveKpiModal`).

### My KPIs read model (`buildConfiguredMyKpis`)
Used by the dashboard (`fetchKpiDashboardAction`), the My KPIs page (`fetchMyKpisPageAction`) and `fetchConfiguredMyKpisAction`. `src/app/(user)/kpi-monitoring/actions.ts:1053`.
1. Scope: `organization` needs corporate access; no location gives the Organization level for unrestricted users and the first allowed location (oldest) for restricted users; a location outside the allowed set returns empty. `src/app/(user)/kpi-monitoring/actions.ts:980`.
2. Selections: active rows of that scope, filtered to applicable KPIs.
3. Year: requested if 2000-2100, else scope reporting year, else current FY. `:1106`.
4. Actuals: catalogue KPIs read stored snapshot values for the view year, the baseline year and (My KPIs) the configured reporting year (Calculations, Stored KPI values). Custom KPIs read `kpi_custom_values` FY row for the year. `:1133`, `:1011`.
5. Current actual = view-year actual (later years are not searched here). `:1210`.
6. Target: Active target with key `near`, else the first Active target. Direction from it, or for custom KPIs the definition's direction. `:1232`.
7. Progress baseline: the KPI's stored `baseline_value`, else the actual of the scope's baseline year. `:1250`.
8. Money units show the reporting currency for the scope and year. `:1168`.
Dashboard rows carry name, pillar, unit, actual, near target value/direction/year, progress and status; an invalid location query returns `siteStatus: invalid`. `:1317`. My KPIs page also returns whether the scope's setup has horizons. `:1401`.

### Targets (`createKpiTargetAction`, `saveKpiTargetAction`)
Admin only (`Forbidden: Only Organization Admins can create KPI targets` / `... manage KPI targets`); status forced Active. In one transaction with the row locked: selection in org (`KPI selection not found or does not belong to organization`); value check (below); scope settings exist (`KPI monitoring setup is not configured for this scope`); horizon key configured (`Target horizon is not configured for this KPI scope`); year 2000-2050 (`Choose a whole target year between 2000 and 2050.`), later than the scope reporting year (`The target year must be later than the configured reporting year.`), equal to the horizon year (`The target year must match the configured year for this horizon.`). Create refuses an existing target (`A target already exists for <label>. Refresh and edit the existing target.`); edit needs one (`Target not found for this KPI selection`) whose year still equals the horizon year (`This target's year does not match its configured horizon. Correct the horizon setup before editing.`). Audit logged. `src/services/kpi-monitoring/kpi-tracking-repository.ts:406`, `src/kpi-monitoring/kpi-target-validation.ts:89`, `:127`.
Value rules: number or numeric string (`Enter a numeric target value.`, `Enter a target value.`, `Target value must be a finite number.`); direction valid (`Choose Increase, Decrease, or Maintain as the target direction.`); no negatives except ENV-016; whole number when the catalogue unit is `Count`; at most 100 when unit is `%` or `% or BDU`, except ENV-015, ENV-016, SOC-120. Custom KPIs have no catalogue unit, so only the generic rules apply. `src/kpi-monitoring/kpi-target-validation.ts:27`, `src/kpi-monitoring/kpi-target-validation-server.ts:4`.

### Custom KPI CRUD
Actions check admin (`Forbidden: Only Organization Admins can manage Custom KPIs`) then feature `kpi_monitoring.custom_kpi_management`; list needs `kpi_monitoring.my_kpis`. Service validations: name, category, unit required after trim (`KPI name|Category|Unit is required.`), max 255/100/100 (`<field> cannot exceed N characters.`); pillar Environment/Social/Governance; direction Increase/Decrease/Maintain (`Invalid Custom KPI direction. Must be Increase, Decrease, or Maintain.`); at least one location (`Select at least one location.`), each a live site of the org (`Selected location was not found.`); name unique per org (`A Custom KPI with this name already exists for your organization.`; DB duplicate gives `A Custom KPI with this identifier or name already exists.`); id positive integer. Update of a missing row returns `Custom KPI not found`. `src/services/kpi-monitoring/custom-kpi-service.ts:97`, `:147`, `:198`, `src/app/(user)/kpi-monitoring/actions.ts:1598`.
Side effects: update removes the KPI from every scope not in its new locations; delete soft deletes the definition and removes it from every scope (targets cleared, baselines kept). Audit logged. `src/services/kpi-monitoring/kpi-custom-repository.ts:235`, `:295`, `src/services/kpi-monitoring/kpi-tracking-repository.ts:239`.

### Predictive Lookout (`fetchPredictiveLookoutAction`)
Feature `kpi_monitoring.analytics`. Inputs `siteId`, `reportingYear`, `scope` (`site` or `organization`; default organization when no site) and optional `kpiId` (one KPI, used by My KPIs). Organization needs corporate access; a site must be a positive allowed live site; otherwise empty success. Loads active selections, Active targets, scope settings, then computes per selection (Calculations, Lookout). Items carry name, pillar, category, unit with currency, targets. `src/app/(user)/kpi-monitoring/actions.ts:1891`.

### Historical actuals (`fetchKpiHistoricalActualsAction`)
Feature `kpi_monitoring.analytics`. Unrestricted users: requested live site or the Organization level. Restricted users: requested site must be allowed (`Forbidden: site access not allowed`) else their first allowed site. Custom KPIs return `kpi_custom_values` FY rows in range; catalogue KPIs return the stored value per year in the inclusive range where finite. `src/app/(user)/kpi-monitoring/actions.ts:2120`.

### Add Data, read (`fetchKpiInsertDataAction`)
Inputs `kpiId`, scope (Site/Corporate), `siteId`, period `{year, yearType FY|CY, month?}`. Messages: `Your session has expired. Sign in and try again.`, `Forbidden: Only Organization Admins can view KPI Monitoring.`, `KPI Monitoring is disabled for your organization.`, `The selected KPI scope or reporting year type is invalid.`, `Choose a valid reporting year.` (2000-2100). `src/app/(user)/kpi-monitoring/insert-data/actions.ts:58`.
- Custom KPI: definition must exist; Organization scope needs corporate access and a tracked Organization row; Site scope needs an allowed live site and a tracked row there. The single source is the custom value: read-only if one exists for the year (`Recorded actual exists for this financial year (Read-only)`), else editable. `:83`.
- Catalogue KPI: authoritative scope from the mapping; `Mixed` returns a placeholder `Mixed Scope (Unsupported)`. Corporate KPIs need corporate access (notice when opened from a site) and an Organization row; Site KPIs need a site, access and a tracked row (`This KPI is not configured for the selected scope.`). Monthly Environment sources need a month (`Choose a month for this Environment source.`); period must pass `validateDateBoundary`. Source scopes must match. KPI must be applicable (default framework from feature states, else `gri`). Sources are marked unresolved when not framework-eligible, when the section is missing or ambiguous, or when its feature key (`esg_data.corporate.<pillar>` or `esg_data.<pillar>.<category>`) is not enabled (global admins and corporate admins bypass). `reporting_currency` units become the reporting currency. `:191`.
- Values: newest submission packet for the section and period; tables as row arrays; dotted keys sum a column or read a nested value; site sources report approval status (`not-applicable` when maker-checker off, else `pending`, `approved`, `rejected`, `unknown`); monthly site sources list the FY's 12 months. Editability: tables editable; recorded scalars read-only (`Recorded value exists for this financial year (Read-only)`); all scalars recorded and no tables makes everything read-only. `:345`, `:533`.

### Add Data, save (`saveKpiInsertDataAction`)
`Forbidden: Only Organization Admins can edit KPI actuals.` and feature as above. `src/app/(user)/kpi-monitoring/insert-data/actions.ts:597`.
- Custom KPI: tracked row for the scope; year type and year; `custom_actual` required, numeric, not negative, at most 100 when unit `%`; refused if a value exists for the year (`An actual value is already recorded for this financial year and cannot be modified.`); notes from `custom_notes`/`notes`, default `Initial Custom KPI actual entry`; repository requires notes of at least 5 characters, non-empty unit, year 1900-2200, live site; upsert of the one row per scope/KPI/year, audit logged. Not subject to maker-checker. `:617`, `src/services/kpi-monitoring/kpi-custom-values-repository.ts:63`.
- Catalogue KPI, in order: mixed scope refused; corporate access or site checks; year type, year, month, date boundary; feature states (`Unable to verify source data access.`); tracked row; at least one value (`No changes to save.`); applicability. Per field: known source field, editable, framework-eligible; table rows validated (known columns, not empty, numeric, not negative, `%` at most 100, select options); scalars numeric, not negative, `%` at most 100, whole number when `validation.integer`. Failures return `fieldErrors`. Section must resolve uniquely and be feature-enabled. `:749`.
- Append-only: recorded scalars and recorded table rows cannot change; new rows cannot duplicate recorded or other new rows. Cross-field rules of the section run on the merged values (`findCrossFieldError`). Read-only totals of the section are recalculated with the Environment, Social and Governance calculations and saved with the values. `:1037`, `:1100`, `:1108`.
- Write per question via `saveESG_Data_ManagementSubmission` with `partialEdit`, expected revision, audit actor; a conflict returns `conflict: true` and the new revision (`This data was modified by another session or user. Your draft has been preserved.`). `:1132`.
- After write: maker-checker is on for site data of non-`org_admin` users when the org setting is on; when off, the scope's FY and monthly snapshots are regenerated and the KPI re-read for `refreshedActual`; with it on, outcome `pending_approval` and note `Source data is pending approval...`. Refresh errors are swallowed. `:1170`.

### KPI report (`GET /api/kpi-report-preview`, `/api/kpi-report-preview/file`, `/api/export-kpi-report-docx`)
Request checks, in order: 401 `Unauthorized`; 403 `Forbidden: KPI reports are available only to organization administrators`; 403 `Feature unavailable` (`reports.kpi.preview` or `.download`); `location` required (400 `Select a location to export this report`); purely numeric 400 `Raw numeric site IDs are not permitted for KPI export`; `organization` needs corporate access (403); `st-` or `kpi1.` token must decode (400 `Invalid or expired site token`) and be allowed (403 `Forbidden: site access not allowed`); other formats 400 `Invalid site token format`; `reportingYear`/`reporting_year` four digits (400 `Invalid reporting year`) within 2000-2100 (400 `Reporting year out of valid range`). No KPIs gives 400 `No KPIs are configured for this site and year`. `src/server/reports/kpi-roadmap/response.ts:64`, `:127`.
- Preview status streams NDJSON: `{version}` when the stored Word file matches the current fingerprint, else `{building: true}` then `{version}` (or `{error}`). Preview file serves the stored Word file for that version (cached immutable), else builds it. `:186`, `:156`.
- Download `format=docx` (default) or `pdf` (else 400 `Invalid format`); attachment `esg-kpi-roadmap-<site>-<period>-<locale>.<ext>`, `no-store`; max duration 300 s. `:173`, `src/app/api/export-kpi-report-docx/route.ts:5`.
- Errors: messages starting `Forbidden` 403, `Unauthorized` 401, site not in org 404 `Site not found`, otherwise 500 `Failed to generate the KPI roadmap report`. `src/server/reports/kpi-roadmap/response.ts:32`.
- Storage: fingerprint = sha256 of a code revision and the report model; a matching stored file is served from R2, otherwise built, uploaded under `<env>/organizations/<org>/kpi-reports/<site>_<year>_<locale>_<fp16>.<fmt>`, the row upserted and the old file deleted. `src/server/reports/kpi-roadmap/storedReport.ts:28`, `:395`.

## Calculations

### Stored KPI values (`readKpiActuals`)
For an org, scope (site, or 0 for Organization), period type (default FY) and years: read `esg_site_snapshots` rows; a missing year is compiled and saved first (one at a time, year order); a row whose `kpi_values` revision differs from the current code revision or whose `kpi_values_at` differs from `calculated_at` is re-resolved from its `data_json` and written back (skipped if the row changed meanwhile); a year with no row resolves from empty data. Each KPI value comes from that year's stored values. `src/services/kpi-monitoring/kpi-snapshot-values-repository.ts:42`, `:72`. Turning maker-checker on (or unlocking a site with approvals off) deletes the affected snapshots when it approves any answer, so they are rebuilt from approved data on next read. `src/lib/maker-checker/setting.ts:32`, `:59`.

### Resolver (`resolveKpiActual`)
Runs over the snapshot's `dynamic_values` as stored rows for the year. `src/kpi-monitoring/kpi-snapshot-values.ts:14`, `src/kpi-monitoring/kpi-value-resolver.ts:1249`.
- Unit-governed fields are converted to a base unit on read (GHG fields to tCO2e using `ghg_unit`/`scope1_unit`/`scope2_unit`/`scope3_unit`; energy fields to GJ using `energy_matrix_unit`/`energy_unit`), then to the KPI's catalogue unit for direct values. `src/kpi-monitoring/kpi-value-resolver.ts:796`, `:814`, `:841`.
- Source label: ENV-082/083 ESG Data Management; GOV-042..049, 064, 066, 068, 070, 072 ESG Data Management at a site else Corporate Disclosure; sourceStorage mentioning corporate gives Corporate Disclosure; ESG Data Management storage or site-scoped gives ESG Data Management; Corporate scope gives Corporate Disclosure; else by context. `:869`.
Order:
1. Unknown id throws `Unknown KPI`.
2. ENV-105 = sustainability_capex_amount / total_capex x 100 (2 dp); missing or zero total gives `NO_DATA`. `:1266`.
3. ENV-159 = stored `scope_3_intensity` x 1,000,000 (2 dp), per million of revenue; missing gives `NO_DATA`. Example 0.0006172 gives 617.2. `:1293`.
4. GOV-080 = (received - pending) / received x 100 over the seven `p9_complaints_matrix` categories, clamped 0-100; no received or total 0 gives `NO_DATA`. Example received 20, pending 5 gives 75. `:1317`.
5. GOV-070 parses `Turnover with Recycling Information | N %` from a text row. `:1348`.
6. Direct value: catalogue field path, then stored aliases, environment snapshot field, environment direct field (not for ENV-104, ENV-115); rounded 2 dp except ENV-167/168/169. `:1367`, `:1595`, aliases `:263`, `:342`, `:372`.
7. GOV-081/082 count rows of `fe_non_monetary_imprisonment_table` / `fe_anti_competitive_table`. `:317`, `:1384`.
8. Calculated KPIs, Environment `esg_intensity` KPIs and ENV-115 run the existing calculation services on the raw values (ENV-115 reads `fossil_share_pct`; ENV-050 of 0 counts as none); 2 dp; else `NO_DATA`. `:1128`, `:1404`.
9. Derived specs, else `NO_DATA`. Each dependency: stored value, then dependency aliases (`:1574`). A missing dependency gives `NO_DATA` (`Missing source dependency: <name>`), except ENV-152 which skips it; ENV-152 with none reported gives `NO_DATA`. Null or non-finite result gives `AMBIGUOUS`. Success `DERIVED`, 2 dp. `:1456`.

|KPI|Formula (`src/kpi-monitoring/kpi-value-resolver.ts:69`)|Null / special|
|---|---|---|
|ENV-011|suppliers_meeting_criteria / suppliers_assessed x 100|assessed <= 0|
|ENV-012|suppliers_assessed / total_strategic_suppliers x 100|denominator <= 0|
|ENV-015|area_restored_enhanced / area_disturbed_operations x 100|denominator <= 0|
|ENV-016|biodiversity_units_gained - biodiversity_units_lost|never|
|ENV-032|total_ren / total_cons x 100|total_cons <= 0|
|ENV-104|sustainability_rnd_amount / total_rnd x 100 (2 dp)|total 0 `NO_DATA`; negative or part > total `AMBIGUOUS`|
|ENV-152|sum of reported `scope3_ghg_matrix_c1..c15_emission`|none reported `NO_DATA`|
|SOC-133 / SOC-134|rehabilitated / affected x 100 (employees / workers)|affected <= 0|
|SOC-139 / SOC-140|sum of six above-minimum-wage counts / sum of six permanent+temporary headcounts x 100|denominator <= 0|
|GOV-067|voluntary_recalls + forced_recalls|never|
|GOV-079|sum of `received_fy` over the seven complaint categories|never|

Examples: ENV-011 40 of 50 gives 80. ENV-104 12.5 of 80 gives 15.63. ENV-152 with categories 1, 3 and 6 reported as 100, 50, 25 gives 175. SOC-139 30 of 50 gives 60.

Read-only total KPIs (no Add Data source): ENV-119, 124, 131, 132, 152, 190, 194, 196. `src/kpi-monitoring/kpi-source-data.ts:14`.

### Progress (`calculateKpiProgress`)
`src/services/kpi-monitoring/kpi-progress.ts:146`. Inputs baseline, current, target, direction. In order:
1. No target or direction: `Not Configured`. 2. No current: `No Data`. 3. No baseline: `Actual Available`.
4. Maintain: equal gives On Track (`Maintained`), else Off Track (`Changed`), progress null.
5. Increase: (current - baseline) / (target - baseline); Decrease: (baseline - current) / (baseline - target).
6. Denominator 0: `Actual Available`, reason `TARGET_EQUALS_REPORTING_YEAR_ACTUAL`.
7. Denominator < 0 (baseline already past target): threshold; met gives progress 100 On Track, else 0 Off Track.
8. progress x 100, unrounded; non-finite `Actual Available`. Increase >= 80 or Decrease >= 70 On Track; >= 50 At Risk; else Off Track.
Examples: Increase baseline 100, current 130, target 150: 60, At Risk. Decrease baseline 200, current 120, target 100: 80, On Track. Increase baseline 200, target 150, current 160: threshold met, 100 On Track.
Status distribution and pillar averages: `src/services/kpi-monitoring/kpi-progress.ts` (`calculateKpiStatusDistribution`, `calculateKpiPillarProgress`), unchanged rules: floor percentages, leftover points to largest remainders.

### Latest actual
`selectCurrentKpiActual`: the newest later-year non-null actual, else the reporting-year actual, else none. Later years = snapshot years at or after the reporting year (FY, the scope's site id or 0) excluding the reporting year, newest first; each KPI takes the first year with a value. Used only by the lookout when no year was requested. `src/services/kpi-monitoring/kpi-latest-actual-service.ts:10`, `:53`.

### Lookout validation (`validateKpiConfiguration`)
First failure wins: missing id `INSUFFICIENT_INFORMATION`; custom KPI with no latest actual `INSUFFICIENT_INFORMATION` (`Custom KPI does not have recorded actuals for projections.`); then baseline, actual, years, year order, target, target year reached, numeric checks as before. `src/services/kpi-monitoring/kpi-validation.ts:82`. `validateKpiProgressConfiguration` has no caller. `:286`.

### Predictive Lookout (`calculatePredictiveLookout`)
`src/services/kpi-monitoring/kpi-predictive-lookout.ts:131`.
1. Early states from validation: `CUSTOM_KPI_NO_ACTUAL`, `INSUFFICIENT_BASELINE`, `NO_LATEST_ACTUAL`, `INSUFFICIENT_HISTORY` (year order).
2. annualMovement = (latest - baseline) / (latest year - baseline year).
3. Trend: Increase/Decrease by sign (zero Stable, not favourable). Maintain: latest equal to target Stable favourable; closer to target than baseline Improving; else Drifting. No direction: by sign, favourability null.
4. Missing target `NO_TARGET`.
5. Series = baseline, recorded actuals before the latest year, latest (one per year). Area units with any negative value or target give `INSUFFICIENT_HISTORY`.
6. Target year reached: `TARGET_YEAR_REACHED`, projected = latest, verdict by direction.
7. Two points: catalogue KPIs `INSUFFICIENT_HISTORY` (`Projection unavailable: at least one intermediate recorded actual is required.`); custom KPIs get a provisional straight line, confidence LOW.
8. Three points reversing direction: `UNSTABLE_TREND`.
9. Model: under 5 points Theil-Sen (median pairwise slope from the last point). From 5 points, walk-forward tournament of Theil-Sen, OLS, Damped trend (0.85), Exponential decay, Median level, Bounded logistic (percent units); a challenger replaces Theil-Sen only if its MAE on shared folds is more than 1% lower. `src/services/kpi-monitoring/kpi-forecasting-models.ts:182`, `:287`.
10. Projection at the target year and a yearly path, clamped: percent 0-100, area and count not below 0. Verdict: Increase >= target, Decrease <= target, Maintain equal (tolerance 1e-7). `src/services/kpi-monitoring/kpi-forecasting-models.ts:360`.
11. 90% prediction interval from 4 points (OLS band, transformed band, or robust residual band); confidence HIGH/MEDIUM/LOW from point count, MASE and Theil-Sen concordance. `:458`, `:479`.
Example: baseline 2020 = 100, 2021 = 90, 2022 = 80, latest 2023 = 70, target 2026 = 50 Decrease: 4 points, Theil-Sen slope -10, projected 40, On Track.
Inputs: baseline = the KPI's stored baseline, else the actual of the scope's baseline year (custom: else the earliest recorded value before the latest); latest = reporting-year actual or, with no requested year, a later year's; target = first Active target else first target, direction else custom direction else Increase. `src/services/kpi-monitoring/kpi-predictive-lookout.ts:507`.

### Report numbers
`loadNormalizedKpiReport`: scope as requested (Organization covers all sites); scope settings fall back to the Organization's when a site has none; year requested, else settings, else current FY; history of 5 years (1-5 when given) ending at the reporting year, minus the baseline year unless it is the reporting year; values from stored KPI values (catalogue) or `kpi_custom_values`; baseline = stored baseline else the baseline year's actual; near (or first) Active target; money unit `INR` shown as the reporting currency; units cleaned to `—` as before (`% or BDU` to `%`); GRI reference from `developer_esg_mappings`; SDG references from keyword rules on category and name. Progress uses `calculateKpiProgress` with that baseline. `src/services/kpi-monitoring/kpi-report-data-adapter.ts:125`, `:316`, `:644`, `:709`, `src/kpi-monitoring/kpi-report-assembly.ts:21`, `src/kpi-monitoring/kpi-sdg-mapping.ts:30`.

## Screens

|Route|Content|Access and behaviour|
|---|---|---|
|`/kpi-monitoring`|Dashboard (`KpiMonitoringDashboard`): location and year filters, total and status tiles, status-by-pillar and progress charts, KPI table (KPI, current, target, progress). Empty `No KPIs are monitored for this selection.`; errors `Dashboard data could not be loaded. Please try again.`, `The requested location is unavailable.`|Feature `kpi_monitoring.dashboard`. Location from query `location`, default Organization (or first location). Old `?section=` links redirect: `library` to Library, `sites`/`targets`/`my-kpis`/`analytics` to My KPIs, `reports` to `/kpi-monitoring`. `src/app/(user)/kpi-monitoring/page.tsx:13`.|
|`/kpi-monitoring/my-kpis`|Location list (`KpiSiteList`): Organization row then sites, configured count, setup status, years. Empty `No physical locations found`.|Feature `kpi_monitoring.my_kpis`. `src/app/(user)/kpi-monitoring/my-kpis/[[...location]]/page.tsx:26`.|
|`/kpi-monitoring/my-kpis/<location>`|`MyKpis`: search, category, status, framework and year filters; rows with actual, status, target(s); Add Data (opens `KpiInsertDataWorkspace`), Configure/Edit Target (`ConfigureTargetModal`, also edits horizons), read-only target details, Remove (`RemoveKpiModal`), View KPI Analytics (`PredictiveLookoutDrawer`, `LookoutTrajectoryChart`). Empty `No KPIs selected yet.`, `No KPIs match your filters.`|`canManage` for org_admin/admin; others see `Read only` and permission tooltips. Add Data shown per `kpi_monitoring.insert_data`.|
|`/kpi-monitoring/library[/<location>]`|`KpiLibrary`: Organization or location picker, framework filter, catalogue and custom KPI cards, multi-select Add, setup panel (`MonitoringSetupPanel`), create/edit/delete custom KPI. Corporate-scope KPIs listed only at Organization level; custom KPIs only where their locations allow. Empty `No KPIs found`.|Feature `kpi_monitoring.library`; managing controls only for org_admin/admin; selection disabled until setup has horizons. `src/app/(user)/kpi-monitoring/_components/KpiLibrary.tsx:191`, `:208`, `:469`.|
|`/reports/kpi[/<location>]`|`KpiReportWorkspace`: year and location (Organization or `st-` token) pickers, live Word preview (`KpiRoadmapPreview`), Export (Word or PDF) when `reports.kpi.download`. File name `<scope>_esg-kpi-roadmap_FY_<year>.<ext>`; error toast `Failed to export KPI report PDF`.|Dev/local only, feature `reports.kpi.preview`. Unknown location opens unselected. Old `/reports?report=kpi&siteId=` links redirect. `src/app/(user)/reports/kpi/[[...location]]/page.tsx:15`, `src/app/(user)/reports/KpiReportWorkspace.tsx:202`, `src/app/(user)/reports/page.tsx:8`.|
|`/experimental/kpi-monitoring`|Present, not part of the product flow (ignored).||

UI copy lives in `src/messages/<locale>/kpiMonitoring.json` and `kpiReport.json` (14 locales).

## Reports and exports

ESG KPI Roadmap, a Word file (A4; pillar pages landscape) built from `buildRoadmapModel`; the PDF is that Word file drawn page for page by docx-preview in headless Chrome with bundled fonts and no network access. `src/server/docx/kpi-roadmap-report/index.ts:32`, `src/server/docx/kpi-roadmap-report/pdf.ts:55`. Language = the user's locale; English for an Indian organization groups digits Indian style. `src/server/docx/kpi-roadmap-report/model.ts:250`.

Sections in order (numbered as they appear; a section without data is skipped):
1. Cover: organization name, subtitle `Up to <last target year>` (else reporting period), facts: scope (Organization or site), reporting year, target year, KPI count; logo.
2. Introduction: organization "about", commitment text, materiality sentence from the latest closed materiality assessment (year, single/double approach, frameworks) else a generic one, KPI counts per pillar and baseline-to-target span. `src/server/reports/kpi-roadmap/loadRoadmapContext.ts:66`.
3. Responsibilities: users who created or updated the report's tracked rows with a baseline or targets, or custom values, with designation and pillars, sorted by KPI count; none gives a shared-responsibility line.
4. Location (when sites exist): each site's name and address (Organization lists all sites).
5. Review: horizons and years; basis sentence (baseline and performance years); deadline (FY end 31 March, CY end 31 December of the last target year).
6. Guidelines: GRI coverage table per pillar (GRI standard, disclosures, up to 4 KPI names), GHG Protocol note.
7. At a glance (when any KPI has On Track/At Risk/Off Track): KPI count, with target, status counts, and `met / projected` from a straight-line projection (baseline to current, extended to the near target year) else not-yet-measurable count; per pillar and per area counts and average progress. `src/server/docx/kpi-roadmap-report/model.ts:144`, `:165`.
8. Per pillar (Environment, Social, Governance; only pillars with KPIs): divider page, then a table grouped by area (category, with an SDG goal = most common SDG of its KPIs). Columns: Baseline (most common baseline year), performance years after it, Status (reporting year), one Target column per Active target year. Cells: values (percent for `%` units, max 2 decimals, `No actual` text when missing, `--` for no target), status label with progress clamped 0-100; notes under cells: baseline/yearly notes, target change against baseline (`hold`, `+/-N pts` for `%`, reduction/increase share, 1 dp). `src/server/docx/kpi-roadmap-report/model.ts:110`, `:134`, `:246`.

No CSV or Excel export exists in this module.

## Edge cases and quirks

- KEEP: recorded source values are append-only from Add Data; a later value needs the source module. `src/app/(user)/kpi-monitoring/insert-data/actions.ts:1037`.
- KEEP: a baseline already past its target is judged as a threshold (100 or 0). `src/services/kpi-monitoring/kpi-progress.ts:197`.
- KEEP: report export refuses raw numeric site ids and never trusts request headers. `src/server/reports/kpi-roadmap/response.ts:86`.
- KEEP: stored reports and stored KPI values are rebuilt automatically when their data or code revision changes. `src/server/reports/kpi-roadmap/storedReport.ts:28`, `src/services/kpi-monitoring/kpi-snapshot-values-repository.ts:33`.
- DECIDE: the whole module and its report are visible only in development/local environments. `src/components/layouts/UserLayout.tsx:361`.
- DECIDE: pages admit any role with the feature, but every KPI action admits only `org_admin`/`admin`, so other roles see empty or failed screens while the site list and library still load. `src/app/(user)/kpi-monitoring/actions.ts:33`, `src/app/(user)/kpi-monitoring/site-list-load.ts:11`.
- FIX: reading KPI values writes: missing snapshots are compiled and stale `kpi_values` rewritten during a read. `src/services/kpi-monitoring/kpi-snapshot-values-repository.ts:89`.
- FIX: no screen or action writes a KPI's own baseline (`saveBaseline` has no caller), yet progress, lookout and report prefer it; migrated rows keep old values. `src/services/kpi-monitoring/kpi-tracking-repository.ts:275`.
- FIX: single select (`toggleKpiSelectionAction`, `createKpiSelection`) requires a site while batch add allows the Organization level. `src/services/kpi-monitoring/kpi-configuration-service.ts:130`.
- FIX: changing a horizon's year leaves existing targets with the old year; they then cannot be edited until the horizon is reset. `src/services/kpi-monitoring/kpi-tracking-repository.ts:450`.
- FIX: dead role checks: `super_admin` in the custom Add Data branch and the corporate-admin bypass can never matter after the admin-only gate; maker-checker on Add Data applies only to role `admin`. `src/app/(user)/kpi-monitoring/insert-data/actions.ts:645`, `:1170`.
- FIX: the "paused" (`Not yet built`) check never fires: every monitoring catalogue entry is `Live`. `src/app/(user)/kpi-monitoring/actions.ts:637`, `:831`.
- FIX: the legacy `/reports?report=kpi&siteId=corporate` redirect produces location `corporate`, which the report page treats as invalid. `src/app/(user)/reports/page.tsx:11`.
- FIX: custom KPI target values get no unit-based checks (no catalogue unit). `src/kpi-monitoring/kpi-target-validation-server.ts:4`.
- DECIDE: status thresholds differ by direction (80 Increase, 70 Decrease). `src/services/kpi-monitoring/kpi-progress.ts:207`.
- DECIDE: setup years capped at 2050 while view years go to 2100 and custom values to 2200. `src/services/kpi-monitoring/kpi-configuration-service.ts:272`, `src/services/kpi-monitoring/kpi-custom-values-repository.ts:75`.
- DECIDE: rounding differs (2 dp resolved values, none for ENV-167/168/169 and progress, percent cells max 2 dp in the report). `src/kpi-monitoring/kpi-value-resolver.ts:336`, `:1150`.
- DECIDE: the report's "projected to meet" uses a straight line while the Lookout uses a model tournament, so the two can disagree. `src/server/docx/kpi-roadmap-report/model.ts:144`.

## Open questions

1. Is KPI Monitoring meant to stay dev/local only, and should non-admin roles see it at all (pages open, actions refuse)?
2. Where should per-KPI baselines (`kpi_tracking.baseline_*`) be set now that no UI writes them?
3. Formula of `calculateSocialData`/`calculateEnvironmentData` outputs used by Calculated KPIs belongs to `calculation.md`.
4. How `esg_site_snapshots` are built for site 0 (Organization) and for monthly data; snapshot service internals not traced here.
5. Per-catalogue-KPI table (310 rows) should be copied as golden data from the catalogue file.
6. Restricted users without a location get their first location in My KPIs, historical actuals and the report loader; intended?
7. Cipher details of `kpi1.` tokens (key source, expiry). `src/services/kpi-monitoring/kpi-url-cipher.ts`.
8. Exact component layout, chart content and per-locale copy not read line by line.

## Sources

- `src/app/(user)/kpi-monitoring/page.tsx`, `layout.tsx`, `library/[[...location]]/page.tsx`, `my-kpis/[[...location]]/page.tsx`, `actions.ts`, `insert-data/actions.ts`, `library-load.ts`, `site-list-load.ts`, `dashboard-load.ts`, `kpi-reporting-context.ts`, `_components/*`
- `src/app/(user)/reports/kpi/[[...location]]/page.tsx`, `src/app/(user)/reports/KpiReportWorkspace.tsx`, `KpiRoadmapPreview.tsx`, `page.tsx`, `ReportsDashboardClient.tsx`
- `src/app/api/export-kpi-report-docx/route.ts`, `src/app/api/kpi-report-preview/route.ts`, `src/app/api/kpi-report-preview/file/route.ts`
- `src/server/reports/kpi-roadmap/*`, `src/server/docx/kpi-roadmap-report/*`
- `src/services/kpi-monitoring/kpi-configuration-service.ts`, `kpi-tracking-repository.ts`, `kpi-scope-settings-repository.ts`, `kpi-custom-repository.ts`, `kpi-custom-values-repository.ts`, `custom-kpi-service.ts`, `kpi-snapshot-values-repository.ts`, `kpi-latest-actual-service.ts`, `kpi-progress.ts`, `kpi-validation.ts`, `kpi-predictive-lookout.ts`, `kpi-forecasting-models.ts`, `kpi-report-data-adapter.ts`
- `src/kpi-monitoring/kpi-final-production-catalog.ts`, `kpi-library-items.ts`, `kpi-master.ts`, `kpi-value-resolver.ts`, `kpi-snapshot-values.ts`, `kpi-framework-applicability.ts`, `kpi-selection-applicability.ts`, `kpi-target-creation.ts`, `kpi-target-validation.ts`, `kpi-source-data.ts`, `kpi-insert-data.ts`, `kpi-report-assembly.ts`, `kpi-sdg-mapping.ts`
- `src/lib/feature-access/catalog.ts`, `src/lib/feature-access/routes.ts`, `src/lib/maker-checker/setting.ts`, `src/lib/impersonation/writeAction.ts`, `src/components/layouts/UserLayout.tsx`
- `migrations/2026_11_28_kpi_new_tables.sql`
