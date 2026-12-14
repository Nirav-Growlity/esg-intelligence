# Intensity

Citations are `path:line` relative to the read-only source tree `D:/esgtech-maindev` (origin/main-dev d4a35ffd2). Platform docs are cited as `_platform/…`. All numbers in examples are made up.

## Purpose

Intensity metrics divide an environmental total (GHG, energy, water, waste) by a business denominator (revenue, turnover, PPP-adjusted revenue, production volume, floor area, employees). Three surfaces exist today:

1. **Organization dashboard** `/intensity-metrics`, one fixed set of 26 metrics for one measurement year, all sites together (`src/app/(user)/intensity-metrics/page.tsx:43`, `src/services/intensity-calculator/index.ts:503`).
2. **Site dashboard**, the same calculator for a single site inside the ESG data-management form, question code `intensity-metrics-dashboard` (`src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:406`, `:422`).
3. **Corporate `esg_intensity` disclosure section**, a separate set of stored intensity fields that are pre-filled and recomputed from org operational data (`src/models/ESG_Data_Management-models/GetESG_Data_ManagementDefaultValues.ts:222`, `src/services/snapshot-service.ts:483`). Documented under Calculations C9.

The organization's denominators are entered on Settings > Operational Data and stored in `org_intensity_metrics` (`src/app/(user)/setting/OrgIntensityMetricsDashboard.tsx:219`). Site denominators come from `site_operational_metrics`, owned by the operations module.

Not documented: `src/utils/intensity-calculations.ts` and `src/models/intensity-models/GetIntensityData.tsx` have no importers outside tests that list file names (`src/lib/site-lock/__tests__/guard.test.ts:37`), so they are treated as dead code.

## Actors and permissions

Role codes as in `_platform/auth-and-permissions.md`: OA = org_admin, OW = owner, MG = manager.

| Action | Who | Source |
|---|---|---|
| View `/intensity-metrics` page | OA only; every other signed-in role is redirected to `/ghg-emission/dashboard/allsites`; no user goes to `/login` | `src/app/(user)/intensity-metrics/page.tsx:12`, `:14` |
| Call `GET /api/intensity-metrics/calculate` | OA only | `src/app/api/intensity-metrics/calculate/route.ts:28` |
| Operational Data tab on Settings | Button and panel shown to OA only | `src/app/(user)/setting/UpdateOrganization.tsx:76`, `:187`, `:725` |
| Server pre-computation on Settings page | Runs for OA, OW, MG (results are not rendered by the tab) | `src/app/(user)/setting/[tab]/page.tsx:61` |
| Create/update org operational row | Any signed-in user of that org. There is no role check, only the org match | `src/app/api/org-intensity-metrics/create/route.ts:39`, `src/app/api/org-intensity-metrics/update/route.ts:31` |
| View site intensity dashboard | Whoever may open the ESG data-management site form; the calculator itself performs no role check | `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:406` |
| Feature gate | Routes `/intensity-metrics`, `/api/intensity-metrics*`, `/api/org-intensity-metrics*` map to feature key `ghg.intensity`, label "Intensity Matrix" | `src/lib/feature-access/routes.ts:153`, `:203`, `src/lib/feature-access/catalog.ts:75` |

There is no delete, approve or maker-checker step for intensity data. Site lock and maker-checker are not applied to `org_intensity_metrics` writes (no reference in `src/app/api/org-intensity-metrics/**`).

## Data

Platform schema: `_platform/data-model.md` (`org_intensity_metrics` at line 1226, `site_operational_metrics` at line 928).

### `org_intensity_metrics` (one row per organization and period start)

| Field | Type | Required | Default | Rule | Source |
|---|---|---|---|---|---|
| `id` | int auto | system | | | `migrations/2026_06_create_org_intensity_metrics.sql:2` |
| `org_id` | int | yes | | FK organizations, cascade delete | `migrations/2026_06_create_org_intensity_metrics.sql:3`, `:22` |
| `reporting_year` | int | yes | | create: integer 2000 to 2100 | `src/app/api/org-intensity-metrics/create/route.ts:9` |
| `reporting_month` | int | yes | | create: only 1 (calendar year) or 4 (financial year) | `src/app/api/org-intensity-metrics/create/route.ts:7`, `:10` |
| `revenue` | decimal(20,4) | no | null | create: number ≥ 0 | `src/app/api/org-intensity-metrics/create/route.ts:11` |
| `revenue_currency` | varchar(10) | no | null | create: string up to 10; UI default "USD" | `src/app/api/org-intensity-metrics/create/route.ts:12`, `src/app/(user)/setting/[tab]/page.tsx:54` |
| `turnover` | decimal(20,4) | no | null | number ≥ 0 | `src/app/api/org-intensity-metrics/create/route.ts:13` |
| `ppp_adjusted_revenue` | decimal(20,4) | no | null | number ≥ 0 | `src/app/api/org-intensity-metrics/create/route.ts:14` |
| `facility_area_sqm` | decimal(20,4) | no | null | number ≥ 0 | `src/app/api/org-intensity-metrics/create/route.ts:15` |
| `employee_count` | int | no | null | integer ≥ 0 | `src/app/api/org-intensity-metrics/create/route.ts:16` |
| `production_output` | decimal(20,4) | no | null | number ≥ 0 | `src/app/api/org-intensity-metrics/create/route.ts:17` |
| `production_unit` | varchar(50) | no | null | string up to 50; UI default "Unit" | `src/app/api/org-intensity-metrics/create/route.ts:18`, `src/app/(user)/setting/[tab]/page.tsx:57` |
| `created_at`, `updated_at` | timestamp | system | now / now on update | | `migrations/2026_06_create_org_intensity_metrics.sql:17` |

