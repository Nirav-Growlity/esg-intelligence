# Question builder

## Purpose

Lets platform staff edit the versioned form definition (fields, dropdown options, emission-factor tables) of each assessment question Q1-Q19 for a chosen year, and clone a year's definitions and factors into another year. Saving a definition also rewrites the relational emission-factor rows for that question and year. Citations are relative to the product repo (`D:/esgtech-main-dev`). Platform context: [data model](_platform/data-model.md), [auth](_platform/auth-and-permissions.md), [inventory](inventory.md#question-builder).

## Actors and permissions

Staff only. Client users and suppliers have no access. See `_platform/auth-and-permissions.md:29-44` for the matrix and 401/403 rules.

|Action|Required key|Citation|
|---|---|---|
|Open page `/admin/question-builder`|`question_builder.view`. Failure redirects to `/login` (401) or `/admin/access-denied` (403)|`src/app/admin/question-builder/layout.tsx:4`, `src/models/user-models/AdminAccess.ts:106-114`|
|View a version (GET form-versions)|`question_builder.view`|`src/app/api/admin/form-versions/route.ts:19`|
|Create, update or fork a version (POST form-versions)|`question_builder.view`. No separate manage key exists|`src/app/api/admin/form-versions/route.ts:74`, `src/types/admin-access.ts:7-32`|
|Read question structure|`question_builder.view`|`src/app/api/admin/question-structure/route.tsx:8`|
|Clone year factors and schemas|`emission_factors.view`, not the builder key|`src/app/api/admin/emission-factors/bulk-clone/route.ts:12`|
|Show the "Question Builder" menu entry|`question_builder.view`|`src/components/layouts/AdminLayout.tsx:85-87`|

- Super Admin holds every key. Admin holds `question_builder.view` by default. Admin User does not. Stored grants can differ from defaults (`src/types/admin-access.ts:49-76`, `src/models/user-models/AdminAccess.ts:40-44`).
- A staff member logged in as a client has no staff context, so every route here returns 401 or 403 (`src/models/user-models/AdminAccess.ts:59`).
- The shared API gate maps `/api/admin/form-versions` to `question_builder.view` (`src/lib/admin-access/routes.ts:25`). `/api/admin/question-structure` and `/api/admin/emission-factors/bulk-clone` fall to the `/api/admin/emission-factor` and catch-all rules (`src/lib/admin-access/routes.ts:23`, `:43`); each route repeats its own check.
- Missing rights return `{ error: "Unauthorized" }` with the status from the check, 401 when no user is signed in, otherwise 403 (`src/models/user-models/AdminAccess.ts:92-103`).
- The proxy runs first for every `/api/` path. It needs a session cookie (else 401 `{ data: {}, message: "Unauthorized", status: "error" }`) and a staff context (else 401 or 403 `Forbidden`). A path mapped to `super_admin` (the catch-all, so `question-structure`) passes for any staff member, and the route's own `question_builder.view` check then decides (`src/proxy.tsx:40-71`). A "login as" (impersonated) session never gets a staff context, so these paths answer 401 `Forbidden` for it even when the client is also staff (`src/proxy.tsx:49-52`, flag set at `src/lib/auth.ts:448`). Proxy errors use the `{data,message,status}` shape, route errors use `{error}`.
- Every route here touches global data. No `org_id` filter applies to `formdefinitions`, `formversions` or `emission_factor_values` (`_platform/data-model.md:514-563`). Audit rows are written with `orgId: null` (`src/app/api/admin/form-versions/route.ts:202`).

## Data

Table details: `_platform/data-model.md:514-563`. DDL: `migrations/2026_06_create_form_engine_tables.sql:1-21`.

**`formdefinitions`** (one row per question). `id` int auto, `code` varchar(255) required unique (`Q1`), `name` varchar(255) required, `scope` int null, `category` varchar(255) null, `isActive` boolean default true, `createdAt`, `updatedAt` (`migrations/2026_06_create_form_engine_tables.sql:1-10`). No screen or API creates, edits or deactivates a definition. Only the seed script inserts them (see Operations, seed).

**`formversions`** (one row per question and starting year). `id` int auto, `questionId` int required FK to `formdefinitions.id` ON DELETE CASCADE, `validFromYear` int required, `formSchema` JSON required, `changelog` varchar(500) null, `createdAt` timestamp default now. Unique on (`questionId`, `validFromYear`) (`migrations/2026_06_create_form_engine_tables.sql:12-21`). There is no `updatedAt`. Updates overwrite `createdAt` instead (`src/app/api/admin/form-versions/route.ts:110`).

