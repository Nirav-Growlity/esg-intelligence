# Calculation

Every citation is a full path relative to the product repository root, with line numbers. All numbers in worked examples are invented.

Field-level appendix (every input id, label, option list, validation) lives in [question-catalog.md](question-catalog.md). This file covers only what is computed.

## Purpose

Turn one submitted assessment row into a tCO2e figure, then roll rows up into scope, category, site, organisation and report totals. Documents the exact current behaviour, including places where the same total is computed differently.

Two code families must not be confused:

| Family | Identifier | Table | Meaning |
|---|---|---|---|
| Form question | `Q1`..`Q19` (`ques_code`) | `entries` | A form in the assessment grid. Mixes Scope 1, 2 and 3 sources. Not a GHG Protocol category number. |
| Protocol category | `C1`..`C15` (also bare `1`..`15`) | `ghg_protocol_entries` | Scope 3 category with alternative methods. `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:27-30`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:837-846`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:1033-1036` |

Routing of a code to a table: code starts with `C` and length <= 3 means `ghg_protocol_entries`, else `entries` (`src/app/api/assessment/v2/insert/route.ts:223-224`, `src/app/api/assessment/v2/update/route.ts:69-70`). A bare numeric code `1`..`15` is calculated as a category (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:839-840`) but the table rule would send it to `entries`. It never gets that far: the feature gate finds no feature for a bare number and refuses it (`src/lib/feature-access/catalog.ts:236-242`, `src/app/api/assessment/v2/insert/route.ts:62-65`).

## Actors and permissions

Full matrix: [_platform/auth-and-permissions.md](_platform/auth-and-permissions.md). Calculation-specific gates on insert and update:
- Signed-in user required, else `Unauthorized` (`src/app/api/assessment/v2/insert/route.ts:24-32`).
- Per-question feature flag must be on for the organisation, else `Feature unavailable` with status 403 (`src/app/api/assessment/v2/insert/route.ts:62-65`, `src/app/api/assessment/v2/update/route.ts:64-67`). Question to feature: C1-C15 need `ghg.scope3.protocol`; Q1-Q3 `ghg.scope1`; Q4-Q5 `ghg.scope2`; Q6-Q19 `ghg.scope3.defra` (so Q17 and Q19 gate on Scope 3 DEFRA although their config scope is 2); any other code has no feature and is always refused (`src/lib/feature-access/catalog.ts:236-242`). Bulk import also needs `ghg.bulk_import` (`src/app/api/assessment/v2/bulk-insert/route.ts:76-79`).
- Insert: the site must belong to the user's organisation, have `is_deleted = 0` (a locked site has `is_deleted = 2` and is answered as `Site not found`) and be in the user's allowed sites (`src/app/api/assessment/v2/insert/route.ts:91-108`). Update: the entry must be undeleted and in the user's organisation, and the user needs access to its site (`src/app/api/assessment/v2/update/route.ts:85-103`).
- Approval status written with the row: `review` if the user is not an org admin and the maker-checker setting is on for the organisation, otherwise `approved` (`src/app/api/assessment/v2/insert/route.ts:201-202`, `src/app/api/assessment/v2/update/route.ts:239-240`).
- Approval filtering depends on the read path. See D6 and the approval example below (src/db/database.tsx:40, src/lib/maker-checker/predicate.ts:12).

## Data

Entities in [_platform/data-model.md](_platform/data-model.md). Calculation touches:
- `entries` and `ghg_protocol_entries`: `emission` (decimal as text, tCO2e), `info` (JSON payload including the factor used), `scope`, `ques_code`, `entry_month`, `entry_year` (strings), `site_id`, `org_id`, `approval_status`, `is_deleted`, `entries_parent_id` on `entries` only (`src/db/db-types.ts:841-868`, `src/db/db-types.ts:1243-1269`).
- `emission_factor_values(question_code, year, context_key, units_json)`: units_json shape `{unit: {label, source:{key:{name,factor}}}}` or legacy `{unit:{label,factor}}` (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:25-47`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:681-745`).
- `exceptional_emission_factors`: CEA rows, see CEA section.
- `site_fuel_cv_overrides`: per site, fuel and unit custom calorific values (`src/models/energy-models/siteFuelCVOverrides.ts`, used at `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:79`).
- `esg_site_snapshots`, `org_intensity_metrics`: snapshot and intensity pipeline.
- Stored payload keys written by every calculation: `emissionFactor`, `emissionSource`, `emissionSourceLabel`, `emissions`, `unitLabel`, plus `energy` for Q1/Q4/Q5/Q19 (`src/app/api/assessment/v2/insert/route.ts:188-199`).

Unit convention: factors are kg CO2e per unit; emission = quantity x factor / 1000 gives tCO2e. Exceptions are flagged per section.

## Operations

### Calculate on insert
Trigger: POST `/api/assessment/v2/insert` (`src/app/api/assessment/v2/insert/route.ts:22`).
1. Require siteId, month, year, questionCode, formPayload, else `Missing required fields` (`src/app/api/assessment/v2/insert/route.ts:54-60`).
2. Feature gate (`src/app/api/assessment/v2/insert/route.ts:62-65`), valid month/year else `Invalid month or year provided` 400 (`src/app/api/assessment/v2/insert/route.ts:67-74`), future period else `Cannot add future data` 400 (`src/app/api/assessment/v2/insert/route.ts:76-83`).
3. Site ownership and access (`src/app/api/assessment/v2/insert/route.ts:85-108`). Question must exist in `questions` else `Question not found` (`src/app/api/assessment/v2/insert/route.ts:134-146`).
4. Load form config for the year with the entry month (CEA depends on month) else `Form config not found` (`src/app/api/assessment/v2/insert/route.ts:148-160`).
5. Validate payload against the form engine; failure returns `Validation failed: <messages>` (`src/app/api/assessment/v2/insert/route.ts:163-178`).
6. Calculate (`calculateEmission`, dispatcher `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:792-848`), store `emission = emissions.toString()` unrounded (`src/app/api/assessment/v2/insert/route.ts:215`).
7. Side rows, calculated before the transaction and inserted in the same transaction (`src/app/api/assessment/v2/insert/route.ts:363-417`):
   - Q4 with feature `ghg.scope3.defra` on: auto-create a Q17 row using Q4's `type`, `unit`, `consumption`; remark defaults to `Auto-generated from Q4 Purchased Electricity`; linked by `entries_parent_id`; a calculation failure only skips Q17 (`src/app/api/assessment/v2/insert/route.ts:237-303`). The Q17 payload carries no `emissionSource`, so Q17 takes the first source key of its own factor entry, never the source chosen on the Q4 row; its stored source falls back to `System` (`src/app/api/assessment/v2/insert/route.ts:254-259,272-273`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:428-432,709`). An organisation without the Scope 3 DEFRA feature gets no Q17 row (`src/app/api/assessment/v2/insert/route.ts:237`).
   - Any row with `return_flight = "yes"` plus origin and destination airport: second row with airports swapped, `return_flight="no"`, remark suffixed ` (Return Flight)` or just `Return Flight`; failure only skips it (`src/app/api/assessment/v2/insert/route.ts:305-360`). Update and bulk import never create return rows (`return_flight` appears under `src/app/api/assessment/v2` only at `src/app/api/assessment/v2/insert/route.ts:307-314`), and editing one row later does not change the other.

### Recalculate on update
Trigger: POST `/api/assessment/v2/update` (`src/app/api/assessment/v2/update/route.ts`).
1. Entry must exist, be in the user's organisation and match the code, else `Entry not found` (`src/app/api/assessment/v2/update/route.ts:89-99`). Review lock check returns 409 (`src/app/api/assessment/v2/update/route.ts:105-108`).
2. Config is loaded with the stored entry month but the request's `year` (`src/app/api/assessment/v2/update/route.ts:150-154`). The route does not re-check month validity or future dates, and the period of the row never changes on update.
3. The payload is validated by the form engine without a catch (`src/app/api/assessment/v2/update/route.ts:163-169`); a failure ends in the generic `Error updating assessment` (`src/app/api/assessment/v2/update/route.ts:454-460`), unlike insert's `Validation failed: ...`.
4. Selected and unit-like fields plus `emissionFactor`, `emissionSource`, `emissionSourceLabel`, `unit`, `unitLabel` are copied from the stored payload over the new payload before calculating (`src/app/api/assessment/v2/update/route.ts:171-178`, `src/app/api/assessment/v2/update/route.ts:469-513`). Effect: factor pinning, see D4 and D15. The factor lookup uses the request `year` (`src/app/api/assessment/v2/update/route.ts:171-179`), so a body year that differs from the stored `entry_year` prices the row with that year's factors while the stored period stays. The stored `info` keeps the submitted answers (`src/app/api/assessment/v2/update/route.ts:182-191`), so where the factor is re-resolved (Q12-Q18, C1-C15) a changed `type` or select is priced with the stored value but saved as the new one.
5. If nothing changed (answers, emission, factor) and status is `approved`, return success without writing (`src/app/api/assessment/v2/update/route.ts:227-237`). Otherwise status is reset as on insert and approval fields are cleared (`src/app/api/assessment/v2/update/route.ts:239-250`).
6. Q4 and Q17 are kept in sync both ways: Q4 edit recalculates its child Q17; Q17 edit recalculates its parent Q4 using the shared type, unit, consumption (`src/app/api/assessment/v2/update/route.ts:274-370`, write `src/app/api/assessment/v2/update/route.ts:408-444`). The paired row is rewritten only when its own payload changed (`src/app/api/assessment/v2/update/route.ts:352-364`), takes the same approval status as the edited row (`src/app/api/assessment/v2/update/route.ts:415`), and its calculation payload is layered with its stored select and unit values like the main row (`src/app/api/assessment/v2/update/route.ts:332-341`).

