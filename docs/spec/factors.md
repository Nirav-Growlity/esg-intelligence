# Factors

Citations are relative to the product repository root (`src/...`, `migrations/...`). Example values and keys below are made up.

## Purpose

Platform staff maintain the emission factor data that assessment forms use to compute tCO₂e. Three things live here:

1. **Yearly factor sets** per question code (Q1-Q19), keyed by a context key and a unit, each unit holding one or more named sources (for example a DEFRA edition). Staff edit them in place, round-trip them through Excel/CSV, and clone a whole year into a new year with a per-question multiplier.
2. **Exceptional factors**: dated rows in a separate table. The only type in use is the India CEA financial-year (FY) grid factor for Q4. Each row has a validity window and is injected into the Q4 and Q19 electricity forms as an extra source.
3. **Supporting logic**: how forms load factors, how the CEA row is chosen and injected, how a source is picked at calculation time, which caches are invalidated, and the maintenance scripts.

Factors are platform-wide. They carry no `org_id`, and all audit rows are written with `orgId: null` (`src/app/api/admin/emission-factors/bulk-clone/route.ts:201`, `src/app/api/(admin)/exceptional-factors/route.ts:131`, `_platform/data-model.md:1111`).

### Inventory coverage

|Inventory item|Covered in|
|---|---|
|Page `/admin/emission-factors` (`src/app/admin/emission-factors/page.tsx:136`)|Operations 1-2, Screens|
|`GET,POST /api/exceptional-factors` (`src/app/api/(admin)/exceptional-factors/route.ts:17`)|Operations 7, 9|
|`GET,PUT,DELETE /api/exceptional-factors/[id]` (`src/app/api/(admin)/exceptional-factors/[id]/route.ts:15`)|Operations 8, 10, 11|
|`PUT /api/admin/emission-factor-values/[id]` (`src/app/api/admin/emission-factor-values/[id]/route.ts:35`)|Operation 3|
|`POST /api/admin/emission-factors/bulk-clone` (`src/app/api/admin/emission-factors/bulk-clone/route.ts:10`)|Operation 6|
|`POST /api/admin/emission-factors/bulk-import` (`src/app/api/admin/emission-factors/bulk-import/route.ts:20`)|Operation 5|
|`GET /api/admin/emission-factors/template` (`src/app/api/admin/emission-factors/template/route.ts:6`)|Operation 4|
|Jobs J26, J27 (`package.json:21`, `package.json:22`)|Operation 17|
|Jobs J65-J115, manual factor tools (`_platform/jobs-and-schedules.md:94` to `:144`)|Operation 18 and Open questions. They are one-off tools whose current use is unconfirmed.|
|Supporting: form load, CEA injection, source selection, caches, `form-versions` dual write, Decarbonisation factor read|Operations 12-16, 19; Calculations|

## Actors and permissions

Permission model: see `_platform/auth-and-permissions.md:29-43` (platform staff matrix) and `:115` (module mapping).

|Action|Who|Source|
|---|---|---|
|Open the page, view factors|Platform staff with `emission_factors.view`|`src/app/admin/emission-factors/layout.tsx:4`|
|Edit, import, clone, template download, and all exceptional-factor CRUD|The same `emission_factors.view` key. The code has no separate manage/write key.|`src/lib/admin-access/routes.ts:23`, `src/lib/admin-access/routes.ts:24`, and the `authorizeAdminPermission("emission_factors.view")` call in each handler (for example `src/app/api/admin/emission-factors/bulk-import/route.ts:22`)|
|Approve|Not applicable. Writes take effect immediately, with no maker-checker step.|`src/app/api/admin/emission-factor-values/[id]/route.ts:173-193`|
|Sidebar link visible|Staff who hold `emission_factors.view`|`src/components/layouts/AdminLayout.tsx:82`|
|Assessment users (clients)|No access to any route here. They receive factors only through the server-side form loader, read-only.|`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:72-78`|

Defaults: Super Admin and Admin hold `emission_factors.view`, Admin User does not (`_platform/auth-and-permissions.md:38`).

Denial behaviour: with no staff context the handler returns 401 for an unauthenticated user and 403 for a signed-in user (`src/models/user-models/AdminAccess.ts:92-104`). On the page, a missing session redirects to `/login` and a missing permission redirects to `/admin/access-denied` (`src/models/user-models/AdminAccess.ts:106-114`).

## Data

Column-level detail is in `_platform/data-model.md:1106` (`emission_factor_values`) and `:1166` (`exceptional_emission_factors`).

### `emission_factor_values`

One row per (question, context, year).

|Field|Type|Required|Notes|
|---|---|---|---|
|`id`|bigint unsigned, auto|yes|`migrations/2025_02_add_emission_factor_values.sql:5`|
|`question_code`|varchar(10)|yes in DDL; the generated type allows null|`migrations/2025_02_add_emission_factor_values.sql:6`, `src/db/db-types.ts:829`|
|`context_key`|varchar(255)|yes|Dot-joined values of the unit field's `dependsOn` fields, for example `liquid_fuels.demo_oil` (`migrations/2025_02_add_emission_factor_values.sql:7`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:258-262`)|
|`year`|smallint|yes|`migrations/2025_02_add_emission_factor_values.sql:8`|
|`units_json`|JSON|yes|See shape below|
|`created_at`, `updated_at`|timestamp|default now|`updated_at` auto-updates in DDL (`migrations/2025_02_add_emission_factor_values.sql:10-11`)|

Unique index on (`question_code`, `context_key`, `year`) (`migrations/2025_02_add_emission_factor_values.sql:14-15`). Secondary index on (`question_code`, `year`) (`:17-18`).

Current `units_json` shape (`src/db/db-types.ts:831`, `src/app/admin/emission-factors/EmissionFactorsTable.tsx:27-39`):

```json
{
  "kwh": {
    "label": "kWh",
    "source": {
      "demo_ed_1": { "name": "Demo Edition 1.0", "factor": 0.512 },
      "demo_ed_2": { "name": "Demo Edition 2.0", "factor": 0.498 }
    }
  }
}
```