There is no unique key on (`org_id`, `reporting_year`, `reporting_month`); uniqueness is enforced only by a select-then-write in the create model (`src/models/org-intensity-metrics-models/create.ts:33`). Values are stored as strings from `number.toString()` (`:24`).

UI option lists:
- Currency: USD, EUR, GBP, INR, JPY, CNY, AUD, CAD, CHF, SGD, HKD, AED, SAR, ZAR, NZD (`src/app/(user)/setting/OrgIntensityMetricsDashboard.tsx:65`).
- Production unit: Unit, Nos, Piece, Dozen, Batch, kg, MT, L, cu m, sq m, m, Pack, Box, Carton, Bag, Bottle, Drum (`:83`).

### Site denominators (read-only here)

`site_operational_metrics` per (`site_id`, `reporting_year`, `reporting_month`, `is_deleted`) unique (`_platform/data-model.md:945`). Fields read by this module: `revenue`, `turnover`, `ppp_adjusted_revenue`, `revenue_currency`, `employee_count`, `production_output`, `production_unit`, `facility_area_sqm` (`src/services/intensity-calculator/index.ts:383`-`:405`). The last one is never present on a site row: the current table type has no such column (`src/db/db-types.ts:2113`-`:2234`) and a migration dropped it (`migrations/2025_03_refine_operational_metrics_simple.sql:41`). Site area lives on `sites.facility_area_sqm` (`src/db/db-types.ts:2251`), edited through `POST /api/site/update-facility-area` (`src/app/api/site/update-facility-area/route.ts:52`) and the site update route (`src/app/api/(admin)/site/update/route.tsx:50`). The calculator never reads it, so every site-level floor-area metric (Energy, Water, Waste per Floor Area) has no value (E20).

### Calculator output

`IntensityMetricResult`: `category` (GHG, Energy, Water, Waste), `metricName`, `calculation` (formula text), `value`, `unit`, `numerator`, `denominator`, `hasData`. Response adds `org_id`, ISO `startDate`/`endDate`, `metrics`, `groupedMetrics` (only metrics with data) and `summary` {`total_metrics`, `metrics_with_data`, `coverage_percentage`} (`src/services/intensity-calculator/index.ts:12`-`:47`, `:879`-`:893`).

## Operations

### O1. Calculate organization intensity (API)

- **Trigger**: `GET /api/intensity-metrics/calculate?start=YYYY-MM-DD&end=YYYY-MM-DD[&wasteMethodology=…]` (`src/app/api/intensity-metrics/calculate/route.ts:16`). No UI calls it today; the page calls the calculator directly.
- **Inputs**: `start`, `end` required; `wasteMethodology` optional free text.
- **Ordered rules and messages** (all returned as `commonResponse` with status "error", data `{}`):
  1. No user: "Unauthorized" (`:20`).
  2. Role not org_admin: "Forbidden: Only org_admin can view intensity metrics" (`:28`).
  3. `start` or `end` missing: "Missing required parameters: start, end" (`:40`).
  4. Either date unparsable: "Invalid date format. Use YYYY-MM-DD for start and end" (`:51`).
  5. start after end: "Start date must be before end date" (`:59`). Equal dates pass.
  6. Run the calculator with the user's `org_id`, no `site_id`, no scope 3 choice (so "GHG Protocol") (`:67`).
  7. Any thrown error returns its message or "Failed to calculate intensity metrics" (`:79`).
- **Result**: success message "Intensity metrics calculated successfully" with the response of Calculations C1 (`:74`).
- **HTTP status**: `commonResponse` defaults an error to HTTP 500 when no code is given (`src/utils/response-format.tsx:26`, `:30`), so every error above, including "Unauthorized" and "Forbidden", returns 500. The route never passes a status code.
- **Quirks**: `start` and `end` are parsed with `new Date(string)` (`route.ts:48`-`:49`). A date-only string such as `2025-04-01` is read as UTC midnight, but the calculator takes month and year with local-time getters (`index.ts:93`-`:96`, `:348`-`:349`), so on a server west of UTC the start month shifts to the previous month (March, which finds no org row). DECIDE whether to keep server-local behaviour; the page avoids it by building local dates (C2). `wasteMethodology` is not validated; an unknown value gives a null waste total, so all five waste metrics are empty (`src/services/intensity-calculator/index.ts:582`). The route cannot select DEFRA scope 3 or a single site.

### O2. View organization dashboard (page)