### Bulk import

Trigger: POST `/api/assessment/v2/bulk-insert` (`src/app/api/assessment/v2/bulk-insert/route.ts:32`).
1. Signed-in user, else `Unauthorized` (`src/app/api/assessment/v2/bulk-insert/route.ts:34-42`). `importId`, when sent, must be a UUID, else `Invalid importId` 400 (`src/app/api/assessment/v2/bulk-insert/route.ts:55-59`). siteId, month, year, questionCode and a non-empty `entries` array are required, else `Missing required fields or invalid entries array` (`src/app/api/assessment/v2/bulk-insert/route.ts:61-74`).
2. Feature gate needs both `ghg.bulk_import` and the question's feature, else `Feature unavailable` 403 (`src/app/api/assessment/v2/bulk-insert/route.ts:76-79`). The request month and year must be valid and not in the future (`src/app/api/assessment/v2/bulk-insert/route.ts:81-97`). Rows may carry their own `month`/`year` (or `_month`/`_year`) that override the request (`src/app/api/assessment/v2/bulk-insert/route.ts:206-207,282-283`); this route does not date-check those. Optional `rowIndices` must hold one number per entry, else `Invalid rowIndices array` (`src/app/api/assessment/v2/bulk-insert/route.ts:99-112`).
3. Site ownership and access as on insert (`src/app/api/assessment/v2/bulk-insert/route.ts:114-137`). The question must exist and its `scope` is copied to every row (`src/app/api/assessment/v2/bulk-insert/route.ts:139-151`). Config is loaded with `isBulkImport: true`, so every month's CEA factor is offered (`src/app/api/assessment/v2/bulk-insert/route.ts:153-165`).
4. Every row is validated against the form engine for its own period before anything is calculated or written. Any failure returns all row errors with message `N entry failed validation` or `N entries failed validation` and writes nothing (`src/app/api/assessment/v2/bulk-insert/route.ts:203-263`).
5. Each row is calculated (`src/app/api/assessment/v2/bulk-insert/route.ts:265-313`). The first calculation error stops the whole request with message `Emission calculation failed` and that row's reason (`src/app/api/assessment/v2/bulk-insert/route.ts:297-313`). Stored payload: factor, source, source label, emissions, unit label, plus `energy` only when the calculation returned one (`src/app/api/assessment/v2/bulk-insert/route.ts:315-323`). `emission` is `emissions.toString()`, `file_url` is null and approval status follows the insert rule (`src/app/api/assessment/v2/bulk-insert/route.ts:276-277,339-342`).
6. Q4 with `ghg.scope3.defra` on: every row also gets a Q17 row, calculated from Q17's own config for the row's period with no `emissionSource` (first source) and the same remark default as insert; a failure only skips that Q17 (`src/app/api/assessment/v2/bulk-insert/route.ts:170-189,348-409`). Return-flight rows are not created.
7. All rows, Q17 rows and audit rows are written in one transaction under the shared import id; any failure rolls back the whole batch (`src/app/api/assessment/v2/bulk-insert/route.ts:414-428`).

### Approval and rollup example

Default query instance `db` appends an approval predicate to every Kysely select on `entries`, `ghg_protocol_entries` and `esg_data_management_question_values`. `workflowDb` (review queues, maker views, lookups before a write) does not (`src/db/database.tsx:40-45`, `src/lib/maker-checker/registry.ts:5-12`). The predicate keeps a row when `approval_status = 'approved'` or when its organisation has `maker_checker_enabled` off (`src/lib/maker-checker/predicate.ts:6-18`); governed tables joined in a query are filtered inside the join condition (`src/lib/maker-checker/plugin.ts:31-52`). With the setting on, rows in `review` or `rejected` are therefore hidden from every `db` read, including the maker's own dashboard and report; with it off all statuses are visible.

Filtered surfaces (all use `db`): the server dashboard (`src/models/summary-models/GetGHGDashboardData.ts:82-115`), `/api/ghg-dashboard` (`src/app/api/ghg-dashboard/route.ts:49-90`), the report summary and its client-ready compaction (`src/models/report-models/GetReportSummary.tsx:48-75,122-147`). The plugin rewrites Kysely selects only, so the raw SQL monthly sums are not filtered: `src/models/summary-models/GetSummary.tsx:7-43` and `src/models/summary-models/GetScopeWiseSummary.tsx:15-120`. Both instances also hide rows of locked sites (`is_deleted = 2`), again only for Kysely selects (`src/db/database.tsx:41-42`, `src/lib/site-lock/plugin.ts:20-26,33-35,91`).

Example (invented): one site and month with 3 tCO2e approved, 2 in review and 1 rejected. Maker-checker on: dashboard, `/api/ghg-dashboard` and report show 3. Maker-checker off: 6. The raw monthly sum shows 6 either way.

### Roll up totals
See Calculations, Aggregation. No write; read paths only.

## Calculations

### Factor resolution (all Q codes using the generic path)
1. If `payload.emissionFactor` is already present and non-empty, use it directly with stored source, label and unitLabel (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:229-240`). Only the generic path does this: Q1-Q11 and Q19 (Q1-Q9 through `calculateBasicEmission`, Q10 and Q11 through `resolveEmissionFactor`, Q4, Q5 and Q19 through `calculateElectricityEnergy`). Q12-Q18 and C1-C15 look the factor up afresh on every save.
2. Else require `unit` (`Unit must be selected for emission calculation`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:245-247`), find the unit field's `options.dependsOn` (`Unit field dependencies not found in configuration`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:249-256`), resolve conditional depends-on (`src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:54-71`).
3. Context key = values of the depends-on fields, falsy values dropped, joined with `.` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:259-262`). Empty key: `Required fields for emission factor key are missing` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:264-266`).
4. Lookup `emissionFactors[key][year][unit]`; missing: `Emission factor not found for provided inputs` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:268-279`).
5. Source pick (`pickFactorAndSource`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:681-745`): if the entry has `source` map, use the requested source key; if not a key, match case-insensitively on `name` or `label` (bulk import sends names, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:696-707`); no request means the first key in the map (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:709`); unknown source throws `Emission source not found for provided inputs` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:711-720`). No source map but inline `factor` is used with source `null` and label `-` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:730-737`).
6. Year fallback when building the config: database rows are loaded only for the entry year (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:33-38`) and replace the static JSON's same-key context as a whole (`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:80-83`). Afterwards, for any context whose merged object has no bucket for the entry year, the nearest earlier year bucket is copied in (`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:85-98`). In practice only contexts that exist solely in the static JSON can be affected. A config exists only for years that have a folder under `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/` (2015-2026 for Q9) or a database form schema; any other year gets `Form config not found` (`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:35-66`, `src/app/api/assessment/v2/insert/route.ts:154-160`).

### Per-question calculations (Q1-Q19)

Dispatcher cases: `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:805-836`. The context-key and field lists below come from the 2026 form configs in `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/`. The 2026 files carry no `title` or `scope` for Q6, Q7 and Q8, so their names come from the seed migration (`migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:102-118`) and their scope from the database (see Open questions). Scope is the `scope` column of `questions` copied to the row at insert (`src/app/api/assessment/v2/insert/route.ts:209`); the JSON `scope` is shown for reference only.

Common: no rounding anywhere in calculation. Result is a JS double, stored via `toString()`. Display rounding is in Reports.

#### Q1 Stationary Combustion (Scope 1)
- Context key: `type` (fuel, e.g. `gaseous_fuels_natural_gas`). `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q1.json:5,280-282`.
- Inputs: `type`, `unit`, `consumption`. Units seen in code: `tonnes, litres, cubic_metres, kg, kwh_net_cv, kwh_gross_cv, kwh, gj` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:70-71`).
- Formula: `consumption x factor / 1000` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:319`). Negative or NaN: throw `Consumption cannot be negative` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:315-317`). Missing consumption is treated as 0 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:313`).
- Energy (extra, same call): skipped if type, unit or consumption is falsy (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:59-61`) or consumption negative (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:65-67`). Physical units: net and gross GJ via site custom CV when one exists else the 2025 fuel property table (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:75-104`, `src/utils/energyCalculator.ts:41-198`, `src/utils/energyCalculator.ts:241-289`); stored `energy_gj` is the net value. Energy units: net only, `kwh` or `kwh_net_cv` x 0.0036, `gj` x 1 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:105-121`, `src/utils/energyCalculator.ts:109-171`). Energy rounded to 3 decimals (`src/utils/energyCalculator.ts:194-197`).
- Fallbacks: source defaults to first source key; no energy result leaves `energy: null`.
- Examples:
  - E1 (normal): natural gas, `kwh_net_cv`, 12,000, factor 0.18293 -> 12,000 x 0.18293 / 1000 = 2.19516 t. Energy 12,000 x 0.0036 = 43.2 GJ.
  - E2 (edge, zero): consumption 0 -> emission 0; energy block skipped because 0 is falsy (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:59`), so no `energy` key is stored.
  - E3 (custom CV): diesel, `litres`, 500, factor 2.55 -> 1.275 t. Site override net 9.8 kWh/litre: 500 x 9.8 x 0.0036 = 17.64 GJ; gross is null when override has no gross (`src/utils/energyCalculator.ts:270-286`). The 0.0036 factor applies only to `litres` and `kg` (override entered in kWh per unit); for `tonnes` and `cubic_metres` the override is GJ per unit and is multiplied by 1; the energy units `kwh_net_cv`, `kwh_gross_cv`, `kwh` and `gj` ignore overrides (`src/utils/energyCalculator.ts:260-270`).
  - E4 (edge, negative): consumption -5 -> error `Consumption cannot be negative`, nothing stored.