- Optional extra source attributes read by Decarbonisation: `geography`, `validFrom`, `validThrough`, `scope2Basis` (`LOCATION_BASED` or `MARKET_BASED`) (`src/models/decarbonisation-models/action-source-evidence.server.ts:145-154`).
- Older shape `{ unit: { sourceKey: { label, value } } }` with `value` as a string is still handled by import, clone and template (`src/app/api/admin/emission-factors/bulk-import/route.ts:204-212`, `src/app/api/admin/emission-factors/bulk-clone/route.ts:103-120`, `src/app/api/admin/emission-factors/template/route.ts:107-120`).
- A unit without a `source` map but with a direct `factor` is accepted by the calculator (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:730-737`).

### `exceptional_emission_factors`

|Field|Type|Required|Allowed values / default|
|---|---|---|---|
|`id`|bigint unsigned, auto|yes||
|`factor_type`|enum|yes|`cea_fy` or `other`, DDL default `other`. `other` has no consumer.|
|`country_code`|varchar(50)|yes|Matches an `emission_factor_values` context key, for example `country_india`|
|`question_code`|varchar(10)|yes|For example `Q4`|
|`period_key`|varchar(50)|yes|For example `FY2030-31`|
|`factor_value`|decimal(10,6)|yes|Six decimal places|
|`unit`|varchar(50)|yes|Default `kwh`|
|`source_name`|varchar(100)|yes|Display name. UI sends `CEA - Central Electricity Authority`.|
|`source_code`|varchar(50)|yes|Default `cea`|
|`valid_from_month`, `valid_from_year`|tinyint, smallint|yes|Month 1-12|
|`valid_to_month`, `valid_to_year`|tinyint, smallint|no|NULL means open-ended|
|`is_active`|boolean|yes|Default true. Soft-delete flag.|
|`notes`|text|no||
|`created_at`, `updated_at`|timestamp||`updated_at` auto-updates|

Unique index (`factor_type`, `country_code`, `question_code`, `period_key`). The index ignores `is_active`. Other indexes: lookup (`factor_type`, `country_code`, `question_code`, `is_active`) and validity (`valid_from_year`, `valid_to_year`) (`migrations/2025_04_create_exceptional_emission_factors.sql:4-52`).

Seed: ten `cea_fy` Q4 `country_india` rows, `FY2014-15` to `FY2023-24`. Each runs April of the start year to March of the next, with unit `kwh`, source code `cea` and the note "Imported from legacy cea-fy-factors.json" (`migrations/2025_04_create_exceptional_emission_factors.sql:58-71`).

### Form definition tables

The form schema also embeds factors. The admin writes to both places.

- `formdefinitions`: `id`, `code`, `name`, `category`, `scope`, `isActive` (`src/db/db-types.ts:1223-1232`).
- `formversions`: `id`, `questionId`, `validFromYear`, `formSchema` (JSON), `changelog`, `createdAt`. The latest row with `validFromYear <=` the requested year applies (`src/db/db-types.ts:1234-1241`, `src/services/database-form-engine/getFormSchemaForYear.ts:9-19`).
- `formSchema.emissionFactors` (2026 format) is `contextKey -> yearString -> unit -> { label, source }`. The older key `emission_factor` is `contextKey -> unit -> ...` (`src/app/api/admin/emission-factors/bulk-import/route.ts:165-166`).
- `questions` supplies the page's question dropdown: `ques_code` and a localized `title` (`src/app/admin/emission-factors/page.tsx:24-28`).

### Static files and caches

- Question config JSON: `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/{year}/{Qn}.json`, with `fields`, `resolver` and optionally `emissionFactors` (`src/utils/loadQuestionConfig.ts:20-29`, `:42-55`). The GHG Protocol categories (C-codes) have their own folder `config/ghg-protocol-questions/{year}/{c}`. The JSON may name `emissionFactorSource` so one category reuses another question's DB factors (`src/app/(user)/sites/[siteId]/assessment/_form/server/get-ghg.ts:108`).
- Legacy `src/data/cea-fy-factors.json`: `{ india: { "FY2022-23": "0.716", ... } }` through FY2023-24 (`src/data/cea-fy-factors.json:1-14`).
- Excel template cache: in-memory LRU (60 MB, 30-day TTL) plus optional Redis (30-day expiry), keys prefixed `excel_` (`src/lib/cache/excel-template-cache.ts:6-13`, `:94-109`).
- Legacy table `emission_factors` is written only by a script (`src/scripts/migrate-emission-factors.ts:29`, `:206`).

### Audit records written

All use `module: "emission_factors"` and `orgId: null`. Each is written in the same transaction as the change. Object types are `exceptional_emission_factors`, `emission_factor_values`, `emission_factors` (year-level actions `EF_YEAR_CLONE` and `EF_BULK_IMPORT`) and `formversions`. Platform-wide audit behaviour is in `_platform/auth-and-permissions.md`; the audit module owns the log screens.

## Operations

### 1. Open the factors page

- **Trigger**: staff open `/admin/emission-factors` with optional `ques_code` and `year` query parameters (`src/app/admin/emission-factors/page.tsx:18-21`).
- **Inputs**: `ques_code` (string, optional), `year` (integer, parsed with `parseInt`, optional).
- **Validation**: permission check in the layout (`src/app/admin/emission-factors/layout.tsx:4`). There is no other validation.
- **Rules, in order**:
  1. Load all questions ordered by `id` ascending (`page.tsx:24-28`).
  2. Load factor rows for the filters (Operation 2).
  3. Build the year list: current server calendar year down to 2015 inclusive (`src/models/question-models/GetEmissionFactorValues.ts:103-110`).
  4. When both `ques_code` and `year` are set, load that year's question config file. For each factor row, find the `dependsOn` field list for its context key, split the key on `.`, and map each part to a field id and its label (`src/utils/loadQuestionConfig.ts:112-190`). Labels come from the field's static options, else from the config resolver tree, else the raw value (`:195-258`).
  5. Column order follows the field order in the config, then any extras (`page.tsx:82-102`).
  6. When `ques_code` is `Q4`, also fetch active CEA rows (`factor_type = cea_fy`, `country_code = country_india`, `question_code = Q4`, `is_active = true`) (`page.tsx:106-116`).
- **Results**: the table, plus the CEA section only for Q4 (`page.tsx:131`).
- **Side effects**: none. A missing config file logs a warning and leaves the column list empty (`src/utils/loadQuestionConfig.ts:57-60`).

### 2. Read factor rows (`getEmissionFactorValues`)

- **Inputs**: optional `question_code` and `year` (`src/models/question-models/GetEmissionFactorValues.ts:27-30`).
- **Rules**:
  1. Select all rows matching the filters, ordered by `context_key` ascending (`:36-46`).
  2. **Fallback**: if no rows are found and both filters are set, find the largest `year` below the requested one for that question. If one exists, return that year's rows with `inheritedFromYear` set on each row (`:52-74`).
  3. If nothing is found, return an empty list. The result is wrapped as `{ data: { emission_factor_values }, status: "success", status_code: 200 }`. On a database error the wrapper returns `status: "error"`, `status_code: 500` and the error message (`:79-100`).
- **Quirk**: with the question filter off, no fallback happens.

### 3. Edit a factor value or source name inline

- **Trigger**: staff click a factor value or a source name in the table (`src/app/admin/emission-factors/EmissionFactorsTable.tsx:143-152`). The client sends `PUT /api/admin/emission-factor-values/{id}`.
- **Inputs**: path `id`. Body `{ units_json, targetYear? }`. The client sends the whole updated `units_json` of that row and `targetYear` = the page's selected year (`EmissionFactorsTable.tsx:202-212`).
- **Client validations and messages** (`EmissionFactorsTable.tsx:157-173`): factor edit must parse as a number, else toast "Please enter a valid number". Source-name edit must be non-empty after trim, else "Source name cannot be empty". "Factor not found" and "Invalid factor data" appear if the row or its `units_json` is missing (`:177-187`). A source name that is empty or blank cannot be edited (`:621-633`). Negative factors are accepted by this screen.
- **Server validations** (`src/app/api/admin/emission-factor-values/[id]/route.ts`):
  - permission (401/403) (`:40-50`);
  - `id` must parse as an integer, else 400 "Invalid ID" (`:54-64`);
  - `units_json` must be present, else 400 "units_json is required" (`:69-78`);
  - the row must exist, else 404 "Factor not found" (`:81-92`).
  - No server check that factors are numeric or non-negative.
- **Ordered rules**:
  1. Compute a change summary: for each unit and source in the new JSON whose `factor` differs from the old, write `"{unit label} {source name} {old} → {new}"` (a missing side shows `—`). Keep the first three, then append " and N more" (`:18-29`, `:94-97`).
  2. **Auto-fork** when `targetYear` is set and differs from the row's `year` (`:99-169`): this happens when the page shows an inherited prior year and the admin edits it.
     - Copy every row of that question from the row's year into `targetYear` with the same `context_key`, replacing only the edited row's `units_json` with the submitted value (`:105-120`).
     - In one transaction, check whether any row already exists for (question, `targetYear`). If none, insert all copies. If some exist (another admin forked first), do not insert; update only the row with the same `context_key` in `targetYear` with the submitted `units_json` (`:122-143`). If that year has rows but none with this `context_key`, the UPDATE matches 0 rows: the edit is silently lost, yet the audit row is written and the success message below is returned. The copy of the old year's rows is read before the transaction opens (`:105-110`), so the row set is not locked.
     - Write an `update` audit row: "Changed {Q} {ctx} factors for {targetYear} · copied N factors from {oldYear} · {changes}". `before` is the old units. `after` is the new units plus `_meta { year, forkedFrom }`. `forkedFrom` is null if the year already existed (`:145-159`).
     - Respond 200 with message "Successfully generated {targetYear} version and saved your edit." and empty data (`:164-168`).
  3. **Normal update**: in a transaction, set `units_json` and `updated_at` on the row, then write the audit row "Changed {Q} {ctx} factors ({year}) · {changes}" (`:171-193`). Respond with the refreshed row and "Emission factor value updated successfully" (`:195-209`).
- **Side effects**: no cache invalidation and no `formversions` update. The embedded schema factors and the Excel template cache are left unchanged (see Edge cases).
- **Errors**: any exception returns 500 with the error message, or "Failed to update emission factor value" (`:210-219`). The client shows the message in a toast and refreshes the router on success (`EmissionFactorsTable.tsx:216-230`).

### 4. Download the factor template

- **Trigger**: "Download Template" in the import modal opens `/api/admin/emission-factors/template?questionCode=&year=&format=xlsx` (`src/components/admin/BulkEfImportModal.tsx:70-73`). The modal also calls it with `questionCode=ALL&format=json` to build the old-value baseline (`:88`).
- **Inputs** (query): `questionCode` (default `ALL`), `year` (default current calendar year), `format` (`xlsx` default, `csv`, `json`) (`src/app/api/admin/emission-factors/template/route.ts:13-17`).
- **Validation**: permission. If no form definition matches the code, 404 `{ error: "No matching questions found" }` (`:24-32`).
- **Rules**:
  1. For each form definition (all, or the matching code), find the `formversions` row with the largest `validFromYear <= year`. Skip questions with no row or no schema, or whose schema JSON does not parse (`:51-69`).
  2. Build an option label map from static field options: `value -> "{group} › {label}"`, with no group prefix when the group is `Default` or missing (`:71-84`).
  3. Read `emission_factor_values` for (question, **exact** year). If rows exist use them. Otherwise fall back to the schema's embedded factors (`emissionFactors`, with the year key matching `year` or else the first year key, or the older `emission_factor`) (`:87-164`). There is no prior-year fallback for DB rows here.
  4. One output row per (context key, unit, source). A unit entry without `source` is read as the source map itself. A source value must be an object. Name = `name` or `label` or the source key. Factor = `factor`, else `value`, else empty (`:104-123`).
- **Results**: columns `question_code, question_title, context_key, option_label, unit_key, source_key, source_name, emission_factor`, sheet "Emission Factors", fixed column widths (`:34-43`, `:168-194`).
  - `json`: `{ success: true, rows }` (`:196-198`).
  - `csv`: `text/csv`, file `emission_factors_{code}_{year}.csv` (`:200-209`).
  - `xlsx`: file `emission_factors_{code}_{year}.xlsx` (`:211-219`).
  - Failure: 500 `{ error }` (`:220-223`).

### 5. Bulk import factors

- **Trigger**: two-step modal "Bulk Import Emission Factors ({year})" (`src/components/admin/BulkEfImportModal.tsx`).
- **Client steps**:
  1. Staff upload a `.xlsx` or `.csv` file. The first sheet is read (`:75-83`).
  2. The client fetches the current factors as the baseline (`template?questionCode=ALL&format=json`) and builds an old-value map keyed `question_context_unit_source` (`:85-101`).
  3. Each row is trimmed. `question_code` is uppercased. A row missing any of the four keys is an error ("Missing required key columns"). A non-numeric or negative factor is an error ("Invalid numeric emission factor"). Error rows are auto-excluded (`:106-124`).
  4. For valid rows with an old value `> 0`, variance % = `round((new − old) / old × 1000) / 10`. `|variance| > 10` marks the row a warning (">10% Var") (`:126-135`).
  5. The preview shows counts, tabs All/Warnings/Errors, and an exclude checkbox per row. The footer says the change "will instantly update all GHG emissions calculations across site assessments" (`:262-316`, `:403-415`). Commit needs the text `CONFIRM` (case-insensitive after trim) and at least one non-excluded row (`:178-182`, `:447`).
  6. The client sends `POST /api/admin/emission-factors/bulk-import` with `{ year, rows (all rows, including excluded), excludedIndices, lastExportTimestamp }`. The timestamp is set when the file is parsed, not when the template was exported (`:154`, `:186-197`).
- **Server validations** (`src/app/api/admin/emission-factors/bulk-import/route.ts`):
  - permission (401/403), then a session check, 401 "Unauthorized" (`:22-30`);
  - `year` must parse and `rows` must be non-empty, else 400 "Invalid payload or empty rows" (`:36-44`);
  - after removing excluded indices, each row: `question_code`, `context_key`, `unit_key`, `source_key` (trimmed, question uppercased) must be non-empty. `emission_factor` must be a number `>= 0`. Failures are collected as "Row N: Missing required keys (question_code, context_key, unit_key, source_key)" or "Row N (Q - ctx): Invalid emission factor 'x'" and returned together as 422 `{ error: "Validation failed for some rows", validationErrors }`. Row numbers count the remaining rows after exclusion (`:46-95`).
- **Ordered rules** (all inside one transaction) (`:114-314`):
  1. Group rows by question code.
  2. **Concurrency check** when `lastExportTimestamp` is given: for each question, find the `formversions` row for exactly `validFromYear = year`. If its `createdAt` is later than the timestamp, throw `CONCURRENCY_CONFLICT: Question {Q} was updated after your template was exported. Please refresh data.`, returned as 409 (`:116-138`, `:329`). The check is skipped when no row exists for that exact year.
  3. For each question: look up the form definition (error "Question definition not found for code: {Q}", HTTP 500, if none). Load the schema from the `formversions` row with the largest `validFromYear <= year`, or an empty `{ fields: [], emissionFactors: {} }` if none (`:140-171`).
  4. Pick the format: 2026 format when the schema has `emissionFactors`, else the older `emission_factor` key (`:165-171`).
  5. For each row set the factor. In 2026 format: `ctx -> year -> unit` is created with `label = unit_key` if missing, then `source[source_key] = { name: source_name, factor }`. In the older format: `source[source_key] = { label: source_name, value: String(factor) }`. `source_name` defaults to the source key (`:174-213`). Existing sources not in the file are untouched. This operation never deletes.
  6. Upsert `formversions` for exactly `year`: update `formSchema` and `createdAt`, with changelog "Bulk EF import updated N factors for {year}". If no row exists for the year, insert one with changelog "Bulk EF import created new year fork with N factors" (`:215-242`).
  7. Re-sync **every** context key in the schema (not only the imported ones) into `emission_factor_values` for (question, ctx, year): update `units_json` if the row exists, else insert. In 2026 format the year bucket equal to `year` is used, else the first year key present (`:244-288`).
  8. Clear cache prefix `excel_{q lower}_` (`:290`).
  9. Write the audit row `EF_BULK_IMPORT`: summary "Imported N factors for {year}" (N formatted `en-IN`) plus " (M rows skipped)" when exclusions exist. The `after` payload holds `targetYear`, `totalFileRows`, `excludedCount`, `committedCount` and the first 50 diffs (`:293-308`).
  10. If query `simulate_error=true` is present, throw after all writes so the transaction rolls back (`:310-313`, `:34`). This is a test hook.
- **Post-commit**: `revalidatePath` on the assessment page (`:316`).
- **Results**: `{ success: true, message: "Successfully imported N emission factors for year {year}", total_file_rows, excluded_invalid_rows, committed_rows_count }` (`:318-324`). Failure: 500 `{ error }` (409 for conflict).
- **Mismatch**: `excluded_invalid_rows` is the count of all excluded rows, not only invalid ones.

### 6. Bulk clone a year

- **Trigger**: "Clone Year Factors" opens the modal (`src/components/admin/CloneEfModal.tsx`).
- **Client**: source year defaults to the current year − 1 and target to the current year. Year choices come from the page's year list. A global multiplier (default `1.000`) fills every question's multiplier. A quick button sets 1.025 (+2.5%). Each of the 19 questions can be overridden. The multiplier text is parsed with `Number`, and a non-numeric value becomes 1.0 (`:44-79`). The button is disabled when source = target, with toast "Source year and target year cannot be identical." (`:66-70`, `:227`). A list of 19 hard-coded question titles is shown (`:16-36`).
- **Server** `POST /api/admin/emission-factors/bulk-clone` (`src/app/api/admin/emission-factors/bulk-clone/route.ts`):
  - validation: permission and session as in Operation 5; `sourceYear` and `targetYear` must parse as non-zero numbers, else 400 "Invalid sourceYear or targetYear". Equal years give 400 "Source year and target year cannot be identical" (`:12-37`).
  - body `questionMultipliers`: question code → number, default 1.0 when the code is absent (`:29`, `:51`). The server does not validate the value: zero, negative and NaN pass. NaN makes every factor NaN, which JSON stores as null.
- The clone reads factors only from the `formversions` schema, never from `emission_factor_values`. Inline edits (Operation 3) that were not synced to the schema are therefore not cloned, and the target-year DB rows are overwritten with schema values (`:54-100`, `:152-195`).
- **Ordered rules**, inside one transaction (`:48-222`). For each form definition:
  1. Read the schema from the `formversions` row with the largest `validFromYear <= sourceYear`. Skip the question if there is no schema or it does not parse (`:53-72`).
  2. Pick the format as in Operation 5.
  3. In 2026 format, for each context key take the source-year bucket (or the first year key present). Deep-copy it. When the multiplier is not 1.0, multiply every numeric `source.*.factor` and round to 8 decimal places: `round(factor × m × 1e8) / 1e8`. Store the copy under the target year key. Count one cloned factor per context (`:82-102`). In the older format no new year key is created. When the multiplier is not 1.0 it multiplies `value` (string) in place, which mutates the source-year schema object being saved (`:103-119`).
  4. Upsert `formversions` for exactly `targetYear`: update (`formSchema`, changelog "Cloned schema & factors from {s} to {t} (multiplier: {m}x)", `createdAt` now) or insert (changelog "Created new year fork by cloning from {s} to {t} (multiplier: {m}x)") (`:123-150`).
  5. Upsert `emission_factor_values` for (question, ctx, `targetYear`) from the bucket for the target year (2026 format) or the whole context object (older format) (`:152-195`).
  6. Clear cache prefix `excel_{q lower}_` and count the question (`:197-198`).
  7. Audit `EF_YEAR_CLONE`: "Cloned {s} factors to {t} · N questions · M factors" (counts formatted `en-IN`), with `before { sourceYear }` and `after` holding years, counts and multipliers (`:201-217`).
  8. `simulate_error=true` throws after the writes to force rollback (`:219-221`).
- **Post-commit**: `revalidatePath` (`:224`).
- **Results**: `{ success, message: "Successfully cloned factors from {s} to {t} across N questions", sourceYear, targetYear, totalClonedQuestions, totalClonedFactors }`. Failure: 500 `{ error }` (`:226-239`).
- **Quirks**: the clone overwrites existing target-year data for those contexts without warning. Contexts present only in the target year are kept. The loop covers every form definition, including inactive ones, because `isActive` is not selected or filtered (`:39-42`).

### 7. List exceptional factors

- `GET /api/exceptional-factors?factorType&countryCode&questionCode&isActive&limit&offset` (`src/app/api/(admin)/exceptional-factors/route.ts:17-57`).
- Permission: `emission_factors.view`, else the "Unauthorized" error response with the permission status code.
- `factorType` is applied only if exactly `cea_fy` or `other`. Other values are ignored. `isActive` applies only for the strings `true` and `false`. `limit` defaults to 100 and `offset` to 0, both via `parseInt` with no bounds (`:24-42`).
- The model returns `{ data, total }` ordered by `valid_from_year` desc, then `valid_from_month` desc. `factorValue` is returned as a string. `isActive` is boolean (`src/models/exceptional-emission-factors/list.ts:36-100`).
- Message: "Exceptional factors fetched successfully", or the error message / "Failed to fetch exceptional factors" on failure.

### 8. Get one exceptional factor

- `GET /api/exceptional-factors/{id}` (`src/app/api/(admin)/exceptional-factors/[id]/route.ts:15-49`). Returns the factor, or "Exceptional factor not found" as an error when absent, or "Exceptional factor fetched successfully". It does not filter on `is_active`.

### 9. Create an exceptional factor

- **Trigger**: "Add New FY Factor" form in the CEA section (Screens). `POST /api/exceptional-factors`.
- **Inputs**: `factorType, countryCode, questionCode, periodKey, factorValue, unit, sourceName, sourceCode, validFromMonth, validFromYear, validToMonth?, validToYear?, notes?` (`src/app/api/(admin)/exceptional-factors/route.ts:72-86`).
- **Validations** (in order):
  1. Permission.
  2. Required and truthy: `factorType, countryCode, questionCode, periodKey, unit, sourceName, sourceCode, validFromMonth, validFromYear`. `factorValue` must not be `undefined`. A missing field returns the error "Missing required fields" (`:89-106`). A zero month or year counts as missing.
  3. `parseFloat` on the value, `parseInt` on months and years (`:109-123`). The values are not checked for NaN, for `factorType` being allowed, or for the value being non-negative.
  4. In the model: when both end month and end year are present, the end date (month, year) must not be earlier than the start date, else "Validity end date must be after or equal to start date" (`src/models/exceptional-emission-factors/create.ts:31-46`). The start month and any end month must be 1-12, else "Month must be between 1 and 12" (`:48-57`). An end year without an end month, or the reverse, skips the date-order check. The route nulls any falsy end value (`route.ts:120-121`). An end month with no end year is stored, but the lookup tests only `valid_to_year`, so the row is treated as open-ended (`get.ts:48-55`).
  6. HTTP status: `commonResponse` uses `statusCode` when given, else 500 for `status: "error"` (`src/utils/response-format.tsx:30`). So "Missing required fields", model validation errors and database duplicate errors all return HTTP 500. Only the explicit 404 branches and permission denials return another code.
  5. The database unique index rejects a duplicate (`factor_type, country_code, question_code, period_key`) and the raw database error message is returned (`:144-150`).
- **Rules**: in one transaction insert the row with `is_active = true`, `valid_to_*` = null when absent and `notes` = null when empty (`create.ts:59-79`), then write audit `create`: "Added {country} {Q} factor {value} {unit} for {period}", `after` = the input (`route.ts:124-137`).
- **Result**: `{ id }`, "Exceptional factor created successfully".

### 10. Update an exceptional factor

- `PUT /api/exceptional-factors/{id}` (`src/app/api/(admin)/exceptional-factors/[id]/route.ts:55-142`).
- **Inputs**: any subset of the create fields plus `isActive`. Sending `isActive: true` re-activates a soft-deleted row, so a restore path exists through the API, with no screen using it (`route.ts:94`, `update.ts:58`). Re-activation does not check for an overlapping window. Only keys present in the body are applied. `validToMonth` and `validToYear` accept explicit `null` to open the window (`:68-95`).
- **Rules**: load the row first; if absent, "Exceptional factor not found" (404 set explicitly) (`:97-100`). In one transaction run the update (`src/models/exceptional-emission-factors/update.ts:29-87`). An empty change set returns 0 rows. A month of 1-12 is enforced only when the new value is truthy. There is no date-order check and no uniqueness pre-check. Then write audit `update`: "Updated {country} {Q} factor for {period}" with " · {old} → {new}" appended when the factor value changed numerically. `before` holds the old value of each changed key, `after` the new values (`route.ts:101-119`).
- **Results**: 0 rows updated gives "Exceptional factor not found or no changes made". Otherwise `{ id, rowsUpdated }`, "Exceptional factor updated successfully". The audit row is written even when 0 rows changed, and the transaction is committed.
- **Note**: the CEA screen only sends `factorValue` (`src/app/admin/emission-factors/CEAFactorsSection.tsx:53-56`).

### 11. Delete an exceptional factor (soft)

- `DELETE /api/exceptional-factors/{id}` (`src/app/api/(admin)/exceptional-factors/[id]/route.ts:148-200`). Loads the row (404 "Exceptional factor not found" if absent), then in a transaction sets `is_active = false` (`src/models/exceptional-emission-factors/delete.ts:12-23`) and writes audit `delete`: "Removed {country} {Q} factor {value} for {period}" with `before` = the full row (`route.ts:163-177`). Result `{ id, rowsDeleted }`, "Exceptional factor deleted successfully".
- Restore and permanent-delete functions exist (`delete.ts:32-60`) but no route or screen calls them. The CEA screen has no delete control.

### 12. Load factors into a form (supporting)

`getFormConfig` (`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:13-122`) and `getGhgFormConfig` (`get-ghg.ts:13-128`) produce the config used by entry forms, bulk import grids, Excel templates, insert and update.

1. Questions whose code starts with `C` and has length ≤ 3 use the GHG Protocol loader (`get.ts:27-30`).
2. Otherwise take the schema from `formversions` (closest year at or before the target) (`get.ts:35-38`). Failing that, read `questions/{year}/{Q}.json`, then the legacy `questions/{Q}.json` (`get.ts:40-66`).
3. DB factors are always on (constant `USE_DB_EMISSION_FACTORS = true`) (`get.ts:11`, `get-ghg.ts:5`). The loader reads `emission_factor_values` for the **exact** (question, year) and builds `{ ctx: { [year]: units } }` (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:33-48`).
4. For Q4 and Q19 it then injects CEA (Calculations, "CEA").
5. Merge: `{ ...schema.emissionFactors, ...dbFactors }`, a shallow merge by context key, so a context found in the DB replaces the schema's entry for that context entirely (`get.ts:80-83`). For each merged context with no bucket for the requested year, copy the bucket of the latest earlier year that exists (`get.ts:85-98`). The loader never loads prior-year DB rows, so this fallback fills only contexts that exist solely in the schema.
6. GHG categories use `emissionFactorSource` as the question code to read from the DB, falling back to the uppercased category code. The merge there has no closest-year step (`get-ghg.ts:106-125`).
7. Labels are translated per the user's locale before return (`get.ts:121`).
- If the question or year has no DB rows, the form uses only the embedded schema factors, with no error.