**`emission_factor_values`** (relational copy of the factors, written here and by clone and import). Columns used: `question_code`, `context_key`, `year`, `units_json`, `created_at`, `updated_at` (`src/app/api/admin/form-versions/route.ts:182-190`). Read at runtime by `src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:33-38`.

**`formSchema` JSON** (`FormConfig`, `src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/types.ts:101-109`): `id`, `title`, `description?`, `fields[]`, `resolver?` (nested lookup tables), `emissionFactors?`, `energyConversion?`. The builder also reads `icon` (`src/app/admin/question-builder/VisualBuilder.tsx:312-318`).

Field (`types.ts:67-86`): `id`, `type` (`select`, `number`, `text`, `file`, `widget`, `airport_autocomplete`, `hidden`, `url`), `label`, `helpText?`, `placeholder?`, `disabled?`, `validation?` (`required` boolean or `{when}`, `requiredMessage`, `min`, `minMessage`, `max`, `maxMessage`, `pattern`, `patternMessage`, `types.ts:8-19`), `visibility?` (`conditions`, `resolver`, `showInEntryTable`, `hidden`, `table.columnHeaderLabel`), `options?` (`static[]` of `{value,label,group?,disabled?}`, `dependsOn`, `resolver`), `storeGroupAs?`, `resetOnChange[]`, `file?` (`accept`, `maxSize`, `maxSizeMessage`), `widget?`, `calculate?` (`operator`: add, subtract, multiply, divide, formula; `fields`; `formula`). Condition operators: `equals`, `in`, `isNotEmpty`, `notIn`, `===`, `notEquals` (`types.ts:23-27`). A real field set is in `catalog/Q1-2026.md:9-15`.

Two `emissionFactors` generations coexist (`_platform/json-shapes.md:77-86`). Made-up examples:

```json
{ "emissionFactors": { "fuel_x": { "2026": { "kwh": { "label": "kWh",
  "source": { "defra_v_1_0": { "name": "Defra v 1.0", "factor": 0.2 } } } } } } }
```
```json
{ "emission_factor": { "fuel_x": { "kwh": { "defra_v_1_0": { "label": "Defra v 1.0", "value": "0.2" } } } } }
```
Current: `emissionFactors[contextKey][year][unit].source[sourceKey].factor` (number). Legacy: `emission_factor[contextKey][unit][sourceKey].value` (string). Detection is by key presence (`VisualBuilder.tsx:45-47`, `bulk-clone/route.ts:74-75`).

Years: the UI offers 2015 to the current calendar year (`src/app/admin/question-builder/page.tsx:104`). The seed script imports 2015 and 2021-2026 only (`src/scripts/setup/seed-form-engine.ts:7`).

## Operations

### List and load a version (GET `/api/admin/form-versions?questionCode=&year=`)
- Trigger: page load and every change of question or year (`page.tsx:129-131`, `:137`).
- Inputs: `questionCode`, `year`. Both required, checked only for emptiness (`route.ts:28`).
- Rules in order: authorize. `parseInt(year)` (`:32`). Find `formdefinitions.id` by `code`. Select the `formversions` row for that question with the greatest `validFromYear <= year` (`:44-51`).
- Result: `{ schema, originalYear, isInherited }` with `isInherited = validFromYear !== year` (`:61-65`). No row gives `{ schema: null, originalYear: null, isInherited: false }` with status 200 (`:53-59`).
- Errors (JSON `{error}`): 401/403 `Unauthorized`; 400 `Missing parameters`; 404 `Question not found`; 500 `Internal Server Error` plus `console.error("GET form-versions error:")` (`:20-30`, `:41`, `:66-68`).
- Runtime uses the same selection rule (`src/services/database-form-engine/getFormSchemaForYear.ts:9-20`).