#### Q2 Mobile Combustion (Scope 1)
- Key: `type`. Inputs: `type`, `unit`, `consumption`. Basic path (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:810-813`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:290-328`). `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q2.json:310`.
- Example E1: petrol, `litres`, 40, factor 2.1 -> 84 kg -> 0.084 t.
- Example E2 (edge): unit empty -> `Unit must be selected for emission calculation`.
- Example E3: 0.5 litres at factor 2.1 -> 0.001050 t (no rounding, stored as 0.00105).

#### Q3 Fugitive Emissions (Scope 1)
- Key: `type` (refrigerant gas). Inputs `type`, `unit`, `consumption`. Basic path. `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q3.json:860`.
- Example E1: gas X, `kg`, 2, factor 2088 -> 4,176 kg -> 4.176 t.
- Example E2 (edge): type present but no matching context in the year -> `Emission factor not found for provided inputs`.
- Example E3: 0.25 kg at 2088 -> 0.522 t.

#### Q4 Imported Electricity (Scope 2)
- Key: `type` only (country context, e.g. `country_india`); the unit field depends on `type` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q4.json:1151-1153`) and `unit` then picks the bucket inside that context; a second dependsOn on `type` and `unit` sits at `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q4.json:1170-1173`..
- Formula: generic emission via `calculateElectricityEnergy` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:751-789`); energy = kWh x 0.0036 only when `unit === "kwh"` and consumption is truthy and non-negative (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:766-777`), unrounded, `cv_factor_used` 0.0036.
- Sources: all DB sources for the country; for India a `cea` source is injected when a CEA row covers the entry month (see CEA).
- Side effect: creates a Q17 companion row on insert when `ghg.scope3.defra` is on (see Q17); bulk import does the same.
- Examples:
  - E1: India, `kwh`, 10,000, Apr 2024, CEA factor 0.7 -> 7.0 t; energy 36 GJ.
  - E2 (edge, no energy): unit `mwh`, 10 -> emission uses the `mwh` factor, `energy` absent (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:766`).
  - E3 (edge, zero month): consumption 0 -> 0 t; entry still stored. Roll-ups include it as 0.

#### Q5 Imported Energy: heat, steam, cooling (Scope 2)
- Key: `type`. Seed name Purchased Heat and Steam (`migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:96-100`). Same code as Q4 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:814-817`). `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q5.json:1372`.
- Example E1: steam, `kwh`, 800, factor 0.2 -> 0.16 t; energy 2.88 GJ.
- Example E2: unit `gj` -> emission only, no `energy` (energy only for `kwh`).
- Example E3: 1 kWh at 0.2 -> 0.0002 t.

#### Q6 Water supply

Scope is the question record's `scope`, which is not in config; the slug resolver lists Q6 under scope-3 (`src/utils/ghg-slug-resolver.ts:21`). Seed name Water Supply (`migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:102-106`); the slug resolver labels Q6 differently (see Open questions).
- Key: `type` = `cubic_meters_water_supply`, the only option (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q6.json:3-21`). Units in the 2026 file: `cubic_meters` (factor 0.1913) and `million_litres` (191.30156) (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q6.json:70-92`). Basic path (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:810-813`): the named or first source gives a factor in kgCO2e per unit and emission = `consumption x factor / 1000` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:313-319`). The form has no `min` on consumption (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q6.json:36-44`), so only the calculation rejects negatives (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:315-317`). Field list: [question-catalog.md](question-catalog.md#q6).
- E1: 120 m3 x 0.149 / 1000 = 0.01788 t.
- E2: 0.5 m3 x 0.2 / 1000 = 0.0001 t.
- E3: 2 `million_litres` x 191 / 1000 = 0.382 t.
- E4 (edge): consumption as an empty string becomes 0 in the calculation (`Number("")`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:313`), giving 0 t; required-field validation is separate.


#### Q7 Water treatment

Scope is the question record's `scope`, not in config; the slug resolver lists Q7 under scope-3 (`src/utils/ghg-slug-resolver.ts:22`). Seed name Water Treatment (`migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:108-112`); the slug resolver labels Q7 differently (see Open questions).
- Key: `type` = `million_litres_cubic_meters`, the only option (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q7.json:3-22`). Units: `cubic_metres` (note the spelling, factor 0.17088) and `million_litres` (170.87549) (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q7.json:74-95`). Basic path (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:811`), `consumption x factor / 1000` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:313-319`). No form `min` on consumption (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q7.json:39-47`). Field list: [question-catalog.md](question-catalog.md#q7).
- E1: 80 m3 x 0.272 / 1000 = 0.02176 t.
- E2: 5 m3 x 0.4 / 1000 = 0.002 t.
- E3: 2 `million_litres` x 170 / 1000 = 0.34 t.
- E4 (edge): -1 m3 with a valid factor -> `Consumption cannot be negative` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:315-317`).


#### Q8 Purchased goods, with loop (Scope 3 in navigation, `src/utils/ghg-slug-resolver.ts:23`; seed name Purchased Goods, `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:114-118`)
- Key: `type.loop` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q8.json:2100-2120`). Basic path.
- Example E1: material M, closed loop, `tonnes`, 2, factor 1850 -> 3.7 t.
- Example E2 (edge): `loop` empty -> falsy dropped, key becomes `type` only. If that context lacks the requested unit and year, expect `Emission factor not found for provided inputs` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:259-279`).
- Example E3: 0.004 tonnes at 1850 -> 0.0074 t.

#### Q9 Waste Disposal (Scope 3)
- Key: `type.loop` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q9.json:266-284`). Has its own wrapper that calls the basic path (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:129-139`).
- Example E1: waste W, `tonnes`, 3, factor 21.3 -> 0.0639 t.
- Example E2 (edge, no config): entry year 2027 -> there is no `2027/Q9.json` and no unversioned `Q9.json`, so unless a database form schema exists insert answers `Form config not found` (`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:35-66`, `src/app/api/assessment/v2/insert/route.ts:154-160`). The year fallback in Factor resolution step 6 only works inside an existing config, for a static-JSON context that has no bucket for the entry year.
- Example E3: 0.5 tonnes at 21.3 -> 0.01065 t.

#### Q10 Business Travel, Air (Scope 3)
- Key: `type.class.air_type` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q10.json:52-95`).
- Quantity: `consumption` if present (including 0), else `no_of_passenger x (travel || kilo_meters_travelled)` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:156-163`). Negative or NaN throws (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:165-167`). Emission = quantity x factor / 1000 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:169`).
- Examples:
  - E1: 3 passengers x 1,200 km at 0.15 -> 3,600 x 0.15 / 1000 = 0.54 t.
  - E2 (edge): `consumption` = 0 with passengers and distance also given -> 0 t, because 0 is not null (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:158-163`).
  - E3 (return flight): same row with `return_flight=yes` stores a second 0.54 t row (airports swapped), total 1.08 t when both `origin_airport` and `destination_airport` are filled (`src/app/api/assessment/v2/insert/route.ts:305-360`); the second row is calculated by the same Q10 rule with the airports swapped and is not linked to the first.

#### Q11 Business Travel, Sea (Scope 3)
- Key: `type`. Quantity: `no_of_passenger x travel`; `consumption` is ignored (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:195-197`).
- Example E1: 10 x 200 km at 0.019 -> 38 kg -> 0.038 t.
- Example E2 (edge): passengers blank -> 0 -> 0 t.
- Example E3: 1 x 0.5 km -> 0.0000095 t.

#### Q12 Business Travel, Land (Scope 3)
- Key: fuel `type`, then `unit`, not the unit field's dependsOn (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:469-474`). Unit `passenger_km`: passengers x travel, else `consumption` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:487-495`). Only `< 0` is checked (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:497-499`). Missing type: `Fuel type must be selected for emission calculation`; missing factor: `Emission factor not found for fuel type: <type>` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:469-477`).
- Example E1: `passenger_km`, 2 x 50 at 0.17 -> 100 x 0.17 / 1000 = 0.017 t.
- Example E2: `km`, consumption 50 -> 0.0085 t.
- Example E3 (edge): `consumption` non-numeric string -> `Number()` gives NaN, the `< 0` test is false, result NaN stored as `"NaN"`; form validation is expected to stop this (open question).