### 13. Excel template for entry (supporting, cache user)

`GET /api/download-template` builds assessment Excel templates from `getFormConfig(... isBulkImport: true)` (`src/app/api/(user)/download-template/route.ts:47`). It caches the file under `excel_v3_{question}_{year}_{methodology}_{category}_{template}_{month|none}_{currentYear}_{currentMonth}` in lowercase, so the cache turns over monthly by itself (`:31-33`, `:110`). The Operation 5, 6 and `form-versions` cache clears use prefix `excel_{q lower}_`, which does not match the `excel_v3_` keys (see Edge cases). Template content is owned by the entries and calculation modules.

### 14. Dual write from the Question Builder (supporting)

`POST /api/admin/form-versions` (permission `question_builder.view`, owned by the question-builder module) saves a new form schema for a (question, year) and syncs factors (`src/app/api/admin/form-versions/route.ts:72-224`). Factor-related rules:

1. If the schema has `emissionFactors` (or `emission_factor`), in the same transaction **delete** `emission_factor_values` rows of that (question, year) whose `context_key` is not among the schema's context keys. If the schema has no contexts at all, delete all rows for that (question, year) (`:126-144`).
2. Upsert one row per context key. In 2026 format the year bucket equal to the year is used, else the first year key present (`:146-193`).
3. Audit "Updated {Q} form for {year} · N factor sets synced" or "Created {year} form version for {Q}" (`:197-210`).
4. After commit clear cache prefix `excel_{q lower}_` and `revalidatePath` (`:213-217`).
5. Responses: 400 "Missing required fields" / "Missing parameters", 404 "Question not found", and a generic 500 "Internal Server Error" (`:82-96`, `:220-223`).

