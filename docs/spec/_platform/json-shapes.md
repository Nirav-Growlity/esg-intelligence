# JSON column shapes

Observed contracts for the MySQL `JSON` columns of ESGtech.ai, taken from the code that writes, reads or validates them. Supplements [data-model.md](data-model.md), which lists the columns and their generated type. Paths are relative to the product repository (`src/...`) and cited as `path:line`. The column line numbers refer to the committed main-dev `src/db/db-types.ts` (`d4a35ffd2`). That file is regenerated from the local database, so the numbers may shift, and it is behind the migrations: a column or table it does not declare is cited from the migration that adds it.

## Reading this document

- **Declared**: every column typed `Json` in the committed `src/db/db-types.ts` (66 columns on 38 tables, all plain `Json`). JSON columns that later migrations add are not in that file and are cited from the migration instead: the catalog `*_i18n` columns (`migrations/2026_10_29_catalog_localization.sql:10-16`), the supplier `translations` columns (`migrations/2026_11_20_supplier_translations.sql:6-24`), the materiality `ma_*` tables (`migrations/materiltity asseement/`), the Decarbonisation lever tables (`migrations/2026_11_decarbonisation_lever_edits.sql`), `esg_site_snapshots.kpi_values` (`migrations/2026_12_01_kpi_snapshot_values.sql:8`) and the KPI tables (`migrations/2026_11_28_kpi_new_tables.sql`).
- **Observed**: a shape stated by an active writer (a `JSON.stringify(...)` or `sql` JSON function) or by a typed or validated reader. Each has a citation.
- **Opaque**: no active code in the repository writes or interprets the column. The shape is not documented here and must be recovered from production data or the owning service. Opaque cases are listed in [Opaque and unverified](#opaque-and-unverified).
- **Dual read**: the driver returns JSON columns as either a string or an already-parsed value, so nearly every reader starts with `typeof value === "string" ? JSON.parse(value) : value`. A rebuild must accept both forms, or normalise at the data layer. Examples: `models/supplier-models/Assessments.ts:84`, `models/decarbonisation-models/action-plan-items.service.ts:88-90`, `lib/brsr-xbrl/jobRepository.ts:54-59`.
- Shapes below describe what is written, not what the database enforces. No migration adds `JSON_VALID` checks beyond the column type.
- No record data appears here. Example values are made up.

## Cross-cutting conventions

| Convention | Evidence |
|---|---|
| Locale-keyed objects: a map from locale code (`en`, `de`, ...) to text, read with `CASE WHEN JSON_VALID(col) = 1 THEN COALESCE(col->>'$.<locale>', col->>'$.en') ELSE col END`, so a legacy plain-text value that is not JSON is returned as it is. The locale is stripped to `[a-zA-Z0-9_-]` before it enters the path. | `lib/db/i18n-sql.ts:24-36` |
| Source-column fallback: `COALESCE(JSON_EXTRACT(col, '$.<locale>'), JSON_EXTRACT(col, CONCAT('$.', <source_locale column>)))`. | `lib/db/i18n-sql.ts:6-10` |
| `translations` columns on supplier tables are nested one level deeper: `{ <locale>: { <field>: text } }`, read with `$.<locale>.<column>`. | `lib/supplier-assessment/translation.ts:58-62` |
| Writers pass `JSON.stringify(...)` as a string for plain inserts and updates, and use `sql` JSON functions for partial updates (`JSON_MERGE_PATCH`, `JSON_SET`). | `models/materiality-assessment/survey.ts:244`, `models/materiality-assessment/translationCoverage.ts:141-142`, `models/materiality-assessment/invitations.ts:189` |
| `JSON_MERGE_PATCH` removes any key whose patch value is `null`. The survey code relies on that to clear an answer. | `models/materiality-assessment/survey.ts:237` |
| Empty or absent is stored as SQL `NULL`, not as `[]` or `{}`, for most optional columns. Counter-examples are listed per column. | for example `models/supplier-models/Assessments.ts:265-266`, `models/supplier-models/Questions.ts:296-297` |

## GHG assessment and emission factors

### `entries.info` (`db-types.ts:856`, nullable)

One JSON document per GHG entry. It is the submitted form payload plus the calculation result, flattened into one object. The form fields differ per question (Q1 to Q19) and per form version, so the top level is **open**. Only the calculation keys below are stable across all writers.

| Key | Type | Source | Cite |
|---|---|---|---|
| (all submitted form fields) | any | `...formPayload` spread first | `app/api/assessment/v2/insert/route.ts:189`, `update/route.ts:183`, `bulk-insert/route.ts:316` |
| `emissionFactor` | number or null | calculator result | `insert/route.ts:191` |
| `emissionSource` | string | result `source`, else the submitted `emissionSource` | `insert/route.ts:192` |
| `emissionSourceLabel` | string | calculator result | `insert/route.ts:193` |
| `emissions` | number (tCO2e) | calculator result, also copied to `entries.emission` as a string | `insert/route.ts:194`, `insert/route.ts:215` |
| `unitLabel` | string or null | result, else submitted, else `null` | `insert/route.ts:195` |
| `supporting_doc` | string (storage key) | only when a file was uploaded | `insert/route.ts:196` |
| `energy` | object | only for questions that return energy (code comment names Q1, Q4, Q5, Q19); inner shape is **opaque** | `insert/route.ts:197-198`, `update/route.ts:189-190`, `bulk-insert/route.ts:322` |
| `...emissionResult` | any | `insert` spreads the whole calculator result before the named keys, so extra result keys also land in `info`. `update` and `bulk-insert` do not. **Contradiction between writers**, see open questions | `insert/route.ts:190` vs `update/route.ts:182-191` |

Variants:

- **Skipped month**: `{ status: "skipped", skipRemark, questionCode, formVersion }` and `emission` is `NULL`. `app/api/assessment/v2/skip/route.ts:103-108`, `:120-121`. Code that sums `emissions` must tolerate entries with no calculation keys.
- **Return flight**: created when `return_flight === "yes"` and both airports are present (`insert/route.ts:307`), for any question code. Only the shipped Q10 definition declares a `return_flight` field (`app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q10.json`). It is a second entry whose payload is the first with `origin_airport` and `destination_airport` swapped, `return_flight: "no"`, and `remark` suffixed with ` (Return Flight)`. `insert/route.ts:309-334`, stored at `:348`.
- **Paired Q4 and Q17 entries**: a Q4 entry also produces a Q17 entry when the feature `ghg.scope3.defra` is enabled. Editing either side rewrites the other's `info`. `insert/route.ts:236-290`, `update/route.ts:286-412`.

Readers that rely on specific keys: `models/entries-models/get.ts:55-58` reads the first non-null of `$.emissionSourceLabel`, `$.emissionSource`, `$.type`, `$.source` as the sub-question label. The string `'null'` is also treated as missing.

### `ghg_protocol_entries.info` (`db-types.ts:1257`, nullable)

Same role for the GHG Protocol (Scope 3 category) entry table. Only `$.methodology` is read by the code inspected, as the sub-question label (`models/entries-models/get.ts:133`). The rest of the shape is **opaque**; writers live in one-off scripts and are not active (see `scripts/ghg-protocol/*`).

### `entries` revision payloads (`old_data`, `new_data`)

These are not declared `Json` in the generated types. The revision routes still parse them as `string | object`, giving an old and new copy of an `info`-shaped payload (`app/api/assessment/v2/revisions/[entryId]/route.ts:118-122`, `app/api/assessment/v2/revisions/question/route.ts:143-146`). Treated as JSON text with the same shape as `entries.info` for the audited entry.

### `emission_factor_values.units_json` (`db-types.ts:833`)

A map for one `(question_code, year, context_key)` row. Keys are unit codes, each holding a label and a per-source factor:

```json
{
  "kwh": {
    "label": "kWh",
    "source": {
      "defra_v_1_0": { "name": "Defra v 1.0", "factor": 0.727 },
      "cea": { "name": "CEA FY2024-25", "factor": 0.730 }
    }
  }
}
```

Shape documented in the product `CLAUDE.md` (Emission Factors section, `CLAUDE.md:199-201`). Loaded as `emissionFactors[context_key][year] = parsed units_json` (`app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:33-47`). Whether `source` always has these keys, and what other sources exist, is a data question (**open**).

### `formversions.formSchema` (`db-types.ts:1237`)

The versioned form definition for one question and starting year. Two generations coexist:

| Generation | Shape | Cite |
|---|---|---|
| Current | `{ fields: [...], emissionFactors: { ... } }` | `app/api/admin/emission-factors/bulk-import/route.ts:161-167` |
| Legacy | emission factors under the key `emission_factor` instead of `emissionFactors` | `bulk-import/route.ts:165-167` |

The importer chooses the key by testing for `emissionFactors` (`:165-166`) and defaults to `{ fields: [], emissionFactors: {} }` when no row exists (`:163`). `fields` is an array of field definitions whose shape is **opaque** here (the form engine owns it). Clone and import write the whole object back with a changelog string (`bulk-clone/route.ts:63-69`, `:134-136`; `bulk-import/route.ts:224-228`). Readers must also accept a string or an object (`admin/emission-factors/template/route.ts:62-65`).

## ESG data management

### `esg_data_management_question_values.values_json` (`db-types.ts:966`) and `corporate_disclosures_question_values.values_json` (`:444`)

A **packet**: one JSON object per `(submission_id, question_code)` with one flat key per field in that section, `field_key -> value`. Writer: `models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:381-386` (insert, with `onDuplicateKeyUpdate` at `:393-394`). Merge rule: the packet starts as the submitted section values (`:327`). Existing keys not in the submission are carried over only if they are allowed for the question code and are not a foreign context key (prefix `p3_`, suffix `_applicable`, prefix `applicable_`, or one of `revenue`, `turnover`, `production_output`, `ppp_adjusted_revenue`). For a full-section save, keys belonging to the section being saved (exact or `<key>_` prefix) are also dropped (`:335-360`). A partial edit keeps all other allowed keys.

| Aspect | Rule | Cite |
|---|---|---|
| Value types | number (from a numeric column), string, or a nested array or object. Structured values are also stored in `value_text` as a JSON string and re-parsed when the text starts with `{` or `[` | `SaveESG_Data_ManagementSubmission.tsx:287-295` |
| Empty values | `null`, `undefined`, `""` are skipped when collecting active keys. The reader also treats `"[]"`, `"{}"`, `"[{}]"` as empty | `SaveESG_Data_ManagementSubmission.tsx:526-531`, `GetESG_Data_ManagementSubmissionDetail.tsx:50-53` |
| Revision token | `sha256(rawValuesText + ":" + approval_status)` first 16 hex chars; a null `approval_status` is hashed as `none` (corporate packets have no status column); `"v0_empty"` when the packet or its `values_json` is null | `SaveESG_Data_ManagementSubmission.tsx:55-60` |
| Applicability flag | applicability keys inside the packet are read with `$.<key>`; the values `no`, `false`, `0` (case-insensitive) mean "not applicable" | `models/ESG_Data_Management-models/ApprovalPackets.ts:8-14` |
| Water balance | the sibling packet is parsed and read for withdrawn and discharged totals | `models/ESG_Data_Management-models/CheckWaterBalance.ts:34-52` |

The `corporate_disclosures_*` table has no `approval_status` and is outside maker-checker (`SaveESG_Data_ManagementSubmission.tsx:391`, comment at `:398`). Field keys are defined by the per-section schema files under `app/(user)/ESG_Data_Management/config/fields/**/*.json` (read at `SaveESG_Data_ManagementSubmission.tsx:123-127`), so the key set is **open** from the database's point of view.

### `esg_site_snapshots.source_submission_ids` (`db-types.ts:1157`)

The writer stores `JSON.stringify(submissionIds)` where `submissionIds` is `{ corporate: number[], sites: { "<siteId>": number[] } }` (default `{ corporate: [], sites: {} }`) or a plain `number[]` (`services/snapshot-service.ts:745-748`, type `types/snapshot-types.ts:19-22`, `:29`). The lineage check in `app/api/admin/duckdb-visual/route.ts:129-141` counts a row as linked only when the value is a non-empty array (or a JSON string of one), so an object-shaped value counts as unlinked. Which of the two shapes older rows hold is **unverified**.

### Catalog localisation: `esg_questions.name_i18n`, `title_i18n`, `description_i18n`; `esg_options.option_label_i18n`, `observations_i18n`, `recommendations_i18n`, `annexure_i18n` (named at `migrations/2026_10_29_catalog_localization.sql:10-16`; not declared in main-dev `db-types.ts`)

Locale-keyed objects, `{ en: "...", de: "..." }`, selected through `jsonLocale` (`models/esg-question-model/localizedSelections.ts:9-56`, `lib/db/i18n-sql.ts:24-36`). `en` is the fallback, and a value that is not valid JSON is returned unchanged (`lib/db/i18n-sql.ts:30-35`). `annexure_i18n` has no reader in the active code (**opaque**).

### `questions.name`, `title`, `label`, `description` (`db-types.ts:1799-1807`)

GHG question catalogue text. Same locale-keyed shape, but the committed types declare all four as plain `string` and the reader passes through a value that is not valid JSON (`lib/db/i18n-sql.ts:30-35`), so legacy plain-text rows exist alongside locale-keyed ones. Read with `jsonLocale("questions.name", "en")` (`models/entries-models/get.ts:52`, `:130`). Seed migration: `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql`.

### `brsr_reports` (`db-types.ts:351-357`)

| Column | Shape | Cite |
|---|---|---|
| `general_disclosures` | array of field objects | write `models/brsr-models/BrsrReport.ts:20`, `:44`; read `app/(user)/brsr/overview/page.tsx:59` |
| `process_disclosures` | array of field objects | `BrsrReport.ts:21`, `:45`; `overview/page.tsx:60` |
| `detail_disclosures` | array of sheets (nullable) | `BrsrReport.ts:22`, `:46`; `api/brsr/report/generate/generate-brsr-pdf-worker.ts:95`, `:2095` |
| `principle_disclosures` | array of principle sheets (nullable) | `BrsrReport.ts:23`, `:47`; `overview/page.tsx:61` |
| `final_review_py_data` | array (written `[]` for an empty template); inner shape **opaque** | `BrsrReport.ts:25-28`, `:48`; `app/api/brsr/empty/route.ts:41` |

Field object as read by the overview page: `{ tag?: string, isHeader?: boolean, value?: unknown, values?: unknown[] }`. A principle sheet is `{ isDetailSheet?: boolean, fields?: Field[] }` (`app/(user)/brsr/overview/page.tsx:7-8`). Header rows are not counted as answerable (`:21-22`). A filled value is any value that is not null, not undefined and not blank after `String(v).trim()` (`:19`). The disclosure arrays are copied from a template file when a blank report is created (`app/api/brsr/empty/route.ts:27-41`), so the full field vocabulary is defined by that template and is **open** here.

### `brsr_generation_payloads.payload_json` (`db-types.ts:338`)

Saved source payload for a BRSR output. No active writer was found in the code searched. **Opaque**.

### `brsr_xbrl_jobs` (`db-types.ts:408`, `:413`, `:418`)

| Column | Shape | Cite |
|---|---|---|
| `input_json` | the full report data object passed to the job (`input.reportData`) | `lib/brsr-xbrl/jobRepository.ts:175` |
| `output_keys` | `{ "report": "<storage key>" }`; set together with `status = 'completed_pending_notify'` | `jobRepository.ts:261-265` |
| `summary` | object; written on success and optionally on failure (`null` when none). Inner keys **opaque** | `jobRepository.ts:265`, `:336` |

## KPI monitoring

### `kpi_scope_settings.horizons` (DDL `migrations/2026_11_28_kpi_new_tables.sql:18`)

The target horizons of one organization or site scope, an array in display order: `{ key: string, label?: string, year: number, locked: boolean }` (`services/kpi-monitoring/kpi-scope-settings-repository.ts:27`). The built-in keys `near` and `long` are stored without a `label`; the screens and the report translate them. A custom horizon stores the label its user typed (`:7-8`, `:47-56`). The whole array is rewritten on every save (`:74-103`). A reader accepts a JSON string or a parsed array, treats null as no horizons, and takes the array position as the sort order (`:36-45`). The migration builds it from the old horizon rows the same way (`migrations/2026_11_28_kpi_new_tables.sql:98-112`).

### `kpi_tracking.targets` (DDL `migrations/2026_11_28_kpi_new_tables.sql:39`)

An object keyed by horizon key, one entry per target: `{ year: number, value: string, direction: "Increase" | "Decrease" | "Maintain", status: "Draft" | "Active", notes: string | null }` (`services/kpi-monitoring/kpi-tracking-repository.ts:15`, `:39-40`; directions `kpi-monitoring/kpi-target-validation.ts:1-5`). `value` is a string, not a number (`:455`). Reads treat null as `{}` (`:42-44`). Saving one target rewrites the object with that key replaced (`:462`); removing a horizon deletes its key from every KPI of the scope and stores SQL `NULL` when nothing is left (`:520-527`); removing a KPI stores `is_deleted = 1` and `NULL` targets (`:229`, `:256`).

### `kpi_custom.location_ids` (DDL `migrations/2026_11_28_kpi_new_tables.sql:63`)

An array of the locations a custom KPI belongs to: site ids, where `null` stands for the Organization level; a SQL `NULL` column means organization-wide (`services/kpi-monitoring/kpi-custom-repository.ts:21-25`). Written with `JSON.stringify(input.locationIds)` on create and update (`:102`, `:245`). The service de-duplicates the list, requires at least one entry ("Select at least one location.") and checks that every site id exists in the organization and is not deleted (`services/kpi-monitoring/custom-kpi-service.ts:147-165`). The driver returns it already parsed (`kpi-custom-repository.ts:22`).

### `esg_site_snapshots.kpi_values` (DDL `migrations/2026_12_01_kpi_snapshot_values.sql:8`)

`{ revision: string, values: { "<kpiId>": StoredKpiValue } }`, the catalogue KPI values resolved from the snapshot's `data_json` (`kpi-monitoring/kpi-snapshot-values.ts:5-6`). `StoredKpiValue` is the KPI resolution without its catalogue fields (id, name, pillar, classification, unit); its inner keys come from `kpi-monitoring/kpi-value-resolver.ts` and are **opaque** here. Written with `JSON.stringify` together with `kpi_values_at = calculated_at` by the snapshot upsert (`services/snapshot-service.ts:749-772`). A row is fresh only when `revision` equals `KPI_VALUES_REVISION` and `kpi_values_at` equals `calculated_at`; stale rows are resolved again and updated only if `calculated_at` is unchanged (`services/kpi-monitoring/kpi-snapshot-values-repository.ts:33-70`).

## Supplier assessment

### `sa_assessments`

| Column | Shape | Written | Read |
|---|---|---|---|
| `theme_scores` (`:1908`) | `{ "<themeId>": number }`, rounded | `models/supplier-models/Assessments.ts:158` | `models/supplier-models/Dashboard.ts:11` |
| `pillar_scores` (`:1897`) | `{ "<pillarId>": number }`, rounded | `Assessments.ts:159` | `models/supplier-models/SupplierPortal.ts:113-114` (averages per pillar) |
| `gap_codes` (`:1892`) | `string[]` of gap codes | `Assessments.ts:160` | not read in the files inspected |
| `pillar_weights` (`:1898`) | `{ "<pillarId>": number }`; snapshot of the live weights taken at submit | `Assessments.ts:304` | `Assessments.ts:120-124`: the saved value is used if present, otherwise the current weights |

The score columns are denormalised results stored so list pages never read the answers (comment at `models/supplier-models/Dashboard.ts:13`).

### `sa_answers` (`db-types.ts:1872`, `db-types.ts:1875`; `translations` added by `migrations/2026_11_20_supplier_translations.sql:22`)

| Column | Shape | Cite |
|---|---|---|
| `option_ids` | `number[]`, only for multiple choice; `NULL` when none picked | write `Assessments.ts:265`; read `:105` (defaults to `[]`) |
| `grid_answers` | `{ "<rowId>": <optionId> }`; `NULL` when empty | write `Assessments.ts:266`; read `:106` (defaults to `{}`) |
| `translations` | typed translations: `{ "<field>": { source: <locale>, <locale>: text, ... } }` for `value_text` and `comment` | `lib/supplier-assessment/translation.ts:257-260`, `:264`, read `:267-270`, `models/supplier-models/Assessments.ts:91` |

One answer row exists per question. Multiple choice and grid answers are packed into JSON on that row (comment at `Assessments.ts:262`). The `value_number`/`value_text` columns are filled by question `type` (`:267-268`).

### `sa_questions` (`db-types.ts:1993`, `:2001`, `:2003`; `translations` added by `migrations/2026_11_20_supplier_translations.sql:6`)

| Column | Shape | Cite |
|---|---|---|
| `rows` | `[ { id: number, label: string } ]` for `grid` questions, `NULL` otherwise | `models/supplier-models/Questions.ts:296`, type `QuestionRow` `:34-37`; read `Questionnaires.ts:84` |
| `documents` | `[ { id, label } ]`, `NULL` when none | `Questions.ts:297` |
| `refs` | JSON of the `refs` input, written only when supplied. Element shape **opaque** | `Questions.ts:295` |
| `translations` | `{ "<locale>": { text?, guidance?, unit?, evidence_example?, why?, fix?, rows?: { "<rowId>": text }, documents?: { "<docId>": text } } }` | type `QuestionTranslations`, `lib/supplier-assessment/translation.ts:17-21`; write `Questions.ts:318-321` |

Rule: ids of kept rows and documents survive an edit; new ones take `max(id) + 1`, so grid answers, follow-ups and attached files still point at the right row (`Questions.ts:275-279`). A translation is used only when it is a non-empty string, otherwise the source text shows (`Questions.ts:115-116`).

### Other supplier translation columns

| Column | Shape | Cite |
|---|---|---|
| `sa_question_options.translations` (`migrations/2026_11_20_supplier_translations.sql:7`) | `{ "<locale>": { label?, meaning? } }` | `translation.ts:22`, write `Questions.ts:314` |
| `sa_themes.translations` (`migrations/2026_11_20_supplier_translations.sql:8`) | `{ "<locale>": { name } }` | `translation.ts:23`, write `models/supplier-models/Themes.ts:47`, `:59` |
| `sa_pillars.translations` (`migrations/2026_11_20_supplier_translations.sql:9`) | `{ "<locale>": { name } }` | `translation.ts:23`, write `models/supplier-models/Pillars.ts:32` |
| `sa_questionnaires.translations` (`migrations/2026_11_20_supplier_translations.sql:14`) | `{ "<locale>": { name, description? } }`; locale set includes `en` | `translation.ts:24`, `:211` (hash of `[name, description]`) |
| `sa_campaigns.translations` (`migrations/2026_11_20_supplier_translations.sql:24`), `sa_actions.translations` (`migrations/2026_11_20_supplier_translations.sql:23`) | not traced to a writer in this pass | **opaque** |

`Target` locales are all supported locales except `en`; the source language is stored separately (`translation.ts:14-15`).

## Materiality assessment

### `ma_assessments` (no interface in main-dev `db-types.ts`; DDL `migrations/materiltity asseement/08_ma_assessments.sql:13-18`)

| Column | Shape | Cite |
|---|---|---|
| `frameworks` | array of framework values; written with `JSON.stringify(frameworks)`. Likely `{ code, ref }` (type `FrameworkRef`), not confirmed at the write site | `models/materiality-assessment/assessments.ts:227`, `:264`; type `models/materiality-assessment/results.ts:14` |
| `questions` | `[ { id: number, required: boolean } ]` | write `assessments.ts:326`; type `QuestionRef` `results.ts:12`, read `:63` |
| `group_weights` | object keyed by stakeholder group id; set at launch, then patched by `JSON_MERGE_PATCH` | `assessments.ts:486`, `models/materiality-assessment/invitations.ts:189` |
| `results` | `{ topics: TopicScore[] }`, see below | write `results.ts:111-113`, type `:32-34` |
| `reports` | no active writer found. **Opaque** | - |

`TopicScore` (`results.ts:23-30`, populated `:99-108`): `{ id, impact, financial, overall, priority, material, n, groups: { "<groupId>": { impact, financial, n } } }`. `impact`, `financial` and `overall` are numbers or null. Note the weight of a stakeholder group comes from a fixed tier table, not from `group_weights` (`results.ts:75-77`), so the stored `group_weights` is informational on this path (see open questions).

### `ma_invitations.answers` (`migrations/materiltity asseement/09_ma_invitations.sql:11`)

`{ "<questionId>": number | number[] | string }`. Validated by `answersSchema`: keys must match `^\d+$`; values are a number (rating, boolean, single choice), a non-empty integer array (multiple choice), a string up to 5000 characters (text), or `null` (clear) (`lib/materiality-assessment/schemas.ts:102-110`; stored type `StoredAnswers`, `results.ts:15`). Each answer is merged with `JSON_MERGE_PATCH` and a `null` removes the key (`survey.ts:237`, `:244`). On submit, every question marked `required` must hold a non-null value, and for a string it must be non-blank after trim (`survey.ts:226-235`).

### `ma_questions` (`migrations/materiltity asseement/04_ma_questions.sql:8-12`) and related bank columns

| Column | Shape | Cite |
|---|---|---|
| `text`, `help_text` | locale-keyed objects | `models/materiality-assessment/questions.ts:351-352` |
| `options` | `[ { id: number, score: number or null } ]`; `NULL` when the question has no options | `questions.ts:353`; type `QuestionOption` `results.ts:13` |
| `option_labels` | `{ "<locale>": { "<optionId>": label } }`; reads select one locale and receive its inner object as JSON text | write `questions.ts:354`; read `survey.ts:117-120`, `invitations.ts:316-318` |
| `frameworks` | array; `NULL` when empty | `questions.ts:355` |
| `ma_topics.name`, `short_name`, `description` (`migrations/materiltity asseement/02_ma_topics.sql:5-7`), `frameworks` (`:8`) | locale-keyed objects; `frameworks` is an array | `models/materiality-assessment/topics.ts:128-131` |
| `ma_isic_classifications.name` (`migrations/materiltity asseement/01_ma_isic_classifications.sql:6`) | locale-keyed object | `models/materiality-assessment/classifications.ts:207` |
| `ma_frameworks.description` (`migrations/materiltity asseement/03_ma_frameworks.sql:4`) | locale-keyed object or `NULL` | `models/materiality-assessment/frameworks.ts:67`, `:102` |
| `ma_stakeholder_groups.name` (`migrations/materiltity asseement/06_ma_stakeholder_groups.sql:6`) | locale-keyed object | seed script only; **opaque** for runtime writers |

Per-locale partial updates use `JSON_SET(col, '$.<locale>', value)` (`translationCoverage.ts:141-142`).

### Older materiality tables

`materiality_questions.options` (`:1432`), `materiality_survey_answers.answer_value` (`:1462`), `materiality_survey_questions.override_options` (`:1476`), `org_materiality_questions.options` (`:1617`): not traced to an active writer in this pass. **Opaque**. Migrations exist (`migrations/2026_06_create_materiality_questions.sql`, `migrations/2026_06_create_materiality_surveys.sql`, `migrations/2026_07_consolidated_materiality_tables.sql`, `migrations/2026_06_29_create_org_materiality_questions.sql`) and may show intended column use.

## Decarbonisation

| Column | Shape | Cite |
|---|---|---|
| `decarbonisation_readiness_checklists.selected_items` (`:598`) | array of unique ids, each from `SBTI_CHECKLIST_ITEMS`, at most 10 | validation `models/decarbonisation-models/readiness-checklist.ts:4-5`; write `readiness-checklist.server.ts:35`; read `:9-11` |
| `decarbonisation_action_plan_items.emission_months`, `represented_months`, `overlap_flags` (`:539`, `:558`, `:548`) | arrays of strings; a saved dynamic item is valid only if the first two are arrays | `models/decarbonisation-models/action-plan-items.service.ts:211-215`, `:456-457`; flags rewritten at `:834-835` |
| `decarbonisation_action_plan_items.translations` (`migrations/2026_11_decarbonisation_create_final_schema.sql:407`), `decarbonisation_action_item_edits.translations` (`migrations/2026_11_decarbonisation_lever_edits.sql:79`), `decarbonisation_custom_actions.translations` (`migrations/2026_11_decarbonisation_lever_edits.sql:113`) | per-action localised text; shape **opaque**, produced by `services/decarbonisation/action-translation.service.ts` | see service |
| `decarbonisation_action_plan_revisions.group_outcomes` (`:582`) | array of group objects; a generation counts as versioned when every group has `fingerprintVersion === "source-data-v2"` | `action-plan-items.service.ts:462-467`; other keys **opaque** |
| `...revisions.selected_item_ids` (`:588`), `planning_snapshot` (`:585`), `target_year_contributions` (`:592`) | arrays; a selection-cleared revision writes `[]` for all three; `planning_snapshot` equals `null` in a comparison at `:651` and a `plans` value at `:957`, so the inner shape is **opaque** | `action-plan-items.service.ts:722-725`, `:744-746`, `:651`, `:957` |
| `decarbonisation_revisions.changed_fields` (`:612`) | `string[]` | `revision.repository.ts:31` |
| `decarbonisation_revisions.before_snapshot` (`:611`), `after_snapshot` (`:610`) | target snapshot object (`before` is `NULL` on creation, `after` is always set). Keys include `name`, `baseYear`, `targetYear`, `targetType`, `reportingPeriod`, `scenario`, `status`, `companyType` (`SME` or `CORPORATE` or null), `peerSector`, `targetingApproach`, `scope3Pathway`, `groups[]` with `groupType` and `reductionPercent` | `revision.repository.ts:32-33`; reader type `app/(user)/decarbonisation/targets/components/RevisionHistoryDrawer.tsx:14-28`; tolerant parser `models/decarbonisation-models/target.service.ts:1079-1091` (returns `null` for a non-object or invalid JSON) |
| `decarbonisation_action_revision_content.payload`, `..._action_scenarios.inputs_snapshot`, `source_snapshot`, `..._project_assessments.input_snapshot`, `validation_snapshot`, `calculation_snapshot`, `..._sbti_assessment_checks.actual_value`, `required_value`, `evidence_snapshot`, `..._sbti_assessments.evidence_snapshot`, `inventory_snapshot`, `organization_profile_snapshot`, `target_snapshot` | these tables are retired: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1282-1294` renames them to `_retired_<name>_20261130`, no active code references them, and main-dev `db-types.ts` no longer declares them (data-model.md) | **opaque** |

## Platform, accounts and administration

| Column | Shape | Cite |
|---|---|---|
| `growlity_admin_user_permission.permissions_json` (`:1282`) | `AdminPermissionKey[]` (for example `"dashboard.view"`, `"organizations.update"`). Readers drop unknown strings and treat non-arrays as `[]`. Super admin gets the full list regardless of the stored value | write `app/api/admin/role-management/users/[userId]/permissions/route.ts:56-57`, `.../users/route.ts:112`, `:178`; read `models/user-models/AdminAccess.ts:14-20`, `:87`, `.../users/route.ts:35-39`; keys `types/admin-access.ts:7-33` |
| `growlity_admin_role.permissions_json` (`:1276`) | no active reader or writer in code; migrations only. **Opaque** | `migrations/2026_10_05_create_admin_role_management.sql` |
| `admin_change_requests.payload_json` (`:53`) | the change body as an object (`Values = Record<string, unknown>`); replayed as a JSON request body or, for multipart types, one form field per key with object values re-stringified | write `models/admin-models/ChangeRequests.ts:180`; replay `:367-379` |
| `admin_change_requests.before_json` (`:43`, nullable) | prior state object | `ChangeRequests.ts:182` |
| `admin_change_requests.file_json` (`:49`, nullable) | `{ r2_key: string, name: string, type: string }` for a held upload | `ChangeRequests.ts:13`, `:181`, `:378` |
| `notifications.data_json` (`:1526`) | free object supplied by the caller, always stringified; a bad value reads back as `{}`. Observed: `{ changeRequestId }` for `admin.change.requested`; in tests `{ reportType, issue }` and `{ reportType }` | `lib/notifications/notificationRepository.ts:37-43`, `:129`; `models/admin-models/ChangeRequests.ts:216`; examples `lib/notifications/notificationRepository.test.ts:49`, `:77` |
| `audit_logs.changed_fields` (`:314`, nullable) | `string[]` of field names, set only when both before and after exist and at least one field changed | `models/log-models/recordAudit.ts:53` |
| `login_logs.ip_check` (`:1392`, nullable) | JSON of an IP lookup result; inner keys **opaque** | `lib/auth.ts:382`; see contradiction below |

Snapshot columns of the audit log (before and after copies) are not typed `Json` but are JSON text. Rule: the payload is redacted, serialised, and kept if it fits `SNAPSHOT_PREVIEW_LIMIT` bytes; otherwise it becomes `{ _truncated: true, size, changed: { <key>: value } }`; if even that is too large it becomes `{ _truncated: true, size }` (`models/log-models/recordAudit.ts:16-28`). A failed audit write rolls the business write back (`recordAudit.ts:30`).

## AI assistant

| Column | Shape | Cite |
|---|---|---|
| `ai_corrections.embedding` (`:141`), `ai_knowledge_chunks.embedding` (`:217`) | embedding vector | read as a selected column in `models/assistant/getCorrections.ts:13`; element type and dimension **opaque** |
| `ai_eval_results.details` (`db-types.ts:168`) | `ai_eval_results` is read in `app/api/assistant/status-check/route.ts:51` and `models/assistant/listEvalResults.ts`. The earlier `ai_data_sharing_consents.approved_categories` table is retired (`migrations/2026_11_retire_ai_data_sharing_consents.sql`) and `ai_learned_mappings` no longer exists on main-dev | **opaque** |

## Policycraft

`policycraft_cover_templates.composition_json` (`:1641`), `policycraft_documents.policy_json` (`:1662`) and `imported_policy_json` (`:1659`), `policycraft_manager_invitations.organization_ids_json` (`:1681`), `policycraft_manager_progress.sections_json` (`:1705`), `policycraft_manuals.manual_json` (`:1720`) and `imported_context_json` (`:1717`), `policycraft_organization_profiles.profile_json` (`:1737`), `policycraft_task_events.details_json` (`:1754`): no code in `src/` references these tables. The only mentions are in generated types and in documents (`docs/merge_progress_record.md`, `DECARBONISATION_CHANGES.md`). **All opaque**: the owning service is not in this repository.

## Opaque and unverified

| Item | Why |
|---|---|
| Whole Policycraft group (9 columns on 7 tables) | no code in the repo |
| Decarbonisation snapshot columns on unused tables (13 columns) | tables retired |
| `entries.info.energy` inner keys, `emission_factor_values.units_json` full key set, `formversions.formSchema.fields` element shape | owned by the calculators and form engine |
| `brsr_reports.*` field vocabulary, `final_review_py_data` | owned by the BRSR template |
| `sa_questions.refs`, `sa_campaigns.translations`, `sa_actions.translations` | writer not traced |
| `ma_assessments.reports`, `ma_stakeholder_groups.name` runtime writer, old materiality tables | no active writer found |
| `ai_*` JSON columns, `login_logs.ip_check` keys, `growlity_admin_role.permissions_json` | no active interpreter |
| `esg_site_snapshots.kpi_values.values[*]` inner keys | owned by the KPI value resolver (`kpi-monitoring/kpi-value-resolver.ts`) |
| `esg_site_snapshots.source_submission_ids` on older rows (array or `{ corporate, sites }`) | both shapes are declared, which one a row holds is not recorded |

## Open questions

1. `insert` spreads the whole calculator result into `entries.info` (`app/api/assessment/v2/insert/route.ts:190`) while `update` and `bulk-insert` store only named keys (`update/route.ts:182-191`, `bulk-insert/route.ts:315-323`). So an entry's `info` keys depend on which route last wrote it. **DECIDE** which set is canonical.
2. `login-logger.ts` writes `ip_check: data.ipCheck || ""` (`utils/login-logger.ts:21`), an empty string for a `JSON` column, while `lib/auth.ts:382` writes valid JSON. MySQL rejects `""` as JSON, so the logger path may fail or may be unused. **Unverified**.
3. `ma_assessments.group_weights` is stored (`assessments.ts:486`) and patched (`invitations.ts:189`), but scoring takes weights from a fixed tier table instead (`results.ts:75-77`). Whether the stored value is ever read is **unverified**.
4. `models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:287-295` stores structured values as JSON text inside `value_text`, then re-parses any string that merely starts with `{` or `[`. A plain text answer that begins with a bracket is re-interpreted as JSON, and a failed parse falls back to the raw string. **FIX candidate**, behaviour to confirm.
5. `entries.form_payload` is read by `app/api/assessment/v2/update/route.ts:145-148` as old data for the audit trail, but no such column is declared in `db-types.ts`. Probably a stale name. **Unverified**.
6. Supplier `grid_answers` keys are row ids as object keys (strings) while the typed shape says `Record<number, number>` (`Assessments.ts:106`). JSON object keys are always strings. Readers must convert.
7. The committed `src/db/db-types.ts` has no `kpi_tracking`, `kpi_custom`, `kpi_scope_settings` or `kpi_monitoring_reports` interface, yet the KPI code imports `KpiTracking` and `KpiCustom` from it (`services/kpi-monitoring/kpi-tracking-repository.ts:2`, `services/kpi-monitoring/kpi-custom-repository.ts:2`). The typings only exist after regeneration from a migrated database, so the JSON columns of those tables are cited from the DDL here.
8. `jsonLocale` returns a value that is not valid JSON unchanged (`lib/db/i18n-sql.ts:30-35`), and the committed types declare `questions.name`, `title`, `label` and `description` as plain `string`. Whether production still holds plain-text rows in those columns, or only locale-keyed objects after `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql`, is a data question (**open**).

## Sources

- `src/db/db-types.ts`
- `src/app/api/assessment/v2/{insert,update,bulk-insert,skip}/route.ts`, `revisions/*/route.ts`
- `src/models/entries-models/get.ts`
- `src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts`
- `src/app/api/admin/emission-factors/{bulk-import,bulk-clone,template}/route.ts`
- `src/models/ESG_Data_Management-models/*`
- `src/models/brsr-models/BrsrReport.ts`, `src/lib/brsr-xbrl/jobRepository.ts`, `src/app/(user)/brsr/overview/page.tsx`, `src/app/api/brsr/empty/route.ts`
- `src/models/supplier-models/*`, `src/lib/supplier-assessment/translation.ts`
- `src/models/materiality-assessment/*`, `src/lib/materiality-assessment/schemas.ts`
- `src/models/decarbonisation-models/{action-plan-items.service,readiness-checklist,readiness-checklist.server,revision.repository,target.service}.ts`
- `src/models/admin-models/ChangeRequests.ts`, `src/models/user-models/AdminAccess.ts`, `src/types/admin-access.ts`, `src/app/api/admin/role-management/**`
- `src/lib/notifications/notificationRepository.ts`, `src/models/log-models/recordAudit.ts`, `src/lib/auth.ts`, `src/utils/login-logger.ts`
- `src/lib/db/i18n-sql.ts`
- `src/services/kpi-monitoring/{kpi-scope-settings-repository,kpi-tracking-repository,kpi-custom-repository,custom-kpi-service,kpi-snapshot-values-repository}.ts`, `src/kpi-monitoring/{kpi-snapshot-values,kpi-target-validation}.ts`
- `src/services/snapshot-service.ts`, `src/types/snapshot-types.ts`
- `migrations/2026_11_28_kpi_new_tables.sql`, `migrations/2026_12_01_kpi_snapshot_values.sql`, `migrations/2026_11_20_supplier_translations.sql`, `migrations/2026_11_decarbonisation_lever_edits.sql`, `migrations/materiltity asseement/`
- `CLAUDE.md` (emission factor structure)