#### Q13 Freighting goods (Scope 3; config title Freighting Goods, seed name Upstream Activities, `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:144-148`)
- Shared handler (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:824-826`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:330-402`). Key from conditional dependsOn: vans `type.fuel_type.class`, freight flights `type.class.air_type`, others `type.class` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:184-210`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:180-206`, comment `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:350-354`). Source read from `payload.emissionSource` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:339`), although the Q13 config lists a field named `source` in `resetOnChange` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:215`; open question). No stored-factor reuse and no negative check. Missing factor: `Emission factor not found for key="<key>", year="<year>", unit="<unit>"` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:363-380`).
- Quantity: unit `tonne.km` or `tonne_km`: `(tonnes || no_of_tonne) x (distance || travel)`; other units: distance only (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:388-393`).
- Examples:
  - E1: `tonne.km`, 20 t x 150 km at 0.1 -> 3,000 x 0.1 / 1000 = 0.3 t.
  - E2: `km`, 150 at 0.1 -> 0.015 t (weight ignored).
  - E3 (edge): unit `tonne_km` with distance 0 -> 0 t.

#### Q14 Hotel Stay (Scope 3)
- Key: country `type`; unit forced to `hotel_stay` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:651-655`). Rooms and nights must be > 0 else `Number of rooms must be greater than 0` / `Number of nights must be greater than 0` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:643-649`). Emission = rooms x nights x factor / 1000 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:669-670`). Missing country: `Country must be selected for emission calculation`; missing factor: `Emission factor not found for country: <country>` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:639-659`).
- Example E1: 4 rooms x 3 nights at 31.1 -> 12 x 31.1 / 1000 = 0.3732 t.
- Example E2 (edge): 0 nights -> error.
- Example E3: 1 x 1 at 31.1 -> 0.0311 t.

#### Q15 Food Consumption (Scope 3)
- Key: `type`. `consumption` must be non-null and >= 0 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:527-529`). Emission = consumption x factor / 1000 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:553`). A debug `console.log` runs on every call (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:544-550`). Missing type: `Food type must be selected for emission calculation`; missing factor: `Emission factor not found for food type: <type>` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:523-535`).
- Example E1: 250 at 1.9 -> 0.475 t.
- Example E2 (edge): consumption null or missing -> `Consumption cannot be negative` (message is misleading for null).
- Example E3: 0 -> 0 t.

#### Q16 Employee Commute (Scope 3)
- Key: `type.air_type` or for `cars_by_size` `type.class.air_type` (field names `class` = fuel, `air_type` = vehicle; `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:573-592`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json:100-135`). Source read from `payload.source`, not `emissionSource` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:581`).
- Quantity: `passenger_km` = passengers x travel, else `consumption` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:607-615`). No negative check. Does not reuse a stored factor (no step 1 of Factor resolution).
- Example E1: `passenger_km`, 4 x 30 at 0.17 -> 120 x 0.17 / 1000 = 0.0204 t.
- Example E2: `km`, consumption 30 -> 0.0051 t.
- Example E3 (edge): negative consumption -10 -> -0.0017 t, because the calculation has no check. The form config sets `min: 0` on `consumption` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json:155`), so the value reaches the calculation only if form validation is bypassed or changed. Missing factor: `Emission factor not found for provided inputs` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:596-598`).

#### Q17 Transmission and Distribution Loss (Scope 2 in config, Scope 3 per code comment)
- Key: `type` = country (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:416-427`). Emission = consumption x factor / 1000; `consumption < 0` throws (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:435-440`). Missing country: `Country must be selected for emission calculation`; no factor for the country and unit: `Emission factor not found for country: <country>` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:418-427`). The source comes from `emissionSource`; the auto-created row passes none, so the first source is used (see Operations). Config scope is 2 (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q17.json:3`) while the slug resolver lists Q17 under scope-3 as End-of-Life Treatment (`src/utils/ghg-slug-resolver.ts:32`); the seed name is Transmission & Distribution Loss (`migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:168-172`).
- Normally created only by Q4 (see Operations); the user cannot choose another type there.
- Examples:
  - E1: auto from E1 of Q4: 10,000 kWh, factor 0.08 -> 0.8 t.
  - E2 (edge): Q4 country has no Q17 factor -> calculation throws, caught, Q17 skipped, Q4 saved alone (`src/app/api/assessment/v2/insert/route.ts:300-302`).
  - E3: Q4 edited from 10,000 to 12,500 -> Q17 recalculated to 1.0 t in the same transaction (`src/app/api/assessment/v2/update/route.ts:322-341`).

#### Q18 Freighting goods

Scope 3 (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:4`, `src/utils/ghg-slug-resolver.ts:33`). Config title Freighting goods (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:5`); seed name Downstream Activities (`migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:174-178`). Shares the Q13 handler (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:824-826`). Key from the unit field's conditional dependsOn: vans `type.fuel_type.class`, freight flights `type.class.air_type`, otherwise `type.class` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:180-206`). Source from `payload.emissionSource` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:339`). Quantity: tonne-distance units (`tonne.km`, `tonne_km`) use `(tonnes || no_of_tonne) x (distance || travel)`, other units use distance only (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:388-393`); emission = quantity x factor / 1000. No stored-factor reuse, no negative check; missing factor message as for Q13 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:363-380`). Field list: [question-catalog.md](question-catalog.md#q18).

- E1: 4 tonnes x 50 km x 0.2 / 1000 = 0.04 t (`tonne_km`).
- E2: 2.5 tonnes x 120 km x 0.3 / 1000 = 0.09 t.
- E3 (edge): `tonne_km` with both weight inputs 0 and 30 km at 0.4 -> 0 t.


#### Q19 Renewable Electricity, Avoided Emission (Scope 2 in config)
- Key `type` then `unit`. Same code as Q4 including 0.0036 energy (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:816-817`). Value is positive and is treated as avoided, not subtracted.
- Feature gate is `ghg.scope3.defra` although the config scope is 2 (`src/lib/feature-access/catalog.ts:241`). Stored-factor reuse on update works as for Q4. CEA injection also applies (uses Q4 rows, see CEA).
- Avoided emission, kept out of every total: server dashboard (`src/models/summary-models/GetGHGDashboardData.ts:222`; charted only as a Scope 2 monthly series, `src/models/summary-models/GetGHGDashboardData.ts:265-270`), `/api/ghg-dashboard` (`src/app/api/ghg-dashboard/route.ts:155,185-190`), report summary where Q19 rows add up to `avoided_emission` (`src/models/report-models/GetReportSummary.tsx:407-410`), entries totals (`src/models/entries-models/get.ts:310-322`), ESG environment dashboard (`src/app/api/esg-dashboard/environmental/environment/route.ts:347`), monthly source breakdown (`src/models/summary-models/monthly-ghg-source.ts:123`), client-ready report (`src/server/pptx/ghg-client-ready-report.ts:538`, `src/server/docx/ghg-client-ready-docx-summary.ts:137-140`) and the scope breakdown table (`src/components/summary/ScopeBreakdownTable.tsx:16-21`). The raw SQL monthly sums include it (D2). The dashboard payload has no avoided total field.
- Example E1: 5,000 kWh at 0.7 -> 3.5 t avoided; energy 18 GJ.
- Example E2 (edge): unit `mwh` -> emission only.
- Example E3: 0 kWh -> 0 t avoided.

### Protocol categories C1-C15 (table `ghg_protocol_entries`)

Selection: `payload.methodology` picks a branch; unknown or missing methodology returns emissions 0 with no error (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:147,226,274,369,414,513,584,629,734,767,810,884,928,974,1027`). Dispatcher uses upper-cased code and returns 0 for an unknown code (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:1038-1042`). Methodology values carry a `_method` suffix, for example `average_data_method`, `spend_based_method`, `lesor_specific_method` (the table below drops it). A code that starts with `C` but is not C1-C15 (for example `C16`) is still treated as a category and returns 0 silently (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:839-843`); any other unknown code throws `Emission calculation not implemented for question code: <code>` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:845`). Factor not found here reads `Emission factor not found for key: <key>` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:51-54`). Factor lookup (`resolveFactorInternal`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:14-66`) differs from the Q path: no stored-factor reuse, source is `payload.source`, and a missing factor value becomes 0 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:61`).

