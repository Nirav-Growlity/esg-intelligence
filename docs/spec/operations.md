# Operations (site operational metrics)

## Purpose

Stores one row per site per calendar month of operational figures (revenue, headcount, production, materials, transport, social, governance cost). They are the denominators for intensity metrics and evidence inputs for decarbonisation targets. Rows are created, read, updated, verified and soft-deleted through four API routes. Paths below are relative to `D:/esgtech-maindev` (origin/main-dev d4a35ffd2). The module has 4 routes (`inventory.md:435-438`) and no page of its own.

## Actors and permissions

Authenticated user is `getAuthUser()`. All paths below are in the table `_platform/auth-and-permissions.md:109`. No feature key maps these routes.

| Action | Who | Source |
|---|---|---|
| Create | Any signed-in user with access to the site (`userHasSiteAccess`) | `src/app/api/operational-metrics/create/route.ts:29` |
| View (get) | Any signed-in user with an org; non-admins are limited to assigned sites | `src/app/api/operational-metrics/get/route.ts:17`, `:45`, `:63` |
| Edit (PUT) | Any signed-in user with access to the metric's site | `src/app/api/operational-metrics/update/route.ts:25`, `:54` |
| Verify (PATCH) | Role `org_admin` only; `admin` and super admin are refused | `src/app/api/operational-metrics/update/route.ts:99` |
| Delete | Any signed-in user with access to the metric's site | `src/app/api/operational-metrics/delete/route.ts:39` |

Site access: roles `admin`, `org_admin` or `is_super_admin = 1` see all sites; others only ids in comma-separated `site_ids`; empty, `-1` or `NaN` gives none (`src/utils/site-filter.ts:3-20`).
Read-only login-as (impersonation) blocks every non-GET call on `/api/*` not on an allow list; these four writes are not on it (`src/lib/impersonation/readOnlyRoutes.ts:3-21`, `src/lib/impersonation/readOnlyRoutes.test.ts:42`).
A locked site (`sites.is_deleted = 2`) hides its rows from every query on this table (`src/lib/site-lock/plugin.ts:20-26`, `:43`).

## Data

Table `site_operational_metrics`, see `_platform/data-model.md:928`. No org column; org ownership is always checked by joining `sites.org_id` (`src/models/operational-metrics-models/create.ts:67`).

Client-settable fields (the whitelist `METRIC_FIELDS`, `src/models/operational-metrics-models/create.ts:52-61`). Types from `src/db/db-types.ts:2113-2234`, units from `migrations/2025_03_create_site_operational_metrics.sql:14-57`:

| Group | Field | Type | Notes |
|---|---|---|---|
| Financial | revenue | decimal(15,2) | |
| | turnover | decimal | Not in the create migration; only the generated type has it (`src/db/db-types.ts:2216`), precision unknown |
| | ppp_adjusted_revenue | decimal | Same as turnover (`src/db/db-types.ts:2155`) |
| | revenue_currency | string(10) | default `USD` |
| People | employee_count, full_time_employees, part_time_employees | int | |
| Production | production_output | decimal(15,3) | |
| | production_unit, production_type | string | unit up to 50, type up to 100 |
| Materials | raw_materials_consumed, recycled_materials_used, packaging_materials | decimal(15,3) | kg |
| Transport | total_fuel_consumed_liters | decimal(15,3) | litres |
| | total_distance_km | decimal(15,2) | km |
| Social | safety_incidents | int | default 0 |
| | training_hours | decimal(10,2) | |
| | community_investment | decimal(15,2) | |
| Governance | environmental_cost, compliance_cost | decimal(15,2) | |
| Meta | remarks | text | |
| | data_quality | enum `estimated`, `measured`, `calculated`, `third_party` | default `measured` |

Server-set: `site_id`, `reporting_year`, `reporting_month`, `verified` (0 on create), `verified_by`, `verified_at`, `created_by`, `updated_by`, timestamps, `is_deleted`, `deleted_at`, `deleted_by` (`create.ts:112-124`, `update.ts:18-32`, `delete.ts:5-18`).
A request may not set these: `pickMetricFields` copies only whitelisted keys that are present in the body (`create.ts:63-65`).
Uniqueness: `UNIQUE (site_id, reporting_year, reporting_month, is_deleted)` (`migrations/2025_03_create_site_operational_metrics.sql:79`).

