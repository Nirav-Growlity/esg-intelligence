# Module: GHG dashboard

Inventory owner: `dashboard` (2 pages, 1 API). Pages `/dashboard` (`src/app/(user)/dashboard/page.tsx:37`) and `/ghg-emission/dashboard/[[...slug]]` (`src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:9`), API `GET /api/ghg-dashboard` (`src/app/api/ghg-dashboard/route.ts:7`). The dashboard PDF export (`/api/export-dashboard-pdf`, `src/app/api/export-dashboard-pdf/route.ts:13`) is documented here for the GHG dashboard only. The other dashboards on `/dashboard` (ESG score, environment, social, governance, ESG data management) belong to other modules.

## Purpose

Read-only view of an organization's greenhouse gas totals for a chosen period and site: four KPI cards (total, Scope 1, 2, 3), a monthly chart for Scope 1, a monthly chart for Scope 2, a category breakdown for Scope 3, an optional baseline-period comparison, and a PDF export of the same screen. Nothing is created, edited, deleted or approved here. The numbers come from the entry tables written by the GHG assessment module (see `entries` module docs) and are summed on every request.

Only the two dashboard pages call this model (`src/app/(user)/dashboard/page.tsx:171`, `src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:160`). The decarbonisation targets, management report and monthly inventory do not: they read their own inventory (`src/models/decarbonisation-models/monthly-inventory.server.ts:18`, `src/models/decarbonisation-models/monthly-inventory.server.ts:28`), which has its own copy of the Scope 3 GHG Protocol minimum rule and shares the source-name and skipped-entry helpers with this model (`src/models/decarbonisation-models/ghg-protocol-calculator.ts:1`, `src/models/decarbonisation-models/monthly-inventory.server.ts:5`, `src/models/decarbonisation-models/monthly-inventory.server.ts:6`, `src/models/decarbonisation-models/monthly-inventory.server.ts:7`). Result fields the screen never shows are listed under Data.

## Actors and permissions

Permissions come from `_platform/auth-and-permissions.md`; this module only adds the points below.

| Action | Who | Evidence |
|---|---|---|
| View | Any signed-in client user whose organization has the module key `ghg` and the key `dashboards.ghg` enabled. Not limited to org_admin (the five org-admin-only dashboards do not include this one). | `src/lib/feature-access/routes.ts:210`, `src/lib/feature-access/routes.ts:231`, `src/lib/feature-access/routes.ts:267`, `_platform/auth-and-permissions.md:86`, `_platform/auth-and-permissions.md:87`, `_platform/auth-and-permissions.md:103` |
| Site scope | org_admin, raw admin and super admin see all sites; other roles only the sites in their comma separated assignment; no assignment means no data. An assignment of `-1`, `NaN` or blank counts as none; entries that are not positive numbers are dropped. A requested site outside the assignment yields an empty result (forced `-1` filter) in the model; the page shows the 403 box first. | `src/utils/site-filter.ts:3`, `src/utils/site-filter.ts:8`, `src/utils/site-filter.ts:11`, `src/utils/site-filter.ts:36`, `src/utils/site-filter.ts:44-47` |
| Create / edit / delete / approve | Not available. | – |
| Export PDF | Same as view, plus the feature gate re-checked at start and on every status poll. Allowed while impersonating in read-only mode. | `src/app/api/export-dashboard-pdf/route.ts:184`, `src/app/api/export-dashboard-pdf/route.ts:244`, `_platform/auth-and-permissions.md:52` |
| Legacy `/dashboard` page access modes | `user.access` is `all`, `ghg_emission` or `esg_score`. GHG data is loaded when `type=ghg-emission` or access is `ghg_emission`. | `src/app/(user)/dashboard/page.tsx:131`, `src/app/(user)/dashboard/page.tsx:144`, `src/app/(user)/dashboard/page.tsx:223`, `src/app/(user)/dashboard/page.tsx:303` |

Unauthenticated page visit redirects to `/login` (`src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:19`). Unauthenticated model call throws "Unauthorized" unless an org id was passed in (`src/models/summary-models/GetGHGDashboardData.ts:43`); in that case no user exists, so no site restriction applies and every non-deleted site of that organization is read (`src/models/summary-models/GetGHGDashboardData.ts:57`, `src/utils/site-filter.ts:62`).

Restricted-site rules on the page:

- A user with exactly one assigned site who opens `allsites` is redirected to that site's token, keeping the query string (`src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:29`, `:41`).
- A token starting `st-` is resolved inside the user's organization. Invalid or unknown token (404) redirects to `allsites` with the query kept (`:47`, `:53`). A site outside the user's assignment (403) renders a red box "403 - Forbidden Access" and the message "Forbidden: ..." or the fallback "You do not have permission to view dashboard data for this site." (`:55`, `:65`, `src/utils/site-token-resolver.ts:59`, `src/utils/site-token-resolver.ts:63`). Resolver 404 messages: "Invalid or malformed site token", "Site not found in your organization" (`src/utils/site-token-resolver.ts:37`, `src/utils/site-token-resolver.ts:51`).
- Any other slug value that is not `allsites` and does not start `st-` is not resolved: the page runs with no site filter (all permitted sites) (`:44`, `:67`).

## Data

Platform schema in `_platform/data-model.md`: `entries` (`_platform/data-model.md:1123`), `ghg_protocol_entries` (`_platform/data-model.md:1184`), `sites` (`_platform/data-model.md:948`), `organizations` (`_platform/data-model.md:737`), `questions` (`_platform/data-model.md:1272`). The module writes nothing.

### Reads

| Table | Columns used | Row filters | Evidence |
|---|---|---|---|
| `entries` joined to `sites`, `organizations`, `questions` | emission, scope, entry_year, entry_month, info, ques_code, question name (English) | `e.is_deleted = 0`, `e.org_id` = user's org, `s.is_deleted = 0`, `o.is_deleted = 0`, `entry_year` in the requested calendar years, site filter | `src/models/summary-models/GetGHGDashboardData.ts:82`, `src/models/summary-models/GetGHGDashboardData.ts:102` |
| `ghg_protocol_entries` joined to `sites`, left join `questions` | site_id, emission, entry_year, entry_month, ques_code, info, question name | same filters minus the organizations join | `src/models/summary-models/GetGHGDashboardData.ts:105`, `src/models/summary-models/GetGHGDashboardData.ts:115` |
| `sites` | id, name | org, `is_deleted = 0`, site filter | `src/models/summary-models/GetGHGDashboardData.ts:58`, `src/models/summary-models/GetGHGDashboardData.ts:65` |
| `organizations` | `scope_3_selection` (`defra`, `ghg_protocol`, `both`; page treats missing as `both`) | org id | `src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:84`, `src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:176` |
| `sites` count | count of the whole organization's non-deleted sites (not the user's assigned ones) | org, `is_deleted = 0` | `src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:72`, `src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:77` |