| Cat | Branch (methodology) | Formula (t) | Cite |
|---|---|---|---|
| C1 | average_data | quantity x resolved factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:75-87` |
| C1 | hybrid | qty x (partial + average factor) / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:88-99` |
| C1 | spend_based | value x fx (default 1) x factor / 1000; manual factor wins over DB | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:100-136` |
| C1 | supplier_specific | qty x PCF / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:137-146` |
| C2 | average_product | qty x factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:156-165` |
| C2 | average_spend | value x fx x factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:166-201` |
| C2 | hybrid | (supplier emissions x portion + secondary x portion) / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:202-215` |
| C2 | supplier_specific | qty x cradle-to-gate factor, **no /1000** | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:216-225` |
| C3 | average_data | qty x factor / 1000; DB factor replaces manual if found, silent fallback to manual | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:235-262` |
| C3 | supplier_specific | qty x ef / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:263-273` |
| C4 | distance | factor x distance x (tonnes if tonne.km else 1) / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:283-299` |
| C4 | fuel_based | fuel x factor / 1000, silent manual fallback | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:300-324` |
| C4 | spend_based | value x factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:325-337` |
| C4 | site_specific | (S1 + S2) x (company volume / total volume, default total 1) / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:338-354` |
| C4 | average_data | volume x duration x ef / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:355-368` |
| C5 | average_data | qty x treatment share (default 1, a fraction) x factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:378-388` |
| C5 | supplier_specific | (S1 waste + S2 waste) / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:389-399` |
| C5 | waste_type_specific / waste_specific | qty x factor / 1000, key `ws_type.ws_loop` | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:400-413` |
| C6 | distance | air: factor x (travel x passengers default 1) / 1000; sea and land and hotel similar; hotel rooms x nights default 1 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:423-467` |
| C6 | fuel_based | fuel x factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:468-493` |
| C6 | spend_based | value x factor / 1000, key `country.product_name` | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:494-512` |
| C7 | average_data | monthly passenger distance x factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:522-535` |
| C7 | distance | factor x (consumption or travel; x passengers when passenger_km) / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:537-557` |
| C7 | fuel_based | fuel x factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:558-583` |
| C8 | asset_specific | (S1 + S2) / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:593-603` |
| C8 | average_data | floor area x factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:604-613` |
| C8 | lessor_specific (`lesor_specific_method`) | (S1 + S2) x share% / 100 / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:614-628` |
| C9 | distance | factor x distance x tonnes (only for unit `tonne.km`, tonnes default 1) / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:638-658` |
| C9 | spend, fuel, site_specific, average_data | as C4 equivalents | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:659-733` |
| C10 | average_data | qty processed x factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:743-752` |
| C10 | site_specific | (elec + fuel + waste qty x ef) / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:753-766` |
| C11 | average_data | units x annual energy x lifetime x ef / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:776-787` |
| C11 | direct_use_phase_emissions | same, lifetime default 1 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:788-799` |
| C11 | indirect_use_phase | units x ef / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:800-809` |
| C12 | average_data | qty x weight x (sum of share x ef) / 100 / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:819-838` |
| C12 | material_composition | qty x weight x weighted ef / 100 / 1000; falls back to "a/b/c" strings | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:839-861` |
| C12 | supplier_specific | cradle-to-gate / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:862-870` |
| C12 | waste_specific | qty x factor / 1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:871-883` |
| C13 | asset_specific, average_data, lessor_specific | same as C8 with C13 field names | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:893-927` |
| C14 | average_data | (floor area x factor, or factor alone for "Franchise Number Method") x allocation% / 100, default 100 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:937-958` |
| C14 | frenchises_specific (sic) | total emissions x share, **share not divided by 100**, no /1000 | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:960-973` |
| C15 | average_data | revenue / 100,000,000 x factor; stored `emissions` is the **unallocated** estimate | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:983-1001` |
| C15 | investmentspecific | (S1 + S2) / share, share as ratio | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:1003-1026` |

C-category worked examples:
- C1 spend: value 50,000, fx 1, factor 0.35 -> 50,000 x 1 x 0.35 / 1000 = 17.5 t.
- C5 average data: waste 10 t, share 0.4, factor 580 -> 10 x 0.4 x 580 / 1000 = 2.32 t. Edge: share typed as 40 -> 232 t (no cap; C12 divides by 100 but C5 does not).
- C14 franchise-specific edge: total 800 t, share entered 25 (meaning 25%) -> 20,000 t, because the code multiplies by the raw value (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:963`). Entered 0.25 -> 200 t.
- C15 average data: revenue 250,000,000, factor 40, share 10% -> estimate 2.5 x 40 = 100 t; allocated 10 t. Stored `emission` column = 100 (the `emissions` key), allocated 10 sits in `total_emissions` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:994-1000`); roll-ups read the column, so the total uses 100 (see D8).
- C14 average data edge: floor area 100, factor 2, allocation entered as 0 -> `Number(0) || 100` is 100, so 200 t instead of 0 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:949-950`).
- C15 investment-specific edge: investee S1 + S2 = 100 t, share entered as 0.1 -> 100 / 0.1 = 1,000 t, not 10 t (division by the share, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:1003-1026`).

### CEA factors (India electricity)

Source of truth: `exceptional_emission_factors`, factor_type `cea_fy`, country `country_india`, question `Q4` (`src/models/exceptional-emission-factors/get.ts:77-88`). Q19 reuses the Q4 rows because the question code is hard-coded (`src/models/exceptional-emission-factors/get.ts:85`, called from `src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:110` for both Q4 and Q19).
- Validity lookup, month granularity, inclusive on both ends (`src/models/exceptional-emission-factors/get.ts:39-57`): row matches when `(from_year < y) or (from_year = y and from_month <= m)` and `(to_year is null) or (to_year > y) or (to_year = y and to_month >= m)`. Only `is_active = 1` rows count (`src/models/exceptional-emission-factors/get.ts:38`).
- Indian financial year runs April to March: FY2023-24 = from April 2023 to March 2024 (`migrations/2025_04_create_exceptional_emission_factors.sql:54-56,70`).
- Injection preconditions all required: context `country_india` exists for the entry year, its `kwh` unit exists and has a `source` map (legacy 2015-2021 shape without `source` is untouched), and a CEA row matches (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:89-116`). The injected source key is `cea` with name `CEA <period_key>` (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:112-115`).
- Month default: if the config is built without a month, month 4 is used (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:109`).
- Default source when the user picks none: first key of the source map. `cea` is appended last, so it is not the default (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:709`).
- Bulk import: all 12 months are looked up; months with the same period are grouped; the group containing the active month is keyed `cea`, others `cea_0`, `cea_1`.. (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:119-157`).
- Admin create rules: month 1-12, end date not before start date, unique per (type, country, question, period_key) (`src/models/exceptional-emission-factors/create.ts:32-57`, migration `migrations/2025_04_create_exceptional_emission_factors.sql:48`). Overlapping periods are not rejected.