A schema saved without any `emissionFactors` key leaves DB factors untouched. A GET on the same route returns the schema for the question and year with `originalYear` and `isInherited` (`:17-70`).

### 15. Cache invalidation

`clearCacheForKeyPrefix(prefix)` removes matching keys from the in-memory cache, then scans Redis in batches of 100 with `MATCH prefix*` and deletes them. Errors are logged and swallowed (`src/lib/cache/excel-template-cache.ts:115-142`). Redis is used only when `REDIS_URL` is set. The retry strategy retries twice (50 ms, then 100 ms) and stops on the third call, and a host-not-found or connection-refused error drops Redis for the instance. Either way it silently falls back to the in-memory cache (`:17-56`). The in-memory part is per process, so a clear on one app instance leaves other instances' memory copies until the 30-day TTL, while the Redis copy is shared. The clear runs inside the write transaction before commit (`bulk-import/route.ts:290`, `bulk-clone/route.ts:197`), so a rollback, including `simulate_error`, still leaves the cache cleared, and a template built between the clear and the commit can cache pre-change factors. `clearAllCache` also exists, with a documented manual one-line command and no route calling it. It runs `flushdb`, which empties the whole Redis database, not only `excel_` keys (`:148-166`).

### 16. Source resolution at form time (supporting)