## Operations

All responses use `commonResponse` giving `{data, message, status, status_code}`; the HTTP status equals `status_code`, defaulting to 200 for success and 500 for error when none is given (`src/utils/response-format.tsx:25-44`). Every write runs in one transaction with its audit row, and a failed audit write rolls the data change back (`src/models/log-models/recordAudit.ts:30`).

### Create — POST `/api/operational-metrics/create`

- Trigger: site-level operational data save. No in-repo caller found (see open questions).
- Inputs (JSON body): `site_id`, `reporting_year`, `reporting_month`, plus any `METRIC_FIELDS` (`create/route.ts:22-25`).
- Ordered rules:
  1. No user: `Unauthorized`, status 500 (no code given) (`create/route.ts:14-19`).
  2. `site_id` or `reporting_year` falsy after `Number()`, or month not within 1 to 12: `Missing or invalid site_id, reporting_year or reporting_month`, 400 (`:26-28`). Year has no range check and neither year nor month is tested for being an integer, so `1.5` passes this rule.
  3. No site access: `You do not have access to this site.`, 403 (`:29-31`).
  4. In a transaction, site must exist in the user's org and not be deleted, otherwise `Site not found` is thrown (`:37-38`, `create.ts:68-76`). The catch returns this message with status 500, not 404 (`:57-63`).
  5. A live row (`is_deleted = 0`) already exists for site, year, month: `Operational metrics already exist for this site for {year}-{month}` (month not zero padded, e.g. `2025-3`), status 500 (`create.ts:99-110`).
  6. Insert whitelisted fields, `verified = 0`, `created_by`, `created_at`, `updated_at` (`create.ts:112-124`).
  7. Audit: action `create`, module `operational_metrics`, object `site_operational_metrics`, summary `Created operational metrics · {site name} · {Mon} {year}` (English short month), `after` = year, month and fields (`create/route.ts:42-52`).
- No value validation: types, signs, ranges, enum membership and units are not checked in code. The database enforces decimals and the enum (`data_quality`); an invalid value surfaces as a raw database error message with 500 (`create/route.ts:59-62`).
- Result: `{ data: { id }, message: "Operational metrics created successfully", status: "success" }` (`:56`).

### Get — GET `/api/operational-metrics/get`

- Query: `id`, or `site_id` with optional `reporting_year` and `reporting_month` (`get/route.ts:31-34`).
- Ordered rules:
  1. No user or no `org_id`: `Unauthorized`, 401 (`:17-24`). Org id not a positive safe integer: `Invalid organization context`, 403 (`:26-28`).
  2. `id` present: not a positive safe integer gives `Invalid operational metric ID`, 422 (`:37-41`). Otherwise load by id joined to a non-deleted site of the user's org, filtered to allowed sites when the user is scoped (`get.ts:22-35`). Empty allowed list or bad ids give `Operational metrics not found` (`get.ts:106-112`). Success 200; not found 404; other failure 500 (`get/route.ts:47`).
  3. `site_id` present: not a positive safe integer gives `Invalid site ID`, 422 (`:53-55`). Site must exist in the org, not deleted, and be accessible, else `Site not found`, 404 (`:56-70`).
  4. `site_id` only: all rows for the site, newest year then month first (`:74-77`, `get.ts:142-165`).
  5. `site_id` and year: rows for that year, month ascending (`:80-86`, `get.ts:76-101`).
  6. `site_id`, year and month: single row; if none, `data: null`, `message: "Operational metrics not found for the specified period"`, `status: "success"` (200) (`:89-96`, `get.ts:51-57`).
  7. Anything else (including month without year): `Missing required parameters`, status 500 (no code) (`:98-102`).
  8. Unexpected error: `Failed to retrieve operational metrics`, 500 (`:103-111`).
- `reporting_year` and `reporting_month` are cast with `Number()` and not validated; non-numeric input reaches the query as `NaN` (`:82`, `:91-92`).
- Deleted rows are excluded everywhere (`get.ts:28`, `:48`, `:85`, `:148`).