Approval: the read goes through the default database connection, so for an organization with maker-checker on only `approved` rows count; with it off every live row counts whatever its `approval_status` (`src/db/database.tsx:42`, `src/lib/maker-checker/predicate.ts:11`-`:17`). `entry_year` and `entry_month` are strings; months may be `"1"`..`"12"` or names such as `Jan`/`January` (`src/models/summary-models/GetGHGDashboardData.ts:122`).

### Request inputs (clean route `/ghg-emission/dashboard/{siteToken}`)

| Input | Values | Default | Evidence |
|---|---|---|---|
| path segment 1 | `allsites` or `st-…` site token | `allsites` | `src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:21` |
| `year` | `2025` (calendar) or `2025-26` (financial) | none | `…/page.tsx:88`, `…/page.tsx:110` |
| `reporting_year_type` or `yearType` | `CY`, `FY`, `CUSTOM`, `TIMEFRAME` (case-insensitive) | derived | `…/page.tsx:89`, `…/page.tsx:92` |
| `from_year`/`fromYear`, `to_year`/`toYear` | 1900..2100 | see C1 | `…/page.tsx:112`, `…/page.tsx:119` |
| `from_month`/`fromMonth`, `to_month`/`toMonth` | 1..12 or English month name | CY 1/12, FY 4/3, CUSTOM 1/12 | `…/page.tsx:135`, `…/page.tsx:146` |
| `baselineYear` | calendar year or `none` | `none` | `…/page.tsx:157` |
| `emissionType` | `defra`, `ghg_protocol` (client only) | from `scope_3_selection` | `src/app/(user)/dashboard/Dashboard.tsx:165` |
| `scope1ViewMode`, `scope2ViewMode` | see Screens (client only) | `Total` | `src/app/(user)/dashboard/Dashboard.tsx:146` |
| `print_mode` | `true` | absent | `src/app/(user)/dashboard/Dashboard.tsx:35` |

### Result shape (model `GetGHGDashboardData`)

`{ status: "success", data }` or `{ status: "error", message }` (`src/models/summary-models/GetGHGDashboardData.ts:484`, `:490`). `data` holds, for the main period, and again under `baselineData` when a baseline was requested (`:475`, `:480`):