The resolver exposes three helpers to forms (`src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts`):

- `getAvailableUnits`: key = values of the resolved `dependsOn` fields joined with `.`. Try an exact key match, then a case-insensitive key match, then return the unit keys of that year's bucket as `{ value: unit, label: label || unit }` (`:127-162`).
- `hasMultipleSources`: true when the selected unit has more than one source (`:165-207`). It ignores `applicableMonths`, so a bulk row whose month filter leaves one source can still count as multiple.
- Both source helpers find the unit field as the resolved `dependsOn` entry named `unit` or ending `_unit`, and build the key from the other fields only (`:172-185`, `:217-230`), with the same exact then case-insensitive key match as `getAvailableUnits`. With no unit selected they return false or an empty list. An unrecognised month value applies no month filter (`:256-264`).
- `getAvailableSources`: the list of the selected unit's sources as `{ value: key, label: name || key }`. When the form's `month` is set and a source carries `applicableMonths`, keep only sources that include that month's three-letter name. Month values 1-12 or `Jan`-`Dec` are accepted. When the filtered list is empty and the country is `india`, return the single option `exiobase_3` / "EXIOBASE 3" (`:210-285`).

### 17. Maintenance commands

- `bun run migrate:emission-factors` runs `src/scripts/backfill-emission-factor-values.ts` (`package.json:21`). It refuses to run when `IS_PRODUCTION=true` or `NODE_ENV=production`. Otherwise it **deletes all** `emission_factor_values`, then reads every `questions/{yyyy}/Q*.json` and inserts one row per context key from `emissionFactors[ctx][year]` in chunks of 500 with an insert-or-update-on-duplicate (`src/scripts/backfill-emission-factor-values.ts:12-35`, `:42-78`, `:87-139`). The file header calls itself an outline and has a "TODO" for batching (`:1-5`, `:117`).
- `bun run sync:emission-factors` points at `src/scripts/sync-emission-factors-to-json.ts` (`package.json:22`), which does **not exist** in the checkout. The script exists at `src/scripts/migrations/sync-emission-factors-to-json.ts`, so the command as written fails (`_platform/jobs-and-schedules.md:56`). The script itself reads every `emission_factor_values` row and, for each (question, year) whose config file exists, deep-compares each unit with `config.emissionFactors[ctx][year][unit]`. It overwrites the JSON file only when something changed (`src/scripts/migrations/sync-emission-factors-to-json.ts:45-139`). It never deletes units and never creates files. It logs "File not found" for missing config files (`:88-91`). Direction: database to JSON files. This is the only "sync".
- `src/scripts/migrate-emission-factors.ts` (and a copy under `src/scripts/migrations/`) empties and refills the legacy `emission_factors` table from `src/data/question/{year}/Q{n}.json` for 2015-2025. It has no package command (`src/scripts/migrate-emission-factors.ts:26-50`).

### 18. Manual factor tools (J65-J115)

About 50 manual scripts under `src/scripts/emission_factor_migration_script/` and `src/scripts/ghg-protocol/`. They load yearly spreadsheets and CSVs, push GHG-category and cross-question copies (for example Q8 to C1, Q13 to C4, Q16 to C7) and verify the database against the Excel files. Their logs describe the targets as the backup JSON, the live JSON, `formversions` and `emission_factor_values` (`src/scripts/emission_factor_migration_script/emission-factor-all-2022.ts:175`, `:373`). The shared helper upserts 100 rows per statement with `ON DUPLICATE KEY UPDATE` on the unique index (`src/scripts/emission_factor_migration_script/db-helper.ts:8-64`). None is scheduled, and the job inventory marks their current use as unconfirmed (`_platform/jobs-and-schedules.md:95-144`). The rebuild should reproduce the resulting data, not these scripts.

### 19. Factor reads by Decarbonisation (supporting)

`readActivityFactorReferences(code, year, connection?, includeCea)` is a one-request wrapper over a batch read (`src/models/decarbonisation-models/action-source-evidence.server.ts:112-127`). The batch reads `emission_factor_values` for every requested (question, year) pair in one query and, for a pair with no rows, falls back to the latest earlier year, the same rule as `getEmissionFactorValues` (`:83-103`). One reference is emitted per (context, unit, source) with a name, a finite non-negative factor and the optional attributes in Data (`:129-157`). Rows with unparseable JSON are logged and skipped (`:133-137`). A failed read throws "Generation factor read is unavailable" when a transaction connection is passed; otherwise it logs "Action factor read failed:" and returns no references (`:104-108,113-119`). For Q4 with `includeCea` it drops `country_india` references whose source is `cea` or `cea_N`, then appends one `cea` reference per active CEA row with `valid_from_year <= year` and open-ended or `valid_to_year >= year`, ordered by start year and month, skipping rows whose value is negative or not finite or whose start month is not 1-12, with validity dates formatted `YYYY-MM-01` and `YYYY-MM` (`:158-178`). `includeCea` is set when the entry's selected source (`emissionSource` or `source`) matches `cea` or `cea_N` (`:328-330`). The Scope 2 basis lookup for the saved period reads Q4 references once per entry year, without CEA (`:459-460`). The matching of an entry to a reference by month window, and the check of the `cea_N` label and value, are at `src/models/decarbonisation-models/action-operational-evidence.ts:335-348`. The Decarbonisation module documents the rest.

## Calculations

### Context key and lookup