CEA boundary examples (invented factor 0.7 for FY2024-25 stored 04/2024-03/2025; 0.75 for FY2025-26 stored 04/2025-03/2026):
- Mar 2025: FY2024-25 row, from_year 2024 < 2025 and to 2025/3 >= 3 -> `cea` = 0.7. 10,000 kWh -> 7.0 t.
- Apr 2025: FY2024-25 fails (to_month 3 < 4), FY2025-26 matches -> `cea` = 0.75 -> 7.5 t.
- Apr 2025 with FY2025-26 row not yet created: no match, no `cea` source; user who picked `cea` earlier then saves -> `Emission source not found for provided inputs` (requested key is kept, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:694-720`).
- Jan 2025 (calendar year view): belongs to FY2024-25 (month 1 <= to_month 3, to_year 2025) -> 0.7.
- Overlap edge: two active rows covering Feb 2025 -> query has no ORDER BY and takes the first (`src/models/exceptional-emission-factors/get.ts:58`), result is undefined by SQL.
- Decarbonisation uses a different, year-only query (`valid_from_year <= year` and `valid_to_year is null or >= year`, ordered by start) and builds `validFrom` as first of month (`src/models/decarbonisation-models/action-source-evidence.server.ts:158-178`). See D10.

### Aggregation

Rollups read stored `emission` of rows; they do not recompute from factors.

Row filters used by the main server aggregate `GetGHGDashboardData`:
- `entries`: not deleted, org matches, site and organisation not deleted, entry_year in range, joined to questions; then month window test on `year x 12 + month` (`src/models/summary-models/GetGHGDashboardData.ts:82-89,130-139`). Month text like `Jan` is accepted (`src/models/summary-models/GetGHGDashboardData.ts:122-128`). Site filter by allowed sites (`src/models/summary-models/GetGHGDashboardData.ts:102,115`).
- Emission parse: `parseFloat`, NaN becomes 0; a row is "valid" only if finite and >= 0 (`src/models/summary-models/GetGHGDashboardData.ts:213-215`); negative values are still added to the totals (`val = parsedEmission || 0`, `src/models/summary-models/GetGHGDashboardData.ts:215,223`).
- `Q19` rows are excluded from total, scope map, Scope 1+2 and Scope 3 sums (`src/models/summary-models/GetGHGDashboardData.ts:222`), but plotted in the Scope 2 chart (`src/models/summary-models/GetGHGDashboardData.ts:265-270`).
- Totals: `totalEmission` = all non-Q19 `entries` rows (any scope value) (`src/models/summary-models/GetGHGDashboardData.ts:142,223`). `s1_s2_total` = scope "1" + "2" (`src/models/summary-models/GetGHGDashboardData.ts:226-228`). Scope 3 DEFRA = scope "3" (`src/models/summary-models/GetGHGDashboardData.ts:235-237`).
- Scope 3 GHG Protocol: category rows grouped by `ques_code`, then per site per month the lowest non-zero method total is kept; the category total is the sum of those picks; Scope 3 total is the sum of categories (`src/utils/ghgProtocolServerCalculator.ts:1-12,35-57,67-96`, use at `src/models/summary-models/GetGHGDashboardData.ts:327-328`). Rationale in source comment: methods estimate the same emissions, so never added. Rows of one methodology name (`Default` when none is stored, `src/models/summary-models/GetGHGDashboardData.ts:288-294`) in the same site-month are summed before comparing, and a method total of 0 or less never wins (`src/utils/ghgProtocolServerCalculator.ts:41,50`).
- The same rule is applied by: the air-emission dashboard (`src/models/summary-models/GetGHGAirEmissionDashboardData.ts:193-196`), the ESG environment dashboard (`src/app/api/esg-dashboard/environmental/environment/route.ts:396-420`), the admin total (`src/models/admin-models/GetTotalDetail.tsx:53-57`), entries totals (`src/models/entries-models/get.ts:343-362`), the report table and FAQ pages (`src/app/(user)/report/TableData.tsx:48-51`, `src/app/(user)/report/SummaryFaqV2.tsx:81-85`) and the Decarbonisation inventory, which carries its own copy of the rule (`src/models/decarbonisation-models/ghg-protocol-calculator.ts:35-57`, used at `src/models/decarbonisation-models/monthly-inventory.server.ts:144` and `src/models/decarbonisation-models/action-source-provenance.ts:43`).
- `totalGHGProtocolEmission` = Scope 1 + 2 + Scope 3 protocol (`src/models/summary-models/GetGHGDashboardData.ts:342`). `totalEmission` instead uses DEFRA Scope 3.
- Period type: FY when window is April-March, else CY (`src/models/summary-models/GetGHGDashboardData.ts:199`). Baseline: FY window shifts to April of baseline year through March next year; else January-December of baseline year (`src/models/summary-models/GetGHGDashboardData.ts:451-471`).
- Source name clash: Scope 1/2 and Scope 3 DEFRA sources are keyed `scope:code`. When a code arrives under a second display name, that row's amount is not added to the source, the source is marked invalid and a `nameClash` flag is raised for the group, but the amount still counts in the totals (`src/models/summary-models/GetGHGDashboardData.ts:175-192,222-241,440-443`). Decarbonisation never repairs a source whose group has a clash (`src/models/decarbonisation-models/action-source-evidence.server.ts:505-510`).

Worked aggregation examples (invented):
- AG1 per-site-month minimum: category C1, site 7. Jan 2025: spend 12.0, average data 9.5, supplier 0. Feb 2025: spend 4.0 only. Picks: Jan 9.5 (lowest non-zero), Feb 4.0 -> 13.5 t. Naive sum would be 25.5.
- AG2 Q19: Scope 2 has Q4 7.0 and Q19 3.5. The dashboard Scope 2 total is 7.0 and Q19 shows only as a Scope 2 monthly chart series (no avoided total in that payload). The report summary gives Scope 2 = 7.0 and `avoided_emission` = 3.5. The raw per-site-month SQL summaries (D2) give Scope 2 = 10.5.
- AG3 edge, zero ties: category with methods A = 0, B = 0 in a month -> no pick (`src/utils/ghgProtocolServerCalculator.ts:50`), contributes 0.
- AG4 report vs dashboard (invented): a row whose question scope is `4` holds 2 t and scopes 1-3 hold 10 t. Dashboard `totalEmission` = 12 (every non-Q19 row); report `total_emission` = 10 because it adds only scopes 1, 2 and 3 (`src/models/summary-models/GetGHGDashboardData.ts:223`, `src/models/report-models/GetReportSummary.tsx:428-437`).
- AG5 approval (invented): with maker-checker on, a rejected 1 t row lowers neither dashboard nor report totals but still counts in the raw monthly sum (see the approval example).

### Divergence register

| # | Divergence | Where | Decision |
|---|---|---|---|
| D1 | `/api/ghg-dashboard` adds all protocol rows (`scope3GhgEmission += val`) with no monthly-minimum rule, no allowed-sites filter, no invalid-value tracking; the server model `GetGHGDashboardData` applies the minimum rule. Same inputs, different Scope 3 GHG Protocol and total. AG1 gives 25.5 vs 13.5. Baseline windows differ too: for a range other than April-March the route reuses the same months in the baseline year and extends the end year by the range length (`src/app/api/ghg-dashboard/route.ts:266-273`); the server model always uses January-December (`src/models/summary-models/GetGHGDashboardData.ts:463-468`). | `src/app/api/ghg-dashboard/route.ts:193-199` vs `src/models/summary-models/GetGHGDashboardData.ts:327-342` | DECIDE which is canonical; the source comment says the minimum rule is intended |
| D2 | Per-site-month SQL totals include Q19 in Scope 2 and have no approval or locked-site filter (raw SQL); `getSummary` has no org filter, `getScopWiseSummary` filters by organisation only when no `site_id` is given, and both string-interpolate inputs into SQL. | `src/models/summary-models/GetSummary.tsx:7-43`, `src/models/summary-models/GetScopeWiseSummary.tsx:14-63` | FIX (Q19) and FIX (isolation) |
| D3 | Report summary skips rows with null info or null emission and drops protocol rows <= 0, dashboard counts null as 0 and keeps tracking; protocol query excludes scope 1 and 2 rows. | `src/models/report-models/GetReportSummary.tsx:68-71,144-148,386-387` | DECIDE |
| D4 | Factor pinning is inconsistent: Q1-Q11 reuse the stored `emissionFactor` on update (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:229-240`), Q12-Q18 and C1-C15 re-resolve from the current database factor each save. Editing a factor table silently changes old Q12-Q16 rows at next save only. | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:229-240` vs `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:451-626`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:14-66` | DECIDE |
| D5 | Source key read differs: `emissionSource` (most), `source` (Q16, C-categories). | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:581`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:57` | FIX |
| D6 | Dashboard, `/api/ghg-dashboard` and report reads apply the organisation's approval setting; the raw SQL monthly sums do not (`src/lib/maker-checker/plugin.ts:39-46`, `src/lib/maker-checker/predicate.ts:6-18`, `src/db/database.tsx:40-45`). With maker-checker on, the same month shows different totals on the summary pages and the dashboard. | `src/models/summary-models/GetGHGDashboardData.ts:82-115`, `src/models/report-models/GetReportSummary.tsx:68-71`, `src/models/summary-models/GetSummary.tsx:7-43` | DECIDE |
| D7 | Q17 scope: config says scope 2, insert code comment says Scope 3. Stored scope is `questions.scope`, value not observable here. | `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q17.json:3`, `src/app/api/assessment/v2/insert/route.ts:235` | DECIDE; open question |
| D8 | C15 average data stores unallocated estimate as `emissions` and the column, allocated share only in `total_emissions`. C14 `frenchises_specific` multiplies by raw share; C14 average divides by 100. C2 supplier-specific lacks /1000. C5 share is a fraction while C12 shares are percent. C14 average turns an allocation of 0 into 100%. C15 `investmentspecific` divides by the share, multiplying the investee total. | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:994-1000,963,949-950,219,380,1016` | FIX or DECIDE each |
| D9 | Energy: electricity energy unrounded, fuel energy rounded to 3 decimals; fuel CV table is the 2025 file regardless of entry year. | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:777`, `src/utils/energyCalculator.ts:194-197,6` | KEEP / DECIDE |
| D10 | CEA lookup: entry path is month-accurate; decarbonisation is year-only. Q19 reads Q4 rows. | `src/models/exceptional-emission-factors/get.ts:39-57`, `src/models/decarbonisation-models/action-source-evidence.server.ts:161-165` | DECIDE |
| D11 | Snapshot GHG fields (`scope1_total`, `scope2_total`, `total_scope_3`) come from ESG-data-management submissions, not from `entries`; the two can disagree. | `src/services/snapshot-service.ts:394-429,506-508` | DECIDE |
| D12 | DuckDB admin ranking labels snapshot key `pillars_environment_emissions` as `scope1_emissions` and adds it to scope 2 and 3 keys for the total; no SQL runs, the connection is never queried, sorting is plain JavaScript. | `src/services/duckdb-service.ts:95-105,132-146` | DECIDE |
| D13 | Report summary and dashboard disagree by design: report groups by `questions.scope`, dashboard by the row's own `entries.scope`; report `total_emission` adds only scopes 1, 2, 3, dashboard adds every non-Q19 row; report needs non-null `info` and `emission` and drops protocol rows with scope 1 or 2 or emission <= 0, dashboard counts them; dashboard also requires the organisation undeleted; report window comes from `start`/`end` dates in server local time, dashboard from numeric from/to month. | `src/models/report-models/GetReportSummary.tsx:52-71,77-82,143-148,386-387,418-437` vs `src/models/summary-models/GetGHGDashboardData.ts:82-115,130-139,213-223` | DECIDE which surface is canonical |
| D14 | Locked sites (`is_deleted = 2`) are hidden from dashboards and reports but included in the raw SQL monthly sums; insert and update refuse a locked site. | `src/lib/site-lock/plugin.ts:20-26,91`, `src/models/summary-models/GetSummary.tsx:7-43`, `src/app/api/assessment/v2/insert/route.ts:91-97` | DECIDE |
| D15 | On update the stored `type`, `unit`, `emissionFactor`, `emissionSource` and other select values override the submitted ones in the calculation, while the submitted values are saved. Whether the UI prevents changing them is not traced. | `src/app/api/assessment/v2/update/route.ts:171-191,469-513` | DECIDE; open question |
| D16 | The monthly-minimum rule, the dashboard source totals and the Q19 exclusion exist twice: the dashboard and report side use `src/utils/ghgProtocolServerCalculator.ts` and `src/models/summary-models/monthly-ghg-source.ts`, the Decarbonisation side has its own copies. The Decarbonisation inventory reads every live site of the organisation with no allowed-site filter. A rebuild needs one implementation. | `src/models/decarbonisation-models/ghg-protocol-calculator.ts:35-96`, `src/models/decarbonisation-models/monthly-inventory.server.ts:12-14,80-168`, `src/models/decarbonisation-models/monthly-ghg-source.ts:123` vs `src/utils/ghgProtocolServerCalculator.ts:35-96` | DECIDE |