### Save a version (POST `/api/admin/form-versions`)
- Trigger: "Confirm Save" in the confirm dialog (`page.tsx:217-250`).
- Inputs: JSON `{ questionCode, targetYear, newJsonSchema }`.
- Validation: any falsy value gives 400 `Missing required fields` (`route.ts:82`). Unknown `code` gives 404 `Question not found` (`:94`). Nothing validates the schema's shape, the year range, or that the code is Q1-Q19. `targetYear` goes through `parseInt` (`:86`).
- Ordered rules, all in one transaction (`:106-211`):
  1. Look up the existing row for (`questionId`, `yearInt`) (`:99-104`).
  2. Exists: set `formSchema` and `createdAt = now`. The `changelog` is not changed (`:107-112`). Missing: insert a row with `changelog` = `Admin manually created new UI layout fork` (`:113-123`). The inserted schema is whatever the client sent, normally the inherited schema after edits.
  3. Factor sync. Take `newJsonSchema.emissionFactors || newJsonSchema.emission_factor` (`:128`). If it is an object:
     - With one or more context keys, delete `emission_factor_values` rows for (`question_code`, `year`) whose `context_key` is not in the key list. With zero keys, delete all rows for that question and year (`:130-144`).
     - For each entry that is a non-null object: in the current format pick the year key equal to `String(year)`, else the first key, and use that value as `units_json`. In the legacy format use the entry itself (`:147-161`). Skip it if empty. Otherwise count it and update or insert the row, setting `units_json` and `updated_at` (`created_at` on insert) (`:163-193`).
     - If neither key exists, no sync runs and existing rows stay.
  4. Audit through `recordAudit` (same transaction). `action` is `update` or `create`. `module` is `emission_factors`. `objectType` is `formversions`. `objectId` is the row id on update and the question id on create. `quesCode` is set. `summary` is `Updated {code} form for {year}` or `Created {year} form version for {code}`, joined with ` · {n} factor sets synced` when n > 0. `before` is the old schema (null on create), `after` the new one (`:197-210`). The actor comes from `getAdminAuditActor` (`src/models/log-models/getAuditActor.ts:47-54`).
  5. Audit rules: an `update` with no differences writes no row (the schema row is still rewritten, including `createdAt`). Both snapshots pass through `redactSensitiveFields`. The summary is cut to 500 characters. A snapshot over 256 KB (`SNAPSHOT_PREVIEW_LIMIT`) is stored as `{_truncated: true, size, changed}`, or `{_truncated: true, size}` when even that is too large. `changed_fields` is stored only when both sides exist and differ. An audit failure rolls back the whole save (`src/models/log-models/recordAudit.ts:16-28`, `:30-38`, `:51-53`, `src/utils/audit-log.ts:5`).
- After commit: `clearCacheForKeyPrefix("excel_" + code.toLowerCase() + "_")`, then `revalidatePath("/sites/[siteId]/assessment/[question]/[year]/[month]", "page")` (`route.ts:214-217`).
- Result: `{ success: true, action: "updated" | "inserted" }` (`:219`). Failure: 500 `{ error: "Internal Server Error" }` plus `console.error("POST form-versions error:")` (`:220-223`).
- Concurrency: none. The last write wins and nothing compares versions.

### Read question structure (GET `/api/admin/question-structure?ques_code=&year=`)
- Inputs: `ques_code`, `year`. Reads `src/data/question/{year}/{ques_code}.json` and returns `{ factor, units }` (`route.tsx:15-46`).
- Responses use `commonResponse`, so every error is HTTP 500 (`src/utils/response-format.tsx:25-30`): `Missing ques_code or year parameter`, `Question file not found: {ques_code}/{year}`, or the thrown error's message (`route.tsx:19-24`, `:32-35`, `:54-58`). Success returns message `ok`.
- No caller was found in `src/`. The builder page does not use it. Path parts are not sanitized (see open questions).