1. Resolve the unit field's `dependsOn` (a list, or a conditional by another field) against the payload. Join the payload values of those fields that are non-empty with `.` to get the key (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:258-262`).
2. If the key is empty: error "Required fields for emission factor key are missing" (`:264-266`).
3. Look up `config.emissionFactors[key][year][unit]`. If missing: error "Emission factor not found for provided inputs", with a console diagnostic (`:268-279`). Several question handlers use their own messages (for example "Emission factor not found for food type: {type}") (`:535-536`).
4. There is no year fallback inside the calculator. The year bucket must already be in the config. Year fallback happens in the loader (Operation 12).
5. If the payload already carries a non-empty `emissionFactor` (an historical record), use it directly without a lookup (`:227-240`).

### Source selection (`pickFactorAndSource`)

(`calculate-emission.ts:681-745`)

1. If the unit entry has a `source` map with keys:
   1. Start from the requested source (`payload.emissionSource` or `payload.source`).
   2. If it is not a key, match it case-insensitively and trimmed against each source's `name` or `label` (Bulk Import sends names) (`:696-707`).
   3. If nothing was requested or matched, use the **first key** of the map (`:709`).
   4. If the chosen key is not in the map: error "Emission source not found for provided inputs" (`:711-720`).
   5. Return `Number(source.factor)`, the source key, the label (`name` or `label`) and the unit label (`unit.label`, else the unit key) (`:722-727`).
2. Else if the unit entry has a direct `factor`, return it with a null source key and label "-" (`:730-737`).
3. Else error "Emission source not found for provided inputs" (`:739-744`).

The GHG-category calculator uses a looser variant: source = `payload.source` or the first key. `Number(factor) || 0`, so a missing source or a non-numeric factor yields **0 with no error**. There is no name matching (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:51-65`).

### Emission formula

`emissions (tCO₂e) = (consumption × factor) / 1000`, with factor in kg CO₂e per unit (`calculate-emission.ts:319`). Per-question variants change only how "consumption" is built: passengers × distance (Q10 `:169`, Q11 `:203`), tonne.km for freight (Q18 and Q13 `:388-393`), rooms × nights for hotels (Q14 `:668-670`), passenger.km vs direct for Q12 and Q16 (`:485-501`, `:605-617`). Negative consumption raises "Consumption cannot be negative". The per-question rules belong to the calculation module.

Worked example (made-up). Context `liquid_fuels.demo_oil`, year `2031`, unit `litres`, sources `{ demo_ed_1: { name: "Demo Edition 1.0", factor: 2.5 }, demo_ed_2: { name: "Demo Edition 2.0", factor: 2.4 } }`, consumption 1,000.

- No source requested: first key `demo_ed_1`, factor 2.5, so `1000 × 2.5 / 1000 = 2.5` tCO₂e.
- Requested `"demo edition 2.0"` (not a key): matched by name, case-insensitive, to `demo_ed_2`, factor 2.4, so `2.4` tCO₂e.
- Requested `"demo_ed_9"`: no key and no name match, so the key stays `demo_ed_9`, which is absent from the map, and the calculation throws "Emission source not found for provided inputs".

### Historical freeze on update

On entry update, the stored `emissionFactor`, `emissionSource`, `emissionSourceLabel`, `unit`, `unitLabel` and every select, file, unit-resolver and source-resolver field are copied from the stored payload over the new payload before the calculation. So the stored factor wins (`src/app/api/assessment/v2/update/route.ts:171-180`, `:469-513`). Inserts always use current factors (`src/app/api/assessment/v2/insert/route.ts:180-186`). A factor edit therefore changes only new entries, and edited entries keep their original factor.

### Admin number handling

- Factor display: `toLocaleString` with up to 10 fraction digits in the table, `N/A` for null (`EmissionFactorsTable.tsx:708-715`); CEA section: up to 6 digits (`CEAFactorsSection.tsx:420-423`).
- Clone rounding: 8 decimal places (Operation 6).
- Bulk import variance: one decimal place (Operation 5).

### CEA (India grid, financial year)

**Lookup** `getCEAFactorFromDb(month, year)` = `getExceptionalEmissionFactor({ factorType: cea_fy, countryCode: country_india, questionCode: Q4, month, year })` (`src/models/exceptional-emission-factors/get.ts:77-88`). It selects the first row (no explicit order) with `is_active = 1` where, comparing (year, month) pairs as calendar months:

- start is not after the entry month: `valid_from_year < year`, or (`valid_from_year = year` and `valid_from_month <= month`);
- and the end is not before it: `valid_to_year` is NULL, or `valid_to_year > year`, or (`valid_to_year = year` and `valid_to_month >= month`) (`get.ts:35-58`).

Both bounds are inclusive. An open end (null `valid_to_year`) always matches the end test, even when `valid_to_month` holds a value. A row with an end year and a NULL end month matches only years after the end year, because the equal-year test fails on NULL.

**FY convention**: the financial year runs April to March. January-March belongs to the FY that started the previous April (`src/app/admin/emission-factors/CEAFactorsSection.tsx:462-477`, defaults `:32-40`, seed `migrations/2025_04_create_exceptional_emission_factors.sql:55-56`). The form defaults new rows to start April this year and end March next year. The lookup uses the stored dates and does not compute the FY.

Worked example (made-up rows). `FY2030-31`, 0.600000, Apr 2030 to Mar 2031. `FY2031-32`, 0.580000, Apr 2031 to Mar 2032.

|Entry month/year|Matching row|Factor|
|---|---|---|
|Mar 2031|`FY2030-31` (end year equals 2031 and end month 3 ≥ 3)|0.6|
|Apr 2031|`FY2031-32`. `FY2030-31` fails because end month 3 ≥ 4 is false.|0.58|
|Jan 2030|none (start Apr 2030 is after Jan 2030)|null|

If two active rows overlap a month, the database returns an arbitrary one. The unique index covers the period key, not the dates.

**Injection** `loadEmissionFactorsFromDb` → `injectCEAFactorForIndia` (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:50-59`, `:75-158`):

1. Runs only for question code `Q4` or `Q19`. Both use the **Q4** CEA rows, because the lookup hard-codes `Q4`. The `questionCode` argument is unused for the lookup.
2. Requires the loaded factors to contain context `country_india` with a bucket for the form year, a `kwh` unit in it, and that unit to have a `source` object. Otherwise nothing is injected. Older sets without `source` (about 2015-2021 per the code comment) are not touched (`:89-106`).
3. Month = the entry month, or **April (4)** when none is given (`:109`). It looks up the CEA row for (month, **form year**) and, if found, sets `source.cea = { factor: parseFloat(value), name: "CEA {period_key}" }`. This overwrites any `cea` source already in the year's data. If no row is found, an existing stored `cea` source stays as it is (`:108-116`).
4. When the form is loaded for bulk import (Excel grid or template) (`isBulkImport`), it also looks up each of the 12 months, builds month → factor, and groups months by `name`. The group containing the active month takes the key `cea`, and each other group takes `cea_0`, `cea_1`, … in group order. Each group carries `applicableMonths` (three-letter names) (`:118-157`). `getAvailableSources` later hides groups not applicable to the row's month (Operation 16).
5. Injection mutates the object in place.

Worked example (made-up rows as above, bulk import form for year 2031, month 5). Months with a match: Jan, Feb, Mar 2031 → `FY2030-31`; Apr-Dec 2031 → `FY2031-32`. Groups: "CEA FY2030-31" (Jan-Mar, factor 0.6) and "CEA FY2031-32" (Apr-Dec, factor 0.58). Active month is May, so `cea` = FY2031-32 and `cea_0` = FY2030-31 (Jan-Mar only). A row dated February sees only `cea_0` (0.6). A row dated May sees `cea` (0.58) plus the base DEFRA-style sources. If no CEA row exists for any month, `cea` stays whatever the stored data has.

**Legacy FY helpers** (`src/utils/questions-response/cea-fy-utils.tsx:16-61`, `emission-factor-utils.tsx:35-54`): convert (month, year) to `FYstart-end` (Jan-Mar → previous year) and read `src/data/cea-fy-factors.json`. They have no live caller, since only the question-format files import them and nothing imports `get-question-emission.tsx` beyond its own definition (see Edge case 27).

### Clone multiplier

New factor = `round(old × m × 1e8) / 1e8`. Example (made-up): source-year factor 0.512, `m` 1.025 → `0.512 × 1.025 = 0.5248` → stored `0.5248`. With m = 1.0 the value is copied unchanged and not re-rounded (`bulk-clone/route.ts:89-99`).

### Import variance

