# Review: _platform/data-model.md

Reviewer: fresh independent reviewer. Selection method: 9 tables drawn with Python `random.seed(20261212)` from the 148 `DB` interface entries (`src/db/db-types.ts:2981`), plus 6 document-level claims chosen in document order (summary counts, triggers, procedures, DDL-only, no-DDL list, apparent-unused). Each was read at its cited line. After the sample showed defects, the same check was run on all 148 tables (1929 columns), all 296 key citations, 159 DDL citations and the trigger and procedure tables.

## Claims checked

| # | Claim | Citation | Verdict |
|---|---|---|---|
| 1 | `kpi_historical_actuals` has 24 columns at the cited lines | `src/db/db-types.ts:1614` | Correct |
| 2 | `ma_frameworks` has 8 columns, DDL at `migrations/materiltity asseement/03_ma_frameworks.sql:1` | `src/db/db-types.ts:1748` | Correct |
| 3 | `kpi_selections` has 10 columns, DDL cited | `src/db/db-types.ts:1669` | Correct |
| 4 | `decarbonisation_action_ai_revisions` lists its columns; `content_state`, `event_type`, `generation_status` rows well formed | `src/db/db-types.ts:516` | Wrong: the three enum rows had no line number in the Line column (`| ... | 54 |` style cells or unparsed). Fixed |
| 5 | `decarbonisation_target_baselines` has one column, `total_emissions`, and "No `id` column" | `src/db/db-types.ts:937` | Wrong: the table has 13 columns including `id` (`src/db/db-types.ts:946`); the 12 others were folded into one Notes cell. Fixed |
| 6 | `sa_answers` columns | `src/db/db-types.ts:2468` | Wrong: `verdict` row malformed (enum cell broke the row). Fixed |
| 7 | `session` has 9 columns | `src/db/db-types.ts:2680` | Correct |
| 8 | `ai_active_models` lists its columns and `org_id` is at line 96 | `src/db/db-types.ts:78` | Wrong: only 7 of 10 columns, `org_id` cell swallowed `fine_tune_job_id`, `id`, `model_id` and doc comments, and `status` had line `97` without the path. Fixed |
| 9 | `corporate_disclosures_submission_values` has 10 columns | `src/db/db-types.ts:452` | Correct |
| 10 | 148 tables, 1687 columns | `src/db/db-types.ts:2981` | Wrong: 1929 columns counted across all 148 interfaces. Fixed |
| 11 | 75 tables have a direct org column | table index | Wrong: 86 tables have `org_id`, `org_code` or `organization_id`. Fixed |
| 12 | 12 triggers created by migrations | `migrations/2026_10_16_audit_logs_append_only.sql:11`, `migrations/2026_11_decarbonisation_create_final_schema.sql:347` | Misleading: 12 `CREATE TRIGGER` statements but 6 distinct triggers (the doc's own table lists 6). Fixed |
| 13 | 18 temporary procedures, 0 permanent, 0 views | `migrations/2026_11_decarbonisation_upgrade_existing.sql:57` and others | Correct: 18 `CREATE PROCEDURE`, each name found at its cited line and each dropped in the same file; no view or function |
| 14 | 57 tables without DDL; 91 with; DDL-only `esg_data_management_fields` and `kpi_monitoring_selections` | `migrations/migration_esg_data_management.sql:38`, `src/scripts/migrations/apply-kpi-monitoring-selections-schema.ts:165` | Correct: 91 / 57 reproduced, the no-DDL list matches exactly |
| 15 | `decarbonisation_revisions` has `PRIMARY KEY (id)` and `primary key (entity_id)` | `migrations/2026_11_decarbonisation_create_final_schema.sql:146` | Wrong: `entity_id` is a plain NOT NULL column at `:151`, only `PRIMARY KEY (id)` at `:164`. Fixed |

Count: 15 checked, 7 correct (1, 2, 3, 7, 9, 13, 14), 8 wrong or misleading (4, 5, 6, 8, 10, 11, 12, 15), all 8 fixed.

## Corrections applied to `_platform/data-model.md`

1. Column tables rebuilt for 68 tables (e.g. `ai_active_models`, `decarbonisation_targets`, `decarbonisation_sbti_assessments`, `org_operational_metrics`, `site_operational_metrics`, `exceptional_emission_factors`, `sites`). Cause: a doc comment or enum cell in the generated file had been merged into a neighbouring row, so rows were missing, merged or had no `src/db/db-types.ts:` prefix. After the fix every one of the 1929 columns has one row whose line number matches `src/db/db-types.ts`, and each enum/union type has its `|` escaped. SQL types, defaults and `auto-increment` were added from the table's DDL where one exists.
2. Summary: columns 1687 -> 1929, direct org column 75 -> 86, triggers 12 -> 6 distinct (12 statements).
3. Org scope lines and index column corrected for 11 tables that were described as having no org column but do: `ai_corrections`, `ai_knowledge_chunks`, `ai_knowledge_docs`, `ai_preference_pairs`, `decarbonisation_revisions`, `decarbonisation_sbti_assessment_checks`, `decarbonisation_sbti_assessments`, `decarbonisation_targets` (`org_id`), `esg_reporting_aggregations`, `org_operational_metrics` (`org_id`), `esg_site_snapshots` (`organization_id`).
4. "No `id` column" removed for `decarbonisation_sbti_assessment_checks`, `decarbonisation_sbti_assessments`, `decarbonisation_target_baselines`, `decarbonisation_target_groups`, `org_operational_metrics`, which all have `id`.
5. `org_operational_metrics` Deletion: it has `deleted_at` and `is_deleted`, not "none observed".
6. Removed the false `primary key (entity_id)` for `decarbonisation_revisions`.
7. Added a note that `src/db/db-types.ts:N` line numbers refer to the regenerated working copy (3130 lines, 148 tables) not the committed file (2385 lines, 120 tables), and an open question for the 28 tables missing from the committed file.

## Verified without change

- 296 key citations: 295 match the DDL block starting at the cited line (primary key, foreign key target or unique key present); the one failure is `decarbonisation_revisions` (fixed above). The `ui_translations` PK was first flagged only because its DDL sits in an escaped template string (`src/scripts/migrations/apply-ui-translations-migration.ts:31`); the claim is correct.
- 159 `DDL` and `Dropped in` citations name the table at or one line after the cited line.
- All 12 trigger statements and 18 procedure names at their cited lines; reset migration `migrations/2026_11_decarbonisation_drop_all_18.sql:169-172` drops 2 procedures and 2 triggers as stated.
- 46 tables flagged "no code reference" in the index and the apparent-unused list agree (count only; individual code searches were not repeated).

## Residual gaps

- `Code access` first-use citations and the "apparent unused" classification were not re-searched table by table.
- Foreign keys created through `ALTER TABLE` in `src/scripts/migrations` were matched only where the DDL block was near the cited line.
- Production state is unknowable from the repository (committed vs generated `db-types.ts`).

## main-dev update (d4a35ffd2)

Re-anchored `_platform/data-model.md` against `D:/esgtech-maindev`. The earlier review used the regenerated working-copy `db-types.ts` (3130 lines, 148 tables); the source of truth is now the committed main-dev file (2487 lines, 124 table interfaces), so every line number moved and the table set changed.

### Claims re-verified
- 1,617 `src/db/db-types.ts:N` citations (interface lines and every column row) re-mapped by interface and column name; a script then checked that each cited line holds that column or `export interface <Table>`. 0 mismatches.
- 2,606 `path:line` citations in the final doc checked for an existing file, a line inside the file, the table name at or near the line (Code access, Deletion, DDL and key lines) and the column name on db-types lines. 0 failures.
- Code access lines regenerated from a scan of `src/` and `scripts/` (selectFrom, insertInto, updateTable, deleteFrom; tests and `src/scripts` excluded). The scan reproduced 63 of 68 untouched lines exactly; the other 5 differ only by files added on main-dev. 26 lines changed, mainly tables whose cited files were deleted or moved (the KPI module, `decarbonisation-models/*`, `snapshot-service.ts`, `ghg-adapter.ts`, `SaveESG_Data_ManagementSubmission.tsx`).
- Hand-checked the non-Kysely lines: `brsr_xbrl_jobs` (securityScoping 164), `organization_feature_access` (server.ts 59), `decarbonisation_action_plan_items` / `_revisions` (service 516 / 436, target.service 1206 / 1212; the context extractor no longer names the table), the `esg_data_management_question_values` hard DELETE (`SaveESG_Data_ManagementSubmission.tsx:442`), `logs` (`UserPermissionsDrawer.tsx:46` unchanged, a UI label).
- Retained Decarbonisation tables: old and new `CREATE TABLE` blocks diffed. Only the four `baseline_*_emissions` columns changed (DECIMAL(20,6) -> (30,6), `migrations/2026_12_05_decarbonisation_widen_target_baseline.sql:21`). Trigger statements and messages are identical; all DDL, key, constraint and trigger line numbers re-anchored.

### Changed
- KPI monitoring: `migrations/2026_11_28_kpi_new_tables.sql` folds seven tables into four and drops the old ones (`:181`). The seven old sections are now short "Dropped" entries (`kpi_baselines`, `kpi_historical_actuals`, `kpi_monitoring_config`, `kpi_monitoring_horizons`, `kpi_selections`, `kpi_targets`, `custom_kpi_definitions`). Their five TypeScript `apply-kpi-*` scripts no longer exist, so those DDL citations are gone.
- Decarbonisation: the upgrade migration was rewritten. It keeps five tables, renames 13 to `_retired_<name>_20261130` (`migrations/2026_11_decarbonisation_upgrade_existing.sql:1282-1294`) and no longer drops them; the reset migration `drop_all_18.sql` is deleted. The 13 sections (12 Decarbonisation tables and `ai_data_sharing_consents`) are now "Retired" entries. `decarbonisation_action_item_edits` and `decarbonisation_custom_actions` now have DDL (`migrations/2026_11_decarbonisation_lever_edits.sql:66`, `:100`, also in `create_final_schema.sql:435`, `:473`), full column, key and check lists, and are used by code (index flag no -> yes).
- `esg_site_snapshots`: columns `kpi_values`, `kpi_values_at` added (`migrations/2026_12_01_kpi_snapshot_values.sql:8-9`); the malformed JSON-columns line was rewritten.
- Triggers, procedures: DDL lines re-anchored; procedures 18 -> 22 (new: `_decarb_create_clear_partial_install`, `_decarb_validate_legacy_target_data`, `_decarb_retire_table`, `_decarb_upgrade_retire_verify`, `_decarb_lever_edits_preflight`, `kpi_check_new_tables`; removed: the two `_decarb_reset_*`). Added a note that the `kpi_ver_*` cache triggers (21 + 72) and `kpi_data_versions` are dropped by migrations that never create them (`2026_11_28_kpi_new_tables.sql:159-179`, `2026_12_02_drop_kpi_cache_triggers.sql:6-80`).
- `questions`: the four i18n columns stay JSON from the migration; the committed types say `string` and `jsonLocale` now returns a non-JSON value unchanged (`src/lib/db/i18n-sql.ts:30-35`). Noted per row and in the open questions.
- Header, "Reading this document", Summary (124 interfaces, 152 documented, 20 retired or dropped, 132 live), index (rows added, removed, marked), DDL-only list, apparent-unused list, tables-without-DDL list, Sources rewritten.

### Removed
- `org_operational_metrics`, `questions_backup_20261029`, `ai_learned_mappings`: no trace in main-dev code, migrations or types (they only existed in the earlier local generated file).
- `kpi_monitoring_selections` DDL-only entry (its script is deleted).
- Open question about the 28 working-copy-only tables, and the one about `drop_all_18.sql`.

### Added
- New sections: `kpi_scope_settings`, `kpi_tracking`, `kpi_custom`, `kpi_custom_values`, `kpi_monitoring_reports` (all from DDL, with keys), `developer_users` and `brsr_report_snapshots` (new interfaces in `db-types.ts`; the first is used only through `as any`, the second has no code reference).
- Open questions: committed `db-types.ts` behind migrations (it lacks the new KPI and lever tables, the `ma_*` tables, `sa_translation_jobs` and several i18n columns, yet KPI code imports `KpiTracking` and `KpiCustom` from it); renamed Decarbonisation tables never dropped; KPI copy keeps only active rows; `LOWER(pillar)` and enum year type; `brsr_report_snapshots` unused; plain-string `questions` rows.

### Gaps
- 17 live tables have no interface in the committed `db-types.ts` (nine `ma_*`, `sa_translation_jobs`, five new KPI tables, two lever tables). The seven new or re-created ones use DDL types. The `ma_*` and `sa_translation_jobs` column rows keep their earlier types with Line `—`; they were not re-derived from their DDL beyond the existing citations.
- The old checkout now holds the merged main-dev `db-types.ts`, so the earlier 3130-line working copy could not be re-read; column and type changes were derived from the doc rows plus main-dev, not from a fresh old/new diff.
- "Used in code" index flags were left as they were except the two lever tables; the new `Code access` scan is a Kysely-call scan, so tables reached only by raw SQL show "named at" lines edited by hand.
- Whether each migration ran in production, and whether the `_retired_*` copies still exist, cannot be decided from the repository.
