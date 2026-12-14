# Question forms and emission factors: how to store and maintain them

Status: proposal for decision · Scope: GHG release 1 (Q1–Q19 DEFRA method, C1–C15 GHG Protocol method) · Date: 2026-12-12

**Rule this proposal follows:** calculation logic does not change. Only where the data lives and how staff maintain it may change. Every existing entry must get the same factor and the same emission as it does today.

Source citations like `get.ts:85` refer to the main-dev snapshot at `D:/esgtech-maindev`. The full paths are in the [Sources](#sources) list at the end. Citations like `factors.md:287` refer to the specs in `docs/spec/`. The measurements come from scripts in `tmp/qf/` (`diff_years.py`, `inspect_changes.py`, `sources.py`). Database numbers marked *(reported)* come from the task brief. I did not re-measure them, because this work made no database requests.

---

## 1. Summary

- **Form structure almost never changes.** The script compared 209 consecutive year pairs of `Q*.json`, ignoring `id` and `version`. 172 pairs are identical. 30 of the other 37 differ only in dropdown or resolver option lists. Only **7 real structural or text changes** happened between 2015 and 2026.
- **The option lists are factor data in disguise.** In 2026, the main dropdown's values match the factor context keys exactly for 7 of the 9 questions where that check applies. The option changes are the factor-key churn of each DEFRA edition.
- **Factor truth sits in five live layers**, plus three legacy or derived copies. **Four different resolution rules** read them, depending on whether the caller is the form, the reports, the admin page or the template.
- **Recommendation: option (c), a hybrid.**
  - Form structure goes in versioned files in git, about 7 versions instead of 228 files.
  - Choice lists and factors go in Postgres as yearly factor sets. Each set records the datasets it came from, and staff publish it through import, diff, approve and publish.
  - The migration **materializes** today's merged result for every question and year. The new runtime lookup is then a plain lookup that reproduces today's output, and a full comparison against today's code proves it.

---

## 2. Current state

### 2.1 Where form and factor data lives

|#|Layer|What it holds|Size|Who reads it|
|---|---|---|---|---|
|1|`formversions.formSchema` (MySQL JSON)|The full form, with factors embedded as `emissionFactors[ctx][year][unit]`|133 rows, 7 per question, 4.9 MB *(reported)*. The seed loads only 2015 and 2021–2026 (`seed-form-engine.ts:7`).|Entry forms, reports, template, admin|
|2|`config/questions/<year>/Q<n>.json`|The same content as files, used as a fallback|228 files. 13.96 MB on disk; minified, 2.83 MB of form and 4.11 MB of factors|Entry forms when there is no `formversions` row (`get.ts:40-51`)|
|3|`config/questions/Q<n>.json` (undated)|Legacy fallback|—|`get.ts:53-66`|
|4|`emission_factor_values`|One row per (question, context, year) with a `units_json` map|53,424 rows, 28 question codes *(reported)*|Entry forms, reports, admin, Decarbonisation|
|5|`exceptional_emission_factors`|India CEA grid factors with a validity window by month|13 rows *(reported)*|Q4 and Q19 injection|
|6|`config/ghg-protocol-questions/<year>/c<n>/*.json`|C1–C15: a main file plus one file per method, some with embedded factors|434 JSON files, 14.0 MB, 2020–2026. Only 275 distinct contents: C4 and C9 share identical method files in 9 groups across years.|GHG Protocol forms (`get-ghg.ts:22-91`)|
|7|`src/data/question/<year>/Q<n>.json`|Older format|209 files, 6.76 MB|Report fallback (`GetQuestionJSON.tsx:49-58`)|
|8|Excel template cache, `emission_factors` table, `cea-fy-factors.json`|Derived or dead copies|—|Template download; scripts only (`factors.md:115-120`)|

`src/app/form/lib/config-loader.ts` has no importers and imports a `../config/questions/Q18.json` that does not exist (`config-loader.ts:1-2`). It is dead code.

### 2.2 How factors are resolved at runtime

**Entry form (`getFormConfig`), Q1–Q19.** Insert, bulk insert and template download use this path.

1. Schema: take the `formversions` row with the largest `validFromYear` that is at or before the requested year (`getFormSchemaForYear.ts:9-19`). If there is none, use `questions/<year>/Q.json`, then `questions/Q.json` (`get.ts:35-66`).
2. Database factors: read `emission_factor_values` for the **exact** (question, year) only (`emission-factor-loader.ts:33-48`).
3. CEA injection for Q4 and Q19, applied to the database part only. It needs `country_india` → year → `kwh` → a `source` map. It looks up month M of the form year, using April if no month is given, and sets `source.cea`. In bulk mode it adds `cea_0`, `cea_1`, … with `applicableMonths` (`emission-factor-loader.ts:51-59`, `:89-116`). Q19 uses the Q4 rows (`factors.md:403`).
4. **Shallow merge** `{...schema.emissionFactors, ...db}`. A database context replaces the schema context wholesale (`get.ts:80-83`).
5. **Closest-earlier-year fill.** Any merged context without a bucket for the requested year takes the latest earlier bucket (`get.ts:85-98`). Database contexts only ever carry the requested year, so in practice this fills **schema-only** contexts.
6. The calculator looks up `[ctx][year][unit]`. If no source is requested it uses the **first key** of the source map, matches names case-insensitively, and throws if nothing matches (`factors.md:345-358`).

**GHG Protocol C1–C15 (`getGhgFormConfig`).** Files only, with no `formversions` lookup. The main file and its method files are merged (`get-ghg.ts:40-91`). Database rows are read by `emissionFactorSource`, falling back to the code, and shallow-merged. **There is no closest-year step** (`get-ghg.ts:106-124`). The GHG calculator returns 0 instead of an error when a factor is missing (`factors.md:358`).

**The other consumers use different rules:**

|Consumer|Rule|Evidence|
|---|---|---|
|Reports (`getQuestionJSON`)|**Replaces** the schema factors with the database rows instead of merging them. If the year has zero rows, it uses the whole previous year that has rows.|`GetQuestionJSON.tsx:65-82`, `GetEmissionFactors.ts:20-45`|
|Admin page, Decarbonisation|The same whole-question previous-year fallback|`factors.md:148`, `:333`|
|Factor template and import baseline|Exact year from the database, else the embedded schema factors. No previous-year database fallback.|`factors.md:182`|

So the same (question, year) can show different factors in the form, the admin page and a report (`factors.md:458`, edge case 8).

### 2.3 How a new year or a new DEFRA edition is added today

1. Staff open the admin factors page and run **Clone Year Factors** (source year to target year, with an optional per-question multiplier). The clone reads **only** `formversions` and copies the full schema, layout included, into a target-year version. It then upserts `emission_factor_values` (`factors.md:219-238`).
2. Staff download the template. It contains database rows for the exact year, else the schema factors (`factors.md:174-188`).
3. Staff hand-edit the spreadsheet against the DEFRA workbook. Nothing maps DEFRA rows to context keys.
4. Staff run **Bulk import**, typing `CONFIRM` in the modal. The import writes `formversions`, then re-syncs **every** schema context into `emission_factor_values`. It clears a cache prefix that does not match any key in use (`factors.md:190-217`, `:453`).
5. If DEFRA added or renamed a fuel, staff edit the dropdown options separately in the Question Builder. The visual editor seeds an empty factor entry for each new option (`question-builder.md:128`).
6. For CEA, staff add a financial-year row with its month range on the Q4 screen (`factors.md:252-264`).
7. Out of band, about 50 scripts under `src/scripts/emission_factor_migration_script/` (27 files) and `src/scripts/ghg-protocol/` (44 files) load yearly spreadsheets into the JSON files, `formversions` and `emission_factor_values` (`factors.md:327-329`).

### 2.4 Pain points, with evidence

|#|Pain|Evidence|
|---|---|---|
|P1|Almost all of the bulk is duplication: 228 Q files and 434 C files for about 7 real form versions|Section 2.5. Only 275 of the 434 C files have distinct content.|
|P2|There is no single source of truth. The schema, the database rows and the files drift apart. An inline edit does not touch `formversions`, and a later import overwrites it with the schema value.|`factors.md:452`, `:467` (edge cases 2 and 17)|
|P3|Four different resolution rules|Section 2.2|
|P4|Source keys are not publication identities. `defra_v_1_0` labels the 2015, 2025 and 2026 values. `defra_v_1_1` is used in 2023 and 2024. The typo `ecoeinvent` sits beside `ecoinvent`.|`sources.py` output|
|P5|Context keys churn between editions. In 2021→2022, 2,934 (context, unit, source) rows were added and 2,310 removed, with only 41 rows comparable. Q3 swapped 165 option values in 2021→22, swapped them back in 2023, and swapped them again in 2026 (`refrigerant_` vs `refrigerants_`).|`diff_years.py`, `inspect_changes.py`|
|P6|Years were copied without real data. 2016–2020 have zero factor value changes against 2015, apart from 3 values in 2017. The seed skips those years entirely.|`diff_years.py`, `seed-form-engine.ts:7`|
|P7|Implicit forks and partial years. An inline edit of an inherited year copies the whole question. A partial target year can silently lose the edit.|`factors.md:165-167`|
|P8|The "first key" default depends on JSON key order, and MySQL may reorder keys on storage|`factors.md:473`, `:486`|
|P9|There is no approval step, yet the screen calls the import a "Regulatory Guard". A write takes effect at once.|`factors.md:38`, `:494`|
|P10|Broken or dead tooling: `sync:emission-factors` points at a missing file, `setup:form-engine` points at a missing script, and the cache prefix never matches|`package.json:25`, `:38`; `factors.md:453`|
|P11|Data quality: 2024 has 356 units with an empty source map. Q4 has 25 factor contexts that no option can reach, and Q19 has 53.|`sources.py`, `diff_years.py`|

### 2.5 How much changed between years

The script diffed each question's year file against the previous year, ignoring `id` and `version`. It matched fields by `id` and options by `value`.

|Kind of change|Year pairs (of 209)|
|---|---|
|No form change|172|
|Dropdown options only (static options or resolver option trees)|30|
|Real structural or text change|**7**|

The 7 real changes:

- Q7 2025: `consumption.validation.min` removed.
- Q8 2022: `loop` field and `dependsOn` and `resetOnChange` reworked.
- Q10 2026: `origin_airport` and `destination_airport` visibility changed.
- Q13 2025: `travel.validation.maxMessage` removed.
- Q16 2025: `air_type.requiredMessage` changed.
- Q18 2025 and Q18 2026: `resetOnChange` lists changed on 5 fields, plus resolver options.

---

## 3. What actually varies

|Changes every edition (data)|Rarely changes (structure)|
|---|---|
|Factor values: 3,895 value changes against 16,359 unchanged values across consecutive years|Field list, field types, order|
|Contexts added or removed: 2,266 added and 1,984 removed in total|`dependsOn`, `resetOnChange`, visibility, validation|
|Units per context, unit labels|Resolver *functions* (`getAvailableUnits`, `getAvailableSources`)|
|Sources per unit, source names, source order (the first one is the default)|Formula per question (in code, not data)|
|**Dropdown option lists** for the field or fields that form the context key|Titles, help text|
|Resolver option trees (`getLoopOptions`, `getVehicleClasses`)||

**Dropdown options are tied to factor availability.** These are the 2026 checks (`diff_years.py` → `option_links_2026`):

- **Q1, Q2, Q3, Q5, Q11, Q12, Q15:** the static options of the unit's `dependsOn` field exactly equal the factor context keys, with no gaps in either direction.
- **Q4 and Q19:** every option has factors, but 25 contexts (Q4) and 53 contexts (Q19) have no option. They are unreachable data.
- **Q6 and Q7:** each has one more context than options.
- **Q8, Q9, Q10, Q16:** keys built from several fields, for example `type.loop`. The sub-options live in resolver trees that change with the factor sets.
- **Q13 and Q18:** conditional `dependsOn`. **Q17:** resolver-driven. **Q14:** no unit field.

The unit and source dropdowns are already derived from the factor data at runtime (`factors.md:316-319`). Moving option lists next to the factors is therefore a storage change only.

---

## 4. Options

All three options share the same factor storage, described in section 5:

- **datasets:** one provenance record per publication.
- **factor rows:** keyed by (method, question, year, context, unit, source).
- **published year sets:** the set of factors that applies to one question in one year.

The options differ in where the **form structure** and the **choice lists** live.

|Criterion|(a) Forms as git files, factors in the database|(b) Everything in the database, with admin screens|(c) Hybrid: structure in git; choices and factors in the database (**recommended**)|
|---|---|---|---|
|Form structure|Versioned JSON per real change, with a JSON Schema and CI checks|`form_version` rows edited in a form builder|Versioned JSON per real change, with CI checks|
|Dropdown options tied to factors|In the form files. Each DEFRA edition forces a new form file (30 of 37 changes so far).|In the database|In the database as **choice lists**, published together with the year's factors|
|Who can make a change|Developers, through a PR|Staff, at runtime|Structure: developers. Choices and factors: staff, with approval.|
|Review and audit|Git history and PR review|Needs our own versioning, diffs and approvals for the form JSON|Git for structure. Import, diff and approval for data.|
|Checking options against factors|Only at runtime or in a CI check that needs the factor data|Possible inside the database|Done when a draft is published: every choice must have a context and the reverse is reported|
|Risk|Low, but DEFRA updates need a developer|High: rebuilding a full form builder (fields, conditions, resolvers) is large, and a runtime edit can break calculations (`question-builder.md:155`)|Low|
|Migration effort|M|L|M|
|Fit with "AI fills data, a person confirms"|Good for factors|Good|Good. An agent can prepare a factor draft and a person approves and publishes it.|

**Why not (a):** each DEFRA edition renames or adds fuels. That means a code release every year for what is really data, so the maintenance pain moves instead of going away.

**Why not (b):** the 7 structural changes in 12 years do not justify building and securing a runtime form builder. The current builder already has 22 recorded quirks (`question-builder.md:178-201`). Form structure also has to stay in step with calculator code, which lives in git anyway.

---

## 5. Recommendation: the hybrid

### 5.1 Form structure (git)

```
backend/ghg/forms/
  schema/form.schema.json            # JSON Schema for a form version
  defra/Q1/2015.json                 # valid from 2015
  defra/Q8/2015.json, defra/Q8/2022.json
  defra/Q18/2015.json, 2025.json, 2026.json
  ghgp/C4/2020/{C4.json, average_data_method.json, ...}  # duplicate files shared via "$ref"
```

- A file contains fields, conditions, validation and resolver *names*. It contains **no factors and no option values** for catalog-driven fields. Such a field says `"options": {"choiceList": "type"}`.
- Selection rule: the latest file whose valid-from year is at or before the requested year. This is today's `formversions` rule (`getFormSchemaForYear.ts:9-19`).
- Per-year labels and ids that were not real changes are dropped. For example, 2026 `Q1.json` still has `"id": "Q1-2025"`.
- CI checks:
  - every file validates against the schema;
  - every `dependsOn` and `resetOnChange` target exists;
  - every `choiceList` name exists in the factor catalogue.

### 5.2 Data model (Postgres)

All of these tables are platform-wide, so they have no `org_id` and no row-level security tenancy. They are readable by any authenticated user and writable only through the staff publication flow.

```
factor_dataset          -- one publication, for example "DEFRA 2025 v1.0" or "CEA Baseline v20"
  id, publisher (DEFRA|CEA|ECOINVENT|CADI|EPA_HUB|LEGACY), edition, version,
  published_on, validity_kind (calendar_year|financial_year|open),
  valid_from date, valid_to date null,
  source_file_sha256, source_file_key (object storage), notes,
  status (draft|approved|published|retired), created_by, approved_by, approved_at

factor_year_set         -- what applies to one (method, question, year): the unit of publication
  id, method (defra|ghgp), question_code, year, revision int,
  status (draft|published|superseded), published_by, published_at, approved_by,
  unique (method, question_code, year) where status = 'published'

choice_item             -- dropdown and resolver options that belong to the year set
  year_set_id, list (for example 'type', 'getLoopOptions'), parent_path text (''|'vans.cng'),
  value, label, group_label, position, disabled
  unique (year_set_id, list, parent_path, value)

factor                  -- one number
  year_set_id, context_key, unit_key, unit_label, source_key, source_name,
  source_position int,  -- preserves today's "first key = default"
  factor numeric        -- exact decimal text as imported
  attrs jsonb           -- geography, validFrom/Through, scope2Basis (Decarbonisation)
  dataset_id            -- provenance: which publication this number came from
  unique (year_set_id, context_key, unit_key, source_key)

dated_factor            -- CEA and any future month-window factor
  dataset_id, method, question_code ('Q4'), context_key ('country_india'),
  unit_key ('kwh'), period_key ('FY2024-25'), valid_from date, valid_to date null,
  factor numeric, active bool
  EXCLUDE USING gist (question_code WITH =, context_key WITH =,
                      daterange(valid_from, valid_to, '[]') WITH &&) WHERE (active)

factor_alias            -- today's emissionFactorSource, for example C1 reading another code's rows
  method, question_code, reads_question_code
```

Notes on the model:

- The CEA overlap constraint turns today's "pick an arbitrary row" behaviour into an error at write time (`factors.md:462`). The importer must first confirm that the current 13 rows do not overlap. If they do, that is a migration finding for the owner to settle.
- A `source_key` stays what it is today, a per-year label such as `defra_v_1_0`, because stored entries reference it. The *publication* identity moves to `dataset_id`. This fixes P4 without rewriting history.
- Factors are stored as `numeric` holding the exact imported text. Python's `float(text)` gives the same IEEE double that JavaScript's `Number(text)` gives today. The importer flags values that are not clean numbers, such as strings saved by the visual builder or empty strings, which `Number()` turns into 0 (`question-builder.md:132`). Those values are kept with the same meaning, not "fixed".

### 5.3 Runtime lookup that maps one-to-one to today

The rest of the platform calls one function:

```
resolve(method, question, year, month?, bulk?)
  → { ctx: { unit: { label, sources: [ {key, name, factor, applicableMonths?} … ] } } }
```

|Today|New|
|---|---|
|`formversions` or year file or undated file → schema|Git form file with the latest valid-from year at or before the requested year|
|Exact-year database rows merged over the schema, then per-context closest-year fill (`get.ts:80-98`)|**Precomputed at migration.** The published year set for (question, year) holds the result of that merge for 2015–2026.|
|A year with no data yet, for example 2027 (whole fallback through the closest-year rule)|The published set of the latest year at or before the requested year, for the DEFRA method only|
|C codes: no closest-year step (`get-ghg.ts:106-124`)|Exact year only for `ghgp`. Alias through `factor_alias`.|
|CEA injection rules (`emission-factor-loader.ts:89-157`)|Ported line for line onto `dated_factor`: the same preconditions, April default, form year, `cea`/`cea_N` grouping, `applicableMonths`, and the same overwrite of a stored `cea`|
|First key is the default|Lowest `source_position`|
|Calculator (`pickFactorAndSource`), freeze on update|Unchanged. Ported as-is, including name matching and the GHG "0 when missing" quirk, until the owner decides otherwise.|

Reports, the admin page, Decarbonisation and the template all call the same `resolve`. **Decision needed:** today they use different rules (section 2.2). They agree wherever a (question, year) has database rows. The equivalence test in section 6 lists every (question, year) where they disagree, so the owner can confirm that unifying them changes no number they publish.

The precompute flattens today's merge into data once. Partial years cannot arise afterwards, because a year set is published whole.

### 5.4 Admin workflow for a new year or publication

1. **Start a draft.** Staff choose "New year set" for year Y. The draft copies the last published set, factors and choice lists, with `revision = 1`. A multiplier option stays available (round to 8 decimals, as in `factors.md:415`). This replaces both Clone and the implicit auto-fork.
2. **Import the publication.** Staff upload the DEFRA "flat file" workbook. A saved **mapping profile** turns DEFRA's Scope, Level 1–4, Column Text and UOM into (question, context key, unit). The profile is versioned data, so key renaming (P5) becomes a reviewed mapping change instead of churn. A `factor_dataset` record is created with the file hash.
3. **Diff against the previous publication.** The draft shows:
   - changed values with their % change (warn above 10%, the current constant);
   - new contexts and units, and removed ones;
   - DEFRA rows the profile does not map;
   - choice items with no factors, and factors with no choice item.
4. **Review and approve.** The maker cannot approve their own draft. An AI agent may prepare steps 1–3, but a person approves, in line with the platform rule.
5. **Publish.** One transaction makes the set immutable and supersedes the previous revision. A correction is a new revision of the same year. Existing entries do not change, because the stored snapshot wins on update (`factors.md:370-372`). The new copy should say so, instead of today's "instantly update all calculations" (`factors.md:454`).
6. **CEA.** Staff add a `dated_factor` with a financial-year validity window: April to March is the default, and a different window can be set. Overlaps are rejected.

### 5.5 Entries: reference plus snapshot

Each entry keeps today's snapshot in its payload: `emissionFactor`, `emissionSource`, `emissionSourceLabel`, `unit`, `unitLabel`. It also gains a reference, `factor_year_set_id` plus (`context_key`, `unit_key`, `source_key`), and `factor_dataset_id`.

- For migrated entries, the reference is set only when the stored value equals the resolved value. Otherwise it is null, with `factor_ref = 'historical'`, which means the factor was edited after the entry was saved.
- The update path keeps using the snapshot, never the reference.

### 5.6 GHG Protocol C1–C15

- The same tables with `method = 'ghgp'`. The year sets come from the 2020–2026 method files, merged with the database rows the way `get-ghg.ts:106-124` does it.
- Method files become `ghgp/<C>/<year>/` form versions, collapsed on identical content. The C4 and C9 duplicates become one shared file.
- Manual-factor methods, which have no factors in the files, need no year set.
- The golden export could not verify any C row: 41,477 rows are unverified (golden `README.md:51`). For C codes, equivalence is therefore proven at factor level only (section 6.2) until protocol replay exists.

---

## 6. Proving equivalence

### 6.1 One-time importer

The importer is read-only against a snapshot of the target environment. Production and dev data differ, so the importer must run against the environment that is going live.

1. Read the `formdefinitions` and `formversions` rows, the 228 Q files, the undated files, the C folders, `emission_factor_values` (including the MySQL key order as the driver returns it) and the active CEA rows.
2. **Write the form files.** Group consecutive identical schemas, after stripping factors, catalog option lists, `id` and `version`, into one versioned file. The expected result is about 7 real versions, plus one baseline per question.
3. **Build each year set.** For each (method, question, year): Q1–Q19 for 2015–2026, C codes for 2020–2026. Call **today's `getFormConfig` or `getGhgFormConfig` code**, with no CEA injection, no translation and the database connection pointed at the snapshot. Flatten the result into `factor` and `choice_item` rows. Using the old code as the source means the importer does not reimplement the merge.
4. Create `factor_dataset` rows from what the source keys suggest, for example `defra_v_1_1` in 2023 becomes DEFRA 2023 v1.1, with `publisher = LEGACY` where the source is unclear. Provenance is informational and never used in calculation.
5. Copy CEA rows to `dated_factor`. Stop with an error if any windows overlap.
6. Write a report: non-numeric factors, empty source maps (356 in 2024), orphan contexts (Q4: 25, Q19: 53), the year pairs where reports and forms disagree today, and the key-order differences between the files and MySQL.

### 6.2 Factor-level check, run in CI against the snapshot

- **Old side.** Run today's TypeScript in a read-only harness over the snapshot, like `tools/recompute.mjs` in the golden kit. Enumerate:
  - every (method, question, year) for years 2014 to 2027, so the "nothing" and "fallback" edges are included;
  - for Q4 and Q19, also every month 1–12 and `isBulkImport` true and false.

  Emit one row per (ctx, unit, source_key) with the factor, unit label, source name, source position and `applicableMonths`.
- **New side.** Run `resolve()` with the same arguments.
- **Pass condition:** identical key sets, equal factors after `float()`, which must be bit-equal and not compared with a tolerance, the same names and labels, and the same first source. Any difference fails the build, with the key printed.
- Also compare the calculator: for a fixed consumption of 1,000, the computed emission per key must be identical. This catches unit-label and default-source effects.

### 6.3 Entry-level check against the golden export

Input: `D:/esgtech-rebuild-golden/run-2026-12-12T05-28-43-506Z/entries.jsonl`, with 67,903 rows. Of the Q1–Q19 rows, 26,420 have `factor_source` and 26,392 have `factor_value`. They span 139 (question, year) pairs from 2015 to 2027.

For each Q entry that has a stored factor:

1. Rebuild the context key from `inputs`, using the unit field's `dependsOn` in the form version for that year. Look up the unit and `factor_source`.
2. Resolve the entry with **both** the old harness and `resolve()`, using the entry month and year.
3. Classify the result:

|Class|Meaning|Counts as|
|---|---|---|
|new = old = stored|Fully reproduced|Pass|
|new = old ≠ stored|The factor was edited after the entry was saved. The snapshot is kept by the freeze rule.|Pass, listed as historical drift|
|new ≠ old|The resolver changed behaviour|**Fail**|
|Context not rebuildable (hashed input, missing factor, skipped)|Not checkable|Counted and reported, never a pass|

4. Recompute the emission from the stored snapshot. It must reproduce `stored_emission` as the golden replay does today: 26,389 match, the 3 known mismatches are explained, and 34 rows are unverified (golden `README.md:48-57`).
5. Check the entry migration itself: every migrated entry carries its stored `emissionFactor`, `emissionSource` and `unit` unchanged, byte for byte.

**Acceptance:**

- zero rows in the "new ≠ old" class;
- an empty diff in 6.2;
- the counts of the other classes are signed off by the owner.

C rows go through steps 1–3 wherever a single factor applies. The rest stay "unverified", as they are in the golden run.

---

## 7. Decisions needed

1. Should reports, the admin page and the template use the single `resolve()` (section 5.3)? The equivalence report shows the affected (question, year) pairs first.
2. Should the orphan factor contexts (Q4: 25, Q19: 53) and the 356 empty source maps in 2024 be kept, or dropped after the migration? Keeping them is the default, since it changes nothing.
3. Who holds the approver role for factor publication? This needs a second staff permission (`factors.md:451`, `:494`).
4. Should future years after the latest published set keep the whole-set fallback, or should forms be blocked until a set is published? Keeping the fallback matches today's behaviour.

## Sources

- **Specs:** `docs/spec/factors.md`, `question-builder.md`, `question-catalog.md`, `entries.md`, `calculation.md`, `_platform/data-model.md` (lines 521, 546, 1167, 1233).
- **Main-dev code:** `src/app/(user)/sites/[siteId]/assessment/_form/server/{get,get-ghg,emission-factor-loader}.ts`, `src/services/database-form-engine/getFormSchemaForYear.ts`, `src/models/question-models/{GetQuestionJSON.tsx,GetEmissionFactors.ts}`, `src/app/form/lib/config-loader.ts`, `src/scripts/setup/seed-form-engine.ts`, `package.json`.
- **Measurements:** `tmp/qf/diff_years.py` (output in `tmp/qf/out.json`), `tmp/qf/inspect_changes.py`, `tmp/qf/sources.py`. Golden export: only the README and aggregate counts were used.