`variance % = round((new − old) / old × 1000) / 10`, shown only when the old value is a number > 0. Example: old 0.500, new 0.560 → `(0.06 / 0.5) × 1000 = 120` → `12` → +12.0%, so a warning (> 10). Old 0.500, new 0.540 → +8.0%, no warning (`BulkEfImportModal.tsx:130-135`).

## Screens

All screens require `emission_factors.view` (layout `src/app/admin/emission-factors/layout.tsx:4`).

### Factors page (`/admin/emission-factors`)

- **Initial state** (no `year`): card "Emission Factors Management", Question and Year dropdowns (the question placeholder reads "Select Question", "Select Year"), and the empty message "Select a Year to Begin" with the text "Choose a year from the dropdown above to view and manage emission factors for that time period." The year is asked for first (`EmissionFactorsTable.tsx:252-317`).
- **Year but no question**: "Select a Question" with "Choose a question from the dropdown above to view and manage emission factors for {year}." (`:319-384`).
- **Both selected**: title "{Q} Emission Factors - {year}"; a yellow badge "Inherited from {year}" when rows come from the prior-year fallback; buttons "Bulk Import / Export" and "Clone Year Factors"; a count of the displayed rows labelled "Total factors"; Question, Year and "Search factors..." filters (`:386-486`). The search is a case-insensitive substring match on the context key, the labelled field values and the unit keys (`:98-121`). Changing a dropdown pushes new query parameters. The option "Select Question" or "Select Year" clears that parameter (`:123-141`).
- **Table**: one column per context field (label from config), then "Unit", "Source", "Factor Value" (`:493-520`). Rows: one per (context, unit, source). The context field values print on the first row of each context only, which is the first row of the first unit and first source (`:537-575`). Source name and factor are click-to-edit with an inline save and cancel (Operation 3). Units with no `source` map are not displayed (`:534`).
- **Empty / error states**: "No Results Found" with "Try adjusting your search terms or filters" when a search is active, else "No emission factors found for the selected criteria" (`:733-751`). Rows saved while the year was inherited trigger the auto-fork (Operation 3) and the toast reads "Factor value updated successfully" or "Source name updated successfully" (`:216-220`), not the server's fork message.
- **CEA section** (only when the question is `Q4`, regardless of year): title "CEA Factors (India Q4)", description text, a count, and "Add New FY Factor" (`src/app/admin/emission-factors/CEAFactorsSection.tsx:151-178`). Add form fields: Period Key (placeholder `FY2024-25`), Factor Value (placeholder `0.727`, step 0.000001), Valid From (month select + year), Valid To (month select + year), Notes (`:181-305`). Defaults: from April of the current year, to March of next year (`:32-40`). "Save Factor" shows "Saving...". On success: toast "CEA factor added successfully" then full page reload (`:80-123`). Errors: "Period key and factor value are required"; the server message or "Failed to add CEA factor" (`:81-84`, `:114-119`). Fixed values sent: factor type `cea_fy`, country `country_india`, question `Q4`, unit `kwh`, source name "CEA - Central Electricity Authority", source code `cea` (`:91-105`). Table columns Period, Factor Value, Validity Period (formatted "Apr 2030 - Mar 2031" or "... - Ongoing") (`:330-340`, `:125-149`). Only the factor value is editable, in place: toast "CEA factor updated successfully" or the server message / "Failed to update CEA factor" (`:47-78`). Empty state "No CEA Factors Found" (`:442-457`). Info box "About CEA Factors" explaining the FY and that the factors appear as an extra source in Q4 forms when the user selects India (`:462-477`). The list shows active rows only, and the page fetches them with the default limit of 100 (`page.tsx:109-115`).
- **Bulk import modal** (Operation 5): steps "Upload" (Step 1 download template, Step 2 select `.xlsx` or `.csv`) and "Preview" (counts: total rows, "Ready to Commit", ">10% Warnings", "Errors"; per-row status Valid / ">10% Var" / Error with the error text as a tooltip; columns Excl., Status, Q Code, Context Key, Unit, Source, Old Factor, New Factor, Variance). Heading "2-Step Confirmation & Regulatory Guard". The commit button reads "Commit N Factors Live", or "Committing Atomic Writes..." while saving. Failure toasts: "Error: {server error}", "Bulk commit failed." The modal does not show the server's per-row `validationErrors` (`BulkEfImportModal.tsx:204-209`).
- **Clone modal** (Operation 6): "Clone Year Emission Factors", source and target year dropdowns, global multiplier with "1.0 (1:1 Copy)" and "+2.5%" buttons, per-question multiplier table, button "Clone All Factors ({s} → {t})" or "Cloning Factors...". Toasts: the server message on success, "Error: {error}" or "Failed to execute year clone." on failure.
- **Unused component**: `EditEmissionFactorModal.tsx` is not imported anywhere and calls `/api/admin/emission-factors/{code}/{year}`, which does not exist (`src/app/admin/emission-factors/EditEmissionFactorModal.tsx:53-54`, `:130-132`).

## Reports and exports

|Export|Format|Content and number source|
|---|---|---|
|Factor template|xlsx (default), csv, json|Columns `question_code, question_title, context_key, option_label, unit_key, source_key, source_name, emission_factor`. Numbers come from `emission_factor_values` for the exact year, else the embedded schema (Operation 4). The JSON form is also the import baseline.|
|Assessment Excel templates|xlsx|Built from the form config with the DB factors, including CEA month groups for bulk import (Operation 13). Owned by entries and calculation.|
|GHG Word report|docx|Static sentence "Emission factors: CEA Baseline Database v20 (grid electricity), UK DEFRA (fuels), IPCC AR6 GWPs (refrigerants)." This text is not generated from the factor tables (`src/server/ai/ghg-word-report/labels.ts:153-154`). `CEA`, `DEFRA`, `FY` and similar names are kept untranslated (`labels.ts:261`). The reports module owns the document.|

No factor audit export exists in this module (the audit module owns log exports).

## Edge cases and quirks