### Snapshot, Redis, DuckDB

- Snapshot compile: values merged from monthly environment submissions and yearly social/governance submissions per site and for the organisation (`site_id = 0`); percentage fields averaged across submissions, then every formula field and split percentage recomputed from summed parts; rounding `toFixed(2)` for values, `toFixed(5)` for ratios and totals (`src/services/snapshot-service.ts:432-481,525-532`). Intensities for the organisation snapshot are recomputed from totals and `org_intensity_metrics` for month 1 (CY) or 4 (FY) (`src/services/snapshot-service.ts:486-494,529-532`). Ratio only set when denominator > 0 (`src/services/snapshot-service.ts:525-527`). Exception: `scope_3_intensity` (Scope 3 per revenue) keeps 6 significant digits instead of 5 decimals, because per-revenue values are tiny (`src/services/snapshot-service.ts:542-543`). Which fields are averaged rather than summed is decided by whole words in the key (`percentage`, `percent`, `pct`, `rate`, `rates`, `ltifr`, `avg`, `average`, `share`, `intensity`), so `strategic` is summed (`src/services/snapshot-service.ts:22-28`).
- Period mapping on save: monthly environment submission refreshes FY year and, unless the organisation is BRSR-only, the CY year; Jan-Mar maps to FY year minus 1 (`src/services/snapshot-service.ts:891-913`). The code comment says CY also moves back; the code keeps CY at the submission year.
- Pipeline and cache: save writes the MySQL vault `esg_site_snapshots` then deletes the Redis key (`src/services/snapshot-service.ts:739-776,831-832`); the same save also writes `kpi_values` and `kpi_values_at` (the KPI Monitoring values built from the booklet) and the same timestamp into `calculated_at` (`src/services/snapshot-service.ts:749-774`); when a compile finds no submissions and no values, the stored row is deleted instead and the cache key is dropped (`src/services/snapshot-service.ts:817-828`); read tries Redis, then vault (repopulating Redis), then compiles (`src/services/snapshot-service.ts:843-873`). Redis key `esg_report:org_<id>:site_<id>:<year>:<FY|CY>`, TTL 30 days, `ready` check, failure falls back silently to the vault; bulk invalidation by `KEYS` pattern (`src/lib/cache/site-snapshot-cache.ts:47-48,60,90,125-126`). A calculated assessment row insert/update does not invalidate this cache (no call in insert/update routes); it refreshes on ESG submissions and site lock/unlock rollups (`src/lib/site-lock/refreshOrgRollups.ts`).
- DuckDB: in-memory instance (`src/services/duckdb-service.ts:14`); snapshots for an organisation and year are loaded from MySQL and flattened with `_`-joined keys (`src/services/duckdb-service.ts:34-61,80-92`); total rounded to 4 decimals (`src/services/duckdb-service.ts:25-28,140-144`); the admin page also reads Redis-backed snapshot per site (`src/app/api/admin/duckdb-visual/route.ts:96-121`).
- `cleanFloat` in the snapshot service keeps 10 significant digits and maps NaN to 0 (`src/services/snapshot-service.ts:17-20`); the DuckDB copy rounds to 4 decimals (`src/services/duckdb-service.ts:25-28`).

### Totals matrix

| Surface | Source rows | Scope 3 protocol rule | Q19 | Approval filter | Locked-site filter | Rounding |
|---|---|---|---|---|---|---|
| Server dashboard `GetGHGDashboardData` | entries + ghg_protocol_entries | monthly minimum per site-month | excluded from totals, charted as a Scope 2 series | approved only when maker-checker is on (`db`) | hidden | none until display |
| `/api/ghg-dashboard` | same | plain sum of every row | excluded from totals | same | hidden | none |
| Raw SQL `getSummary`, `getScopWiseSummary` | entries | n/a | included | none (raw SQL) | none (raw SQL) | none |
| Report summary `getReportSummary` | entries with non-null info and emission; protocol rows whose question scope is not 1 or 2 | monthly minimum on rows > 0 | summed to `avoided_emission` | as dashboard | hidden | none |
| Client-ready report | report summary or compacted rows from the same queries | same as report | avoided shown separately | as report | hidden | percentages `toFixed(1)` (`src/server/docx/ghg-client-ready-docx-summary.ts:180`) |
| Scope breakdown UI | dashboard data | n/a | detected by code `Q19` or name containing "avoided" | n/a | n/a | percentages `toFixed(2)` (`src/components/summary/ScopeBreakdownTable.tsx:16,72`) |
| Other minimum-rule consumers (air-emission dashboard, ESG environment dashboard, admin total, entries totals, report pages, Decarbonisation inventory) | entries + protocol rows | monthly minimum | excluded in the ESG environment dashboard and entries totals | `db` imported by the first three; others not traced | follows `db` | none |
| Snapshot and DuckDB | ESG submissions | n/a | n/a | not traced; `esg_data_management_question_values` is a governed table (`src/lib/maker-checker/registry.ts:8-11`) | hidden for locked sites (`src/lib/site-lock/plugin.ts:28-31,49`) | 2 / 4 / 5 decimals as above; `cleanFloat` as above |

## Screens