### Clone a year (POST `/api/admin/emission-factors/bulk-clone`), opened from the builder
Owned by the emission-factors module; it rewrites `formversions`, so it is specified here too.
- Inputs: `{ sourceYear, targetYear, questionMultipliers }`. Optional query `simulate_error=true` (`bulk-clone/route.ts:23-29`).
- Validation, in order: `emission_factors.view` (401/403 `Unauthorized access`, `:12-15`); `getAuthUser` else 401 `Unauthorized` (`:17-20`); missing or NaN years give 400 `Invalid sourceYear or targetYear` (`:31-33`); equal years give 400 `Source year and target year cannot be identical` (`:35-37`). The server does not validate multipliers (not number, zero, negative or NaN are accepted).
- Rules, one transaction over every `formdefinitions` row, with no `isActive` filter (`:39-222`). For each question:
  1. Multiplier = `Number(questionMultipliers[code])` when the key is not `undefined`, else 1.0. A JSON `null` therefore becomes 0 and zeroes every factor of that question (`:51`).
  2. Source = latest `formversions` row with `validFromYear <= sourceYear`. Skip the question if none, the schema is empty, or the JSON fails to parse (`:54-72`).
  3. Current format: for each context key take `factorData[sourceYear]` or its first key, deep-copy it, and when the multiplier is not 1.0 multiply every source's `factor` that is typeof number, rounded to 8 decimals. Store it as `factorData[targetYear]`, keeping the other year keys (`:82-102`). Legacy format: when the multiplier is not 1.0, replace each `value` with `String(round8(Number(value) * m))` if numeric (`:103-119`). `totalClonedFactors` rises by 1 per context key: in the current format only when the chosen year entry is an object (`:87`, `:101`), in the legacy format for every object context, even when unchanged (`:118`).
  4. Upsert the target `formversions` row with the whole modified schema. Update: changelog `Cloned schema & factors from {s} to {t} (multiplier: {m}x)` and `createdAt = now`. Insert: `Created new year fork by cloning from {s} (multiplier: {m}x)` (`:124-150`). An existing target schema, including admin layout edits, is overwritten entirely.
  5. Upsert `emission_factor_values` for the target year (current format: `factorData[targetYear]` or first key; legacy: the entry). It deletes nothing, unlike the POST above (`:152-195`).
  6. Clear the template cache prefix `excel_{code lowercase}_` (inside the loop, so not rolled back) and count the question (`:197-198`).
- Audit: `EF_YEAR_CLONE`, module `emission_factors`, object type `emission_factors`, object id the target year, no org. Summary: `Cloned {s} factors to {t} · {q} questions · {n} factors`, with `n` formatted `en-IN`. `before` is `{sourceYear}`. `after` has both years, both counters and the multipliers (`:202-217`).
- `simulate_error=true` throws `FORCED_TRANSACTION_ROLLBACK_TEST` after the audit, rolling everything back (`:219-221`).
- After commit: `revalidatePath` as above. Result: `{ success, message: "Successfully cloned factors from {s} to {t} across {q} questions", sourceYear, targetYear, totalClonedQuestions, totalClonedFactors }` (`:224-233`). Failure: 500 `{ error: error.message || "Failed to clone emission factors" }`, which exposes the raw message (`:234-238`).

### Seed (maintenance command `seed:form-engine`)
Command `bun run src/scripts/setup/seed-form-engine.ts` (`package.json:32`). For years 2015, 2021-2026, read every `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/{year}/*.json` (sorted by the number after `Q`; `seed-form-engine.ts:11-20`). Insert a `formdefinitions` row if the code is missing (`name` = schema `title` or the code, `scope` null, `category` null, `isActive` 1). Insert a `formversions` row with `INSERT IGNORE` and changelog `Historical import for year {year}` (`seed-form-engine.ts:7-64`). A missing year directory is skipped with a warning (`:21-24`). `setup:form-engine` points at `src/scripts/setup/setup-form-engine.ts`, which is missing from the checkout (`package.json:33`, `inventory.md:774`).

### How versions are consumed (dependency on this module)
- Assessment form config: DB schema first, else `config/questions/{year}/{Q}.json`, else `config/questions/{Q}.json`, else null (`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:35-66`). Codes starting with `C` (length <= 3) are GHG-protocol and skip the DB (`get.ts:27-30`).
- Factors: DB rows for the year are merged over the schema's own `emissionFactors` by context key. A context lacking the requested year copies the closest earlier year (`get.ts:72-98`).
- Report and question JSON: DB schema first, then the file, then `src/data/question/{year}/{Q}.json`. `emissionFactors` is then replaced by the DB result (`src/models/question-models/GetQuestionJSON.tsx:43-88`). Error `Question not found` (`:62`).
- Emission calculation reads the schema for the entry year, falling back to `src/data/question/{year}/{Q}.json` (`src/utils/questions-response/get-question-emission.tsx:21-29`).
- Excel template download uses `getFormConfig` and caches the file (`src/app/api/(user)/download-template/route.ts:47`, `:110`).