|#|Behaviour|Decision|
|---|---|---|
|1|One key (`emission_factors.view`) gates both viewing and every write, including clone and import (`routes.ts:23-24`).|DECIDE: add a separate write permission or keep.|
|2|Editing a factor in `emission_factor_values` (inline edit) does not update `formversions.formSchema` nor clear the Excel cache (`emission-factor-values/[id]/route.ts:171-193`), while import, clone and the builder keep all three in step. The next schema-based load can disagree with the DB for contexts absent from the DB, and templates cached under the `excel_` prefix stay stale.|FIX: one write path updates all stores.|
|3|The cache prefix cleared on writes is `excel_{q}_`, while `download-template` keys begin `excel_v3_` (`bulk-import/route.ts:290`, `download-template/route.ts:33`), so the clear never matches current template keys. Keys expire naturally by month rolling.|FIX: align prefix and key.|
|4|A factor edit never changes existing entries, because the update flow re-uses the stored factor (`update/route.ts:469-513`). The import modal says it will "instantly update all GHG emissions calculations across site assessments" (`BulkEfImportModal.tsx:412`).|DECIDE: keep freeze and correct the copy, or add recalculation.|
|5|Auto-fork: editing an inherited year copies all of that question's prior-year rows into the new year (`emission-factor-values/[id]/route.ts:99-169`). If the target year already has any row for that question, only the edited context is updated and other contexts are not copied. If the target year lacks the edited context, the edit is lost while the response reports success (`:132-143`).|KEEP the fork, FIX the partial-year case: insert the missing context and flag the others.|
|6|The inline edit's toast hides the server's "Successfully generated {year} version" message (`EmissionFactorsTable.tsx:216-220`).|FIX: show the server message.|
|7|The page year list is current server year down to 2015, so next year's factors cannot be chosen until the year rolls, except as clone targets from the same list (`GetEmissionFactorValues.ts:103-110`).|DECIDE.|
|8|Prior-year fallback for display applies only when a (question, year) has zero rows. With some rows, missing contexts do not inherit (`GetEmissionFactorValues.ts:52`). The form loader never inherits DB rows from a prior year, only schema-derived buckets (`get.ts:85-98`). The admin view and the form can show different factors for the same year.|DECIDE a single inheritance rule.|
|9|Shallow merge `{...schema, ...db}`: a DB context replaces the schema's context entry wholesale, dropping that context's other years from the loaded config (`get.ts:80-83`).|KEEP for current-year use, DECIDE for history.|
|10|CEA injected for Q19 uses Q4 rows (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:51-59`, `src/models/exceptional-emission-factors/get.ts:77-88`). It is also limited to `country_india` and the `kwh` unit, and it uses the form year with the entry month, April by default.|KEEP, DECIDE whether Q19 should have its own rows.|
|11|Injected CEA overwrites any stored `cea` source for that unit. When no CEA row matches the month, the stored source stays (`emission-factor-loader.ts:108-116`).|DECIDE.|
|12|Overlapping CEA validity windows are not prevented. The lookup has no ordering and returns an arbitrary match (`get.ts:26-58`).|FIX: reject overlaps on create and update.|
|13|The unique index on exceptional factors ignores `is_active`, so a soft-deleted period cannot be re-created. The restore function is unused, but `PUT` with `isActive: true` re-activates a row without a screen (`[id]/route.ts:94`, `update.ts:58`, `delete.ts:32-42`).|FIX: add a restore control, or let create revive.|
|14|Create does not check `factorType` against the allowed list, NaN factors, or negative values. Update does not re-check date order (`exceptional-factors/route.ts:89-123`, `update.ts:66-78`). Database errors on a duplicate are returned verbatim.|FIX: validate and map duplicate to a clear message.|
|15|Month validation on update is skipped for a falsy value, and an end year given without an end month passes (`update.ts:66-78`, `create.ts:32-57`).|FIX.|
|16|Bulk import: the concurrency timestamp is the time the file was parsed in the browser, not the template export time (`BulkEfImportModal.tsx:154`, `:186-197`). It compares only `formversions.createdAt` of the exact target year, so a change made only to `emission_factor_values` (inline edit) is not detected.|FIX.|
|17|Bulk import re-syncs every context of the schema into `emission_factor_values`, not only imported ones (`bulk-import/route.ts:244-288`). A drifted schema therefore overwrites newer inline edits made directly to the DB rows.|FIX (links to #2).|
|18|`excluded_invalid_rows` counts every excluded row (`bulk-import/route.ts:49`, `:321-323`). Server row numbers in errors are positions after exclusion (`:63-72`).|FIX.|
|19|The import accepts new context, unit and source keys without checking they exist in the question config. A typo creates an orphan factor. A new unit's label defaults to its key (`bulk-import/route.ts:182-198`).|DECIDE whether to restrict to existing keys.|
|20|Clone iterates every form definition, overwrites target-year contexts silently, keeps target-only contexts, and in the older schema format mutates values in place (`bulk-clone/route.ts:39-119`).|FIX: warn on overwrite, skip inactive forms.|
|21|`simulate_error=true` on import and clone is a live test hook available to any holder of the permission (`bulk-import/route.ts:34`, `:310-313`).|FIX: remove from production.|
|22|Template: DB rows are used only for the exact year. If none, the embedded schema is used, so a new inherited year exports the schema's closest earlier factors, not the admin page's prior-year DB rows (`template/route.ts:87-164`).|DECIDE with #8.|
|23|Source default is the first key of the source map, which is insertion order in code but the JSON column's key order after storage (`calculate-emission.ts:709`). Whether storage reorders keys was not verified.|DECIDE: make default explicit.|
|24|The GHG calculator returns factor 0 silently for a missing source or non-numeric factor, while other questions throw (`calculate-ghg-emission.ts:56-65`).|FIX.|
|25|`calculate-emission.ts` logs debug output and `console.log` in the Q15 handler on every calculation (`:544-550`).|FIX.|
|26|Q4 CEA section is shown for any selected year and is not tied to the table's year filter (`page.tsx:106-116`).|KEEP.|
|27|Legacy duplicates: `cea-fy-factors.json` stops at FY2023-24 and its helpers are unreachable. The `emission_factors` table is written by scripts only. `getEmissionFactor` (legacy getter) still serves report summaries through `getQuestionJSON` (`src/models/question-models/GetQuestionJSON.tsx:65`, `src/models/report-models/GetReportSummary.tsx:221`).|FIX: drop dead code, keep the getter only if reports need it.|
|28|`sync:emission-factors` points at a missing path (`package.json:22`).|FIX.|
|29|`migrate:emission-factors` truncates `emission_factor_values` (dev only by flag) and reads only `questions/` JSON, not the GHG category folders (`backfill-emission-factor-values.ts:34-35`, `:42-52`).|KEEP as a dev reset, DECIDE.|
|30|`emission_factor_values.question_code` is NOT NULL in the DDL and nullable in generated types (`db-types.ts:829`).|FIX types.|

## Open questions

1. Resolved: `commonResponse` uses `statusCode` as the HTTP status and defaults errors to 500 (`src/utils/response-format.tsx:30-43`). See Operation 9.
2. Are the 50 manual factor tools run in any current process? Current use is unconfirmed (`_platform/jobs-and-schedules.md:95-144`). Their individual rules are not specified here.
3. Does MySQL reorder JSON object keys on storage? If so the "first source" default depends on key length and byte order, not on the order admins wrote. Not verified in code or a database.
4. Which sources and factor values exist per question and year? That is data, not code. A golden data export of `emission_factor_values` and `exceptional_emission_factors` is needed for the rebuild (`progress.md`, "Golden data").
5. Is the `other` factor type planned? No code reads it (`get.ts` only requests `cea_fy`).
6. Should Q19 (renewable avoided emissions) use grid factors from the Q4 CEA rows? Code comments say yes by design for Q4 and Q19 (`emission-factor-loader.ts:50`).
7. What are the intended factor and year rules for GHG categories C1-C15? The loader accepts `emissionFactorSource` and merges without a closest-year step (`get-ghg.ts:106-125`).
8. Who uses `src/data/question/{year}/Q{n}.json`? `getQuestionJSON` still reads it for report summaries (`GetQuestionJSON.tsx:50-58`). The report module should state whether that path is live.
9. `questions/{year}/{Q}.json` and `formversions` both hold schemas and factors. The precedence is formversions first, then year file, then legacy file (`get.ts:35-66`). Which is the source of truth in production is not stated in the code.
10. Is the 10% variance warning threshold a business rule? It is a client-side constant (`BulkEfImportModal.tsx:132`).
11. Who approves factor changes? The code has none, yet the copy calls the import a "Regulatory Guard".

## Sources

- Page and screens: `src/app/admin/emission-factors/{page,layout,EmissionFactorsTable,CEAFactorsSection,EditEmissionFactorModal}.tsx`, `src/components/admin/{BulkEfImportModal,CloneEfModal}.tsx`, `src/components/layouts/AdminLayout.tsx:82`
- APIs: `src/app/api/(admin)/exceptional-factors/{route.ts,[id]/route.ts}`, `src/app/api/admin/emission-factor-values/[id]/route.ts`, `src/app/api/admin/emission-factors/{bulk-clone,bulk-import,template}/route.ts`, `src/app/api/admin/form-versions/route.ts`
- Models: `src/models/exceptional-emission-factors/{list,get,create,update,delete}.ts`, `src/models/question-models/{GetEmissionFactorValues,GetEmissionFactors,GetQuestionJSON}.ts(x)`, `src/models/decarbonisation-models/{action-source-evidence.server,action-operational-evidence}.ts`
- Form engine and calculation: `src/app/(user)/sites/[siteId]/assessment/_form/server/{get,get-ghg,emission-factor-loader,calculate-emission,calculate-ghg-emission}.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts`, `src/app/api/assessment/v2/{insert,update}/route.ts`, `src/app/api/(user)/download-template/route.ts`, `src/services/database-form-engine/getFormSchemaForYear.ts`, `src/utils/loadQuestionConfig.ts`
- Cache, access, data: `src/lib/cache/excel-template-cache.ts`, `src/lib/admin-access/routes.ts`, `src/models/user-models/AdminAccess.ts`, `src/db/db-types.ts`, `migrations/2025_02_add_emission_factor_values.sql`, `migrations/2025_04_create_exceptional_emission_factors.sql`, `src/data/cea-fy-factors.json`, `src/utils/questions-response/{cea-fy-utils,emission-factor-utils}.tsx`
- Scripts: `package.json:21-22`, `src/scripts/backfill-emission-factor-values.ts`, `src/scripts/migrations/sync-emission-factors-to-json.ts`, `src/scripts/migrate-emission-factors.ts`, `src/scripts/emission_factor_migration_script/db-helper.ts`
- Reports: `src/server/ai/ghg-word-report/labels.ts`
- Platform docs: `_platform/auth-and-permissions.md`, `_platform/data-model.md`, `_platform/jobs-and-schedules.md`, `_platform/glossary.md`