Calculation-bearing screens from [inventory.md](inventory.md#calculation): site summary `/sites/[siteId]/assessment/summary/[year]/[month]`, scope summary `.../scope-summary/[year]/[month]`, energy pages, `/ghg-emission/[site_token]/[scope_slug]/summary`, admin `/admin/duckdb-analytics`. Their layout belongs to the module specs; this file defines only the numbers they show.

## Reports and exports

- Number format: up to 5 decimals, Excel format `0.00000`, thousands separators, unparsable or empty shows `-`, negative zero becomes 0 (`src/utils/number-format.ts:1-2,9-35,37-78`).
- Report summary fields `total_emission`, `avoided_emission`, `total_ghg_protocol_emission` and per-scope list (`src/models/report-models/GetReportSummary.tsx:374-440`). Total DEFRA = S1 + S2 + S3 DEFRA; protocol total = S1 + S2 + S3 protocol; avoided = sum of Q19 rows; scopes "4", "Avoided Emissions", "Avoided" are not added (`src/models/report-models/GetReportSummary.tsx:418-420`).
- Date window uses `new Date(start).getMonth()/getFullYear()` in server local time, so a start instant near midnight can land in the neighbouring month (`src/models/report-models/GetReportSummary.tsx:77-82`).
- Client-ready report merges rows of the same group and sums emissions; avoided detected by code `Q19` (`src/server/pptx/ghg-client-ready-report.ts:457-480,538,599-613`).
- Report vs dashboard differences (D13). Scope grouping: the report uses `questions.scope` (`src/models/report-models/GetReportSummary.tsx:64,460-474`), the dashboard uses the row's own `entries.scope` (`src/models/summary-models/GetGHGDashboardData.ts:94,216`). Totals: the report adds scopes 1, 2 and 3 only (`src/models/report-models/GetReportSummary.tsx:428-437`), the dashboard adds every non-Q19 row (`src/models/summary-models/GetGHGDashboardData.ts:223`). Rows: the report needs non-null `info` and `emission` on both tables (`src/models/report-models/GetReportSummary.tsx:68-71,143-145`), drops protocol rows with scope 1 or 2 (`src/models/report-models/GetReportSummary.tsx:148`) and with emission <= 0 (`src/models/report-models/GetReportSummary.tsx:386-387`), inner-joins questions for protocol rows (`src/models/report-models/GetReportSummary.tsx:124`); the dashboard keeps null and non-positive rows, left-joins questions for protocol rows (`src/models/summary-models/GetGHGDashboardData.ts:108`) and requires the organisation to be undeleted (`src/models/summary-models/GetGHGDashboardData.ts:90`). Window: report from `start` and `end` dates (`src/models/report-models/GetReportSummary.tsx:77-101`), dashboard from numeric from/to year and month (`src/models/summary-models/GetGHGDashboardData.ts:130-139`).
- Both report and client-ready queries use `db`, so they inherit the approval and locked-site filters (see the approval example).

## Edge cases and quirks

- Zero consumption passes (Q1, Q2-Q13, Q16, Q17, Q19) and stores 0; Q14 rejects 0. KEEP / DECIDE.
- Q15 null consumption error text says "negative". FIX.
- Non-numeric consumption can yield NaN (Q12, Q15, Q16, Q17). FIX or confirm validation (open question).
- Q16 accepts negative quantities. FIX.
- Unknown methodology or code in C1-C15 gives 0 silently, and failed factor lookups in C3/C4/C6/C7/C9 fall back to manual values silently. FIX.
- Leftover `console.log` in Q15 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:544-550`). FIX.
- Return flight doubles the row; no link between the two rows. DECIDE.
- Protocol category labels in Q configs do not match GHG Protocol numbering: Q10 "Category 5", Q9 and Q14 and Q15 "Category 6", Q13 and Q17 "Category 8", Q18 "Category 9", Q16 "Category 7" (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q10.json:233`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q9.json:325`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q14.json:228`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q15.json:4`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:288`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q17.json:4`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:284`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json:298`). Official numbering: 4 upstream transport and distribution, 5 waste, 6 business travel, 7 commuting, 8 upstream leased, 9 downstream transport, 3 fuel and energy related (includes T&D loss). Do not use these labels for reporting. DECIDE.
- Year fallback silently uses an older year's factors (`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:85-98`). DECIDE.
- Unknown source key throws instead of falling back to default (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:711-720`). KEEP.
- Skipped months: `emission` null with placeholder info is treated as skipped and does not invalidate sources (`src/models/decarbonisation-models/target-baseline.ts:18-29`, used `src/models/summary-models/GetGHGDashboardData.ts:281`).
- Update validation errors surface as the generic `Error updating assessment` instead of the field messages insert returns (`src/app/api/assessment/v2/update/route.ts:169,454-460`). FIX.
- On update the stored `type`, `unit` and select values override the submitted ones in the calculation while the submitted values are saved (`src/app/api/assessment/v2/update/route.ts:171-191,469-513`). DECIDE (D15).
- The auto-created Q17 row ignores the source chosen on Q4 and always uses the first source (`src/app/api/assessment/v2/insert/route.ts:254-259`). DECIDE.
- A `C` code outside C1-C15 returns 0 silently while other unknown codes throw (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:839-845`). FIX.
- Bulk import does not date-check rows that carry their own month or year (`src/app/api/assessment/v2/bulk-insert/route.ts:206-207,282-283`). DECIDE.
- Dashboard totals include negative emission values; only the validity flag notices them (`src/models/summary-models/GetGHGDashboardData.ts:213-215`). DECIDE.
- Q6 and Q7 forms have no minimum on consumption while Q8 and Q9 have `min: 0` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q6.json:36-44`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q8.json:2127-2134`); the calculation still rejects negatives. KEEP.
- C14 average treats an allocation of 0 as 100%, and C15 investment-specific divides by the share (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:949-950,1016`). FIX.
- Locked-site rows are hidden from dashboards and reports but counted by the raw monthly sums (D14). DECIDE.
- Q12 `km` rows with blank consumption recompute to 0 on re-save (golden-data finding). A Q12 taxi entry with unit `km`, blank consumption, travel 1000 and 2 passengers has a stored emission of passengers x distance x factor / 1000, for example 2 x 1000 x 0.2 / 1000 = 0.4 t. The current calculator reads only `consumption` for every unit except `passenger_km` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:487-495`), so `Number(consumption || 0)` is 0 and a re-save changes the stored emission to 0. No error is raised because only `< 0` is checked (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:497-499`). Q16 has the same `km` branch (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:605-615`); Q10 also prefers `consumption` over passengers x distance (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:156-163`). DECIDE: should a `km` row with blank consumption fall back to passengers x distance, or is the old stored value a legacy-data artefact? See open question 10.
- Baseline scope states `MISSING`, `INVALID` and `SOURCE_UNAVAILABLE` now also carry a reason code and values next to the text reason, and a base-year change of 5% or more is the shared "significant change" threshold (`src/models/decarbonisation-models/target-baseline.ts:6-16,50-75`). KEEP.

## Open questions

1. `questions.scope` for Q6, Q7, Q8 and Q17 is only in the database; their names are known from the seed migration (`migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:102-118,168-172`). Q17 config scope is 2 (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q17.json:3`), the insert comment says Scope 3 (`src/app/api/assessment/v2/insert/route.ts:235`) and the slug resolver says scope-3. The slug resolver also labels Q6 "Purchased Goods & Services", Q7 "Capital Goods" and Q17 "End-of-Life Treatment of Sold Products" (`src/utils/ghg-slug-resolver.ts:21,22,32`), contradicting the config and seed names. Confirm live values (affects D7 and Scope 3 DEFRA totals).
2. Column precision and rounding of `entries.emission` (typed as text in `src/db/db-types.ts:850`); `ghg_protocol_entries.emission` is decimal (`src/db/db-types.ts:1252`).
3. `src/lib/redis.ts` and `src/services/analytics/*` were not traced; confirm they reuse `calculateEmission` and which cache they use.
4. CEA seed in migration ends at FY2023-24; later rows come from the admin screen, values not in repo.
5. Default state of `ghg.scope3.defra` for a new organisation: `getEffectiveFeatureState` treats anything not explicitly enabled as hidden (`src/lib/feature-access/catalog.ts:225-233`); a test expects it enabled on the legacy basic plan (`src/lib/feature-access/featureAccess.test.ts:134,137`); how a new organisation's states are first assigned was not traced.
6. Does the edit form lock `type`, `unit` and other selects? That decides how serious D15 is.
7. Q13 config lists a field named `source` in `resetOnChange` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:215`) while the calculator reads `emissionSource` for Q13 and Q18 and `source` for Q16 and C1-C15 (D5). Which key does the form send?
8. Which screens consume `/api/ghg-dashboard`, the plain-sum variant (D1)? Not traced.
9. Do snapshot reads of `esg_data_management_question_values` go through `db` and so get the approval filter? Not traced.
10. Q12 `km` rows: the golden-data finding is taken from the orchestrating thread's golden data and was not reproduced against a database here. Not traced: whether the Q12 form (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q12.json:247-283,285-420`) shows passengers and distance for taxis with unit `km`, and whether a blank consumption reaches the calculator as `""`, null or missing (this decides whether the Q10 consumption-first rule at `calculate-emission.ts:156-163` is hit too).

## Sources

- `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts`
- `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q1.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q2.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q3.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q4.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q5.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q6.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q7.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q8.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q9.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q10.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q11.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q12.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q14.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q15.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q17.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q19.json`
- `src/app/api/assessment/v2/insert/route.ts`, `src/app/api/assessment/v2/update/route.ts`, `src/app/api/assessment/v2/bulk-insert/route.ts`
- `src/models/exceptional-emission-factors/get.ts`, `src/models/exceptional-emission-factors/create.ts`, `migrations/2025_04_create_exceptional_emission_factors.sql`, `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql`, `src/models/decarbonisation-models/action-source-evidence.server.ts`, `src/models/decarbonisation-models/target-baseline.ts`, `src/models/decarbonisation-models/ghg-protocol-calculator.ts`, `src/models/decarbonisation-models/monthly-inventory.server.ts`, `src/models/decarbonisation-models/action-source-provenance.ts`
- `src/lib/feature-access/catalog.ts`, `src/lib/feature-access/featureAccess.test.ts`, `src/lib/maker-checker/predicate.ts`, `src/lib/maker-checker/registry.ts`, `src/lib/maker-checker/plugin.ts`, `src/lib/site-lock/plugin.ts`, `src/db/database.tsx`, `src/db/db-types.ts`
- `src/utils/energyCalculator.ts`, `src/utils/ghgProtocolServerCalculator.ts`, `src/utils/number-format.ts`, `src/utils/ghg-slug-resolver.ts`
- `src/models/summary-models/GetGHGDashboardData.ts`, `src/models/summary-models/GetGHGAirEmissionDashboardData.ts`, `src/models/summary-models/GetSummary.tsx`, `src/models/summary-models/GetScopeWiseSummary.tsx`, `src/models/summary-models/monthly-ghg-source.ts`, `src/models/entries-models/get.ts`, `src/models/admin-models/GetTotalDetail.tsx`, `src/app/api/ghg-dashboard/route.ts`, `src/app/api/esg-dashboard/environmental/environment/route.ts`, `src/app/(user)/report/TableData.tsx`, `src/app/(user)/report/SummaryFaqV2.tsx`
- `src/models/report-models/GetReportSummary.tsx`, `src/server/pptx/ghg-client-ready-report.ts`, `src/server/docx/ghg-client-ready-docx-summary.ts`, `src/components/summary/ScopeBreakdownTable.tsx`
- `src/services/snapshot-service.ts`, `src/services/duckdb-service.ts`, `src/lib/cache/site-snapshot-cache.ts`, `src/app/api/admin/duckdb-visual/route.ts`