### Dependency rules the schema drives (form engine)
- `options.dependsOn` lists field ids. A dependent select with a `resolver` name reads `config.resolver[name]` and walks it by the values of the `dependsOn` fields in order. Missing any value gives `[]`. Case-insensitive fallback on keys (`.../lib/form-engine/resolvers.ts:34-124`).
- Conditional `dependsOn`: `{conditional:{field, cases:{value:[...], default:[...]}}}` picks the list by the value of one field, else `default` (`resolvers.ts:54-71`).
- Resolver `getAvailableUnits`: key = values of the resolved `dependsOn` fields joined with `.`; options = unit keys of `emissionFactors[key][year]` (label = unit label or key); case-insensitive key fallback (`resolvers.ts:127-162`). In Q1 `unit` depends on `type`, so each `type` option value must equal an `emissionFactors` context key (`catalog/Q1-2026.md:11-12`).
- `getAvailableSources`: options = source keys under the chosen unit, filtered by `applicableMonths` when the row has a month. If empty and the country is `india`, offers `exiobase_3` (`resolvers.ts:210-285`). `hasMultipleSources` is true when more than one source exists (`resolvers.ts:165-207`).
- `resetOnChange` lists fields cleared when this field changes (`catalog/Q1-2026.md:11-12`, `.../components/BulkImportGrid.tsx:990`).
- Q4 and Q19 add the CEA source for India at load time. It is not stored in the schema (`emission-factor-loader.ts:51-157`).

### Screen-side operations (no server call until Save)
- Switch tabs. Visual to Code opens a warning dialog. Code to Visual parses the editor text and, on failure, alerts `Invalid JSON format. Please fix syntax errors before switching to Visual Builder.` and stays (`page.tsx:188-210`). An empty editor switches without updating state.
- Save click. Code tab: parse the editor; on failure alert `Invalid JSON format. Please fix any syntax errors before saving.`. Visual tab: if there is no schema, alert `No layout data to save.`. Otherwise open the confirm dialog (`page.tsx:164-186`). The Save button is disabled while loading or saving (`:320`).
- Edit root fields `title`, `description`, `icon` (`VisualBuilder.tsx:49-51`, `:292-320`).
- Edit a field's `label`, `helpText` and `validation.required` (`:53-68`, `:370-397`). Reorder fields up or down; ignored at the ends (`:185-192`). Fields cannot be added, removed or retyped, and `id`, `dependsOn`, `resetOnChange` and visibility are edited only in the code tab.
- Dropdown options (only `select` fields with `options.static`; resolver-driven selects show `This dropdown is dynamically populated via a resolver. Static options cannot be edited visually.`, `:493-497`):
  - Add option. Label is required, else alert `Please provide an option name (label).`. Group defaults to `Default`. The id is `clean(group)_clean(label)`, or `clean(label)` when either part cleans to empty, falling back to `new_option_{timestamp}`. `clean` lowercases, turns runs of non `a-z0-9` into `_` and trims `_` at the ends (`:826-840`, `:125-153`).
  - Edit group or label. If the current id equals the generated id (or starts with `new_option_`), the id is regenerated. Editing the id field directly sets it as typed (`:70-123`).
  - Delete option, after the confirm `Are you sure you want to delete this option? This action cannot be undone.` (`:630-656`).
  - Auto-link to factors. Add seeds an empty entry under the new id in the emission-factor object: `{ [yearKey]: {} }` (current format, `yearKey` = first year key of the first context, else `"2026"`) or `{}` (legacy). An existing entry with the same id is replaced by the empty one without warning (`:137-150`). Rename moves the existing entry to the new key if present. Delete removes the entry and all its units (`:112-120`, `:137-150`, `:173-180`). This happens for any select field's options, not only the one tied to factors.
- Emission-factor matrix, shown only if the schema has an emission-factor object (`:507-627`):
  - Title of a context = `group › label` of the matching static option (just `label` when group is `Default`), else the key title-cased (`:551-565`). Search matches title or key, case-insensitive (`:567-570`).
  - Dropdown options also have a `Search options...` box (matches group, label or id, case-insensitive) and the id column is a text box that can be edited directly (`:405-412`, `:445-451`, `:468-474`).
  - Edit a factor. The shown value is `factor || ""`, so a stored 0 displays as blank (`:213`). Only the first source key of the unit is edited; the first year key is used in the current format. Input keeps only digits and `.`, and extra dots are merged after the first (`:222-254`). The value is stored as a string (`:241`, `:249`).
  - Add unit. A blank name does nothing, silently (`:702`). Factor = `Number(text) || 0`. Current format creates `{label: name, source: {defra_v_1_0: {name: "Defra v 1.0", factor}}}`. Legacy creates `{defra_v_1_0: {label: "Defra v 1.0", value: String(factor)}}` (`:256-272`). A name that already exists is replaced silently. The factor box in the dialog also keeps only digits and one dot (`:680-687`).
  - Delete unit, after `Are you sure you want to delete the unit {unit} from {fuel}? This action cannot be undone.` (`:717-745`). Empty list text: `No units defined for this fuel.` (`:616-618`).
