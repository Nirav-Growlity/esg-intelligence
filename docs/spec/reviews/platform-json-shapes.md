# Review: _platform/json-shapes.md

Reviewer: independent, fresh. Selection method: every distinct claim about a writer-backed JSON shape was enumerated from the doc, then 15 spread across the GHG, ESG data, supplier, materiality, decarbonisation, platform and BRSR sections were read at source (the first claim of each section, then evenly spaced). Paths are relative to `src/` in D:/esgtech-main-dev (read only). No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|`entries.info` = payload spread, then named calculation keys; `insert` also spreads the whole result|app/api/assessment/v2/insert/route.ts:188-199|CONFIRMED|
|2|`update` and `bulk-insert` store only named keys, no result spread|app/api/assessment/v2/update/route.ts:182-191; bulk-insert/route.ts:315-323|CONFIRMED|
|3|Skipped month info `{status, skipRemark, questionCode, formVersion}`, `emission` NULL|app/api/assessment/v2/skip/route.ts:103-121|CONFIRMED|
|4|Return flight entry: "Q6 style", swapped airports, remark suffix|app/api/assessment/v2/insert/route.ts:306-334; config/questions/2026/Q10.json|CONTRADICTED on the label: the trigger is generic and only Q10 declares `return_flight` (fixed)|
|5|Q4 produces Q17 entry when feature `ghg.scope3.defra` is on|insert/route.ts:237|CONFIRMED|
|6|Sub-question label is first non-null of four info keys, `'null'` treated as missing; `ghg_protocol_entries` reads `$.methodology`|models/entries-models/get.ts:54-59, :133|CONFIRMED|
|7|`formSchema` key chosen by testing `emissionFactors`, default `{fields: [], emissionFactors: {}}`|app/api/admin/emission-factors/bulk-import/route.ts:161-167|CONFIRMED|
|8|`values_json` packet inserted with upsert|models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:381-394|CONFIRMED|
|9|Merge rule: same-name keys replaced, unrelated existing keys kept|SaveESG_Data_ManagementSubmission.tsx:327-366|CONTRADICTED: only allowed, non-foreign keys survive; section keys dropped on a full-section save (fixed)|
|10|Revision token `sha256(values:approval_status)` 16 hex, `v0_empty` when null|SaveESG_Data_ManagementSubmission.tsx:55-60|CONFIRMED, `none` default for null status added (fixed)|
|11|`sa_answers.option_ids`, `grid_answers` NULL when empty; `sa_questions.rows`, `documents` NULL when empty|models/supplier-models/Assessments.ts:265-266; Questions.ts:296-297|CONFIRMED|
|12|`ma_invitations.answers` schema: digit keys, number, non-empty int array, string max 5000, null|lib/materiality-assessment/schemas.ts:102-110|CONFIRMED|
|13|Readiness checklist: unique ids, at most 10|models/decarbonisation-models/readiness-checklist.ts:4-5|CONFIRMED|
|14|Audit snapshot truncation `{_truncated, size, changed}` then `{_truncated, size}`; `changed_fields` only when before and after exist and change|models/log-models/recordAudit.ts:16-28, :48-55|CONFIRMED|
|15|`login-logger` writes `""` into `ip_check`; `lib/auth.ts` writes `JSON.stringify(ipDetails)`|utils/login-logger.ts:21; lib/auth.ts:382|CONFIRMED|
|16|Change request `file_json` is `{r2_key, name, type}`; `payload_json` and `before_json` stringified|models/admin-models/ChangeRequests.ts:13, :180-182|CONFIRMED|
|17|BRSR field type and filled-value rule|app/(user)/brsr/overview/page.tsx:7-8, :19-22|CONFIRMED|
|18|115 `Json` columns on 62 tables; three `Generated<Json>` at :1730, :1737, :1972; column line numbers (`entries.info` :1162, `units_json` :1139, `formSchema` :1550, `ip_check` :1705)|db/db-types.ts (script count)|CONFIRMED against the working-tree file|

Claims 1 to 15 are the logged sample; 16 to 18 are extra.

## Corrections applied to json-shapes.md