- **Trigger**: open `/intensity-metrics?year=&myear=&wasteMethodology=&scope3Methodology=`.
- **Rules**:
  1. Not signed in: redirect `/login`. Not OA: redirect `/ghg-emission/dashboard/allsites` (`src/app/(user)/intensity-metrics/page.tsx:12`-`:16`).
  2. Year = `year` param or the current calendar year (`:24`).
  3. Period type: `myear=cy` gives Calendar Year, `myear=fy` Financial Year, otherwise the organization's measurement-year setting, default Calendar Year (`:26`). The page UI offers no `myear` control.
  4. Range from `getMeasurementPeriodRange` (C2).
  5. Waste method = param or `waste_type_specific_method` (`:30`).
  6. Scope 3 method: organization `scope_3_selection` "defra" forces "DEFRA", "ghg_protocol" forces "GHG Protocol", otherwise (default "both") the param or "GHG Protocol" (`:32`-`:38`).
  7. Calculate with no `site_id` (`:43`) and render (S1).
- **Change handlers**: year change sets `year`, deletes `start` and `end` (`src/app/(user)/intensity-metrics/IntensityMetricsClient.tsx:118`); waste and scope 3 changes set their params and navigate (`:127`, `:133`).

### O3. Save organization operational data (create)

- **Trigger**: "Save operational data" when the screen has no existing row id (`src/app/(user)/setting/OrgIntensityMetricsDashboard.tsx:232`-`:243`).
- **Payload**: `org_id`, `reporting_year` = start date year, `reporting_month` = start date month + 1, plus the eight data fields. For a calendar-year period that is (year, 1); for a financial year it is (start year, 4).
- **Rules and messages** (`src/app/api/org-intensity-metrics/create/route.ts:22`-`:53`):
  1. No user: "Unauthorized".
  2. Schema failure (type, range, month not 1 or 4, null instead of omitted): "Invalid operational data".
  3. `org_id` differs from the user's org: "Unauthorized".
  4. Model upsert: find a row with the same org, year, month; if found, update it with only the provided fields and return "Metrics updated successfully" with that id; else insert and return "Metrics saved successfully" with the new id; if no insert id, "Failed to insert metric record" (`src/models/org-intensity-metrics-models/create.ts:33`-`:73`).
  5. Model errors return the raw error message, otherwise "Failed to save metrics" (`:74`). Route-level failure returns "Something went wrong" (`:50`).