- Diff for the confirm dialog: see Screens.

## Calculations

**Version selection.** Version for (question, year) = row with the largest `validFromYear` not above `year`. None gives no schema. Example: versions 2015, 2023, 2026. Year 2024 gives the 2023 row, `isInherited` true. Year 2026 gives the 2026 row, `isInherited` false. Year 2014 gives none (`route.ts:44-65`).

**Clone multiplier.** `new = round(old × multiplier × 1e8) / 1e8`, rounding half up via `Math.round` (`bulk-clone/route.ts:94`, `:111`). Example: old 0.18316, multiplier 1.025, new = 0.187739. Legacy value `"0.5"` with 1.025 gives `"0.5125"`. Multiplier exactly 1.0 copies values untouched. In the current format, a factor stored as a string (as the visual builder saves it, `VisualBuilder.tsx:241`) is skipped because only numbers are multiplied (`bulk-clone/route.ts:93`). The legacy format converts strings.

**Factor key lookup.** Key = dependency field values joined by `.`; table = `emissionFactors[key][year]` (`resolvers.ts:134-142`). Example: `type = gaseous_fuels_natural_gas`, year 2026 gives units `kwh`, `tonnes`, ... (`catalog/Q1-2026.md:27`, `:78-79`). Emission formula itself is outside this module.

**Client multiplier input.** Per question: `Number(perQuestion || global)`; NaN becomes 1.0 (`src/components/admin/CloneEfModal.tsx:74-79`).

## Screens

Access for all: `question_builder.view` (clone dialog also needs `emission_factors.view` to succeed).

### Question Builder page `/admin/question-builder`
- Header "Question Builder". Searchable question dropdown (Q1-Q19 with fixed titles, `page.tsx:107-127`) and year dropdown (2015 to current year). Defaults: Q1 and the current year (`:86-87`).
- Tabs "Visual Builder" and "Code Editor". Status chip: `Loading...`; yellow `Inherited from {originalYear}`; green `Native to {year}` (`:300-310`). Button `Save Layout` / `Saving...`.
- Visual tab: root properties, "Input Fields" list (expand a row for label, help text, "Is Required?", options), and, if factors exist, "Dynamic Data & Emission Factors" (with a sub-line `Manage the complex math formulas and dynamic units for each fuel type here.`, `:512`) with buttons "Bulk Import / Export", "Clone Year Factors" and a search box `Search by name or ID...` (`VisualBuilder.tsx:292-546`). A required/optional badge sits on each field row (`:360-362`). Empty state: `No schema loaded to edit visually.` (`:41-43`).
- Code tab: JSON editor, 600 px, with the warning `Warning: Modifying field IDs can break the backend calculation engine. Only edit labels, add options, or configure visibility rules unless you are intentionally refactoring the question architecture.` (`page.tsx:340-360`).
- No schema for the pair: editor text `// No schema found for this question yet.`, no chip (`:145-151`). Load failure (network or unreadable response): editor text `// Error fetching schema` (`:152-155`). An HTTP 4xx or 5xx with a JSON body has no `schema`, so it shows the "No schema found" state instead (`:137-151`). With no loaded schema the confirm dialog shows `Unable to generate changes summary.` (`:414-417`).
- Save success toast: `Successfully created new year fork!` (inserted) or `Successfully updated layout!` (updated), then reload. Failure toast `Error: {error}`; network failure `Failed to save layout.` (`:233-245`).

### Confirm save dialog
"Confirm Save & Review Changes". Text names the question title and year. Table of changes (Action, Property Changed, Old Value, New Value) from a client-side diff of the loaded schema against the pending one. `No changes detected.` when equal (save is still allowed). `Unable to generate changes summary.` when either side is missing (`page.tsx:363-419`). Banner when not inherited: `Warning: You are about to overwrite an existing native layout. This will permanently change historical data for {year}.` Banner when inherited: `This will automatically fork the layout and create a new, independent native timeline for {year}.` (`:420-435`). Buttons `Cancel`, `Confirm Save`.

Diff rules (`page.tsx:17-83`): compare recursively by key (arrays by index). A key only in the new side is `added`, only in the old `removed`, differing primitives (compared as strings) `modified`. Display value: `Option: {label} (under {group})` for objects with both, else `label`, else `Data Added` / `Data Removed`; a primitive added or removed value shows `Added` / `Removed` (`:54-77`). Path clean-up: strip a leading `emissionFactors > ` or `emission_factor > ` to `Emission Factor: `, drop 4-digit year nodes, drop `> source > x > factor`, drop `> defra_* > value`, rename `fields > n > options > static > m` to `Field n Dropdown Option`, `fields > n > ` to `Field n: `, replace `_` with spaces, ` > ` with ` ➔ `, then capitalize each word.