1. Return flight: removed "Q6 style". It is created for any question with `return_flight === "yes"` and both airports, and only the Q10 definition has the field (`insert/route.ts:307`).
2. ESG packet merge rule rewritten to the real filter (allowed keys only, foreign context key list, partial edit versus full-section behaviour, `SaveESG_Data_ManagementSubmission.tsx:327-366`).
3. Revision token: null `approval_status` hashes as `none`; `v0_empty` also when `values_json` is null.

## Residual gaps

- Several columns remain opaque by design (Policycraft, unused decarbonisation snapshots, `ai_*`). Not source-answerable.
- Open question numbering skips 6 in the doc (list jumps from 5 to 7); not renumbered.
- `ma_assessments.frameworks` element shape and the unsynced Q4/Q17 update path (`update/route.ts:286-412`) were not re-read in full.
- Line numbers of `db-types.ts` shift whenever the DB is regenerated.

## main-dev update (d4a35ffd2)

### Claims re-verified
- Every `db-types.ts` column citation (headings and first-column cells, about 60) re-mapped through the interface and column names used by `data-model.md`, then checked: each new line holds the named column. The two cited-file drifts were `src/db/db-types.ts` and `src/lib/db/i18n-sql.ts`; no other cited file changed.
- `lib/db/i18n-sql.ts` citations re-read: `localized` (`:6-10`) is unchanged; `jsonLocale` moved to `:24-36` and now wraps the lookup in `CASE WHEN JSON_VALID(col) = 1 THEN COALESCE(...) ELSE col END`, so a non-JSON value is returned as it is.
- "Declared" count recomputed from the committed file: 66 plain `Json` columns on 38 tables, no `Generated<Json>` (earlier 115 on 62, which included tables the committed file lacks).

### Changed
- Line 3 and the "Declared" bullet describe the committed main-dev file and list the JSON columns that now come from migrations instead (catalog `*_i18n`, supplier `translations`, `ma_*`, lever tables, `kpi_values`, KPI tables).
- Cross-cutting locale convention, the catalog localisation note and the `questions` note updated for the `JSON_VALID` passthrough; the `questions` section says the committed types now declare plain `string`.
- `esg_site_snapshots.source_submission_ids`: corrected. The writer stores `{ corporate: number[], sites: { "<siteId>": number[] } }` or a plain array (`services/snapshot-service.ts:745-748`, `types/snapshot-types.ts:19-22`, `:29`), and the lineage check counts only arrays (`app/api/admin/duckdb-visual/route.ts:129-141`). The earlier text said "an array of submission ids" only.
- Cites for `ma_*`, supplier `translations`, catalog `*_i18n` and the lever-table `translations` now point to DDL (`migrations/materiltity asseement/*`, `migrations/2026_11_20_supplier_translations.sql`, `migrations/2026_11_decarbonisation_*`) because the committed types no longer declare them.
- Retired Decarbonisation snapshot tables row and the AI row updated (`ai_data_sharing_consents` retired, `ai_learned_mappings` gone, `ai_eval_results.details` re-anchored).
- Open questions renumbered (the gap at 6 is closed) and two added (KPI types missing from the committed file; plain-string `questions` rows).

### Added
- New section "KPI monitoring": `kpi_scope_settings.horizons`, `kpi_tracking.targets`, `kpi_custom.location_ids`, `esg_site_snapshots.kpi_values`, each with writer, reader and validation citations (`services/kpi-monitoring/kpi-scope-settings-repository.ts`, `kpi-tracking-repository.ts`, `kpi-custom-repository.ts`, `custom-kpi-service.ts:147-165`, `kpi-snapshot-values-repository.ts`, `kpi-monitoring/kpi-snapshot-values.ts`). Two rows added to the opaque table.

### Removed
- The `Generated<Json>` line numbers (`ma_assessments`, `ma_topics`), which no longer exist in the committed file.

### Gaps
- `kpi_values.values[*]` inner keys are owned by `kpi-monitoring/kpi-value-resolver.ts` and were not documented.
- Which shape older `source_submission_ids` rows hold is not recorded in the repository.
- Citations to `ma_*` and supplier columns now rely on the DDL comments; writer behaviour for them was not re-read because those files did not change.