- **Response shape quirk**: the route-level rejections in rules 1 to 3 are returned as `Response.json(commonResponse(...))` (`create/route.ts:26`, `:33`, `:40`, `:50`), which serializes a response object, not its body. A plain `Response` serializes to `{}` (checked with a one-line runtime test; the route's `NextResponse` subclass was not run), so the client most likely receives HTTP 200 with an empty body and shows its fallback "Failed to save operational metrics" (`OrgIntensityMetricsDashboard.tsx:261`). Only results from the model (rule 4 and 5) reach the client with their own message. The same applies to the update route (`update/route.ts:11`, `:19`, `:32`, `:52`). See E21.
- **Side effects**: none beyond the row; the UI shows "Operational metrics saved successfully!" and refreshes server data (`OrgIntensityMetricsDashboard.tsx:253`-`:259`, `:602`).
- The default currency "USD" and unit "Unit" are always part of the payload because the form state is pre-filled (`src/app/(user)/setting/[tab]/page.tsx:54`, `:57`).

### O4. Update organization operational data

- **Trigger**: save when a row exists for the selected period (`PUT /api/org-intensity-metrics/update`).
- **Rules** (`src/app/api/org-intensity-metrics/update/route.ts:7`-`:55`):
  1. No user: "Unauthorized".
  2. Body without `id` (also `0`): "ID is required".
  3. Row not found or its `org_id` differs: "Unauthorized".
  4. Update only the fields whose value is not `undefined`; no type or range validation here (the create schema is not reused), so negative or non-numeric values pass to the database (`src/models/org-intensity-metrics-models/update.ts:19`-`:26`).
  5. Zero rows changed: "No record found to update"; success: "Metrics updated successfully" (`:34`-`:45`).
- **Quirk**: the UI sends `undefined` for a cleared input, which drops the key from JSON, so clearing a number and saving keeps the old stored value (`OrgIntensityMetricsDashboard.tsx:443`-`:451`, `update.ts:19`).

### O5. Load organization operational data for the screen

Settings page for OA, OW, MG: look up the row with `getOrgIntensityMetric(org, start year, start month)`, newest `updated_at` first, and map empty fields to `undefined` (with defaults "USD" and "Unit") (`src/app/(user)/setting/[tab]/page.tsx:61`-`:85`, `src/models/org-intensity-metrics-models/get.ts:9`-`:40`). A missing row returns success with null data, message "Metrics not found for the specified period" (`get.ts:20`). A stored `0` is shown as empty because of truthiness checks (`page.tsx:76`-`:83`).

### O6. View site intensity dashboard

- **Trigger**: the data-management site form with question code `intensity-metrics-dashboard`; not a corporate form (`EsgFormEngine.tsx:406`).
- **Rules**:
  1. Year type: BRSR-only organizations are forced to FY; a `year` containing "-" is FY; otherwise the passed reporting year type, default FY (`:78`-`:82`).
  2. Target year = text before "-" in `year` (`:66`). FY period = 1 April of target year to 31 March of the next year; CY = 1 January to 31 December (`:410`-`:416`).
  3. If a site id is present, call the calculator with `org_id`, `site_id`, the range and the waste method (`:421`-`:428`). Without a site id, nothing is calculated.
  4. Also loads the site's metric for the target month (current month if none) and `sites.facility_area_sqm`; neither is used by the displayed result (`:430`-`:446`, `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/components/AssessmentFormWrapper.tsx:174`-`:183`, component ignores them).
  5. Saving this "question" never stores a month: month and quarter are null (`src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/hooks/useAssessmentFormLogic.ts:1089`-`:1090`).
- **Waste method**: query param `wasteMethodology`, default `waste_type_specific_method` (`EsgFormEngine.tsx:53`, `:596`). Scope 3 is always "GHG Protocol" here (calculator default).

## Calculations

All sums run through `calculateIntensityMetrics` (`src/services/intensity-calculator/index.ts:503`). Rounding: none in the calculator; screens show 2 decimals.

### C1. Metric row and coverage

`value = numerator ÷ denominator`; `null` if denominator is null or 0, or numerator is null (`index.ts:55`-`:62`). `hasData = value !== null` (`:82`). A numerator of 0 with a positive denominator gives `value = 0` and `hasData = true`. `coverage_percentage = metrics_with_data / total_metrics × 100`, and 0 if there are no metrics (`:888`-`:891`). `total_metrics` is 26: GHG 9, Energy 6, Water 6, Waste 5 (`:593`-`:863`). `groupedMetrics` drops metrics without data (`:867`-`:877`).

Metric table (denominator source in C4). Unit text uses the saved currency (default text "Currency") and production unit (default "unit") (`:587`-`:591`).

| Category | Metric | Numerator | Denominator | Unit | Line |
|---|---|---|---|---|---|
| GHG | per Revenue (Scope 1 + Scope 2) | S12 | revenue | tCO₂e/currency | `:594` |
| GHG | per Turnover (S1+S2) | S12 | turnover | tCO₂e/currency | `:604` |
| GHG | per PPP-adjusted Revenue (S1+S2) | S12 | ppp | tCO₂e/currency | `:614` |
| GHG | per Unit of Product (S1+S2) | S12 | production | tCO₂e/production unit | `:624` |
| GHG | per Employee (S1+S2) | S12 | employees | tCO₂e/employee | `:635` |
| GHG | per Revenue (Scope 3 - method) | S3 | revenue | tCO₂e/currency | `:647` |
| GHG | per PPP-adjusted Revenue (Scope 3 - method) | S3 | ppp | tCO₂e/currency | `:657` |
| GHG | per Unit of Product (Scope 3 - method) | S3 | production | tCO₂e/production unit | `:667` |
| GHG | per Employee (Scope 3 - method) | S3 | employees | tCO₂e/employee | `:678` |
| Energy | per Revenue / Turnover / PPP revenue | E | revenue / turnover / ppp | GJ/currency | `:690`-`:719` |
| Energy | per Unit of Product | E | production | GJ/production unit | `:720` |
| Energy | per Floor Area | E | area | GJ/m² | `:730` |
| Energy | per Employee | E | employees | GJ/employee | `:740` |
| Water | per Revenue / Turnover / PPP revenue | W | revenue / turnover / ppp | m³/currency | `:752`-`:781` |
| Water | per Unit of Product | W | production | m³/production unit | `:782` |
| Water | per Floor Area | W | area | m³/m² | `:792` |
| Water | per Employee | W | employees | m³/employee | `:802` |
| Waste | per Revenue / PPP revenue | T | revenue / ppp | MT/currency | `:814`-`:833` |
| Waste | per Unit of Product | T | production | MT/production unit | `:834` |
| Waste | per Floor Area | T | area | MT/m² | `:844` |
| Waste | per Employee | T | employees | MT/employee | `:854` |

There is no scope 3 per-turnover metric, no waste per-turnover metric and no GHG per floor area. `{method}` in scope 3 names is the active scope 3 method text (`:650`). Unused: the separate scope 1 and scope 2 totals are fetched but no metric uses them (`:534`-`:549`).

### C2. Measurement period

Calendar Year: 1 Jan to 31 Dec of `year`. Financial Year: 1 Apr of `year − 1` to 31 Mar of `year` (`src/utils/measurement-year.ts:15`-`:36`). The FY option labelled "2025-26" has value 2026 (`src/utils/get-year-options.tsx:8`). Year options run from 2015 to `max(current year, 2026)`, plus one more year for FY (`:3`-`:4`). Only the start and end month and year are used for entries: a row is in range if (year, month) ≥ (start year, start month) and ≤ (end year, end month); the day is ignored (`index.ts:86`-`:111`).

Worked example: financial year option "2025-26" (value 2026) gives 2025-04-01 to 2026-03-31; an entry for March 2026 is in range, March 2025 is not.

### C3. Numerators

**S12 (Scope 1 + 2 tCO₂e)**: `SUM(entries.emission)` for the organization (or one site), not deleted, on non-deleted sites and organization, `emission` not null, `scope` in ("1","2"), `ques_code` not Q19 (`index.ts:189`-`:232`, `:526`-`:533`). Q19 (renewable generation, avoided emission) is excluded (`_platform` catalog `catalog/Q19-2026.md:1`, `:5`). The sum is null when no rows match.

**S3, GHG Protocol**: all `ghg_protocol_entries` rows with the same filters except scope, `ques_code` defaults to "C1" if empty, `info.methodology` names the method ("Default" if absent or unparsable). Per category, per site-month, add emissions by method, keep the lowest method total above zero, then sum the picks over all site-months and categories (`index.ts:133`-`:187`, `src/utils/ghgProtocolServerCalculator.ts:1`-`:12`, `:35`-`:57`, `:67`-`:96`). This returns 0, not null, when there are no rows, so GHG Protocol scope 3 metrics show 0 whenever the denominator exists.

**S3, DEFRA**: `SUM(entries.emission)` with `scope` = "3", excluding Q19 (`:557`-`:565`). The calculator computes both and picks by `scope3Methodology` (`:578`-`:580`).

**E (energy, GJ net)**: entries with `ques_code` in Q1, Q2, Q4, Q19 within the period (`:263`); for each distinct site, load fuel calorific-value overrides and merge them into one list (`:295`-`:302`); then the batch calculator runs. It only counts Q1, Q4, Q5 and Q19, so Q2 rows are skipped (`src/models/energy-models/calculateEntriesEnergy.ts:70`, `:236`). Q1 entries: `consumption × calorific value` for the fuel, unit and override, only if fuel type, unit and consumption > 0 (`:75`-`:115`). Q1 fuel energy per entry is itself rounded to 3 decimals (`src/utils/energyCalculator.ts:194`, `:280`); with no override the factor comes from the fuel table (kWh per kg or per litre × 0.0036 GJ/kWh, `:93`-`:107`); with an override, units litres and kg multiply by 0.0036 and any other non-energy unit uses the override as GJ per unit, while units kwh, kwh_net_cv, kwh_gross_cv and gj ignore the override (`:260`-`:272`). Other questions (Q4, Q19): `consumption × 0.0036` GJ, rounded to 3 decimals per entry, only if consumption > 0; the entry's unit is never read, so the number is always treated as kWh (`:67`, `:120`-`:145`). Total net GJ is rounded to 3 decimals (`:263`). Result is null when there are no entries or the total is not above 0 (`index.ts:289`-`:291`, `:320`).

**W (water)**: `SUM(entries.emission)` where `ques_code` = Q6 (`index.ts:567`-`:573`). See Edge cases E1.

**T (waste)**: from `ghg_protocol_entries` with `ques_code` = "C5", summing a field from `info` by the chosen method: `waste_type_specific_method` uses `ws_consumption`; `supplier_specific_method` uses `ss_quantity_of_waste`; `average_data_method` uses `ad_quantity_of_waste` (blank becomes null; cast to decimal) (`:427`-`:501`). A sum of 0 becomes null (`:497`-`:499`).

### C4. Denominators

**Organization (no site)**: one row from `org_intensity_metrics` for the organization, `reporting_year` = start year, `reporting_month` = start month, newest `updated_at`, limit 1 (`index.ts:338`-`:351`). A financial-year range needs a row with month 4; calendar year needs month 1. Values are used as stored, no summing across months.

**Site**: all `site_operational_metrics` rows of the site, not deleted, in the period range (`:332`-`:337`, `:353`-`:363`).

Aggregation over the rows (both cases; org has at most one row) (`:369`-`:424`):
- revenue, turnover, PPP revenue, production output: sum of non-null values; if the sum is not above 0 the value is null.
- employee count and facility area: average of non-null values (sum divided by count of non-null); null if no non-null values.
- currency and production unit: first non-empty value found.
- If no rows at all, the whole denominator set is null (`:367`).

### C5. Display

Value shown with exactly 2 decimals, thousands separators; null shows "—". Org page uses fixed `en-US` (`src/app/(user)/intensity-metrics/IntensityDashboardView.tsx:94`-`:100`); site form uses the user's locale (`.../IntensityDashboardFormBody.tsx:171`-`:177`).

### Worked examples (made-up data)

Organization, calendar year 2025, `org_intensity_metrics` row (2025, 1): revenue 500, currency "INR", turnover 450, PPP revenue empty, area 12,000, employees 250, production 80,000 "MT".

1. S12 = 1,200.5 tCO₂e. GHG per revenue = 1,200.5 ÷ 500 = 2.401, shown **2.40** tCO₂e/INR. Per employee = 1,200.5 ÷ 250 = 4.802, shown **4.80**. Per PPP revenue: denominator null, no value, hidden.
2. Energy: one Q4 entry of 1,000,000 kWh gives 1,000,000 × 0.0036 = 3,600.000 GJ. Per floor area = 3,600 ÷ 12,000 = **0.30** GJ/m². Per employee = 14.40.
3. Scope 3 (GHG Protocol), category C1, site A, March: spend method 50, average-data method 30, so 30 is kept. April: spend 40, average-data 0, so 40 is kept (zero totals never win). C1 total = 70.
4. Waste with method `waste_type_specific_method`: C5 entries with `ws_consumption` 90 and 30 give T = 120. Per unit of product = 120 ÷ 80,000 = 0.0015, shown **0.00** MT/MT (2-decimal display hides small values).
5. Coverage: assume the period also has a scope 3 GHG Protocol result (even 0), a Q6 water total and a waste total, so every numerator is non-null. Only the 5 PPP metrics (GHG S12, GHG S3, Energy, Water, Waste) lack a denominator, so 21 of 26 have data: 21 ÷ 26 × 100 = 80.769… = **80.77%** (site form shows 81%). A missing water total would remove 6 more metrics.

Site, financial year 2025-26, site operational rows for April, May, June: revenue 10, 12, 8 and employees 100, 110, 120, area 5,000 on each: revenue = 30, employees = (100+110+120) ÷ 3 = 110, area = 5,000. S12 = 66 gives GHG per revenue = 66 ÷ 30 = **2.20**.

### C9. Corporate `esg_intensity` section

Site-independent fields saved in the corporate disclosure and recomputed for the organization snapshot (`src/services/snapshot-service.ts:483`-`:559`), only for the corporate-level (site 0) snapshot (`:486`):
- Denominators from `org_intensity_metrics` (year, month 1 for CY or 4 for FY, newest first): turnover, PPP revenue, production output, revenue; missing is 0; custom denominator from field `ghg_int_custom_denominator_value` (`:487`-`:524`).
- `setRatio` writes `numerator ÷ denominator` rounded to 5 decimals (`toFixed(5)`, stored as a number) only if the numerator is not null and the denominator is above 0 (`:525`-`:527`). `w_consumed` and `ws_consumed` are rounded to 2 decimals, `total_ghg_s123_location` and `_market` to 5 (`:529`-`:532`). `scope_3_intensity` does not use `setRatio`: it is `S3 ÷ revenue` kept to 6 significant digits (`toPrecision(6)`) so small ratios do not store as 0, written only when S3 is not null and revenue is above 0 (`:542`-`:543`). Scope 3 per revenue and both total ratios divide by `revenue`, all others by `turnover`, `ppp_adjusted_revenue`, `production_output` or the custom denominator (`:534`-`:558`).
- Numerators: energy GJ = total consumption × unit factor to GJ; S12 = (scope1 + scope2) × unit factor to tCO₂e; scope 3 with its own unit; total location-based = S12 + S3; total market-based = (scope1 + scope2 market) × factor + S3; water consumed = withdrawn − discharged; waste = `wg_total` (`:503`-`:518`, `:529`-`:532`).
- Ratios: `energy_int_rev_auto`, `_phys_auto`, `energy_int_ppp_adj`, `energy_int_custom`; `ghg_int_rev_auto`, `ghg_int_rev_ppp_auto`, `ghg_int_phys`, `ghg_int_custom`; `scope_3_intensity` and `scope_3_int_custom`; `total_ghg_int_rev_location` and `_market` (revenue is "per million" because revenue is stored in millions); `w_int_*`, `ws_int_*`, `wi_*` (`:534`-`:558`). Field definitions: `src/app/(user)/ESG_Data_Management/config/fields/universal/Environment/intensity/esg_intensity.json:22`-`:642`.
- Pre-fill for the form: scope totals and operational data are loaded for the year (month 1 or 4 by `reportingYearType`); scope 3 picks GHG Protocol when above 0, else DEFRA, when the organization allows both (`GetESG_Data_ManagementDefaultValues.ts:35`, `:186`-`:218`, `:494`-`:528`, `:676`-`:704`); the fossil-energy and climate-target questions load the same totals, not only `esg_intensity` (`:222`).

Worked example (C9): turnover 450, S12 1,200.5, energy 3,600 GJ: `ghg_int_rev_auto` = 1,200.5 ÷ 450 = **2.66778**; `energy_int_rev_auto` = 3,600 ÷ 450 = **8.00000**; missing PPP gives no value for the PPP fields.

## Screens

### S1. Intensity Metrics (`/intensity-metrics`, OA only)

- Header: title, organization name, Reporting Year dropdown (FY labels like "2025-26" when the organization is FY) (`IntensityMetricsClient.tsx:140`-`:169`).
- Strip of nine framework logos: CSRD, BRSR, GRI, CDP, SASB, TCFD, IFRS, EcoVadis, CBAM; hover shows the full name (`:22`-`:77`, `:171`-`:198`).
- Card with categories in the order GHG, Energy, Water, Waste, each with a count chip. A category is shown only if it has metrics, except Waste, which is always shown (`IntensityDashboardView.tsx:264`-`:268`).
- Waste shows a methodology select (Waste type - Specific method, Supplier-Specific Method, Average Method) (`:285`-`:299`). GHG shows a Scope 3 Calculation Methodology select (GHG Protocol, DEFRA) only when the organization selection is "both" (`:302`-`:316`).
- Each metric card: title, formula text, value with 2 decimals and unit (`:324`-`:350`). Titles and formulas are translated by matching English strings (`:133`-`:220`).
- Empty/error: no results object shows "No Data Yet" (`:241`-`:250`); a category with no data shows "No waste data for this method." (`:318`-`:322`); no metric with data shows "No metrics could be calculated. Please ensure you have entered emission and operational data for this period." (`:354`-`:361`); `resultsError` and calculating states exist but are not fed by this page.
- Messages: `src/messages/en/intensity.json`.

### S2. Settings > Operational Data (OA only)

- Reporting period control: a CY/FY toggle plus year dropdown; the toggle is independent of the organization setting, which is only the default (`OrgIntensityMetricsDashboard.tsx:326`-`:342`, `:371`-`:392`).
- Form: Revenue (number), Currency "(in Mn.)" dropdown, Turnover, PPP-adjusted revenue, Facility Area (m²), Number of employees (integer parse), Production output, Unit of product dropdown, "Save operational data" button (`:436`-`:596`).
- Feedback: green "Operational metrics saved successfully!", red error text (`:598`-`:614`).
- Results are passed in but not rendered on this screen.

### S3. Site intensity dashboard (inside the ESG site form)

- Shown only when results exist and at least one metric has data; otherwise the component renders nothing (`IntensityDashboardFormBody.tsx:221`-`:223`).
- Three counters: total metrics, metrics with data, coverage rounded to a whole percent (`:267`-`:292`); same categories as S1 with the waste select but no scope 3 select and no title translation (`:295`-`:365`).
- Access follows the site form.

## Reports and exports

No intensity export or PDF. Org operational values feed other outputs:
- ESG report: `turnover` and `revenue_currency` for the year, month 1 (CY) or 4 (FY), as `_turnover` and `_revenue_currency` (currency defaults to "INR" for the report) (`src/models/ESG_Data_Management-models/GetESGReportData.ts:54`-`:65`; the code comment says turnover is in millions of the chosen currency).
- BRSR payload: newest row for the reporting year (month ignored) gives `total_revenue_company`, `revenue`, `total_revenue`, `turnover`, `company_turnover` (rounded to 2 decimals) and `facility_area_sqm` (`src/services/brsr/brsr-payload-transformer.ts:349`-`:377`).
- ESG form defaults and wellbeing, value-chain and economic-value fields: revenue and turnover pre-fills (`GetESG_Data_ManagementDefaultValues.ts:707`-`:742`).
- Corporate snapshot recomputation: C9 (`src/services/snapshot-service.ts:483`).
- Decarbonisation actions read the row for the base year and period start month: revenue and turnover in "<currency> million" and employee count, each valid only when a number of at least 0 (employees also an integer) and always unverified (`src/models/decarbonisation-models/action-supplemental-evidence.server.ts:243-248,471-488`). Stored generation results are marked stale when any row of that year changes (`src/services/decarbonisation/generation-orchestration.server.ts:456-457`). The earlier SBTi readiness reader no longer exists.
- The ESG approval detail and `getReportingCurrency` read `revenue_currency` for a period (`src/models/ESG_Data_Management-models/getReportingCurrency.ts:36-45`).

## Edge cases and quirks

- **E1 Water numerator is an emission, not a volume. FIX or DECIDE.** Q6 is "Water Supply" with factors of 0.1913 per m³ (`catalog/Q6-2026.md:24`-`:29`), and the calculator sums the `emission` column (`index.ts:567`-`:573`) yet labels results m³ (`:752`-`:811`). The value is probably tCO₂e from water supply per denominator. Project guidance also says Q6 is travel, which contradicts the catalog.
- **E2 Energy question list mismatch. FIX.** The query fetches Q1, Q2, Q4, Q19 (`index.ts:263`) but the energy engine only handles Q1, Q4, Q5, Q19 (`calculateEntriesEnergy.ts:70`): Q2 is read and discarded, Q5 is never read. Q19 is renewable generation, yet is added to energy "consumed".
- **E3 Overrides from different sites collide. DECIDE.** Overrides are concatenated into one map keyed by fuel and unit (`index.ts:297`-`:302`, `calculateEntriesEnergy.ts:224`-`:227`), so the last site's override applies to every site's entries.
- **E4 Scope 3 GHG Protocol shows 0 with no data. FIX.** The function returns 0 rather than null (`index.ts:185`-`:186`), so these metrics are "with data" and inflate coverage when a denominator exists. DEFRA scope 3, energy, water and waste return null when empty.
- **E5 Waste of 0 is "no data". KEEP/DECIDE** (`:497`-`:499`).
- **E6 CY/FY row mismatch. FIX.** Operational data can be saved for CY (month 1) while the dashboard of an FY organization reads month 4 (`page.tsx:26`, `index.ts:346`-`:351`, `OrgIntensityMetricsDashboard.tsx:326`-`:328`); denominators come back empty with no message. The dashboard page has no CY/FY toggle.
- **E7 Default year for FY organizations. DECIDE.** `year` defaults to the current calendar year (`page.tsx:24`), which for FY is the financial year ending in that year, not the one in progress after April.
- **E8 Org denominators are independent of site data. KEEP/DECIDE.** Organization ratios use the org row, not the sum of site rows; site ratios aggregate months of site rows, so the two can disagree.
- **E9 Cleared fields cannot be saved. FIX** (O4 quirk), and update has no validation (`update.ts:19`-`:26`).
- **E10 Defaults saved silently. DECIDE.** Currency "USD" and unit "Unit" are always sent on save (`page.tsx:54`, `:57`).
- **E11 Revenue unit is not defined. DECIDE.** Currency label says "(in Mn.)" (`OrgIntensityMetricsDashboard.tsx:457`), the snapshot comment says revenue is stored in millions (`snapshot-service.ts:545`), as do the report-data and decarbonisation-evidence code (`GetESGReportData.ts:63`, `action-supplemental-evidence.server.ts:473-474`), but metric unit text is `tCO₂e/INR` with no "million", and the placeholder is 1,000,000.
- **E12 No unique key. FIX.** Concurrent creates can insert duplicate rows; readers take the newest `updated_at` (`create.ts:33`-`:54`).
- **E13 Create and update have no role check. DECIDE** (only the page and tab are OA-only).
- **E14 BRSR payload ignores the month. FIX.** If both a CY and FY row exist for a year, the newest wins (`brsr-payload-transformer.ts:351`-`:357`).
- **E15 Site operational query has no org filter. DECIDE.** The site branch filters only by `site_id` (`index.ts:332`-`:337`); entries are filtered by org, but denominators rely on the caller having verified the site.
- **E16 Display hides small ratios. DECIDE.** Always 2 decimals (C5 example 4).
- **E17 Case-sensitive translation matching. KEEP/DECIDE.** Titles are matched on English text and fall back to it (`IntensityDashboardView.tsx:133`-`:220`).
- **E18 Two year conventions. KEEP.** The org page uses the FY end year (`year` 2026 means 2025-26); the site form uses the FY start year from "2026-27" (`EsgFormEngine.tsx:66`), but both map to the same April to March range for the same label.
- **E19 Unused scope 1 and scope 2 totals** are queried every time (`index.ts:534`-`:549`). FIX (remove).
- **E20 Site floor-area metrics never have data. FIX.** The calculator reads `facility_area_sqm` from `site_operational_metrics` rows (`index.ts:401`), a column that no longer exists, while the real value is `sites.facility_area_sqm` (`EsgFormEngine.tsx:438`-`:446` loads it, then the component ignores it). Organization-level area metrics work because `org_intensity_metrics` has the column (`migrations/2026_06_create_org_intensity_metrics.sql:11`).
- **E21 Route-level rejections lose their message. FIX.** `Response.json(commonResponse(...))` in the org create and update routes (O3, O4) most likely sends an empty body with HTTP 200, so the user sees the generic fallback instead of "Invalid operational data" or "Unauthorized".
- **E22 Server timezone shifts API periods. DECIDE.** See O1 quirks.

## Open questions

1. Is Q6 intended to be water volume or water emission? Which question holds water consumption in m³ (E1)?
2. Should energy include Q2 and Q5, and should Q19 renewable generation count as consumed energy (E2)?
3. Closed from source: site area is entered on the site itself (`src/app/api/site/update-facility-area/route.ts:52`, `src/app/api/(admin)/site/update/route.tsx:50`), the migration dropped the metrics column and the generated type lacks it (`src/db/db-types.ts:2113`-`:2234`), so site area metrics never have data (E20). Remaining question: should the site metric read `sites.facility_area_sqm`, which is the likely intent?
4. Closed from source comments: four places treat revenue and turnover as millions of the chosen currency (E11). Remaining: the metric unit text still says `tCO₂e/INR`, not per million.
5. Does the site dashboard need role or feature gating beyond the site form, and which feature key governs `intensity-metrics-dashboard` (only `ghg.intensity` is mapped, for the org routes)?
6. Which row should the BRSR payload use when both CY and FY rows exist (E14)?
7. Should the API route accept `scope3Methodology` and `site_id`?
8. Is `org_operational_metrics` (`_platform/data-model.md:132`) a leftover? It has no code references (`_platform/data-model.md:4580`).

## Sources

- `src/services/intensity-calculator/index.ts`
- `src/app/api/intensity-metrics/calculate/route.ts`
- `src/app/api/org-intensity-metrics/create/route.ts`, `src/app/api/org-intensity-metrics/update/route.ts`
- `src/models/org-intensity-metrics-models/create.ts`, `update.ts`, `get.ts`
- `src/app/(user)/intensity-metrics/page.tsx`, `IntensityMetricsClient.tsx`, `IntensityDashboardView.tsx`
- `src/app/(user)/setting/[tab]/page.tsx`, `UpdateOrganization.tsx`, `OrgIntensityMetricsDashboard.tsx`
- `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx`, `components/AssessmentFormWrapper.tsx`, `components/IntensityDashboardFormBody.tsx`, `hooks/useAssessmentFormLogic.ts`
- `src/utils/measurement-year.ts`, `src/utils/get-year-options.tsx`, `src/utils/ghgProtocolServerCalculator.ts`
- `src/models/energy-models/calculateEntriesEnergy.ts`, `src/models/operational-metrics-models/get.ts`
- `src/models/ESG_Data_Management-models/GetESG_Data_ManagementDefaultValues.ts`, `GetESGReportData.ts`, `src/services/snapshot-service.ts`, `src/services/brsr/brsr-payload-transformer.ts`, `src/models/decarbonisation-models/action-supplemental-evidence.server.ts`, `src/services/decarbonisation/generation-orchestration.server.ts`, `src/models/ESG_Data_Management-models/getReportingCurrency.ts`
- `src/app/(user)/ESG_Data_Management/config/fields/universal/Environment/intensity/esg_intensity.json`
- `src/lib/feature-access/routes.ts`, `catalog.ts`; `src/messages/en/intensity.json`
- `migrations/2026_06_create_org_intensity_metrics.sql`, `migrations/2025_03_refine_operational_metrics_simple.sql`
- Spec: `_platform/auth-and-permissions.md:108`, `_platform/data-model.md`, `catalog/Q6-2026.md`, `catalog/Q19-2026.md`