### Other dialogs
`Advanced Code Editor` (warning `Warning: Modifying the raw schema incorrectly can break the form and its underlying logic. Proceed with caution.`, buttons `Go Back`, `I Understand, Proceed`, `page.tsx:453-480`); `Delete Option`; `Add Unit to {fuel}` (fields Unit Name `e.g. gallons`, Emission Factor `e.g. 1.2345`); `Delete Unit`; `Add New Option` (Group with suggestions from existing groups, Option Name) (`VisualBuilder.tsx:630-847`).

### Clone Year Emission Factors dialog (`src/components/admin/CloneEfModal.tsx`)
Source year (default current - 1) and target year (default current), both 2015 to current. "Category Multipliers" with a Global Factor box (default `1.000`, shortcuts `1.0 (1:1 Copy)` and `+2.5%` = 1.025) that overwrites all rows, and a table of Q1-Q19 with per-question multipliers (`:44-60`, `:144-212`). Button `Clone All Factors ({s} → {t})`, `Cloning Factors...` while busy, disabled when busy or the years match (`:225-238`). Toasts: `Source year and target year cannot be identical.`; success `result.message` or `Successfully cloned emission factors!`; failure `Error: {error}` or `Failed to clone emission factors`; network `Failed to execute year clone.` (`:66-105`). On success the dialog closes and the page reloads the current schema.

The "Bulk Import / Export" dialog (`BulkEfImportModal`) belongs to the emission-factors module (`VisualBuilder.tsx:850-858`).

## Reports and exports

None owned. The change table is on-screen only. Saved schemas feed the Excel templates (`download-template/route.ts:47-110`), whose cache key is `excel_v3_{questionCode}_{year}_{methodology}_{filterCategory}_{templateFileName}_{month or none}_{currentYear}_{currentMonth}`, lowercased (`:33`). Cache layers: in-process LRU 60 MB, 30 day TTL, and Redis 30 days when `REDIS_URL` is set (`src/lib/cache/excel-template-cache.ts:6-13`, `:102`). Prefix clearing scans both (`:115-142`). Cache failures are logged and swallowed (`:139-141`).

## Edge cases and quirks

|#|Observed behavior|Cite|Verdict|
|---|---|---|---|
|1|Cache invalidation prefix `excel_q1_` never matches keys that start `excel_v3_q1_...`, so saving or cloning does not clear existing templates. They expire by month change in the key or after 30 days|`src/app/api/admin/form-versions/route.ts:214`, `bulk-clone/route.ts:197`, `download-template/route.ts:33`|FIX|
|2|Writing a form requires only the view key|`route.ts:74`|DECIDE|
|3|Failed load leaves the previous `schemaObj`, so the Visual tab and Save would write the old question's schema to the newly selected question|`page.tsx:152-156`|FIX|
|4|No race guard: out-of-order responses can show the wrong version|`page.tsx:129-158`|FIX|
|5|"Native" chip and overwrite warning derive from `isInherited`, which is false when no schema exists, so a first save shows the overwrite warning but inserts|`page.tsx:143-150`, `:420`|FIX|
|6|A question with no version cannot be started from the UI: the code tab holds a comment that fails JSON parsing. It also needs an existing `formdefinitions` row|`page.tsx:146`, `:171-174`, `route.ts:94`|DECIDE|
|7|Update keeps the old `changelog` and rewrites `createdAt`, so creation time is lost|`route.ts:110`|DECIDE|
|8|Create audit `objectId` is the question id, update uses the version id|`route.ts:201`|DECIDE|
|9|Option id rename moves the factor entry. Duplicate ids or a target key already present are not checked and silently overwrite|`VisualBuilder.tsx:112-120`, `:256-272`|FIX|
|10|Renaming an option id or deleting an option does not look at saved entries that store the old value|`VisualBuilder.tsx:155-183`|DECIDE|
|11|Visual factor edits store strings. Clone with a multiplier skips string factors in the current format|`VisualBuilder.tsx:241`, `bulk-clone/route.ts:93`|FIX|
|12|Visual editor changes only the first source and first year key. Other sources (for example CEA, or extra sources) cannot be edited visually|`VisualBuilder.tsx:199`, `:213`, `:236-241`|DECIDE|
|13|Forking keeps the inherited year key inside factors. Save sync maps `year` to the key equal to it, else the first key, so inherited-year values land under the new year|`route.ts:153-157`|KEEP|
|14|Clone overwrites the whole target-year schema (layout edits included) with no warning and no deletion of stale factor rows, while Save deletes stale rows|`bulk-clone/route.ts:131-150`, `:152-195`, `route.ts:132-144`|DECIDE|
|15|Clone includes inactive definitions. Clone accepts any multiplier, including NaN|`bulk-clone/route.ts:39-51`|DECIDE|
|16|`simulate_error` test switch is live on the clone route|`bulk-clone/route.ts:24`, `:219`|FIX|
|17|Clone error message is the raw thrown message|`bulk-clone/route.ts:236-238`|FIX|
|18|`question-structure` has no caller and builds a file path from unchecked inputs|`route.tsx:27-29`|FIX|
|19|Non-numeric `targetYear` passes the emptiness check and reaches the query as NaN, ending as 500|`route.ts:82-86`|FIX|
|20|The `emission_factor_values` delete and upsert run in the same transaction as the schema write, so a failure leaves nothing changed (KEEP). The cache clear and page revalidation happen after commit|`route.ts:106-217`|KEEP|
|21|Unit add with empty name or option add with empty label gives no feedback (unit) or an alert (option)|`VisualBuilder.tsx:702`, `:839`|FIX|
|22|`isActive` is not used when selecting a version|`getFormSchemaForYear.ts:10-17`|DECIDE|