### Update — PUT `/api/operational-metrics/update`

- Inputs: `id` plus any `METRIC_FIELDS` (`update/route.ts:43`, `:55`). Site, year and month cannot be changed.
- Ordered rules:
  1. No user: `Unauthorized`, 500 (`:33-38`).
  2. `id` not a positive safe integer: `Missing required field: id`, status 500 (`:44-50`).
  3. Load the row with a row lock through the site join, `is_deleted = 0` and org match; absent gives `Operational metrics not found` (`:22-24`, `create.ts:78-89`). Another org's id reads as not found. The lookup does not check `sites.is_deleted`, so a row of a soft-deleted site can still be updated, verified or deleted, unlike get by id which requires a live site (`create.ts:78-89`, `get.ts:29-30`).
  4. No access to the row's site: `You do not have access to this site.` (`:25`). Its catch maps it to `Failed to update operational metrics`, 500 (`:77-83`), so the specific text is hidden.
  5. Update only supplied whitelisted fields; set `updated_by`, `updated_at`. An empty body still bumps `updated_at` (`update.ts:4-16`).
  6. Re-read, then audit action `update` with before and after of all `METRIC_FIELDS` (null when absent). Summary `Updated operational metrics · {site} · {Mon year} · {n} field(s)` (`:56-71`). If no field changed, `recordAudit` writes no row for `update` (`recordAudit.ts:38`).
- Errors: not found gives 404 with its message; everything else 500 `Failed to update operational metrics` (`:76-83`).
- Result: `{ data: { id }, message: "Operational metrics updated successfully" }` (`:74`).
- Updating does not clear `verified` (`update.ts:4-16`). See quirks.

### Verify — PATCH `/api/operational-metrics/update`

- Inputs: `id` (`update/route.ts:103-105`).
- Rules in order: no user gives `Unauthorized` (`:91-96`); role other than `org_admin` gives `Only an org admin can verify operational metrics.`, 403 (`:99-101`); `id` check as for update (`:105-111`); load and site access as in update step 3 and 4 (`:116`); set `verified = 1`, `verified_by`, `verified_at`, `updated_by`, `updated_at` (`update.ts:18-32`). Verifying an already verified row simply overwrites verifier and time.
- Audit: action `verify`, summary `Verified operational metrics · {site} · {Mon year}`, before `{verified, verified_by, verified_at}`, after `{verified: 1, verified_by}` (`:120-131`).
- Errors as update, with `Failed to verify operational metrics` (`:135-144`). Result message `Operational metrics verified successfully` (`:134`).
- There is no unverify operation.

### Delete — DELETE `/api/operational-metrics/delete?id=`

- Rules in order: no user gives `Unauthorized` (`delete/route.ts:15-21`); `id` not a positive safe integer gives `Missing required parameter: id`, status 500 (`:26-32`); locked load through site, else `Operational metrics not found` (`:37-38`); site access, else thrown `You do not have access to this site.` (`:39`), returned as `Failed to delete operational metrics`, 500 (`:62-70`).
- Soft delete: sets `is_deleted = 1`, `deleted_at`, `deleted_by`, `updated_by`, `updated_at`; row kept (`delete.ts:4-18`).
- Audit: action `delete`, summary `Deleted operational metrics · {site} · {Mon year}`, `before` has period and all fields (`delete/route.ts:44-58`).
- Not found gives 404; other errors 500. Result `Operational metrics deleted successfully` with `{id}` (`:61-70`).
- Deleting a verified row is allowed. No other check.

### Period changes

There is no operation to move a row to another period. Period (site, year, month) is fixed at create; to change it, delete and recreate (`update.ts:4-16`, `create.ts:63-65`).

### Imports and forms

No import or bulk endpoint exists in this module. No form posting to these four routes was found in `src` (see open questions). The assessment form reads a row server-side for a site and month (see Derived usage).

## Calculations

The module itself does no arithmetic. Consumers:

- Intensity aggregate `getOperationalMetricsAggregate` (`src/services/intensity-calculator/index.ts:323-425`): for a site scope it reads live rows of that site within the date range filter (`:332-337`, `:353-362`); for org scope it reads `org_intensity_metrics` for the start month's year and month, newest `updated_at`, limit 1 (`:339-351`). Over rows: revenue, turnover, PPP revenue and production output are summed and returned null when the sum is not above 0; employee count is the average of non-null rows (null when none); currency and unit are the first non-empty seen (`:382-424`).
  Worked example (made up): months with revenue 100, null, 50 give revenue 150; employees 10, 20, null give 15; employees 0, 0 give average 0, not null (count check, not sum check, `:420`), but a metric divided by 0 is null (`:59`); revenue all 0 gives null.
  Every row read here lacks `facility_area_sqm` (the column was dropped, `src/db/db-types.ts:2113-2234`), so the aggregate's area is always null at site level (`intensity.md` E20).
- Targets, physical activity: for a CY or FY sequence of months, reads rows of the org's non-deleted sites for matching calendar years, then keeps rows whose year and month are in the expected set (`src/models/decarbonisation-models/target.service.ts:223-256`). Fields passed on: production output, unit, type, data quality, verified.
- Evidence for actions: reads rows of the org's non-deleted sites for the baseline year range, in pages of 2,000 ordered by id (main-dev raised the page from 500 and dropped the 10,000-row truncation state), fields fuel litres, distance, raw materials, recycled materials, packaging, employee count, production output and unit, data quality and verified (`src/models/decarbonisation-models/action-supplemental-evidence.server.ts:64,193-220`). Per row inside the period: a value counts only when it is a number of at least 0, and production output also needs a non-blank unit, otherwise it is reported INVALID with a null value; a valid value is AVAILABLE_VALID with provenance REVIEWED when the row is verified and its data quality is `measured` or `third_party`, else AVAILABLE_UNVERIFIED (`:387-434`). Units come from the shared supplemental-metrics registry: litres, km, kg (three fields), people, and none for production output (`src/models/decarbonisation-models/supplemental-metrics.ts:198-213`). The same read now also takes the organization-level operational data row (`org_intensity_metrics` for the base year and the first month of the period, April for FY and January for CY), see `intensity.md` (`action-supplemental-evidence.server.ts:243-248`).
- Reporting currency: `getReportingCurrency` reads the newest live `revenue_currency` of a site within the measurement period (April start for FY, January for CY), falling back to the organization's operational data and then to none; the ESG approval detail uses it (`src/models/ESG_Data_Management-models/getReportingCurrency.ts:12-46`, `src/app/api/approvals/esg-data-management/[packetId]/route.ts:41-48`).
- Decarbonisation generation fingerprint: counts live-site rows and takes the latest `updated_at` for the requested years, so an edit here marks stored generated plans stale (`src/services/decarbonisation/generation-orchestration.server.ts:443-444`). The SBTi readiness reader that used the last 12 rows for employee candidates no longer exists on main-dev; no other code reads `full_time_employees` or `part_time_employees` outside this module.
- The site-level figure `facility_area_sqm` is not stored in this table (the entity's `facility_area_sqm` type was removed; it lives on `sites`) (`create.ts:47-48`, `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:438-446`).

## Screens

No screen calls the four routes in this repo (see open questions). Related:

- Assessment form: on load for a site, `getOperationalMetric` fetches the row for the target year and month (month defaults to the current month when none given) and passes it, with the intensity result, to the form wrapper (`EsgFormEngine.tsx:399-436`, `:595`). It runs only for a site on the intensity dashboard question (`intensity-metrics-dashboard`), and also loads the site's `facility_area_sqm` (`:406,438-446`). The wrapper turns each field into a number, `undefined` when empty or 0, with currency default `USD` and production unit default `Unit` (`src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/components/AssessmentFormWrapper.tsx:175-184`). Row id becomes `initialExistingId`.
- Settings tab "Operational Data" (`src/app/(user)/setting/tabs.ts:1`) saves to `/api/org-intensity-metrics/create` and `/update`, not to this module (`src/app/(user)/setting/OrgIntensityMetricsDashboard.tsx:232-249`); documented in `intensity.md`.

## Reports and exports

None directly. Values feed intensity and decarbonisation outputs listed under Calculations.

## Edge cases and quirks

- DECIDE: Verified flag is kept after an edit. Editing a verified row's figures leaves `verified = 1` (`update.ts:4-16`).
- FIX: Soft delete clashes with the unique key. The key includes `is_deleted`, so deleting the same period a second time (create, delete, create, delete) hits a duplicate key and returns 500 (`migrations/2025_03_create_site_operational_metrics.sql:79`, `delete.ts:7-17`).
- FIX: Status codes are inconsistent. Unauthorized returns 500 in create, update, verify and delete, but 401 in get; site-not-found in create is 500 but 404 in get (`create/route.ts:15-19`, `:57-63`, `get/route.ts:18-24`).
- FIX: Site-access refusal on update, verify and delete is returned as a generic 500 message because only the "not found" text is passed through (`update/route.ts:77-83`, `delete/route.ts:62-70`). Create gives a proper 403 (`create/route.ts:29-31`).
- FIX: No value validation. Negative values, `NaN` and strings are accepted by code (`create.ts:63-65`).
- FIX: The get route checks site ownership and access for every `site_id` branch, but the model functions `getOperationalMetric`, `getOperationalMetricsByYear` and `getOperationalMetricsBySite` filter only by `site_id` (`get/route.ts:56-70`, `get.ts:40-71`, `:76-101`, `:142-165`). The assessment form calls `getOperationalMetric` directly with a site id and no org check there (`EsgFormEngine.tsx:431-435`).
- KEEP: Org ownership always resolved through site; another org's row reads as not found (`create.ts:78-89`, `update/route.ts:21`).
- KEEP: Every write is audited in the same transaction (`recordAudit.ts:30`).
- KEEP: Only org_admin verifies (`update/route.ts:98-101`).
- KEEP: One live row per site per month; period cannot be edited (`create.ts:99-110`).
- DECIDE: A month-only query without year returns `Missing required parameters` with 500 (`get/route.ts:98-102`).
- DECIDE: Empty-result period read returns success with null data (`get.ts:51-57`).

## Open questions

1. No caller of `/api/operational-metrics/*` found in `src` besides the import in `EsgFormEngine.tsx:13`. A repo-wide search for the path string found only that import. Is it called by an external client or built dynamically?
2. The site-level form body `IntensityDashboardFormBody.tsx` has an `initialExistingId` prop (`:24`, `:134`) but no fetch; where does it save? Unverified.
3. The later migration `migrations/2025_03_refine_operational_metrics_simple.sql:40` alters the table (the created DDL still lists `facility_area_sqm`, `board_members` and others that the current type file lacks). The type file confirms the current column set (`src/db/db-types.ts:2113-2234`), and `turnover` and `ppp_adjusted_revenue` appear there with no migration in the repo. Remaining: exact decimal precision of those two and confirmation of the production schema.
4. `unique_site_period` includes `is_deleted`, see quirk on repeated deletes. Is the index the same in production?

## Sources

- `src/app/api/operational-metrics/create/route.ts`, `delete/route.ts`, `get/route.ts`, `update/route.ts`
- `src/models/operational-metrics-models/create.ts`, `get.ts`, `update.ts`, `delete.ts`
- `src/utils/site-filter.ts`, `src/utils/response-format.tsx`, `src/models/log-models/recordAudit.ts`
- `src/lib/site-lock/plugin.ts`, `src/lib/impersonation/readOnlyRoutes.ts`
- `src/db/db-types.ts:2113-2234`, `migrations/2025_03_create_site_operational_metrics.sql`
- `src/services/intensity-calculator/index.ts`, `src/models/decarbonisation-models/target.service.ts`, `action-supplemental-evidence.server.ts`, `supplemental-metrics.ts`, `src/models/ESG_Data_Management-models/getReportingCurrency.ts`, `src/services/decarbonisation/generation-orchestration.server.ts`
- `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx`, `components/AssessmentFormWrapper.tsx`
- `src/app/(user)/setting/OrgIntensityMetricsDashboard.tsx`
- Platform: `_platform/auth-and-permissions.md`, `_platform/data-model.md`