| Field | Meaning | Shown on screen |
|---|---|---|
| `totalEmission` | DEFRA-basis total (C2) | yes, KPI total in DEFRA mode |
| `totalGHGProtocolEmission` | Scope 1 + Scope 2 + Scope 3 GHG Protocol (C4) | yes, KPI total in GHG Protocol mode |
| `questionTotalEmission` | `[{scope, total_emission}]`, scopes sorted, plus `"3 (GHG Protocol)"` | yes, scope cards |
| `scope1Summary`, `scope2Summary` | per question code, 12 monthly cells | yes |
| `scope1SummaryByYear`, `scope2SummaryByYear` | same, per calendar year | yes |
| `scope3Summary`, `scope3SummaryByYear` | DEFRA categories `{name, total_emission}` | yes |
| `scope3GhgProtocolSummary`, `…ByYear` | GHG Protocol categories after the minimum rule | yes |
| `scope3GhgProtocolTotalByReportingYear` | per reporting year | no (other modules) |
| `monthlySourceBreakdown` | per month source values with present/valid flags | no (other modules) |
| `sourceBreakdown` | `scope12`, `scope3Defra`, `scope3GhgProtocol`, totals, present, valid, `nameClash` (`scope12`, `scope3Defra`: true when one question code carried two different source names, so the second name's emission is in the scope total but left out of the source list) | no (other modules) |
| `sites` | `{id, name}` visible to the user | yes, site picker |
| `hasAllSitesAccess` | user's visible sites equal all org sites, or all-sites role | yes |

(`src/models/summary-models/GetGHGDashboardData.ts:397`, `:419`, `:440`, `:475`)

## Operations

### O1 View dashboard (clean route)

Trigger: opening `/ghg-emission/dashboard[/siteToken][?query]`. Forced dynamic (`src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:9`).

Ordered rules:

1. No session: redirect `/login` (`:19`).
2. Slug and single-site redirect, then token resolution as in Actors (`:21`-`:68`).
3. If the organization has no non-deleted site, render the empty-dashboard screen (`:79`-`:82`).
4. Work out period type: `CY` when the type param is `CY`; `FY` when the param is `FY` or `year` contains `-`; `CUSTOM` when from-date params exist or the param is `CUSTOM`/`TIMEFRAME`; otherwise `CY` (`:89`-`:99`).
5. For `CY`/`FY` with `year`, `validateDateBoundary` (clock Asia/Kolkata) rejects a future year: redirect to the same site with `year` set to the current year (CY) or current FY label such as `2026-27` (FY) (`:101`-`:108`, `src/utils/date-boundary-validator.ts:88`, `:170`). A non-numeric year is also rejected (`src/utils/date-boundary-validator.ts:74`, `:156`). A future month inside the current year is not checked here because no month is passed.
6. From-year: param, else start year of `year`, else current server year; out of range 1900..2100 falls back the same way (`:110`-`:117`). To-year: param; if missing, FY uses from-year + 1, otherwise start year of `year`, else from-year (`:119`-`:128`).
7. Months as in the inputs table; an unrecognized month falls back to the type default (`:143`-`:147`).
8. CUSTOM with from-date after to-date: redirect with `fromYear`/`fromMonth` deleted and `from_year`/`from_month` set to the to-values, so the range becomes a single month (`:149`-`:155`).
9. Call the model with from/to year, from/to month, numeric site id (if any), `baselineYear`, org id (`:159`-`:168`). The page renders the `Dashboard` client component titled "GHG Dashboard" with `initialData` and `scope3Selection` (`:170`-`:180`).

Result: the screen in Screens. If the model returns an error, `initialData` is undefined and the client shows its loading spinner indefinitely (`:159`-`:168`, `src/app/(user)/dashboard/Dashboard.tsx:1086`).

### O2 Legacy `/dashboard` redirect

`/dashboard` without `isCleanRoute` and without a valid `year` (1900..2100 on the part before `-`) redirects to `/dashboard?year={current year}&type={type or ghg-emission}` (`src/app/(user)/dashboard/page.tsx:43`-`:53`). With `type=ghg-emission`, or no type/category/pillar, it redirects to the clean GHG route with the numeric `siteId` encoded as a site token (`allsites` when absent or invalid) and other parameters carried (`:86`-`:108`, `src/utils/ghg-slug-resolver.ts:200`-`:244`; that builder drops `type`, `siteId`, `isCleanRoute`, and may add `year` from browser storage key `esg_dashboard_year` when no period parameter is present, `:226`-`:240`). The inline GHG branch at `:143`-`:181` and the renders at `:242`, `:303` run only for requests that skip the redirect (`isCleanRoute`) or for `user.access === "ghg_emission"`; that branch parses month names only (`:155`-`:168`) and defaults the year type to `CY` (`:147`).

### O3 Change filters (client)

Trigger: any filter change. Sequence (`src/app/(user)/dashboard/Dashboard.tsx:273`-`:373`):

1. Filter state is written back to the URL by `router.push`, once per change, skipping writes caused by reading the URL (`:274`-`:285`).
2. `CY`: `year={fromYear}`; `FY`: `year={fromYear}-{last two digits of fromYear+1}`; all raw period params removed (`:297`-`:321`). `CUSTOM`: `from_year`, `from_month` (1..12), `to_year`, `to_month` set, `year` removed, `baselineYear` removed (`:322`-`:340`).
3. `baselineYear` kept unless `none` or CUSTOM (`:342`). `emissionType` kept unless equal to the organization default (`:343`-`:347`). Scope view modes are not written to the URL.
4. Site change: on `/ghg-emission/dashboard…` the path token is replaced (`allsites` or encoded site id); elsewhere `siteId` is set/removed (`:349`-`:368`).
5. Switching period type resets months/years: CY Jan–Dec of the current from-year; FY Apr–Mar from the from-year to the next; CUSTOM Jan to December (or to the current month when the from-year is the current year), and clears the baseline (`:377`-`:397`).
6. Changing from/to year re-selects each chart's year filter to the from-year (`:158`-`:162`).
7. Every change triggers a server render (O1) because the data is loaded on the server.
8. A restricted user with several assigned sites and no all-sites access has no "All Site" option and is moved to the first assigned site on load, which pushes that site's token (`:111`, `:122`, `:262`, `:354`-`:358`).

### O4 API `GET /api/ghg-dashboard`

Trigger: HTTP only. No screen in the product calls it; the only references are its tests and feature-gate mappings (`src/app/api/ghg-dashboard/route.test.ts:52`, `src/lib/feature-access/routes.ts:154`). Inputs: `site_id`, `year`, `from_year`, `to_year`, `from_month`, `to_month`, `baseline_year` (`src/app/api/ghg-dashboard/route.ts:19`-`:30`). Defaults: year = current server year; from/to year = year; months 1 and 12 (`:24`-`:28`).

Validations and messages (all through `commonResponse`):

- No session: "Unauthorized", status error (`:10`-`:16`).
- `site_id` not an integer or not among the organization's non-deleted sites: "Site not found", status code 404 (`:40`-`:42`).
- Any thrown error: data null, "Unable to load GHG dashboard data. Please try again." (`:284`-`:291`).
- Success: "Data fetched successfully from GHG Dashboard" (`:279`-`:283`).

Rules differ from the screen's model; see Edge cases "Two implementations".

### O5 Export PDF: start

Trigger: button "Export as PDF" (label while running: "Generating PDF..."). Disabled while exporting or while no dashboard data is loaded (`src/components/ExportPDFButton.tsx:316`, `src/app/(user)/dashboard/Dashboard.tsx:1025`). Hidden in print mode (`src/app/(user)/dashboard/Dashboard.tsx:842`).

Client (`src/components/ExportPDFButton.tsx:180`-`:304`): builds the target path = current pathname + query (`:235`) from the live URL query, then overrides (`:41`-`:156`):

- CUSTOM: `yearType=CUSTOM`, month names and years as `fromMonth/toMonth/fromYear/toYear`, remove `year` and `baselineYear` (`:60`-`:67`).
- FY: `yearType=FY`, `year=YYYY-YY`, remove all from/to params (`:68`-`:80`). CY: `yearType=CY`, `year=YYYY` (`:81`-`:94`).
- `baselineYear` kept when not CUSTOM and not `none` (`:96`-`:100`). `siteId` set when a site is selected, else removed (`:102`-`:106`). `scope1ViewMode`, `scope2ViewMode`, `emissionType` copied (`:108`-`:116`). `print_mode=true` (`:117`).
- Posts `POST /api/export-dashboard-pdf?targetUrl={path?query}`. A failed start throws "Failed to start PDF generation: {message} (status)" and the user sees the alert "Failed to start PDF export. Please try again." (`:244`-`:248`, `:299`-`:303`). Missing job id throws "No job ID returned" (`:251`). This screen passes no `downloadName` prop (`src/app/(user)/dashboard/Dashboard.tsx:1027`).

Server `POST` (`src/app/api/export-dashboard-pdf/route.ts:133`-`:224`), in order:

1. No session: 401 "Unauthorized" (`:134`-`:137`).
2. Missing `targetUrl`: 400 "Missing targetUrl parameter" (`:143`-`:145`).
3. File name `{category}-report.pdf` where category is the target's `category`, else `type`, else `dashboard` (`kpi-monitoring` for KPI pages); an optional `downloadName` query value, with runs of characters outside letters, digits, "_" and "-" turned into "_" and edge underscores trimmed, replaces it as `{downloadName}.pdf` when non-empty (`:141`, `:147`-`:158`). A GHG clean-route target has neither category nor type and the GHG dashboard sends no `downloadName`, so the name is `dashboard-report.pdf`.
4. Appends `print_mode=true` if missing (`:161`-`:164`).
5. Target must start with `/` and not `//`: else 400 "Invalid dashboard URL" (`:170`-`:172`).
6. Feature key from the URL must start `dashboards`, or be `esg_score`, or start `kpi_monitoring.`; for GHG every required key (`ghg` and `dashboards.ghg`) must be effectively enabled; for KPI monitoring URLs only the single `kpi_monitoring.*` key is checked, and a numeric `location` is refused with 400 (neither applies to GHG); otherwise 403 "Feature unavailable" (`:173`-`:208`, `src/lib/feature-access/routes.ts:267`-`:275`).
7. Creates a random UUID job id, writes `{status:"processing", orgId, featureKey, requiredFeatures}` to storage, starts the render in the background, returns `{status:"success", jobId}` immediately (`:214`-`:223`).

Background render, see Reports and exports.

### O6 Export PDF: poll

The client polls `GET /api/export-dashboard-pdf?jobId=` every 3000 ms; once elapsed time exceeds 120000 ms it stops and alerts "PDF generation timed out. Please try again later." (`src/components/ExportPDFButton.tsx:253`-`:264`). A non-OK poll response is ignored and polling continues (`:268`). On `completed` with a url it clicks a hidden link to download, named `{category}-report.pdf` from the current page query (`:271`-`:284`); on `error` it alerts "Failed to export PDF: {message}" (default "Unknown error") (`:287`-`:292`). The interval is cleared on unmount (`:306`-`:311`).

Server `GET` (`src/app/api/export-dashboard-pdf/route.ts:226`-`:265`): 401 "Unauthorized"; 400 "Missing jobId parameter"; 404 "Job not found" when no status file exists, when the job's org differs from the caller's, or when the feature keys stored with the job are no longer all enabled; 500 "Internal server error" on read failure. The reply removes `orgId`, `featureKey`, `requiredFeatures` and returns the rest (a non-KPI job stored without a non-empty `requiredFeatures` list also answers 404; a KPI job is checked against its own stored `kpi_monitoring.*` key): `{status:"processing"}`, `{status:"completed", url}` or `{status:"error", message}` (`:238`-`:265`). Any member of the same organization with the feature enabled can read any job of that organization by id; the job id is the only secret (`:244`-`:252`).

### O7 Caching and analytics

None for this module.

- No server cache is applied to the dashboard data. The general `cached()` helper is a no-op that always calls the fetcher (`src/utils/cache.ts:9`-`:15`). The Redis-backed cache found in the code serves Excel templates and ESG site snapshots and is not imported by the GHG dashboard model, pages, route or components (`src/lib/cache/excel-template-cache.ts:2`, `src/lib/cache/excel-template-cache.ts:15`-`:17`; the snapshot cache is invalidated on site delete/lock and ESG saves, e.g. `src/app/api/(admin)/site/delete/route.tsx:7`). Saving GHG entries therefore needs no invalidation; each page view recomputes from the tables.
- Every filter change is a fresh server render and fresh database reads (O3, O1). Two reads run in parallel for the main period and, if requested, the baseline period (`src/models/summary-models/GetGHGDashboardData.ts:117`, `:473`).
- The only browser storage touched is `esg_dashboard_year`, read when building a GHG dashboard URL without any period parameter (`src/utils/ghg-slug-resolver.ts:226`-`:240`).
- No usage analytics, tracking events or logging beyond `console.error` on failures appear in the page, `Dashboard.tsx`, `ExportPDFButton.tsx` or the model (`src/models/summary-models/GetGHGDashboardData.ts:489`). The analytics engine in `src/services/analytics/` is used by ESG report generation, not this module.
- Export job state is not cached either: it is a JSON file in object storage (O5/O6, `_platform/files-and-storage.md`).

## Calculations

Common vocabulary: "entry" = row of `entries` (DEFRA-based question entries Q1..Q19); "protocol entry" = row of `ghg_protocol_entries` (GHG Protocol categories, codes like C1..C15). Units: tonnes CO2 equivalent (tCO2e). Emission values are decimal strings parsed with `parseFloat`; a value that does not parse counts as 0 in sums, while negative values parse and are added as they are (a negative or unparsable value only clears the source-validity flags used by other modules) (`src/models/summary-models/GetGHGDashboardData.ts:213`-`:215`, `:281`). No rounding happens on the server; rounding happens only in display (C8).

### C1 Period window

Calendar years from `fromYear` to `toYear` are loaded (a list of years as strings; empty list becomes `-1`, so nothing matches) (`src/models/summary-models/GetGHGDashboardData.ts:77`-`:79`). A row is kept when its month index (0..11) is valid and

`fromYear*12 + (fromMonth-1) <= entryYear*12 + monthIndex <= toYear*12 + (toMonth-1)` (inclusive both ends) (`:130`-`:139`).

Month parsing: an integer 1..12 is used; otherwise the text is lower-cased and matched against `jan..dec` by "starts with"; anything else is -1 and the row is dropped (`:122`-`:128`). Entry year that does not parse is dropped.

Worked example (financial year 2025-26: from 2025/4 to 2026/3): `absFrom = 2025*12+3 = 24303`, `absTo = 2026*12+2 = 24314`. An entry for April 2025 is 24303, kept; March 2026 is 24314, kept; March 2025 is 24302, dropped; entry_month `"Mar"` in 2026 is month index 2 → 24314, kept.

### C2 DEFRA-basis totals and scope sums

For each entry in the window (`src/models/summary-models/GetGHGDashboardData.ts:210`-`:271`):

- `val` = parsed emission (0 if not parsable).
- Q19 (renewable electricity generation) entries are excluded from every total (`:222`): `totalEmission` = sum of `val` over all other entries regardless of scope value (`:223`).
- Per scope value in a map: `questionTotalEmission` has one row per scope seen (`1`, `2`, `3`, …), skipping the scope value `3-ghg` (`:344`-`:351`), plus a synthetic row `"3 (GHG Protocol)"` carrying the GHG Protocol Scope 3 total (`:353`-`:356`), sorted numerically by scope then by text (`:358`-`:364`).
- Scope 1 + Scope 2 sum `s1_s2_total` (scope `"1"` or `"2"`) (`:226`-`:227`).
- Scope 3 DEFRA categories: per question name (English, normalized by `normalizeEmissionSourceName`: JSON text or object names take `en`, else `name`, else `title`, else first string value, else the question code) the sum of scope `"3"` values (`:235`-`:243`, `src/models/decarbonisation-models/dashboard-enrichment.ts:55`-`:77`). The same sums are kept per entry calendar year (`:244`-`:249`).

### C3 Scope 3 GHG Protocol category rule (minimum per site-month)

The alternative calculation methods of one category estimate the same emissions and are never added together (`src/utils/ghgProtocolServerCalculator.ts:1`-`:12`). Method name = `info.methodology`, default `"Default"` (`src/models/summary-models/GetGHGDashboardData.ts:288`-`:294`). For every category code:

1. Group protocol entries by site-month key `siteId:year-month` (`src/utils/ghgProtocolServerCalculator.ts:31`-`:33`).
2. Inside a group sum emissions per method name (`:35`-`:43`).
3. Pick the method with the smallest sum strictly above 0; a group where all methods are 0 or none contributes 0 (`:47`-`:52`).
4. Category total = sum of the picks over all site-months; the Scope 3 GHG Protocol total = sum of category totals (`:45`-`:56`, `:67`-`:96`).

The result also returns each category's methods summed over all months with a flag for methods picked at least once (`:78`-`:90`); the screen does not show it.

Worked example (made-up data, category C1, protocol entries):

| Site | Month | Method | Emission |
|---|---|---|---|
| 7 | 2025-3 | spend-based | 12.0 |
| 7 | 2025-3 | average-data | 8.0 |
| 7 | 2025-4 | spend-based | 3.0 |
| 8 | 2025-3 | average-data | 0 |
| 8 | 2025-3 | spend-based | 5.0 |

Picks: site 7 Mar → 8.0 (smaller); site 7 Apr → 3.0 (only method); site 8 Mar → 5.0 (0 is ignored). C1 total = 16.0. Comparing whole-period method totals instead (spend 20.0, average 8.0) would give 8.0 and lose April and site 8; that is why the rule works per site-month (`src/utils/ghgProtocolServerCalculator.ts:6`-`:9`).

### C4 GHG Protocol total

`totalGHGProtocolEmission = s1_s2_total + scope 3 GHG Protocol total` (`src/models/summary-models/GetGHGDashboardData.ts:342`). Example with C2 data below (Scope 1 10.5, Scope 2 4.5) and C3 total 16.0: `10.5 + 4.5 + 16.0 = 31.0`.

### C5 Monthly Scope 1/Scope 2 cells

Cells exist for question codes Q1, Q2, Q3 (Scope 1) and Q4, Q5, Q19 (Scope 2), 12 months each, initialized to 0 (`src/models/summary-models/GetGHGDashboardData.ts:149`-`:161`). An entry adds its value to the cell of its code and calendar month when scope is `"1"` and the code is a Scope 1 code, or scope is `"2"` and the code is a Scope 2 code, or the code is Q19 (`:253`-`:270`). Rows with other codes under these scopes are in totals (C2) but in no chart cell. The same cells are kept per calendar year (`:194`-`:208`).

Chart series on the client, per month (`src/app/(user)/dashboard/Dashboard.tsx:524`-`:572`): Scope 1 `total = Q1+Q2+Q3`; Scope 2 `total = Q4+Q5` (Q19 is shown only in the breakdown series and not in the Scope 2 total, `:566`). For FY the 12 slots are labelled April..March and read calendar indexes 3..11 then 0..2 (`:528`-`:534`).

### C6 Per-year chart selection

Each scope chart reads one calendar year's cells. The selected year defaults to the from-year and resets when from/to year change (`src/app/(user)/dashboard/Dashboard.tsx:154`-`:162`, `:464`-`:472`). The year picker is hidden in print mode or when the range covers one calendar year (`:481`). Baseline charts use the all-years cells (`:809`, `:817`).

### C7 Baseline window

Only when `baselineYear` is a year (not `none`) the same calculation runs again (`src/models/summary-models/GetGHGDashboardData.ts:451`-`:471`):

- main period April..March (`fromMonth = 4` and `toMonth = 3`): baseline April of the baseline year to March of the next year (`:458`-`:463`);
- any other main period: the whole calendar baseline year January..December (`:463`-`:468`).

Example: FY 2025-26 with baseline `2023` compares 2023-04 .. 2024-03. A CY 2025 view with baseline `2023` compares 2023-01 .. 2023-12. The user can choose a baseline equal to the current year or any of the last ten calendar years (`src/app/(user)/dashboard/Dashboard.tsx:437`); FY baselines display as `YYYY-YY` (`:439`-`:446`). The option is hidden for CUSTOM and cleared when switching to CUSTOM (`:342`, `:395`, `:990`).

### C8 KPI cards and display rounding

(`src/app/(user)/dashboard/Dashboard.tsx:699`-`:799`)

- Displayed total = `totalEmission` in DEFRA mode, `totalGHGProtocolEmission` in GHG Protocol mode (`:702`).
- Scope 1 and 2 cards take the `questionTotalEmission` rows for scopes `1` and `2`; the Scope 3 card takes row `3` (DEFRA) or `3 (GHG Protocol)`; a missing row shows 0 (`:704`-`:706`, `:784`-`:796`).
- Share of total = `value / displayedTotal * 100` with 2 decimals, `"0.00"` when the total is 0 or less (`:714`). The total card has no share line (`:760`).
- Number shown: `formatAmount(Number(value.toFixed(2)))`, 2 decimals, English locale formatting; a value of 0 or below shows `0` (`:739`, `src/utils/format-amount.tsx:1`-`:19`). Unit text: `TCO2Eq` (`src/messages/en/ghg.json:36`).
- The DEFRA/GHG Protocol switch is shown on the total card only when the organization setting is `both` and the card is not the baseline card; Scope 3 card title follows the choice for `both`, otherwise just "Scope 3" (`:744`-`:759`, `:786`-`:792`).
- Pie and tooltip numbers: thousands separator, at most 2 decimals, values under 0.01 show 4 decimals; shares 1 decimal, below 0.01 % show `<0.01%` (`src/components/PieChartWithLabels.tsx:35`-`:39`, `:112`-`:118`). Bar and area tooltips use the raw value.

Worked example (made-up, DEFRA mode, window Jan–Dec 2025): entries Q1 scope 1 Jan = 10.5; Q4 scope 2 Jan = 4.5; Q6 scope 3 Feb = 5.0; Q19 Jan = 2.0.

- `totalEmission = 10.5 + 4.5 + 5.0 = 20.0` (Q19 left out, `…GetGHGDashboardData.ts:222`).
- Cards: Scope 1 10.5 → `10.50 / 20.00 = 52.50%`; Scope 2 4.5 → `22.50%`; Scope 3 5.0 → `25.00%`.
- Scope 2 chart, January: `q4 = 4.5`, `q19 = 2.0`, `total = q4 + q5 = 4.5` (`Dashboard.tsx:566`).

### C9 Scope 3 chart data

Data = DEFRA category list or GHG Protocol category list for the chosen year; items with value 0 or below are dropped; 12 fixed colours cycle (baseline set at half opacity); names are localised through two fixed lookup tables (DEFRA display names to translation keys such as `scope3.categories.employeeCommute`; lower-cased GHG Protocol names to `questions.C1.name`..`C15`), otherwise the English name is shown as is (`src/app/(user)/dashboard/Dashboard.tsx:574`-`:686`). The lookups are case-sensitive for DEFRA: `Freighting Goods` and `Freighting Goods (WTT)` map to different keys than `Freighting goods` (`:589`-`:591`). The GHG Protocol list is keyed by category name, so two codes with identical names overwrite each other (`src/models/summary-models/GetGHGDashboardData.ts:338`-`:340`).

## Screens

### S1 GHG dashboard (`/ghg-emission/dashboard/{allsites|st-…}`)

Access: see Actors. Title "GHG Dashboard" (translated key `dashboard.title`) with SDG badges (`src/app/(user)/dashboard/Dashboard.tsx:828`-`:835`).

Filter row (hidden in print mode, `:842`):

| Filter | Options | Notes |
|---|---|---|
| Reporting Year | CY, FY, Timeframe | switch resets dates (O3) (`:845`-`:869`) |
| Year (CY, FY) | current year and nine before; FY shown as `2025-26` | sets from/to automatically (`:872`-`:904`) |
| From / To (Timeframe) | month-year pickers; no later than the current month; From no later than To; To no earlier than From | the From picker's upper bound is the smaller of the To date and the current month (`:905`-`:953`) |
| Locations | "All Site" plus the visible sites; restricted multi-site users have no "All Site" | single choice (`:956`-`:987`) |
| Baseline (CY, FY only) | "No Comparison" plus the last ten calendar years | (`:990`-`:1023`) |
| Export as PDF | see O5 | right-aligned (`:1025`-`:1042`) |

Content, top to bottom:

1. When a baseline is active the heading "Current Period" (`:1093`), then four KPI cards (Total GHG Emissions, Scope 1, Scope 2, Scope 3 with its DEFRA/GHG Protocol label) (`:1096`). With a baseline: heading "Baseline (YYYY)" and a second set of KPI cards for the baseline window, without the switch (`:1098`-`:1103`).
2. Card "Scope 1": bar chart per month; dropdown Total / Breakdown (All) / Stationary Combustion (Q1) / Mobile Combustion (Q2) / Fugitive Emissions (Q3); year picker when the range spans several calendar years; a second chart for the baseline beside it (`:1107`-`:1235`).
3. Card "Scope 2": area chart per month; dropdown Total / Breakdown (All) / Imported Electricity (Q4) / Imported Energy (Q5) / Renewable Electricity Generation (Q19); year picker; baseline chart (`:1238`-`:1366`).
4. Card "Scope 3 (DEFRA)" or "Scope 3 (GHG Protocol)" or "Scope 3": donut chart with centre total, hover tooltip (name, value, share), a legend below when no baseline is active; year picker; baseline donut beside it (`:1369`-`:1491`).

All UI copy comes from the `ghg` translation namespace (`src/messages/en/ghg.json:2`-`:72`).

States:

| State | Behaviour | Evidence |
|---|---|---|
| Loading | Route-level loading shows a spinner with "Loading dashboard..." (English only) while the server renders; inside the client a spinner shows whenever the data object is missing | `src/app/(user)/dashboard/loading.tsx:1`-`:17`, `src/app/(user)/dashboard/Dashboard.tsx:1086`-`:1089` |
| No sites in the organization | Empty-dashboard screen: "Welcome to Your ESG Dashboard", "To start tracking your ESG metrics, you need to first create a site. Sites represent your physical locations or facilities that you want to monitor.", Step 1 "Go to Account Settings", Step 2 "Create Your First Site", button "Create Your First Site" linking to `/setting/sites-users` | `src/app/(user)/dashboard/EmptyDashboard.tsx:8`-`:49`, `src/messages/en/esg.json:8912`-`:8919` |
| No data in the window | KPI cards show `0` and `0.00%`; Scope 1/2 charts draw flat zero; Scope 3 donut shows a grey placeholder ring labelled "No Data" with no tooltip | `src/app/(user)/dashboard/Dashboard.tsx:739`, `src/components/PieChartWithLabels.tsx:99`-`:106` |
| Server data error | Spinner forever; export button disabled | `src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:159`-`:168`, `src/components/ExportPDFButton.tsx:316` |
| Forbidden site | Red 403 box (Actors) | `…/page.tsx:55`-`:65` |

### S2 Print mode (`print_mode=true`)

Used only by the PDF renderer. Differences from S1 (`src/app/(user)/dashboard/Dashboard.tsx:1046`-`:1084`, `:1134`-`:1183`, `:1265`-`:1314`, `:1393`-`:1449`):

- Filters and export button are replaced by one summary line: "Reporting Period: …" (`CY 2025`, `FY 2025-26`, or `Mmm YYYY → Mmm YYYY`), "Type: Calendar Year/Financial Year/Timeframe", "Site: {name or All Sites}", and "Baseline: …" when active.
- Charts are fixed size (900 wide, 630 beside a baseline chart, 280 high), without tooltips or hover, and there is one chart per calendar year in the range that has any non-zero value, each headed "Scope n - YYYY" when the range spans more than one year. When no year has data the text "No Scope 1 emissions data available" (or Scope 2/3) is shown (`:1147`, `:1278`, `:1404`).
- The scope view modes and emission type come from the URL as copied by the export button.
- Scope 3 shows one donut per year with its own legend; the baseline donut is the all-years one.

## Reports and exports

### PDF of the dashboard

Format: one PDF page (no pagination) rendered from the live screen in print mode by a headless browser (`src/app/api/export-dashboard-pdf/route.ts:15`-`:131`). Contents and numbers: exactly the S2 screen, i.e. the same model output as S1 for the URL given.

Rendering rules:

1. Viewport 1400×1080; the caller's session cookies are copied so the page authenticates as the user (`:21`-`:34`).
2. Load the URL, wait until the network is idle, 30 s limit (`:41`). (KPI monitoring pages are loaded differently: reduced motion, then a wait of up to 15 s for a ready marker and a failed job when the page flags a dashboard error, `:36`-`:42`, `src/server/pdf/kpi-dashboard-readiness.ts:7`-`:16`.)
3. Screen media; injected styles switch off animations and transitions, avoid breaks inside cards/tables, force a 1400 px page, background `#f7f8fa`, container 1340 px (`:44`-`:77`).
4. Wait for fonts and an extra 1.2 s (`:79`-`:85`).
5. Height = tallest of body/html scroll/offset/client heights + 80 px; page width 1440 px; margins top 20, bottom 30, left 20, right 20 px; backgrounds printed (`:87`-`:109`).
6. Upload to object storage under `reports/jobs/{jobId}/{filename}` and create a signed link valid 3600 seconds that downloads as an attachment with that name (`:112`-`:116`). Status file `reports/jobs/{jobId}.json` is set to `completed` with the url (`:119`), or to `error` with the thrown message ("Unknown error" if empty) (`:123`, `src/utils/r2-storage.ts:268`-`:277`). The browser is closed in a `finally` block, also after a failure (`:124`-`:130`).
7. The route allows up to 300 seconds (`:13`).

Example target for CY 2025, all sites, DEFRA view: `/ghg-emission/dashboard/allsites?year=2025&yearType=CY&scope1ViewMode=Total&scope2ViewMode=Total&emissionType=defra&print_mode=true`; downloaded as `dashboard-report.pdf` (`src/components/ExportPDFButton.tsx:81`-`:117`, `src/app/api/export-dashboard-pdf/route.ts:147`-`:158`). Selected per-chart year pickers are not part of the export; print mode renders every year.

No spreadsheet or CSV export exists for this module. Retention: report prefixes older than 24 hours are removed by the cleanup routine when it runs (`src/utils/r2-storage.ts:559`-`:564`). `reports/jobs/` is covered: the daily `/api/cleanup-pdfs` job lists `reports/temp/` and `reports/jobs/` and removes objects older than 24 hours (`src/app/api/cleanup-pdfs/route.ts:21`, `src/app/api/cleanup-pdfs/route.ts:41`, `vercel.json:16`), and the default prefix list of the manual cleanup contains `reports/` (`src/utils/r2-storage.ts:67`, `src/utils/r2-storage.ts:68`); see [reports](reports.md).

## Edge cases and quirks

Two implementations (source mismatch)

- DECIDE/FIX: `GET /api/ghg-dashboard` is a second, older implementation that differs from the model the screen uses: it returns every site of the organization and checks `site_id` only against the organization, not the user's assigned sites (`src/app/api/ghg-dashboard/route.ts:33`-`:42` versus `src/models/summary-models/GetGHGDashboardData.ts:57`-`:65`); it sums protocol entries with a plain total, without the minimum-per-site-month rule (`route.ts:193`-`:197`, `route.ts:199`, versus model `:327`-`:342`); it returns no GHG Protocol category lists, source breakdowns or monthly breakdown; the baseline window for non-FY periods keeps the main period's months and shifts years (`route.ts:261`-`:273`) while the model uses the full baseline calendar year (`model:463`-`:468`); it does not use the shared site filter. No screen calls it, so for a rebuild keep only the model's behaviour and drop the route or make it a thin wrapper.
- DECIDE: Two entry parameter vocabularies. Legacy `/dashboard` reads `fromYear`, `toYear`, month names only and default `CY` (`src/app/(user)/dashboard/page.tsx:147`-`:168`); the clean route reads both snake and camel names, month numbers or names, and the `year=2025-26` form (`src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:88`-`:147`). The legacy page's inline GHG branch is reached only with `isCleanRoute` or `user.access === "ghg_emission"` (O2). Keep one.

Totals

- KEEP: for organizations with maker-checker on, only approved rows count; with it off, every live row counts. The dashboard query applies this through the default connection's maker-checker filter (`src/models/summary-models/GetGHGDashboardData.ts:1`, `src/db/database.tsx:42`, `src/lib/maker-checker/predicate.ts:11`-`:17`), and the platform admin totals apply the same predicate (`src/models/admin-models/GetTotalDetail.tsx:93`), so the two agree on approval status. The raw site-month summaries do not apply it (see `calculation.md`).
- KEEP: Q19 (renewable generation) is excluded from totals and from the Scope 2 chart total, but is visible in the breakdown series (`…GetGHGDashboardData.ts:222`, `Dashboard.tsx:566`).
- DECIDE: `totalEmission` adds every scope value except Q19, while the scope cards show only scope rows `1`, `2`, `3` (and the synthetic GHG Protocol row); a row whose scope is something else (the value `3-ghg` is used by the GHG Protocol assessment pages, e.g. `src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/layout.tsx:39`) would be in the total but in no card (`…GetGHGDashboardData.ts:223`-`:224`, `:345`-`:351`). Whether such rows exist in `entries` is unconfirmed.
- FIX: Chart cells exist only for fixed codes (Q1–Q3, Q4/Q5/Q19). Entries under scope 1/2 with another code count in cards but not in the monthly chart (`…GetGHGDashboardData.ts:161`-`:162`, `:255`-`:270`).
- KEEP: Skipped/placeholder protocol entries (null emission with a `skipped` status or only emission-source info) do not mark Scope 3 GHG Protocol data invalid (`…GetGHGDashboardData.ts:281`, `src/models/decarbonisation-models/target-baseline.ts:18`-`:38`). Other consumers (not the screen) rely on the validity flags.

FY / multi-year views

- FIX: In FY view (two calendar years) each chart shows only the selected calendar year, defaulting to the from-year, so January–March of the next calendar year appear only after switching the year picker; the KPI cards still count the whole FY, so the default charts and the cards disagree (`src/app/(user)/dashboard/Dashboard.tsx:154`-`:162`, `:464`-`:472`, `:502`-`:511`; cells per year `…GetGHGDashboardData.ts:194`-`:208`). Same for the Scope 3 donut. A selected year also labels all 12 months with that year, including slots that hold no data for it (`Dashboard.tsx:537`-`:549`). The PDF is not affected (print mode shows each year).
- KEEP: FY is always April–March, labelled by start year (`src/models/decarbonisation-models/reporting-periods.ts:22`-`:27`).
- FIX: Year boundaries use different clocks: page validation uses Asia/Kolkata (`src/utils/date-boundary-validator.ts:22`) while the browser year list and date-picker limits use the visitor's clock (`Dashboard.tsx:84`, `:437`, `:896`, `:916`-`:918`); the legacy page uses the server clock (`src/app/(user)/dashboard/page.tsx:52`).
- DECIDE: A baseline in the URL is honoured on a CUSTOM period (the picker is hidden but the state reads the URL), computed as the full calendar baseline year (`Dashboard.tsx:133`, `:990`, `…GetGHGDashboardData.ts:463`-`:468`). No future-month check exists for CUSTOM through the URL (`…/page.tsx:101`).
- FIX: CUSTOM from-after-to silently collapses to one month instead of showing an error (`…/page.tsx:149`-`:155`).

Scope 3 view choice

- FIX: A URL `emissionType=ghg_protocol` is honoured even when the organization setting is `defra`, and then no switch and no method label are shown (`Dashboard.tsx:165`-`:171`, `:744`, `:786`-`:792`). The inverse holds for `defra` against a `ghg_protocol` setting.
- KEEP: With setting `both` the switch changes only Scope 3, the total and the shares; Scope 1/2 are unaffected (`Dashboard.tsx:702`-`:706`).

Access and states

- FIX: Server error → endless spinner with no message (O1, S1).
- FIX: The "no sites" check counts all organization sites, so a restricted user with no assigned site sees a dashboard of zeros instead of the empty screen (`…/page.tsx:72`-`:82`, `src/utils/site-filter.ts:8`-`:10`, `:54`-`:57`).
- KEEP: A stale or malformed site token falls back to all sites; a token for a site outside the user's assignment is a visible 403 (`…/page.tsx:47`-`:65`).
- FIX: Hard-coded English in several places: "Filtered Site", "All Site" fallback (`Dashboard.tsx:115`-`:118`), alerts in the export button (`ExportPDFButton.tsx:231`, `:262`, `:291`, `:301`), "Loading dashboard..." (`loading.tsx:11`), API messages.
- FIX: The filter row hides on any `print_mode` value but print layout needs exactly `true` (`Dashboard.tsx:35`, `:842`).
- FIX: View modes are not saved in the URL, so a shared link loses them; they travel only inside the export request (`Dashboard.tsx:286`-`:347` writes none; `ExportPDFButton.tsx:108`-`:113`).

Export

- FIX: Export status files are readable by any member of the organization who knows the job id; the signed link lasts one hour (`export-dashboard-pdf/route.ts:114`, `:244`).
- DECIDE: The export target is any path beginning `/` whose feature key is a dashboard, so the renderer can be pointed at any dashboard page the caller can view; the feature gate is the only check (`export-dashboard-pdf/route.ts:170`-`:208`).
- KEEP: The client gives up after 120 s, but the server allows 300 s, so a slow job can finish after the client alert (`ExportPDFButton.tsx:254`, `export-dashboard-pdf/route.ts:13`).
- FIX: The browser file name is built from the page's current `category`/`type`; the stored name from the target. Both end as `dashboard-report.pdf` for this module; the optional `downloadName` override is used only by the KPI dashboard (`ExportPDFButton.tsx:277`-`:279`, `route.ts:153`-`:158`).

## Open questions

1. Do `entries` rows with scope `3-ghg` exist, and should they count in `totalEmission` (`…GetGHGDashboardData.ts:223`)?
2. Closed: review and rejected entries are already excluded for maker-checker organizations (`src/lib/maker-checker/predicate.ts:11`-`:17`).
3. Closed: `reports/jobs/` is removed after 24 hours by the daily `/api/cleanup-pdfs` job (`src/app/api/cleanup-pdfs/route.ts:21`, `vercel.json:16`); `_platform/jobs-and-schedules.md` has the schedule.
4. Is `/api/ghg-dashboard` used by any external client or dashboard embed outside this repository (only tests and the feature gate reference it)?
5. Why do two Scope 3 category names that normalize equal overwrite each other (`…GetGHGDashboardData.ts:338`-`:340`)? Unknown whether duplicates occur in real data. For the DEFRA and Scope 1/2 source lists the model now raises `nameClash` (`…GetGHGDashboardData.ts:440`-`:443`); the GHG Protocol category list has no such flag.
6. Should the FY charts span all 12 FY months by default (see FIX above)? Needs a product decision.
7. The organization setting `measurement_year` is read on `/dashboard` (`src/app/(user)/dashboard/page.tsx:112`) but not used to choose the default period of the clean route; whether it should be is not established.
8. Two copies of the Scope 3 GHG Protocol minimum rule exist (`src/utils/ghgProtocolServerCalculator.ts:1`, `src/models/decarbonisation-models/ghg-protocol-calculator.ts:1`), one used by this dashboard and one by the decarbonisation inventory. Are they meant to stay identical, so that both modules show the same Scope 3 total for one period?

## Sources

- `src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx`
- `src/app/(user)/dashboard/page.tsx`, `Dashboard.tsx`, `EmptyDashboard.tsx`, `loading.tsx`
- `src/app/api/ghg-dashboard/route.ts`, `route.test.ts`
- `src/models/summary-models/GetGHGDashboardData.ts`, `monthly-ghg-source.ts`
- `src/utils/ghgProtocolServerCalculator.ts`, `site-filter.ts`, `site-token-resolver.ts`, `date-boundary-validator.ts`, `ghg-slug-resolver.ts`, `format-amount.tsx`, `cache.ts`, `r2-storage.ts`
- `src/models/decarbonisation-models/reporting-periods.ts`, `dashboard-enrichment.ts`, `target-baseline.ts`, `monthly-inventory.server.ts`, `ghg-protocol-calculator.ts`
- `src/components/ExportPDFButton.tsx`, `PieChartWithLabels.tsx`
- `src/app/api/export-dashboard-pdf/route.ts`, `src/server/pdf/kpi-dashboard-readiness.ts`, `src/app/api/cleanup-pdfs/route.ts`
- `src/lib/feature-access/routes.ts`, `src/lib/cache/excel-template-cache.ts`
- `src/messages/en/ghg.json`, `src/messages/en/esg.json`
- Platform docs: `_platform/auth-and-permissions.md`, `_platform/data-model.md`, `_platform/files-and-storage.md`, `_platform/jobs-and-schedules.md`