## Open questions

1. Who creates new `formdefinitions` rows now that `setup:form-engine`'s script is missing (`package.json:33`)? Only the seed script was seen inserting them (`seed-form-engine.ts:43-51`).
2. Which cache key is intended? The v3 key may have been introduced without updating the prefix (`download-template/route.ts:29`).
3. Seed only covers 2015 and 2021-2026 (`seed-form-engine.ts:7`). For 2016-2020 the DB serves the 2015 schema, so year-specific files for those years are ignored once seeded. Intended?
4. `getFormConfig` merges DB factors over schema factors while `GetQuestionJSON` replaces them. Which is the source of truth for reports (`get.ts:80-83`, `GetQuestionJSON.tsx:65-82`)?
5. Whether `isActive` should hide a question. Not read in the four loaders read here.
6. Do admins edit labels that are also translated (`translateFormSchema`, `get.ts:121`)? How are translations kept in step?
7. Is `/api/admin/question-structure` dead? Only `codemaps/backend.md` in the repo mentions it.
8. How do existing entries behave after an option id is renamed or removed (entry shape is owned by assessment docs)?
9. Whether multiple year keys can exist inside one context for a form version, since the builder, save and clone each pick a year key differently (`VisualBuilder.tsx:199`, `route.ts:154`, `bulk-clone/route.ts:86`).
10. Real contents of `emission_factor_values.units_json` and `formSchema.fields` for each question are opaque here (`_platform/json-shapes.md:268`).

## Sources

- `src/app/admin/question-builder/{layout,page,VisualBuilder}.tsx`
- `src/app/api/admin/form-versions/route.ts`
- `src/app/api/admin/question-structure/route.tsx`
- `src/app/api/admin/emission-factors/bulk-clone/route.ts`
- `src/components/admin/CloneEfModal.tsx`
- `src/services/database-form-engine/getFormSchemaForYear.ts`
- `src/app/(user)/sites/[siteId]/assessment/_form/server/{get,emission-factor-loader}.ts`
- `src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/{resolvers,types}.ts`
- `src/models/question-models/GetQuestionJSON.tsx`, `src/utils/questions-response/get-question-emission.tsx`
- `src/lib/cache/excel-template-cache.ts`, `src/app/api/(user)/download-template/route.ts`
- `src/models/user-models/AdminAccess.ts`, `src/types/admin-access.ts`, `src/lib/admin-access/routes.ts`, `src/components/layouts/AdminLayout.tsx`
- `src/models/log-models/{recordAudit,getAuditActor}.ts`, `src/utils/audit-log.ts`, `src/utils/response-format.tsx`
- `src/scripts/setup/seed-form-engine.ts`, `package.json:32-33`, `migrations/2026_06_create_form_engine_tables.sql`
- Spec: `inventory.md`, `_platform/data-model.md`, `_platform/auth-and-permissions.md`, `_platform/json-shapes.md`, `catalog/Q1-2026.md`
