# Data model

Observed schema of the MySQL database behind ESGtech.ai on main-dev (`d4a35ffd2`), rebuilt from `src/db/db-types.ts` (committed generated column typing, 124 tables, 1514 columns), the SQL and TypeScript migrations in `migrations/`, `scripts/migrations/` and `src/scripts/migrations/`, and the table names found in application code. Table purposes are descriptive notes derived from names, columns and code use; nothing here is a design proposal. Paths are relative to the product repository and are cited as `path:line`.

See [JSON shape evidence](json-shapes.md) for application-level field contracts. Also see [tenant enforcement](tenant-enforcement.md).

## Reading this document

- **Type**: shown as the declared field type with `Json` meaning a MySQL JSON column and `decimal` returned as a string. Column order is alphabetical because that is how the generated file lists them, not the table order.
- **Null**: `yes` when the generated type allows null. **Default**: the default found in a migration; `DB default` means the generated type marks the column optional on insert but no migration in the three folders states the value (the table was created outside the folders or by an earlier tool).
- **Keys**: primary, unique and foreign keys appear only when a migration declares them. Relationships marked *inferred* come from column names such as `site_id` and are not enforced by the database as far as the migrations show.
- **Schema source line numbers** (`src/db/db-types.ts:N`) refer to the committed main-dev file (124 table interfaces, 2487 lines). `bun dev` and `bun run build` regenerate it from the local database, so the numbers move whenever it is regenerated. A Line of `—` means the main-dev file has no such column, or types it differently (the row says so): the table or column is then documented from the DDL in the migrations and, for tables unchanged since the earlier review, from the earlier generated file. The committed file is behind the migrations: it has no interface for the new KPI tables, the Decarbonisation lever tables, the materiality `ma_*` family or `sa_translation_jobs`, and it still declares tables that migrations dropped or retired. The KPI code imports `KpiTracking` and `KpiCustom` from it (`src/services/kpi-monitoring/kpi-tracking-repository.ts:2`, `src/services/kpi-monitoring/kpi-custom-repository.ts:2`), so those interfaces exist only after the file is regenerated from a migrated database.
- **Org scope** follows the project rule that tenant data carries `org_id`. See `tenant-scope-index.md` for how code applies it.
- **Code access** lists the first places application code (outside migration and one-off scripts) names the table. It is evidence of use, not a complete call graph.

## Summary

| Measure | Count |
|---|---|
| Table interfaces in `db-types.ts` | 124 |
| Tables documented below | 152 |
| Of those, retired or dropped by a main-dev migration | 20 |
| Live tables documented | 132 |
| Live tables with an interface in `db-types.ts` | 115 |
| Live tables with no interface in `db-types.ts` | 17 |
| Live tables with a `CREATE TABLE` in the three migration folders | 89 |
| Live tables with no `CREATE TABLE` in any migration folder | 43 |
| Live tables with a direct org column (`org_id`, `org_code` or `organization_id`) | 76 |
| Live tables with no application-code reference | 29 |
| Tables with a DDL block but no documented table section | 1 |
| Triggers created by migrations (distinct / `CREATE TRIGGER` statements) | 6 / 12 |
| Stored procedures created by migrations (permanent / temporary helpers) | 0 / 22 |
| Views and functions created by migrations | 0 |

## Table index

| Table | Domain | Purpose | Org scope | Used in code |
|---|---|---|---|---|
| `account` | Platform, accounts and administration | Sign-in provider account linked to a user | global/other | yes |
| `admin_change_requests` | Platform, accounts and administration | Proposed administrative change with prior state, payload, requester and decision | org_id | yes |
| `admin_org_access_requests` | Platform, accounts and administration | Request for administrator access to a particular organization | org_id | yes |
| `ai_active_models` | AI assistant | Activated AI model and its fine-tuning lineage | org_id | yes |
| `ai_chat_messages` | AI assistant | Conversation turn belonging to an assistant session | org_id | yes |
| `ai_chat_sessions` | AI assistant | User conversation and its title | org_id | yes |
| `ai_corrections` | AI assistant | Correction attached to a session or message, with retrieval metadata | org_id | yes |
| `ai_data_sharing_consents` | AI assistant | Retired: History of approvals for sharing categories of AI data | org_id | no |
| `ai_eval_results` | AI assistant | Evaluation outcomes for an AI model or training run | org_id | yes |
| `ai_fine_tuning_jobs` | AI assistant | Fine-tuning run, provider identifiers and lifecycle | org_id | yes |
| `ai_knowledge_chunks` | AI assistant | Searchable segment of an assistant knowledge document | org_id | yes |
| `ai_knowledge_docs` | AI assistant | Knowledge source document and indexing metadata | org_id | yes |
| `ai_preference_pairs` | AI assistant | Chosen and rejected assistant responses for the same preference example | org_id | yes |
| `audit_log_archives` | Platform, accounts and administration | Audit history archive manifest and range of archived identifiers | org_id | yes |
| `audit_logs` | Platform, accounts and administration | Activity evidence with actor, target and changed fields | org_id | yes |
| `brsr_generation_payloads` | ESG data management and reporting | Saved source payload for generating a BRSR output | org_id | yes |
| `brsr_report_snapshots` | ESG data management and reporting | Parsed snapshot of an uploaded BRSR workbook for an organization and year | org_id | no |
| `brsr_reports` | ESG data management and reporting | Organization BRSR disclosures and review data | org_id | yes |
| `brsr_xbrl_jobs` | ESG data management and reporting | XBRL generation request, output references and execution state | org_id | yes |
| `contact_us` | Platform, accounts and administration | Support inquiry | via parent | yes |
| `corporate_disclosures_question_values` | ESG data management and reporting | Corporate disclosure values grouped into a question packet | via parent | yes |
| `corporate_disclosures_submission_values` | ESG data management and reporting | Individual corporate disclosure field values | via parent | yes |
| `corporate_disclosures_submissions` | ESG data management and reporting | Corporate disclosure submission header for a pillar | org_id | yes |
| `countries` | Platform, accounts and administration | Country reference data | global/other | yes |
| `custom_kpi_definitions` | Platform, accounts and administration | Dropped: Organization-defined KPI and originating site | org_id | no |
| `decarbonisation_action_ai_revisions` | Decarbonisation | Retired: AI action revision with owner, reviewer and preceding revision | org_id | no |
| `decarbonisation_action_item_edits` | Decarbonisation | Edits and translations for an action plan item | org_id | yes |
| `decarbonisation_action_plan_items` | Decarbonisation | Generated or selected action plan item and contribution metadata | org_id | yes |
| `decarbonisation_action_plan_revisions` | Decarbonisation | Version of a generated action plan and its planning snapshot | org_id | yes |
| `decarbonisation_action_revision_content` | Decarbonisation | Retired: Content attached to an AI action revision | org_id | no |
| `decarbonisation_action_scenarios` | Decarbonisation | Retired: Action scenario with project and source snapshots | org_id | no |
| `decarbonisation_custom_actions` | Decarbonisation | Organization-authored action for a target | org_id | yes |
| `decarbonisation_project_assessments` | Decarbonisation | Retired: Project assessment with inputs, validation and calculation evidence | org_id | no |
| `decarbonisation_readiness_checklists` | Decarbonisation | Per-user readiness selections for a target version | org_id | yes |
| `decarbonisation_revisions` | Decarbonisation | Change history for a decarbonisation entity | org_id | yes |
| `decarbonisation_sbti_assessment_checks` | Decarbonisation | Retired: Actual and required evidence for one target assessment check | org_id | no |
| `decarbonisation_sbti_assessments` | Decarbonisation | Retired: Science-based target assessment and captured evidence | org_id | no |
| `decarbonisation_sbti_scope3_evidence` | Decarbonisation | Retired: Scope 3 evidence history for a target | org_id | no |
| `decarbonisation_selected_actions` | Decarbonisation | Retired: Action selection, ownership and prior selection | org_id | no |
| `decarbonisation_submission_contexts` | Decarbonisation | Retired: Submission context history for a target | org_id | no |
| `decarbonisation_target_baselines` | Decarbonisation | Retired: Baseline associated with a target | global/other | no |
| `decarbonisation_target_group_scopes` | Decarbonisation | Retired: Scope membership of a target group | via parent | no |
| `decarbonisation_target_groups` | Decarbonisation | Retired: Grouping under a target | via parent | no |
| `decarbonisation_targets` | Decarbonisation | Organization target with baseline and goal settings | org_id | yes |
| `developer_esg_mappings` | Platform, accounts and administration | Developer mapping for an ESG field | global/other | yes |
| `developer_users` | Platform, accounts and administration | Developer-area sign-in account | global/other | yes |
| `emission_factor_values` | GHG assessment and emission factors | Emission factors keyed by question and context | global/other | yes |
| `entries` | GHG assessment and emission factors | Site and period GHG activity, calculated emissions and approval state | org_code, org_id | yes |
| `esg_aggregation_jobs` | ESG data management and reporting | ESG aggregation job and processing status | org_id | no |
| `esg_assessment` | ESG data management and reporting | Legacy ESG assessment record for a site | org_code, org_id | yes |
| `esg_data_management_categories` | ESG data management and reporting | ESG category belonging to a pillar | via parent | yes |
| `esg_data_management_pillars` | ESG data management and reporting | Top-level ESG data management pillar | global/other | yes |
| `esg_data_management_question_values` | ESG data management and reporting | Site ESG values grouped into a question packet | via parent | yes |
| `esg_data_management_sections` | ESG data management and reporting | Section belonging to an ESG category | via parent | yes |
| `esg_data_management_submission_values` | ESG data management and reporting | Individual site ESG field values | via parent | yes |
| `esg_data_management_submissions` | ESG data management and reporting | Site ESG submission header for a pillar | org_id | yes |
| `esg_entries` | ESG data management and reporting | ESG assessment answer and organization observations | org_code, org_id | yes |
| `esg_options` | ESG data management and reporting | ESG choice with translated recommendation and observation text | global/other | yes |
| `esg_questions` | ESG data management and reporting | ESG assessment question catalog | global/other | yes |
| `esg_report` | ESG data management and reporting | ESG assessment report record | org_code, org_id | yes |
| `esg_reporting_aggregation_values` | ESG data management and reporting | One reported value belonging to an ESG aggregation | via parent | yes |
| `esg_reporting_aggregations` | ESG data management and reporting | ESG reporting aggregation header | org_id | yes |
| `esg_site_snapshots` | ESG data management and reporting | Site-level ESG snapshot and source submission references | organization_id | yes |
| `exceptional_emission_factors` | GHG assessment and emission factors | Special factor with an effective period | global/other | yes |
| `formdefinitions` | Platform, accounts and administration | Form identity and metadata | global/other | yes |
| `formversions` | Platform, accounts and administration | Versioned form schema | global/other | yes |
| `ghg_protocol_entries` | GHG assessment and emission factors | GHG protocol activity with its own emission and approval record | org_code, org_id | yes |
| `growlity_admin_role` | Platform, accounts and administration | Administrative role and permissions | global/other | yes |
| `growlity_admin_user_permission` | Platform, accounts and administration | Per-user administrative permission settings | via parent | yes |
| `kpi_baselines` | KPI monitoring | Dropped: KPI selection baseline | via parent | no |
| `kpi_custom` | KPI monitoring | Organization-defined KPI definition | org_id | yes |
| `kpi_custom_values` | KPI monitoring | Entered KPI actual value for a reporting year and scope | org_id | yes |
| `kpi_historical_actuals` | KPI monitoring | Dropped: Historical KPI observation with source and supersession information | org_id | no |
| `kpi_monitoring_config` | KPI monitoring | Dropped: Organization monitoring configuration | org_id | no |
| `kpi_monitoring_horizons` | KPI monitoring | Dropped: Planning horizon belonging to a monitoring configuration | via parent | no |
| `kpi_monitoring_reports` | KPI monitoring | Generated KPI roadmap report file with fingerprint and storage key | org_id | yes |
| `kpi_scope_settings` | KPI monitoring | Newest KPI monitoring setup per organization or site with horizons as JSON | org_id | yes |
| `kpi_selections` | KPI monitoring | Dropped: KPI chosen for monitoring | org_id | no |
| `kpi_targets` | KPI monitoring | Dropped: Target for a KPI selection | via parent | no |
| `kpi_tracking` | KPI monitoring | KPI chosen for monitoring with baseline columns and targets as JSON | org_id | yes |
| `login_logs` | Platform, accounts and administration | Login activity and IP check result | via parent | yes |
| `logs` | Platform, accounts and administration | General activity log | global/other | yes |
| `ma_assessments` | Materiality assessment | Materiality exercise, selected questions, weights and outputs | org_id | yes |
| `ma_frameworks` | Materiality assessment | Framework catalog for materiality | global/other | yes |
| `ma_invitations` | Materiality assessment | Stakeholder invitation and survey answers | org_id | yes |
| `ma_isic_classifications` | Materiality assessment | Industry classification catalog | global/other | yes |
| `ma_question_classifications` | Materiality assessment | Industry classification assigned to a materiality question | via parent | yes |
| `ma_questions` | Materiality assessment | Materiality question with topic, options and framework references | org_id | yes |
| `ma_stakeholder_groups` | Materiality assessment | Stakeholder grouping for materiality | org_id | yes |
| `ma_stakeholders` | Materiality assessment | Stakeholder associated with a group | org_id | yes |
| `ma_topics` | Materiality assessment | Materiality topic and shared framework references | global/other | yes |
| `materiality_frameworks` | Materiality assessment | Earlier materiality framework catalog | global/other | no |
| `materiality_question_frameworks` | Materiality assessment | Earlier materiality question to framework association | via parent | no |
| `materiality_question_sectors` | Materiality assessment | Earlier materiality question to sector association | via parent | no |
| `materiality_questions` | Materiality assessment | Earlier materiality question catalog | org_id | no |
| `materiality_stakeholders` | Materiality assessment | Earlier stakeholder directory | org_id | no |
| `materiality_survey_answers` | Materiality assessment | Individual answer belonging to a survey response | via parent | no |
| `materiality_survey_questions` | Materiality assessment | Question selected for an earlier survey with optional overrides | via parent | no |
| `materiality_survey_responses` | Materiality assessment | Earlier survey response header | org_id | no |
| `materiality_surveys` | Materiality assessment | Earlier survey definition | org_id | no |
| `materiality_topics` | Materiality assessment | Earlier materiality topic | global/other | no |
| `notifications` | Platform, accounts and administration | Notification recipient, content and read state | org_id | yes |
| `org_intensity_metrics` | GHG assessment and emission factors | Organization intensity metric | org_id | yes |
| `org_materiality_question_frameworks` | Materiality assessment | Framework association for an organization-specific materiality question | via parent | no |
| `org_materiality_questions` | Materiality assessment | Organization-specific materiality question | org_id | no |
| `organization_feature_access` | Platform, accounts and administration | Organization feature entitlements | org_id | yes |
| `organization_frameworks` | Platform, accounts and administration | Organization reporting framework assignments | org_id | yes |
| `organizations` | Platform, accounts and administration | Organization identity, limits, subscription and assessment settings | org_code | yes |
| `policycraft_cover_assets` | PolicyCraft | PolicyCraft cover asset | org_id | no |
| `policycraft_cover_templates` | PolicyCraft | PolicyCraft cover template and composition | org_id | no |
| `policycraft_documents` | PolicyCraft | PolicyCraft document and imported policy data | org_id | no |
| `policycraft_manager_invitations` | PolicyCraft | PolicyCraft invitation covering one or more organizations | global/other | no |
| `policycraft_manager_organizations` | PolicyCraft | PolicyCraft manager assignment | org_id | no |
| `policycraft_manager_progress` | PolicyCraft | PolicyCraft manager progress by document | org_id | no |
| `policycraft_manuals` | PolicyCraft | PolicyCraft manual and imported context | org_id | no |
| `policycraft_organization_migration_state` | PolicyCraft | PolicyCraft organization migration state | global/other | no |
| `policycraft_organization_profiles` | PolicyCraft | PolicyCraft profile payload | org_id | no |
| `policycraft_organizations` | PolicyCraft | PolicyCraft organization with ESG organization reference | global/other | no |
| `policycraft_task_events` | PolicyCraft | PolicyCraft task event | org_id | no |
| `policycraft_tasks` | PolicyCraft | PolicyCraft task and assignee | org_id | no |
| `policycraft_user_access` | PolicyCraft | PolicyCraft access grant | via parent | no |
| `policycraft_user_signatures` | PolicyCraft | PolicyCraft document signature | org_id | no |
| `questions` | GHG assessment and emission factors | Localized GHG question and scope catalog | global/other | yes |
| `report_jobs` | Platform, accounts and administration | Report job lifecycle | via parent | yes |
| `resource_category` | Platform, accounts and administration | Resource category under a resource | global/other | yes |
| `resource_faq` | Platform, accounts and administration | Help question and answer in a resource category | via parent | yes |
| `resource_type` | Platform, accounts and administration | Resource type | global/other | yes |
| `sa_actions` | Supplier assessment | Supplier corrective action linked to an assessment and question | org_id | yes |
| `sa_answers` | Supplier assessment | Supplier response with selected options or grid answers | org_id | yes |
| `sa_assessments` | Supplier assessment | Supplier assessment and scores for a campaign and questionnaire | org_id | yes |
| `sa_campaigns` | Supplier assessment | Supplier invitation campaign for a questionnaire | org_id | yes |
| `sa_files` | Supplier assessment | Supplier evidence associated with an answer or action | org_id | yes |
| `sa_org_suppliers` | Supplier assessment | Organization to supplier relationship | org_id | yes |
| `sa_pillars` | Supplier assessment | Supplier questionnaire pillar | global/other | yes |
| `sa_question_options` | Supplier assessment | Answer option for a supplier question | via parent | yes |
| `sa_questionnaire_questions` | Supplier assessment | Question membership in a questionnaire | via parent | yes |
| `sa_questionnaires` | Supplier assessment | Supplier questionnaire | org_id | yes |
| `sa_questions` | Supplier assessment | Supplier question, evidence and conditional display settings | org_id | yes |
| `sa_supplier_users` | Supplier assessment | User membership of a supplier | via parent | yes |
| `sa_suppliers` | Supplier assessment | Supplier master record | global/other | yes |
| `sa_themes` | Supplier assessment | Theme under a supplier pillar | via parent | yes |
| `sa_translation_jobs` | Supplier assessment | Translation task for a supplier entity | org_id | yes |
| `session` | Platform, accounts and administration | Authenticated session | global/other | yes |
| `site_assessment_metadata` | Platform, accounts and administration | Site assessment metadata | org_id | no |
| `site_fuel_cv_overrides` | Platform, accounts and administration | Site-specific fuel calorific value override | global/other | yes |
| `site_operational_metrics` | Platform, accounts and administration | Operational measurements associated with a site | global/other | yes |
| `sites` | Platform, accounts and administration | Organization facility and its assessment settings | org_code, org_id | yes |
| `states` | Platform, accounts and administration | Subdivision of a country | via parent | yes |
| `ui_translations` | Platform, accounts and administration | UI translation record | global/other | yes |
| `ui_translations_v2` | Platform, accounts and administration | Second UI translation record format | global/other | yes |
| `users` | Platform, accounts and administration | Platform identity, role and organization membership | org_code, org_id | yes |
| `verification` | Platform, accounts and administration | Verification record with expiry | global/other | yes |

## Triggers, procedures and views

### Triggers

Each trigger is created by a migration; the MySQL server enforces them, so any client of the database inherits the behaviour.

| Trigger | Fires | Table | Message | Created at |
|---|---|---|---|---|
| `audit_logs_no_update` | BEFORE UPDATE | `audit_logs` | audit_logs is append-only | `migrations/2026_10_16_audit_logs_append_only.sql:11`, `migrations/2026_10_16_audit_logs_append_only.sql:26` |
| `audit_logs_no_delete` | BEFORE DELETE | `audit_logs` | audit_logs is append-only | `migrations/2026_10_16_audit_logs_append_only.sql:14`, `migrations/2026_10_16_audit_logs_append_only.sql:29` |
| `trg_action_plan_revisions_no_update` | BEFORE UPDATE | `decarbonisation_action_plan_revisions` | Action plan revision history is append-only | `migrations/2026_11_decarbonisation_create_final_schema.sql:513`, `migrations/2026_11_decarbonisation_upgrade_existing.sql:1132` |
| `trg_action_plan_revisions_no_delete` | BEFORE DELETE | `decarbonisation_action_plan_revisions` | Action plan revision history is append-only | `migrations/2026_11_decarbonisation_create_final_schema.sql:516`, `migrations/2026_11_decarbonisation_upgrade_existing.sql:1135` |
| `trg_action_plan_binding_insert` | BEFORE INSERT | `decarbonisation_action_plan_items` | New dynamic Action requires a source binding type | `migrations/2026_11_decarbonisation_create_final_schema.sql:519`, `migrations/2026_11_decarbonisation_upgrade_existing.sql:1138` |
| `trg_action_plan_binding_update` | BEFORE UPDATE | `decarbonisation_action_plan_items` | Action binding type cannot be removed or reclassified | `migrations/2026_11_decarbonisation_create_final_schema.sql:526`, `migrations/2026_11_decarbonisation_upgrade_existing.sql:1145` |

A trigger listed with several citations is defined more than once: the audit-log pair is written twice in one file (plain statements and a DELIMITER-wrapped copy for the mysql client), and the decarbonisation pair is created both by the fresh-install migration and the upgrade migration. The upgrade migration drops two earlier triggers, `decarbonisation_ai_revision_no_update` and `decarbonisation_revision_content_immutable` (`migrations/2026_11_decarbonisation_upgrade_existing.sql:1245-1246`), and two earlier procedures, `decarbonisation_ai_history_health` and `decarbonisation_lock_ai_target` (`migrations/2026_11_decarbonisation_upgrade_existing.sql:1243-1244`); no migration in the folders creates them, so they belong to a prior generation.

The KPI cache triggers named `kpi_ver_<table>_ai/_au/_ad` (insert, update, delete) are not created by any migration in the folders. `migrations/2026_11_28_kpi_new_tables.sql:159-179` drops the 21 on the old KPI tables, `migrations/2026_12_02_drop_kpi_cache_triggers.sql:6-77` drops 72 more (24 tables, three each) `:79` drops the `kpi_bump_data_version` procedure and `:80` drops the `kpi_data_versions` table they fed. None of them remain after those migrations.

### Stored procedures

Every procedure below is created and dropped inside the same migration file (temporary helpers used for preflight checks, one-time data moves or verification). None is meant to remain in the database after a migration finishes.

| Procedure | Purpose from file | Created at | Dropped in same file |
|---|---|---|---|
| `backfill_ghg_approval_baseline_for_org` | data backfill | `migrations/2026_10_09_backfill_ghg_approval_baseline.sql:11` | yes |
| `approve_rows_for_maker_checker_off_orgs` | data backfill | `migrations/2026_10_14_approve_rows_for_maker_checker_off_orgs.sql:9` | yes |
| `migrate_esg_catalog_localization` | data backfill | `migrations/2026_10_29_catalog_localization.sql:3` | yes |
| `migrate_questions_to_json_if_needed` | data backfill | `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:11` | yes |
| `_decarb_create_preflight` | verification | `migrations/2026_11_decarbonisation_create_final_schema.sql:50` | yes |
| `_decarb_create_clear_partial_install` | schema step | `migrations/2026_11_decarbonisation_create_final_schema.sql:183` | yes |
| `_decarb_create_verify` | verification | `migrations/2026_11_decarbonisation_create_final_schema.sql:543` | yes |
| `_decarb_upgrade_preflight` | verification | `migrations/2026_11_decarbonisation_upgrade_existing.sql:74` | yes |
| `_decarb_validate_existing_trigger` | schema step | `migrations/2026_11_decarbonisation_upgrade_existing.sql:222` | yes |
| `_decarb_assert_dormant_table_empty` | verification | `migrations/2026_11_decarbonisation_upgrade_existing.sql:255` | yes |
| `_decarb_validate_legacy_target_data` | verification | `migrations/2026_11_decarbonisation_upgrade_existing.sql:279` | yes |
| `_decarb_add_or_validate_target_column` | schema step | `migrations/2026_11_decarbonisation_upgrade_existing.sql:484` | yes |
| `_decarb_validate_or_add_target_check` | schema step | `migrations/2026_11_decarbonisation_upgrade_existing.sql:533` | yes |
| `_decarb_ensure_items_translations` | schema step | `migrations/2026_11_decarbonisation_upgrade_existing.sql:748` | yes |
| `_decarb_migrate_target_data_if_needed` | data backfill | `migrations/2026_11_decarbonisation_upgrade_existing.sql:772` | yes |
| `_decarb_verify_retained_tables_structure` | verification | `migrations/2026_11_decarbonisation_upgrade_existing.sql:969` | yes |
| `_decarb_upgrade_final_verify` | verification | `migrations/2026_11_decarbonisation_upgrade_existing.sql:1165` | yes |
| `_decarb_retire_table` | schema step | `migrations/2026_11_decarbonisation_upgrade_existing.sql:1250` | yes |
| `_decarb_upgrade_retire_verify` | verification | `migrations/2026_11_decarbonisation_upgrade_existing.sql:1299` | yes |
| `_decarb_lever_edits_preflight` | verification | `migrations/2026_11_decarbonisation_lever_edits.sql:30` | yes |
| `kpi_check_new_tables` | verification | `migrations/2026_11_28_kpi_new_tables.sql:144` | yes |
| `_validate_ai_consent_before_drop` | schema step | `migrations/2026_11_retire_ai_data_sharing_consents.sql:22` | yes |

### Views and functions

None created by any migration.

## Tables

### Platform, accounts and administration

#### `account`

Sign-in provider account linked to a user.

- **Schema source**: `src/db/db-types.ts:26`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/(admin)/user/change-password/route.tsx:48`, `scripts/migrate-users-to-accounts.ts:42`; insertInto `src/app/api/(admin)/organization/insert/route.tsx:335`, `src/app/api/(admin)/organization/update/route.tsx:417` (+6 more); updateTable `src/app/api/(admin)/user/change-password/route.tsx:98`, `src/models/supplier-models/Campaigns.ts:180` (+1 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `accessToken` | string | yes |  |  | src/db/db-types.ts:27 |
| `accessTokenExpiresAt` | datetime | yes |  |  | src/db/db-types.ts:28 |
| `accountId` | string | no |  |  | src/db/db-types.ts:29 |
| `createdAt` | datetime | no | DB default |  | src/db/db-types.ts:30 |
| `id` | string | no | DB default |  | src/db/db-types.ts:31 |
| `idToken` | string | yes |  |  | src/db/db-types.ts:32 |
| `password` | string | yes |  |  | src/db/db-types.ts:33 |
| `providerId` | string | no |  |  | src/db/db-types.ts:34 |
| `refreshToken` | string | yes |  |  | src/db/db-types.ts:35 |
| `refreshTokenExpiresAt` | datetime | yes |  |  | src/db/db-types.ts:36 |
| `scope` | string | yes |  |  | src/db/db-types.ts:37 |
| `updatedAt` | datetime | no |  |  | src/db/db-types.ts:38 |
| `userId` | string | no |  |  | src/db/db-types.ts:39 |

**Keys and constraints**: none declared in migrations.

#### `admin_change_requests`

Proposed administrative change with prior state, payload, requester and decision.

- **Schema source**: `src/db/db-types.ts:42` and DDL `migrations/2026_10_17_admin_change_requests.sql:2`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: status value marks end of life ("applying" \| "approved" \| "cancelled" \| "pending" \| "rejected")
- **Code access**: selectFrom `src/models/admin-models/ChangeRequests.ts:161`, `src/models/admin-models/ChangeRequests.ts:245` (+4 more); insertInto `src/models/admin-models/ChangeRequests.ts:172`; updateTable `src/models/admin-models/ChangeRequests.ts:347`, `src/models/admin-models/ChangeRequests.ts:386` (+3 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `before_json` | JSON | yes |  |  | src/db/db-types.ts:43 |
| `change_type` | string | no |  | SQL VARCHAR(40) | src/db/db-types.ts:44 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:45 |
| `decided_at` | datetime | yes |  |  | src/db/db-types.ts:46 |
| `decided_by` | number | yes |  | SQL INT | src/db/db-types.ts:47 |
| `decision_note` | string | yes |  | SQL VARCHAR(1000) | src/db/db-types.ts:48 |
| `file_json` | JSON | yes |  |  | src/db/db-types.ts:49 |
| `id` | number | no | DB default | SQL INT UNSIGNED; auto-increment | src/db/db-types.ts:50 |
| `last_error` | string | yes |  | SQL VARCHAR(500) | src/db/db-types.ts:51 |
| `org_id` | number | yes |  | SQL INT | src/db/db-types.ts:52 |
| `payload_json` | JSON | no |  |  | src/db/db-types.ts:53 |
| `requester_id` | number | no |  | SQL INT | src/db/db-types.ts:54 |
| `status` | "applying" \| "approved" \| "cancelled" \| "pending" \| "rejected" | no | 'pending' |  | src/db/db-types.ts:55 |
| `summary` | string | no |  | SQL VARCHAR(500) | src/db/db-types.ts:56 |
| `target_id` | number | yes |  | SQL INT | src/db/db-types.ts:57 |
| `target_type` | string | yes |  | SQL VARCHAR(20) | src/db/db-types.ts:58 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:59 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_10_17_admin_change_requests.sql:2`)

Inferred links without a declared FK: target_id -> decarbonisation_targets.

**JSON columns**: `before_json` (shape not documented in schema); `file_json` (shape not documented in schema); `payload_json` (shape not documented in schema)

#### `admin_org_access_requests`

Request for administrator access to a particular organization.

- **Schema source**: `src/db/db-types.ts:62` and DDL `migrations/2026_10_17_admin_org_access_requests.sql:2`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: status value marks end of life ("approved" \| "cancelled" \| "pending" \| "rejected" \| "revoked")
- **Code access**: selectFrom `src/models/admin-models/OrgAccessRequests.ts:34`, `src/models/admin-models/OrgAccessRequests.ts:66` (+4 more); insertInto `src/models/admin-models/OrgAccessRequests.ts:76`; updateTable `src/models/admin-models/OrgAccessRequests.ts:137`, `src/models/admin-models/OrgAccessRequests.ts:224` (+1 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:63 |
| `decided_at` | datetime | yes |  |  | src/db/db-types.ts:64 |
| `decided_by` | number | yes |  | SQL INT | src/db/db-types.ts:65 |
| `decision_note` | string | yes |  | SQL VARCHAR(1000) | src/db/db-types.ts:66 |
| `expires_at` | datetime | yes |  |  | src/db/db-types.ts:67 |
| `granted_hours` | number | yes |  |  | src/db/db-types.ts:68 |
| `id` | number | no | DB default | SQL INT UNSIGNED; auto-increment | src/db/db-types.ts:69 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:70 |
| `reason` | string | no |  | SQL VARCHAR(1000) | src/db/db-types.ts:71 |
| `requested_hours` | number | no |  |  | src/db/db-types.ts:72 |
| `requester_id` | number | no |  | SQL INT | src/db/db-types.ts:73 |
| `status` | "approved" \| "cancelled" \| "pending" \| "rejected" \| "revoked" | no | 'pending' |  | src/db/db-types.ts:74 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:75 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_10_17_admin_org_access_requests.sql:2`)

#### `audit_log_archives`

Audit history archive manifest and range of archived identifiers.

- **Schema source**: `src/db/db-types.ts:293` and DDL `migrations/2026_10_16_audit_log_archives.sql:4`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: archived_at
- **Code access**: selectFrom `src/app/api/admin/audit-logs/archives/[archiveId]/route.ts:23`, `src/models/log-models/queryAuditLogs.ts:334` (+2 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `archived_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:294 |
| `fy_label` | string | no |  | SQL VARCHAR(10) | src/db/db-types.ts:295 |
| `fy_start` | datetime | no |  |  | src/db/db-types.ts:296 |
| `id` | number | no | DB default | SQL INT UNSIGNED; auto-increment | src/db/db-types.ts:297 |
| `max_id` | number | no |  | SQL INT UNSIGNED | src/db/db-types.ts:298 |
| `min_id` | number | no |  | SQL INT UNSIGNED | src/db/db-types.ts:299 |
| `org_id` | number | yes |  | SQL INT UNSIGNED | src/db/db-types.ts:300 |
| `r2_key` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:301 |
| `row_count` | number | no |  | SQL INT UNSIGNED | src/db/db-types.ts:302 |
| `sha256` | string | no |  | SQL CHAR(64) | src/db/db-types.ts:303 |
| `size_bytes` | number | no |  | SQL BIGINT UNSIGNED | src/db/db-types.ts:304 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uq_archive_org_fy (org_id, fy_start)` (`migrations/2026_10_16_audit_log_archives.sql:4`)
- PK `primary key (id)` (`migrations/2026_10_16_audit_log_archives.sql:4`)

#### `audit_logs`

Activity evidence with actor, target and changed fields.

- **Schema source**: `src/db/db-types.ts:307`; no `CREATE TABLE` in the migration folders
- **Later alterations**: `migrations/2026_10_14_audit_logs_context.sql:3`, `migrations/2026_10_14_audit_logs_context.sql:28`, `migrations/2026_10_16_audit_logs_admin_indexes.sql:5`, `migrations/2026_10_16_audit_logs_ques_code_width.sql:3`, `migrations/2026_10_17_audit_logs_impersonated_by_index.sql:3`, `migrations/2026_10_22_audit_logs_ques_code_length.sql:2`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: trigger audit_logs_no_delete guards DELETE (audit_logs is append-only) `migrations/2026_10_16_audit_logs_append_only.sql:14`; trigger audit_logs_no_delete guards DELETE (audit_logs is append-only) `migrations/2026_10_16_audit_logs_append_only.sql:29`
- **Code access**: selectFrom `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:326`, `src/app/api/ESG_Data_Management/v1/revisions/question/route.ts:150` (+7 more); insertInto `src/models/log-models/recordAudit.ts:68`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `action` | string | no |  |  | src/db/db-types.ts:308 |
| `action_at` | datetime | no | DB default |  | src/db/db-types.ts:309 |
| `action_by` | number | no |  |  | src/db/db-types.ts:310 |
| `action_role` | string | no |  |  | src/db/db-types.ts:311 |
| `actor_email` | string | yes |  |  | src/db/db-types.ts:312 |
| `actor_name` | string | yes |  |  | src/db/db-types.ts:313 |
| `changed_fields` | JSON | yes |  |  | src/db/db-types.ts:314 |
| `id` | number | no | DB default |  | src/db/db-types.ts:315 |
| `impersonated_by` | number | yes |  |  | src/db/db-types.ts:316 |
| `ip_address` | string | yes |  |  | src/db/db-types.ts:317 |
| `module` | string | yes |  |  | src/db/db-types.ts:318 |
| `new_data` | string | yes |  |  | src/db/db-types.ts:319 |
| `object_id` | number | no |  |  | src/db/db-types.ts:320 |
| `object_type` | string | no |  |  | src/db/db-types.ts:321 |
| `old_data` | string | yes |  |  | src/db/db-types.ts:322 |
| `org_id` | number | yes |  |  | src/db/db-types.ts:323 |
| `period_start` | datetime | yes |  |  | src/db/db-types.ts:324 |
| `ques_code` | string | yes |  |  | src/db/db-types.ts:325 |
| `request_id` | string | yes |  |  | src/db/db-types.ts:326 |
| `site_id` | number | yes |  |  | src/db/db-types.ts:327 |
| `source` | string | yes |  |  | src/db/db-types.ts:328 |
| `summary` | string | yes |  |  | src/db/db-types.ts:329 |
| `user_agent` | string | yes |  |  | src/db/db-types.ts:330 |

**Keys and constraints**: none declared in migrations. Inferred links: request_id -> admin_change_requests, site_id -> sites.

**JSON columns**: `changed_fields` (shape not documented in schema)

#### `contact_us`

Support inquiry.

- **Schema source**: `src/db/db-types.ts:423`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column; reaches an organization through user_id -> sa_supplier_users (inferred from column names)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: insertInto `src/app/api/(user)/help/insert/route.tsx:56`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:424 |
| `description` | string | no |  |  | src/db/db-types.ts:425 |
| `file` | string | no |  |  | src/db/db-types.ts:426 |
| `id` | number | no | DB default |  | src/db/db-types.ts:427 |
| `subject` | string | no |  |  | src/db/db-types.ts:428 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:429 |
| `user_id` | number | no |  |  | src/db/db-types.ts:430 |

**Keys and constraints**: none declared in migrations. Inferred links: user_id -> sa_supplier_users.

#### `countries`

Country reference data.

- **Schema source**: `src/db/db-types.ts:478`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/(utils)/countries/route.tsx:9`, `src/models/organization-models/GetCountries.tsx:8` (+1 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `capital` | string | yes |  |  | src/db/db-types.ts:479 |
| `created_at` | datetime | yes |  |  | src/db/db-types.ts:480 |
| `currency` | string | yes |  |  | src/db/db-types.ts:481 |
| `currency_name` | string | yes |  |  | src/db/db-types.ts:482 |
| `currency_symbol` | string | yes |  |  | src/db/db-types.ts:483 |
| `emoji` | string | yes |  |  | src/db/db-types.ts:484 |
| `emojiU` | string | yes |  |  | src/db/db-types.ts:485 |
| `flag` | number | no | DB default |  | src/db/db-types.ts:486 |
| `id` | number | no |  |  | src/db/db-types.ts:487 |
| `iso2` | string | yes |  |  | src/db/db-types.ts:488 |
| `iso3` | string | yes |  |  | src/db/db-types.ts:489 |
| `latitude` | decimal (string) | yes |  |  | src/db/db-types.ts:490 |
| `longitude` | decimal (string) | yes |  |  | src/db/db-types.ts:491 |
| `name` | string | no |  |  | src/db/db-types.ts:492 |
| `nationality` | string | yes |  |  | src/db/db-types.ts:493 |
| `native` | string | yes |  |  | src/db/db-types.ts:494 |
| `numeric_code` | string | yes |  |  | src/db/db-types.ts:495 |
| `phonecode` | string | yes |  |  | src/db/db-types.ts:496 |
| `region` | string | yes |  |  | src/db/db-types.ts:497 |
| `region_id` | number | yes |  |  | src/db/db-types.ts:498 |
| `subregion` | string | yes |  |  | src/db/db-types.ts:499 |
| `subregion_id` | number | yes |  |  | src/db/db-types.ts:500 |
| `timezones` | string | yes |  |  | src/db/db-types.ts:501 |
| `tld` | string | yes |  |  | src/db/db-types.ts:502 |
| `translations` | string | yes |  |  | src/db/db-types.ts:503 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:504 |
| `wikiDataId` | string | yes |  | Rapid API GeoDB Cities | src/db/db-types.ts:508 |

**Keys and constraints**: none declared in migrations.

#### `custom_kpi_definitions`

Dropped. Organization-defined KPI and originating site; its rows were copied into `kpi_custom`.

- **Schema source**: no longer created on main-dev; dropped by `migrations/2026_11_28_kpi_new_tables.sql:181`; main-dev `src/db/db-types.ts:511` still declares the interface (the generated file was not regenerated after the drop)
- **Code access**: none found outside `db-types.ts` and migrations

#### `developer_esg_mappings`

Developer mapping for an ESG field.

- **Schema source**: `src/db/db-types.ts:804` and DDL `migrations/2026_06_create_developer_esg_mappings.sql:1`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/services/kpi-monitoring/kpi-report-data-adapter.ts:465`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `brsr_mapping` | string | yes | NULL | SQL varchar(255) | src/db/db-types.ts:805 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:806 |
| `field_id` | string | no |  | SQL varchar(255) | src/db/db-types.ts:807 |
| `file_path` | string | no |  | SQL varchar(1024) | src/db/db-types.ts:808 |
| `gri_mapping` | string | yes | NULL | SQL varchar(255) | src/db/db-types.ts:809 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:810 |
| `title` | string | yes | NULL | SQL varchar(255) | src/db/db-types.ts:811 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:812 |

**Keys and constraints** (from migrations):

- PK `PRIMARY KEY (id)` (`migrations/2026_06_create_developer_esg_mappings.sql:1`)
- UQ `UNIQUE KEY idx_unique_mapping (file_path(255)` (`migrations/2026_06_create_developer_esg_mappings.sql:1`)

#### `developer_users`

Developer-area sign-in account with a bcrypt-hashed password.

- **Schema source**: `src/db/db-types.ts:815`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/developer/login/actions.ts:27`, `scripts/create-developer.ts:10`; insertInto `scripts/create-developer.ts:23`; updateTable `scripts/create-developer.ts:17`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | DB default |  | src/db/db-types.ts:816 |
| `id` | number | no | DB default |  | src/db/db-types.ts:817 |
| `password` | string | no |  |  | src/db/db-types.ts:818 |
| `username` | string | no |  |  | src/db/db-types.ts:819 |

**Keys and constraints**: none declared in migrations.

#### `formdefinitions`

Form identity and metadata.

- **Schema source**: `src/db/db-types.ts:1223` and DDL `migrations/2026_06_create_form_engine_tables.sql:1`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/admin/emission-factors/bulk-clone/route.ts:40`, `src/app/api/admin/emission-factors/bulk-import/route.ts:120` (+10 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `category` | string | yes |  | SQL VARCHAR(255) | src/db/db-types.ts:1224 |
| `code` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1225 |
| `createdAt` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1226 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1227 |
| `isActive` | number | no | TRUE |  | src/db/db-types.ts:1228 |
| `name` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1229 |
| `scope` | number | yes |  | SQL INT | src/db/db-types.ts:1230 |
| `updatedAt` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1231 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_06_create_form_engine_tables.sql:1`)
- UQ `unique (code)` (`migrations/2026_06_create_form_engine_tables.sql:1`)

#### `formversions`

Versioned form schema.

- **Schema source**: `src/db/db-types.ts:1234` and DDL `migrations/2026_06_create_form_engine_tables.sql:12`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: DB cascade from parent: questionId -> formdefinitions(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/api/admin/emission-factors/bulk-clone/route.ts:55`, `src/app/api/admin/emission-factors/bulk-clone/route.ts:125` (+12 more); insertInto `src/app/api/admin/emission-factors/bulk-clone/route.ts:141`, `src/app/api/admin/emission-factors/bulk-import/route.ts:233` (+2 more); updateTable `src/app/api/admin/emission-factors/bulk-clone/route.ts:132`, `src/app/api/admin/emission-factors/bulk-import/route.ts:224` (+8 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `changelog` | string | yes |  | SQL VARCHAR(500) | src/db/db-types.ts:1235 |
| `createdAt` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1236 |
| `formSchema` | JSON | no |  |  | src/db/db-types.ts:1237 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1238 |
| `questionId` | number | no |  | SQL INT | src/db/db-types.ts:1239 |
| `validFromYear` | number | no |  | SQL INT | src/db/db-types.ts:1240 |

**Keys and constraints** (from migrations):

- FK `questionId -> formdefinitions(id) ON DELETE CASCADE` (`migrations/2026_06_create_form_engine_tables.sql:12`)
- UQ `UNIQUE (questionId, validFromYear)` (`migrations/2026_06_create_form_engine_tables.sql:12`)
- PK `primary key (id)` (`migrations/2026_06_create_form_engine_tables.sql:12`)

**JSON columns**: `formSchema` (shape not documented in schema)

#### `growlity_admin_role`

Administrative role and permissions.

- **Schema source**: `src/db/db-types.ts:1271` and DDL `migrations/2026_10_05_create_admin_role_management.sql:2`, `migrations/2026_10_adminrole.sql:2`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: soft-delete/lifecycle columns: is_active
- **Code access**: selectFrom `src/app/api/admin/role-management/users/route.ts:73`, `src/app/api/admin/role-management/users/route.ts:169`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1272 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1273 |
| `is_active` | number | no | 1 | SQL TINYINT(1) | src/db/db-types.ts:1274 |
| `is_system_role` | number | no | 1 | SQL TINYINT(1) | src/db/db-types.ts:1275 |
| `permissions_json` | JSON | no |  |  | src/db/db-types.ts:1276 |
| `role_key` | string | no |  | SQL VARCHAR(32) | src/db/db-types.ts:1277 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1278 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uq_growlity_admin_role_key (role_key)` (`migrations/2026_10_05_create_admin_role_management.sql:2`, `migrations/2026_10_adminrole.sql:2`)
- PK `primary key (id)` (`migrations/2026_10_05_create_admin_role_management.sql:2`, `migrations/2026_10_adminrole.sql:2`)

**JSON columns**: `permissions_json` (shape not documented in schema)

#### `growlity_admin_user_permission`

Per-user administrative permission settings.

- **Schema source**: `src/db/db-types.ts:1281` and DDL `migrations/2026_10_17_admin_user_permissions.sql:2`
- **Org scope**: no org column; reaches an organization through user_id -> sa_supplier_users (inferred from column names)
- **Deletion**: hard DELETE in code: `src/app/api/admin/role-management/users/[userId]/route.ts:95`, `src/app/api/admin/role-management/users/[userId]/route.ts:117`
- **Code access**: insertInto `src/app/api/admin/role-management/users/[userId]/permissions/route.ts:55`, `src/app/api/admin/role-management/users/route.ts:110` (+1 more); deleteFrom `src/app/api/admin/role-management/users/[userId]/route.ts:95`, `src/app/api/admin/role-management/users/[userId]/route.ts:117`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `permissions_json` | JSON | no |  |  | src/db/db-types.ts:1282 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1283 |
| `updated_by` | number | yes |  | SQL INT | src/db/db-types.ts:1284 |
| `user_id` | number | no |  | SQL INT | src/db/db-types.ts:1285 |

**Keys and constraints** (from migrations):

- PK `primary key (user_id)` (`migrations/2026_10_17_admin_user_permissions.sql:2`)

Inferred links without a declared FK: user_id -> sa_supplier_users.

**JSON columns**: `permissions_json` (shape not documented in schema)

#### `login_logs`

Login activity and IP check result.

- **Schema source**: `src/db/db-types.ts:1386`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column; reaches an organization through user_id -> sa_supplier_users (inferred from column names)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/models/admin-models/GetRecentCreatedDetail.tsx:24`, `src/models/admin-models/GetRecentCreatedDetail.tsx:73` (+1 more); insertInto `src/lib/auth.ts:376`, `src/utils/login-logger.ts:15`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `browser` | string | yes |  |  | src/db/db-types.ts:1387 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1388 |
| `device` | string | yes |  |  | src/db/db-types.ts:1389 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1390 |
| `ip_address` | string | yes |  |  | src/db/db-types.ts:1391 |
| `ip_check` | JSON | yes |  |  | src/db/db-types.ts:1392 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1393 |
| `user_id` | number | no |  |  | src/db/db-types.ts:1394 |

**Keys and constraints**: none declared in migrations. Inferred links: user_id -> sa_supplier_users.

**JSON columns**: `ip_check` (shape not documented in schema)

#### `logs`

General activity log.

- **Schema source**: `src/db/db-types.ts:1397`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: named at `src/components/admin-role-management/UserPermissionsDrawer.tsx:46`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `activity` | string | no |  |  | src/db/db-types.ts:1398 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1399 |
| `created_by` | number | no |  |  | src/db/db-types.ts:1400 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1401 |
| `present_log` | string | yes |  |  | src/db/db-types.ts:1402 |
| `previous_log` | string | yes |  |  | src/db/db-types.ts:1403 |
| `table_name` | string | no |  |  | src/db/db-types.ts:1404 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1405 |

**Keys and constraints**: none declared in migrations.

#### `notifications`

Notification recipient, content and read state.

- **Schema source**: `src/db/db-types.ts:1524` and DDL `migrations/2026_08_create_notifications.sql:1`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: hard DELETE in code: `src/models/admin-models/AdminNotifications.ts:125`
- **Code access**: selectFrom `src/models/admin-models/AdminNotifications.ts:46`, `src/models/admin-models/AdminNotifications.ts:82` (+1 more); insertInto `src/models/admin-models/ChangeRequests.ts:208`, `src/models/admin-models/OrgAccessRequests.ts:102` (+1 more); updateTable `src/models/admin-models/AdminNotifications.ts:110`; deleteFrom `src/models/admin-models/AdminNotifications.ts:125`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no |  |  | src/db/db-types.ts:1525 |
| `data_json` | JSON | no |  |  | src/db/db-types.ts:1526 |
| `dedupe_key` | string | yes |  | SQL VARCHAR(255) | src/db/db-types.ts:1527 |
| `id` | string | no |  | SQL CHAR(36) | src/db/db-types.ts:1528 |
| `message` | string | no |  | SQL TEXT | src/db/db-types.ts:1529 |
| `org_id` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1530 |
| `read_at` | datetime | yes |  |  | src/db/db-types.ts:1531 |
| `title` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1532 |
| `type` | string | no |  | SQL VARCHAR(120) | src/db/db-types.ts:1533 |
| `user_id` | number | no |  | SQL INT | src/db/db-types.ts:1534 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uq_notifications_user_dedupe (user_id, org_id, dedupe_key)` (`migrations/2026_08_create_notifications.sql:1`)
- PK `primary key (id)` (`migrations/2026_08_create_notifications.sql:1`)

Inferred links without a declared FK: user_id -> sa_supplier_users.

**JSON columns**: `data_json` (shape not documented in schema)

#### `organization_feature_access`

Organization feature entitlements.

- **Schema source**: `src/db/db-types.ts:1537` and DDL `migrations/2026_09_create_organization_feature_access.sql:1`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE CASCADE)
- **Deletion**: DB cascade from parent: org_id -> organizations(id) ON DELETE CASCADE
- **Code access**: named at `src/lib/feature-access/server.ts:59`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `feature_key` | string | no |  | SQL VARCHAR(160) | src/db/db-types.ts:1538 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:1539 |
| `state` | "enabled" \| "hidden" \| "locked" | no |  |  | src/db/db-types.ts:1540 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1541 |
| `updated_by` | number | yes |  | SQL INT | src/db/db-types.ts:1542 |

**Keys and constraints** (from migrations):

- FK `org_id -> organizations(id) ON DELETE CASCADE` (`migrations/2026_09_create_organization_feature_access.sql:1`)
- FK `updated_by -> users(id) ON DELETE SET NULL` (`migrations/2026_09_create_organization_feature_access.sql:1`)
- PK `PRIMARY KEY (org_id, feature_key)` (`migrations/2026_09_create_organization_feature_access.sql:1`)

#### `organization_frameworks`

Organization reporting framework assignments.

- **Schema source**: `src/db/db-types.ts:1545` and DDL `migrations/migration_organization_frameworks.sql:1`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: hard DELETE in code: `src/app/api/(admin)/organization/framework/route.ts:97`
- **Code access**: selectFrom `src/app/(user)/kpi-monitoring/insert-data/actions.ts:268`, `src/app/(user)/kpi-monitoring/insert-data/actions.ts:822` (+9 more); insertInto `src/app/api/(admin)/organization/framework/route.ts:103`, `src/app/api/(admin)/organization/insert/route.tsx:271` (+1 more); updateTable `src/models/organization-models/GetOrganizationFrameworks.ts:48`; deleteFrom `src/app/api/(admin)/organization/framework/route.ts:97`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1546 |
| `framework` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1547 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1548 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:1549 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1550 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY org_framework_unique (org_id, framework)` (`migrations/migration_organization_frameworks.sql:1`)
- PK `primary key (id)` (`migrations/migration_organization_frameworks.sql:1`)

#### `organizations`

Organization identity, limits, subscription and assessment settings.

- **Schema source**: `src/db/db-types.ts:1553`; no `CREATE TABLE` in the migration folders
- **Later alterations**: `migrations/2026_06_add_scope3_selection_to_organizations.sql:5`, `migrations/2026_09_add_company_image_to_organizations.sql:4`, `migrations/2026_09_add_site_limit_to_organizations.sql:8`, `migrations/2026_09_add_user_limit_to_organizations.sql:8`, `migrations/2026_10_09_add_maker_checker_to_organizations.sql:1`, `migrations/add_subscription_to_organizations.sql:1`, `scripts/migrations/add-user-limit-to-organizations.ts:12`, `src/scripts/migrations/apply-site-limit-migration.ts:21`, `src/scripts/migrations/apply-user-limit-migration.ts:21`
- **Org scope**: direct column org_code (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted
- **Code access**: selectFrom `src/app/(auth)/choose-panel/page.tsx:24`, `src/app/(auth)/login/layout.tsx:22` (+74 more); updateTable `src/app/api/organization/logo/route.ts:72`, `src/app/api/organization/measurement-year/route.ts:45`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `about` | string | no |  |  | src/db/db-types.ts:1554 |
| `access` | "all" \| "esg_score" \| "ghg_emission" | no | DB default |  | src/db/db-types.ts:1555 |
| `address` | string | no |  |  | src/db/db-types.ts:1556 |
| `city` | string | no |  |  | src/db/db-types.ts:1557 |
| `company_image` | string | yes |  |  | src/db/db-types.ts:1558 |
| `company_name` | string | no |  |  | src/db/db-types.ts:1559 |
| `country` | string | no |  |  | src/db/db-types.ts:1560 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1561 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:1562 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:1563 |
| `employee` | string | no |  |  | src/db/db-types.ts:1564 |
| `expiry_date` | datetime | yes |  |  | src/db/db-types.ts:1565 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1566 |
| `industry` | string | yes |  |  | src/db/db-types.ts:1567 |
| `is_deleted` | number | no | DB default |  | src/db/db-types.ts:1568 |
| `maker_checker_enabled` | number | no | DB default |  | src/db/db-types.ts:1569 |
| `measurement_year` | string | no |  |  | src/db/db-types.ts:1570 |
| `org_code` | string | no |  |  | src/db/db-types.ts:1571 |
| `scope_3_selection` | "both" \| "defra" \| "ghg_protocol" | no | DB default |  | src/db/db-types.ts:1572 |
| `sector` | string | yes |  |  | src/db/db-types.ts:1573 |
| `site_limit` | number | yes |  |  | src/db/db-types.ts:1574 |
| `state` | string | no |  |  | src/db/db-types.ts:1575 |
| `sub_sector` | string | yes |  |  | src/db/db-types.ts:1576 |
| `subscription` | string | yes |  |  | src/db/db-types.ts:1577 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1578 |
| `user_limit` | number | yes |  |  | src/db/db-types.ts:1579 |
| `website` | string | no |  |  | src/db/db-types.ts:1580 |
| `zip_code` | string | no |  |  | src/db/db-types.ts:1581 |

**Keys and constraints**: none declared in migrations.

#### `report_jobs`

Report job lifecycle.

- **Schema source**: `src/db/db-types.ts:1811` and DDL `migrations/2026_08_create_report_jobs.sql:2`
- **Org scope**: no org column; reaches an organization through job_id -> ai_fine_tuning_jobs (inferred from column names)
- **Deletion**: hard DELETE in code: `src/app/api/cron/report-jobs-cleanup/route.ts:19`
- **Code access**: selectFrom `src/server/reports/esg-word/job.ts:67`, `src/server/reports/esg-word/job.ts:94`; insertInto `src/server/reports/esg-word/job.ts:79`; updateTable `src/server/reports/esg-word/job.ts:83`, `src/server/reports/esg-word/job.ts:104`; deleteFrom `src/app/api/cron/report-jobs-cleanup/route.ts:19`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1812 |
| `id` | number | no | DB default | SQL INT UNSIGNED; auto-increment | src/db/db-types.ts:1813 |
| `job_id` | string | no |  | SQL VARCHAR(36) | src/db/db-types.ts:1814 |
| `r2_key` | string | no |  | SQL VARCHAR(512) | src/db/db-types.ts:1815 |
| `status` | "completed" \| "failed" \| "pending" | no | 'pending' |  | src/db/db-types.ts:1816 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uq_r2_key (r2_key)` (`migrations/2026_08_create_report_jobs.sql:2`)
- PK `primary key (id)` (`migrations/2026_08_create_report_jobs.sql:2`)

Inferred links without a declared FK: job_id -> ai_fine_tuning_jobs.

#### `resource_category`

Resource category under a resource.

- **Schema source**: `src/db/db-types.ts:1819`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/models/resource-models/GetResourcesCategory.tsx:19`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `category` | string | no |  |  | src/db/db-types.ts:1820 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1821 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1822 |
| `resource_id` | number | no |  |  | src/db/db-types.ts:1823 |
| `sort_order` | string | no |  |  | src/db/db-types.ts:1824 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1825 |

**Keys and constraints**: none declared in migrations.

#### `resource_faq`

Help question and answer in a resource category.

- **Schema source**: `src/db/db-types.ts:1828`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column; reaches an organization through resource_category_id -> resource_category (inferred from column names)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/models/resource-models/GetResourcesCategory.tsx:30`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1829 |
| `description` | string | no |  |  | src/db/db-types.ts:1830 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1831 |
| `resource_category_id` | number | no |  |  | src/db/db-types.ts:1832 |
| `resource_id` | number | no |  |  | src/db/db-types.ts:1833 |
| `sort_order` | string | no |  |  | src/db/db-types.ts:1834 |
| `title` | string | no |  |  | src/db/db-types.ts:1835 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1836 |

**Keys and constraints**: none declared in migrations. Inferred links: resource_category_id -> resource_category.

#### `resource_type`

Resource type.

- **Schema source**: `src/db/db-types.ts:1839`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/models/resource-models/GetResourcesCategory.tsx:8`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1840 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1841 |
| `name` | string | no |  |  | src/db/db-types.ts:1842 |
| `sort_order` | string | no |  |  | src/db/db-types.ts:1843 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1844 |

**Keys and constraints**: none declared in migrations.

#### `session`

Authenticated session.

- **Schema source**: `src/db/db-types.ts:2061`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: hard DELETE in code: `src/app/api/(admin)/organization/delete/route.tsx:55`, `src/app/api/admin/role-management/users/[userId]/route.ts:116`
- **Code access**: selectFrom `src/lib/auth.ts:62`, `src/models/admin-models/OrgAccessRequests.ts:21` (+4 more); deleteFrom `src/app/api/(admin)/organization/delete/route.tsx:55`, `src/app/api/admin/role-management/users/[userId]/route.ts:116`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `createdAt` | datetime | no | DB default |  | src/db/db-types.ts:2062 |
| `expiresAt` | datetime | no |  |  | src/db/db-types.ts:2063 |
| `id` | string | no |  |  | src/db/db-types.ts:2064 |
| `impersonatedBy` | string | yes |  |  | src/db/db-types.ts:2065 |
| `ipAddress` | string | yes |  |  | src/db/db-types.ts:2066 |
| `token` | string | no |  |  | src/db/db-types.ts:2067 |
| `updatedAt` | datetime | no |  |  | src/db/db-types.ts:2068 |
| `userAgent` | string | yes |  |  | src/db/db-types.ts:2069 |
| `userId` | string | no |  |  | src/db/db-types.ts:2070 |

**Keys and constraints**: none declared in migrations.

#### `site_assessment_metadata`

Site assessment metadata.

- **Schema source**: `src/db/db-types.ts:2073`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | DB default |  | src/db/db-types.ts:2074 |
| `id` | number | no | DB default |  | src/db/db-types.ts:2075 |
| `org_id` | number | no |  |  | src/db/db-types.ts:2076 |
| `site_id` | number | no |  |  | src/db/db-types.ts:2077 |
| `standard_choice` | string | no | DB default |  | src/db/db-types.ts:2078 |
| `updated_at` | datetime | yes | DB default |  | src/db/db-types.ts:2079 |

**Keys and constraints**: none declared in migrations. Inferred links: site_id -> sites.

#### `site_fuel_cv_overrides`

Site-specific fuel calorific value override.

- **Schema source**: `src/db/db-types.ts:2082` and DDL `migrations/2025_06_create_site_fuel_cv_overrides.sql:5`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: hard DELETE in code: `src/models/energy-models/siteFuelCVOverrides.ts:156`; DB cascade from parent: site_id -> sites(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/models/energy-models/siteFuelCVOverrides.ts:27`, `src/models/energy-models/siteFuelCVOverrides.ts:54` (+1 more); insertInto `src/models/energy-models/siteFuelCVOverrides.ts:136`; updateTable `src/models/energy-models/siteFuelCVOverrides.ts:126`; deleteFrom `src/models/energy-models/siteFuelCVOverrides.ts:156`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:2083 |
| `created_by` | number | yes |  | SQL INT; User ID who created the override | src/db/db-types.ts:2087 |
| `fuel_type_key` | string | no |  | Fuel identifier from fuelPropertiesData (e.g., gaseous_fuels_natural_gas) | src/db/db-types.ts:2091 |
| `gross_cv_value` | decimal (string) | yes |  | Custom Gross CV value (optional) | src/db/db-types.ts:2095 |
| `id` | number | no |  | SQL INT; auto-increment | src/db/db-types.ts:2096 |
| `net_cv_value` | decimal (string) | no |  | Custom Net CV value | src/db/db-types.ts:2100 |
| `site_id` | number | no |  | SQL INT | src/db/db-types.ts:2101 |
| `unit` | string | no |  | Unit of measurement (e.g., cubic_metres, tonnes, litres, kg) | src/db/db-types.ts:2105 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP | SQL DATETIME | src/db/db-types.ts:2106 |
| `updated_by` | number | yes |  | SQL INT; User ID who last updated | src/db/db-types.ts:2110 |

**Keys and constraints** (from migrations):

- FK `site_id -> sites(id) ON DELETE CASCADE` (`migrations/2025_06_create_site_fuel_cv_overrides.sql:5`)
- UQ `UNIQUE KEY unique_site_fuel_unit (site_id, fuel_type_key, unit)` (`migrations/2025_06_create_site_fuel_cv_overrides.sql:5`)
- PK `primary key (id)` (`migrations/2025_06_create_site_fuel_cv_overrides.sql:5`)

#### `site_operational_metrics`

Operational measurements associated with a site.

- **Schema source**: `src/db/db-types.ts:2113` and DDL `migrations/2025_03_create_site_operational_metrics.sql:7`
- **Later alterations**: `migrations/2025_03_refine_operational_metrics_simple.sql:40`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: DB cascade from parent: site_id -> sites(id) ON DELETE CASCADE ON UPDATE CASCADE
- **Code access**: selectFrom `src/models/ESG_Data_Management-models/getReportingCurrency.ts:19`, `src/models/decarbonisation-models/action-supplemental-evidence.server.ts:194` (+9 more); insertInto `src/models/operational-metrics-models/create.ts:113`; updateTable `src/models/operational-metrics-models/delete.ts:7`, `src/models/operational-metrics-models/update.ts:6` (+1 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `community_investment` | decimal (string) | yes |  | Community investment amount | src/db/db-types.ts:2117 |
| `compliance_cost` | decimal (string) | yes |  | Total compliance cost | src/db/db-types.ts:2121 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP | SQL TIMESTAMP | src/db/db-types.ts:2122 |
| `created_by` | number | no |  | SQL INT; User ID who created the record | src/db/db-types.ts:2126 |
| `data_quality` | "calculated" \| "estimated" \| "measured" \| "third_party" | yes | DB default | Quality/source of data | src/db/db-types.ts:2130 |
| `deleted_at` | datetime | yes |  | SQL TIMESTAMP | src/db/db-types.ts:2131 |
| `deleted_by` | number | yes |  | SQL INT | src/db/db-types.ts:2132 |
| `employee_count` | number | yes |  | SQL INT; Total number of employees for the period | src/db/db-types.ts:2136 |
| `environmental_cost` | decimal (string) | yes |  | Total environmental compliance cost | src/db/db-types.ts:2140 |
| `full_time_employees` | number | yes |  | SQL INT; Number of full-time employees | src/db/db-types.ts:2144 |
| `id` | number | no |  | SQL INT UNSIGNED; auto-increment | src/db/db-types.ts:2145 |
| `is_deleted` | number | no | FALSE | SQL BOOLEAN | src/db/db-types.ts:2146 |
| `packaging_materials` | decimal (string) | yes |  | Packaging materials used in kg | src/db/db-types.ts:2150 |
| `part_time_employees` | number | yes |  | SQL INT; Number of part-time employees | src/db/db-types.ts:2154 |
| `ppp_adjusted_revenue` | decimal (string) | yes |  |  | src/db/db-types.ts:2155 |
| `production_output` | decimal (string) | yes |  | Total production output quantity | src/db/db-types.ts:2159 |
| `production_type` | string | yes |  | Type of production output (optional description) | src/db/db-types.ts:2163 |
| `production_unit` | string | yes |  | Unit of production (kg, units, liters, tonnes, etc.) | src/db/db-types.ts:2167 |
| `raw_materials_consumed` | decimal (string) | yes |  | Total raw materials consumed in kg | src/db/db-types.ts:2171 |
| `recycled_materials_used` | decimal (string) | yes |  | Recycled materials used in kg | src/db/db-types.ts:2175 |
| `remarks` | string | yes |  | SQL TEXT; Additional notes or remarks | src/db/db-types.ts:2179 |
| `reporting_month` | number | no |  | SQL INT; Reporting month (1-12) | src/db/db-types.ts:2183 |
| `reporting_year` | number | no |  | SQL INT; Reporting year (e.g., 2024) | src/db/db-types.ts:2187 |
| `revenue` | decimal (string) | yes |  | Revenue in organization currency for the period | src/db/db-types.ts:2191 |
| `revenue_currency` | string | yes | DB default | Currency code (USD, EUR, INR, etc.) | src/db/db-types.ts:2195 |
| `safety_incidents` | number | yes | 0 | SQL INT; Number of safety incidents | src/db/db-types.ts:2199 |
| `site_id` | number | no |  | SQL INT; Foreign key to sites table | src/db/db-types.ts:2203 |
| `total_distance_km` | decimal (string) | yes |  | Total distance traveled in kilometers | src/db/db-types.ts:2207 |
| `total_fuel_consumed_liters` | decimal (string) | yes |  | Total fuel consumed in liters | src/db/db-types.ts:2211 |
| `training_hours` | decimal (string) | yes |  | Total training hours provided | src/db/db-types.ts:2215 |
| `turnover` | decimal (string) | yes |  |  | src/db/db-types.ts:2216 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP | SQL TIMESTAMP | src/db/db-types.ts:2217 |
| `updated_by` | number | yes |  | SQL INT; User ID who last updated the record | src/db/db-types.ts:2221 |
| `verified` | number | no | FALSE | SQL BOOLEAN; Whether data has been verified | src/db/db-types.ts:2225 |
| `verified_at` | datetime | yes |  | SQL TIMESTAMP; Timestamp of verification | src/db/db-types.ts:2229 |
| `verified_by` | number | yes |  | SQL INT; User ID who verified the data | src/db/db-types.ts:2233 |

**Keys and constraints** (from migrations):

- FK `site_id -> sites(id) ON DELETE CASCADE ON UPDATE CASCADE` (`migrations/2025_03_create_site_operational_metrics.sql:7`)
- UQ `UNIQUE KEY unique_site_period (site_id, reporting_year, reporting_month, is_deleted)` (`migrations/2025_03_create_site_operational_metrics.sql:7`)
- PK `primary key (id)` (`migrations/2025_03_create_site_operational_metrics.sql:7`)

#### `sites`

Organization facility and its assessment settings.

- **Schema source**: `src/db/db-types.ts:2236`; no `CREATE TABLE` in the migration folders
- **Later alterations**: `migrations/2025_03_add_static_fields_to_sites.sql:8`, `migrations/2025_03_add_static_fields_to_sites.sql:14`, `migrations/2025_06_remove_board_members_from_sites.sql:8`, `migrations/2026_10_20_sites_is_deleted_index.sql:2`
- **Org scope**: direct column org_code, org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: is_deleted
- **Code access**: selectFrom `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:439`, `src/app/(user)/ESG_Data_Management/actions/getmethod.ts:258` (+146 more); insertInto `src/app/api/(admin)/site/insert/route.tsx:96`; updateTable `src/app/api/(admin)/site/lock/route.tsx:81`, `src/app/api/(admin)/site/unlock/route.tsx:80` (+2 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `about` | string | no |  |  | src/db/db-types.ts:2237 |
| `address` | string | no |  |  | src/db/db-types.ts:2238 |
| `board_members` | number | yes |  | Number of board members - used for governance intensity metrics | src/db/db-types.ts:2242 |
| `city` | string | yes |  |  | src/db/db-types.ts:2243 |
| `country` | string | no |  |  | src/db/db-types.ts:2244 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:2245 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:2246 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:2247 |
| `facility_area_sqm` | decimal (string) | yes |  | Total facility area in square meters - used for area-based intensity metrics | src/db/db-types.ts:2251 |
| `id` | number | no | DB default |  | src/db/db-types.ts:2252 |
| `is_deleted` | number | no | DB default |  | src/db/db-types.ts:2253 |
| `landmark` | string | no |  |  | src/db/db-types.ts:2254 |
| `name` | string | no |  |  | src/db/db-types.ts:2255 |
| `org_code` | string | no |  |  | src/db/db-types.ts:2256 |
| `org_id` | string | no |  |  | src/db/db-types.ts:2257 |
| `site_code` | string | no |  |  | src/db/db-types.ts:2258 |
| `state` | string | no |  |  | src/db/db-types.ts:2259 |
| `type` | string | no |  |  | src/db/db-types.ts:2260 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:2261 |
| `zip_code` | number | no |  |  | src/db/db-types.ts:2262 |

**Keys and constraints**: none declared in migrations.

#### `states`

Subdivision of a country.

- **Schema source**: `src/db/db-types.ts:2265`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column; reaches an organization through country_id -> countries (inferred from column names)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/(utils)/states/route.tsx:11`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `country_code` | string | no |  |  | src/db/db-types.ts:2266 |
| `country_id` | number | no |  |  | src/db/db-types.ts:2267 |
| `created_at` | datetime | yes |  |  | src/db/db-types.ts:2268 |
| `fips_code` | string | yes |  |  | src/db/db-types.ts:2269 |
| `flag` | number | no | DB default |  | src/db/db-types.ts:2270 |
| `id` | number | no |  |  | src/db/db-types.ts:2271 |
| `iso2` | string | yes |  |  | src/db/db-types.ts:2272 |
| `latitude` | decimal (string) | yes |  |  | src/db/db-types.ts:2273 |
| `longitude` | decimal (string) | yes |  |  | src/db/db-types.ts:2274 |
| `name` | string | no |  |  | src/db/db-types.ts:2275 |
| `type` | string | yes |  |  | src/db/db-types.ts:2276 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:2277 |
| `wikiDataId` | string | yes |  | Rapid API GeoDB Cities | src/db/db-types.ts:2281 |

**Keys and constraints**: none declared in migrations. Inferred links: country_id -> countries.

#### `ui_translations`

UI translation record.

- **Schema source**: `src/db/db-types.ts:2284` and DDL `migrations/2026_09_04_create_ui_translations.sql:1`, `src/scripts/migrations/apply-ui-translations-migration.ts:23`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/models/translation-models/translation-model.ts:74`, `src/models/translation-models/translation-model.ts:113`; insertInto `src/models/translation-models/translation-model.ts:166`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:2285 |
| `id` | string | no |  | SQL VARCHAR(36) | src/db/db-types.ts:2286 |
| `source_hash` | string | no |  | SHA-256 hash of original trimmed English text | src/db/db-types.ts:2290 |
| `source_text` | string | no |  | SQL TEXT; Original English string | src/db/db-types.ts:2294 |
| `target_locale` | string | no |  | e.g. de, es, hi, fr, ja | src/db/db-types.ts:2298 |
| `translated_text` | string | no |  | SQL TEXT; Cached translation output | src/db/db-types.ts:2302 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:2303 |

**Keys and constraints** (from migrations):

- PK `PRIMARY KEY (id)` (`migrations/2026_09_04_create_ui_translations.sql:1`, `src/scripts/migrations/apply-ui-translations-migration.ts:23`)
- UQ `UNIQUE KEY idx_source_hash_target_locale (source_hash, target_locale)` (`migrations/2026_09_04_create_ui_translations.sql:1`, `src/scripts/migrations/apply-ui-translations-migration.ts:23`)

#### `ui_translations_v2`

Second UI translation record format.

- **Schema source**: `src/db/db-types.ts:2306`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/models/translation-models/translation-model.ts:59`, `src/models/translation-models/translation-model.ts:103`; insertInto `src/models/translation-models/translation-model.ts:157`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | DB default |  | src/db/db-types.ts:2307 |
| `id` | number | no | DB default |  | src/db/db-types.ts:2308 |
| `source_text` | string | no |  | Original English string | src/db/db-types.ts:2312 |
| `target_locale` | string | no |  | e.g. de, es, hi, fr, ja | src/db/db-types.ts:2316 |
| `translated_text` | string | no |  | Cached translation output | src/db/db-types.ts:2320 |
| `updated_at` | datetime | yes | DB default |  | src/db/db-types.ts:2321 |

**Keys and constraints**: none declared in migrations.

#### `users`

Platform identity, role and organization membership.

- **Schema source**: `src/db/db-types.ts:2324`; no `CREATE TABLE` in the migration folders
- **Later alterations**: `migrations/2026_06_add_site_ids_to_users.sql:2`, `migrations/2026_10_05_create_admin_role_management.sql:14`, `migrations/2026_10_adminrole.sql:14`
- **Org scope**: direct column org_code, org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: active, deleted_at, deleted_by, is_deleted
- **Code access**: selectFrom `src/app/(auth)/login/layout.tsx:11`, `src/app/(auth)/login/layout.tsx:33` (+70 more); insertInto `src/app/api/(admin)/organization/insert/route.tsx:314`, `src/app/api/(admin)/organization/update/route.tsx:399` (+4 more); updateTable `src/app/api/(admin)/user/change-name/route.tsx:24`, `src/app/api/(admin)/user/change-password/route.tsx:90` (+10 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `active` | number | no | DB default |  | src/db/db-types.ts:2325 |
| `admin_role_id` | number | yes |  |  | src/db/db-types.ts:2326 |
| `banExpires` | datetime | yes |  |  | src/db/db-types.ts:2327 |
| `banned` | number | yes |  |  | src/db/db-types.ts:2328 |
| `banReason` | string | yes |  |  | src/db/db-types.ts:2329 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:2330 |
| `createdAt` | datetime | no | DB default |  | src/db/db-types.ts:2331 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:2332 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:2333 |
| `designation` | string | no |  |  | src/db/db-types.ts:2334 |
| `email` | string | no |  |  | src/db/db-types.ts:2335 |
| `emailVerified` | number | yes | DB default |  | src/db/db-types.ts:2336 |
| `id` | number | no | DB default |  | src/db/db-types.ts:2337 |
| `image` | string | yes |  |  | src/db/db-types.ts:2338 |
| `is_deleted` | number | no | DB default |  | src/db/db-types.ts:2339 |
| `is_super_admin` | number | yes |  |  | src/db/db-types.ts:2340 |
| `mobile` | string | no |  |  | src/db/db-types.ts:2341 |
| `name` | string | no |  |  | src/db/db-types.ts:2342 |
| `org_code` | string | no |  |  | src/db/db-types.ts:2343 |
| `org_id` | string | no |  |  | src/db/db-types.ts:2344 |
| `password` | string | yes | DB default |  | src/db/db-types.ts:2345 |
| `phone` | string | yes |  |  | src/db/db-types.ts:2346 |
| `role` | string | no |  |  | src/db/db-types.ts:2347 |
| `site_ids` | string | yes |  |  | src/db/db-types.ts:2348 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:2349 |
| `updatedAt` | datetime | no | DB default |  | src/db/db-types.ts:2350 |

**Keys and constraints**: none declared in migrations. Inferred links: admin_role_id -> growlity_admin_role.

#### `verification`

Verification record with expiry.

- **Schema source**: `src/db/db-types.ts:2353`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/lib/auth.ts:225`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `createdAt` | datetime | no | DB default |  | src/db/db-types.ts:2354 |
| `expiresAt` | datetime | no |  |  | src/db/db-types.ts:2355 |
| `id` | string | no | DB default |  | src/db/db-types.ts:2356 |
| `identifier` | string | no |  |  | src/db/db-types.ts:2357 |
| `updatedAt` | datetime | no | DB default |  | src/db/db-types.ts:2358 |
| `value` | string | no |  |  | src/db/db-types.ts:2359 |

**Keys and constraints**: none declared in migrations.

### GHG assessment and emission factors

#### `emission_factor_values`

Emission factors keyed by question and context.

- **Schema source**: `src/db/db-types.ts:822` and DDL `migrations/2025_02_add_emission_factor_values.sql:4`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: hard DELETE in code: `src/app/api/admin/form-versions/route.ts:134`, `src/app/api/admin/form-versions/route.ts:140`, `scripts/cleanup/fix-q13-q18-db.ts:60`
- **Code access**: selectFrom `src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:34`, `src/app/api/admin/emission-factor-values/[id]/route.ts:82` (+28 more); insertInto `src/app/api/admin/emission-factor-values/[id]/route.ts:131`, `src/app/api/admin/emission-factors/bulk-clone/route.ts:182` (+10 more); updateTable `src/app/api/admin/emission-factor-values/[id]/route.ts:134`, `src/app/api/admin/emission-factor-values/[id]/route.ts:175` (+9 more); deleteFrom `src/app/api/admin/form-versions/route.ts:134`, `src/app/api/admin/form-versions/route.ts:140` (+3 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `context_key` | string | no |  | Dot-joined key derived from dependsOn (e.g., gaseous_fuels_butane) | src/db/db-types.ts:826 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP | SQL TIMESTAMP | src/db/db-types.ts:827 |
| `id` | number | no |  | SQL BIGINT UNSIGNED; auto-increment | src/db/db-types.ts:828 |
| `question_code` | string | yes |  |  | src/db/db-types.ts:829 |
| `units_json` | JSON | no |  | SQL JSON; JSON blob keyed by unit -> { label, source{code{name,factor}} } | src/db/db-types.ts:833 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP | SQL TIMESTAMP | src/db/db-types.ts:834 |
| `year` | number | no |  | SQL SMALLINT; Year for the factor set (e.g., 2025) | src/db/db-types.ts:838 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2025_02_add_emission_factor_values.sql:4`)

#### `entries`

Site and period GHG activity, calculated emissions and approval state.

- **Schema source**: `src/db/db-types.ts:841`; no `CREATE TABLE` in the migration folders
- **Later alterations**: `migrations/2026_10_09_add_ghg_approval_columns.sql:1`, `migrations/add_energy_fields_to_entries.sql:1`
- **Org scope**: direct column org_code, org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted
- **Code access**: selectFrom `src/app/(user)/ESG_Data_Management/actions/getpreviousunit.ts:474`, `src/app/(user)/ESG_Data_Management/actions/submit-validation-corporate.ts:189` (+62 more); insertInto `src/app/api/(user)/assessment/skip/route.tsx:87`, `src/app/api/assessment/v2/bulk-insert/route.ts:461` (+1 more); updateTable `src/app/api/(admin)/site/delete/route.tsx:145`, `src/app/api/(user)/assessment/delete/route.tsx:61` (+7 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `approval_comment` | string | yes |  |  | src/db/db-types.ts:842 |
| `approval_status` | "approved" \| "rejected" \| "review" | no | DB default |  | src/db/db-types.ts:843 |
| `approved_at` | datetime | yes |  |  | src/db/db-types.ts:844 |
| `approved_by` | number | yes |  |  | src/db/db-types.ts:845 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:846 |
| `created_by` | number | no |  |  | src/db/db-types.ts:847 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:848 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:849 |
| `emission` | string | yes |  |  | src/db/db-types.ts:850 |
| `entries_parent_id` | number | yes |  |  | src/db/db-types.ts:851 |
| `entry_month` | string | no |  |  | src/db/db-types.ts:852 |
| `entry_year` | string | no |  |  | src/db/db-types.ts:853 |
| `file_url` | string | yes |  |  | src/db/db-types.ts:854 |
| `id` | number | no | DB default |  | src/db/db-types.ts:855 |
| `info` | JSON | yes |  |  | src/db/db-types.ts:856 |
| `is_deleted` | number | no | DB default |  | src/db/db-types.ts:857 |
| `org_code` | string | no |  |  | src/db/db-types.ts:858 |
| `org_id` | number | no |  |  | src/db/db-types.ts:859 |
| `ques_code` | string | no |  |  | src/db/db-types.ts:860 |
| `ques_id` | number | no |  |  | src/db/db-types.ts:861 |
| `remark` | string | yes |  |  | src/db/db-types.ts:862 |
| `scope` | string | no |  |  | src/db/db-types.ts:863 |
| `site_code` | string | no |  |  | src/db/db-types.ts:864 |
| `site_id` | number | no |  |  | src/db/db-types.ts:865 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:866 |
| `updated_by` | number | no |  |  | src/db/db-types.ts:867 |

**Keys and constraints**: none declared in migrations. Inferred links: site_id -> sites.

**JSON columns**: `info` (shape not documented in schema)

#### `exceptional_emission_factors`

Special factor with an effective period.

- **Schema source**: `src/db/db-types.ts:1161` and DDL `migrations/2025_04_create_exceptional_emission_factors.sql:4`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: hard DELETE in code: `src/models/exceptional-emission-factors/delete.ts:55`
- **Code access**: selectFrom `src/models/decarbonisation-models/action-source-evidence.server.ts:159`, `src/models/exceptional-emission-factors/get.ts:27` (+3 more); insertInto `src/models/exceptional-emission-factors/create.ts:60`; updateTable `src/models/exceptional-emission-factors/delete.ts:17`, `src/models/exceptional-emission-factors/delete.ts:36` (+1 more); deleteFrom `src/models/exceptional-emission-factors/delete.ts:55`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `country_code` | string | no |  | Country code matching emission_factor_values (e.g., country_india) | src/db/db-types.ts:1165 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP | SQL TIMESTAMP | src/db/db-types.ts:1166 |
| `factor_type` | "cea_fy" \| "other" | no | DB default | Type of exceptional factor (cea_fy = CEA Financial Year based, other = future types) | src/db/db-types.ts:1170 |
| `factor_value` | decimal (string) | no |  | Emission factor value | src/db/db-types.ts:1174 |
| `id` | number | no |  | SQL BIGINT UNSIGNED; auto-increment | src/db/db-types.ts:1175 |
| `is_active` | number | no | TRUE | SQL BOOLEAN; Soft delete flag - inactive factors are not used in calculations | src/db/db-types.ts:1179 |
| `notes` | string | yes |  | SQL TEXT; Optional notes for admin reference | src/db/db-types.ts:1183 |
| `period_key` | string | no |  | Period identifier (e.g., FY2023-24 for CEA, could be quarters/months for others) | src/db/db-types.ts:1187 |
| `question_code` | string | no |  | Question code (e.g., Q4) | src/db/db-types.ts:1191 |
| `source_code` | string | no | DB default | Source code used in calculations and API responses | src/db/db-types.ts:1195 |
| `source_name` | string | no |  | Display name shown in UI (e.g., "CEA - Central Electricity Authority") | src/db/db-types.ts:1199 |
| `unit` | string | no | DB default | Unit of measurement (kwh, tonnes, etc.) | src/db/db-types.ts:1203 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP | SQL TIMESTAMP | src/db/db-types.ts:1204 |
| `valid_from_month` | number | no |  | SQL TINYINT; Starting month (1-12) | src/db/db-types.ts:1208 |
| `valid_from_year` | number | no |  | SQL SMALLINT; Starting year (e.g., 2023) | src/db/db-types.ts:1212 |
| `valid_to_month` | number | yes |  | SQL TINYINT; Ending month (1-12), NULL means ongoing/no end date | src/db/db-types.ts:1216 |
| `valid_to_year` | number | yes |  | SQL SMALLINT; Ending year, NULL means ongoing/no end date | src/db/db-types.ts:1220 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE INDEX uq_exceptional_factors_period (factor_type, country_code, question_code, period_key)` (`migrations/2025_04_create_exceptional_emission_factors.sql:4`)
- PK `primary key (id)` (`migrations/2025_04_create_exceptional_emission_factors.sql:4`)

#### `ghg_protocol_entries`

GHG protocol activity with its own emission and approval record.

- **Schema source**: `src/db/db-types.ts:1243`; no `CREATE TABLE` in the migration folders
- **Later alterations**: `migrations/2026_10_09_add_ghg_approval_columns.sql:8`
- **Org scope**: direct column org_code, org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted
- **Code access**: selectFrom `src/app/(user)/decarbonisation/targets/adapters/ghg-adapter.ts:215`, `src/app/(user)/decarbonisation/targets/adapters/ghg-adapter.ts:232` (+26 more); updateTable `src/app/api/(admin)/site/delete/route.tsx:153`, `scripts/migrate-c7-average-data.ts:171`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `approval_comment` | string | yes |  |  | src/db/db-types.ts:1244 |
| `approval_status` | "approved" \| "rejected" \| "review" | no | DB default |  | src/db/db-types.ts:1245 |
| `approved_at` | datetime | yes |  |  | src/db/db-types.ts:1246 |
| `approved_by` | number | yes |  |  | src/db/db-types.ts:1247 |
| `created_at` | datetime | yes | DB default |  | src/db/db-types.ts:1248 |
| `created_by` | number | yes |  |  | src/db/db-types.ts:1249 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:1250 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:1251 |
| `emission` | decimal (string) | yes |  |  | src/db/db-types.ts:1252 |
| `entry_month` | string | no |  |  | src/db/db-types.ts:1253 |
| `entry_year` | string | no |  |  | src/db/db-types.ts:1254 |
| `file_url` | string | yes |  |  | src/db/db-types.ts:1255 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1256 |
| `info` | JSON | yes |  |  | src/db/db-types.ts:1257 |
| `is_deleted` | number | yes | DB default |  | src/db/db-types.ts:1258 |
| `org_code` | string | no |  |  | src/db/db-types.ts:1259 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1260 |
| `ques_code` | string | no |  |  | src/db/db-types.ts:1261 |
| `ques_id` | number | yes |  |  | src/db/db-types.ts:1262 |
| `remark` | string | yes |  |  | src/db/db-types.ts:1263 |
| `scope` | string | yes | DB default |  | src/db/db-types.ts:1264 |
| `site_code` | string | no |  |  | src/db/db-types.ts:1265 |
| `site_id` | number | no |  |  | src/db/db-types.ts:1266 |
| `updated_at` | datetime | yes | DB default |  | src/db/db-types.ts:1267 |
| `updated_by` | number | yes |  |  | src/db/db-types.ts:1268 |

**Keys and constraints**: none declared in migrations. Inferred links: site_id -> sites.

**JSON columns**: `info` (shape not documented in schema)

#### `org_intensity_metrics`

Organization intensity metric.

- **Schema source**: `src/db/db-types.ts:1584` and DDL `migrations/2026_06_create_org_intensity_metrics.sql:1`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE CASCADE)
- **Deletion**: DB cascade from parent: org_id -> organizations(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/api/org-intensity-metrics/update/route.ts:26`, `src/models/ESG_Data_Management-models/GetESGReportData.ts:55` (+12 more); insertInto `src/models/org-intensity-metrics-models/create.ts:57`; updateTable `src/models/org-intensity-metrics-models/create.ts:44`, `src/models/org-intensity-metrics-models/update.ts:29`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1585 |
| `employee_count` | number | yes | NULL | SQL int(11) | src/db/db-types.ts:1586 |
| `facility_area_sqm` | decimal (string) | yes | NULL | SQL decimal(20,4) | src/db/db-types.ts:1587 |
| `id` | number | no | DB default | SQL int(11); auto-increment | src/db/db-types.ts:1588 |
| `org_id` | number | no |  | SQL int(11) | src/db/db-types.ts:1589 |
| `ppp_adjusted_revenue` | decimal (string) | yes | NULL | SQL decimal(20,4) | src/db/db-types.ts:1590 |
| `production_output` | decimal (string) | yes | NULL | SQL decimal(20,4) | src/db/db-types.ts:1591 |
| `production_unit` | string | yes | NULL | SQL varchar(50) | src/db/db-types.ts:1592 |
| `reporting_month` | number | no |  | SQL int(11) | src/db/db-types.ts:1593 |
| `reporting_year` | number | no |  | SQL int(11) | src/db/db-types.ts:1594 |
| `revenue` | decimal (string) | yes | NULL | SQL decimal(20,4) | src/db/db-types.ts:1595 |
| `revenue_currency` | string | yes | NULL | SQL varchar(10) | src/db/db-types.ts:1596 |
| `turnover` | decimal (string) | yes | NULL | SQL decimal(20,4) | src/db/db-types.ts:1597 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1598 |

**Keys and constraints** (from migrations):

- FK `org_id -> organizations(id) ON DELETE CASCADE` (`migrations/2026_06_create_org_intensity_metrics.sql:1`)
- PK `PRIMARY KEY (id)` (`migrations/2026_06_create_org_intensity_metrics.sql:1`)

#### `questions`

Localized GHG question and scope catalog.

- **Schema source**: `src/db/db-types.ts:1797`; no `CREATE TABLE` in the migration folders
- **Later alterations**: `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:24`, `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:48`, `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:55`, `scripts/migrations/001_migrate_ghg_questions_to_json.ts:10`, `scripts/migrations/001_migrate_ghg_questions_to_json.ts:38`, `scripts/migrations/001_migrate_ghg_questions_to_json.ts:47`, `scripts/migrations/apply-ghg-questions-i18n.ts:51`, `scripts/migrations/apply-ghg-questions-i18n.ts:79`, `scripts/migrations/apply-ghg-questions-i18n.ts:88`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/page.tsx:129`, `src/app/(user)/ghg-emission/[site_token]/scope-3/[category_slug]/[methodology_slug]/page.tsx:126` (+26 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1798 |
| `description` | JSON | yes |  | main-dev `src/db/db-types.ts:1799` still types it as string, and reads return a value that is not valid JSON unchanged (`src/lib/db/i18n-sql.ts:30-35`) | — |
| `faq_link` | string | no |  |  | src/db/db-types.ts:1800 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1801 |
| `label` | JSON | yes |  | main-dev `src/db/db-types.ts:1802` still types it as string, and reads return a value that is not valid JSON unchanged (`src/lib/db/i18n-sql.ts:30-35`) | — |
| `name` | JSON | no |  | main-dev `src/db/db-types.ts:1803` still types it as string, and reads return a value that is not valid JSON unchanged (`src/lib/db/i18n-sql.ts:30-35`) | — |
| `ques_code` | string | no |  |  | src/db/db-types.ts:1804 |
| `scope` | string | no |  |  | src/db/db-types.ts:1805 |
| `sort_order` | number | no |  |  | src/db/db-types.ts:1806 |
| `title` | JSON | no |  | main-dev `src/db/db-types.ts:1807` still types it as string, and reads return a value that is not valid JSON unchanged (`src/lib/db/i18n-sql.ts:30-35`) | — |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1808 |

**Keys and constraints**: none declared in migrations.

**JSON columns**: `description` (shape not documented in schema); `label` (shape not documented in schema); `name` (shape not documented in schema); `title` (shape not documented in schema)

### ESG data management and reporting

#### `brsr_generation_payloads`

Saved source payload for generating a BRSR output.

- **Schema source**: `src/db/db-types.ts:333` and DDL `src/scripts/migrations/createbrsrpayload.ts:9`
- **Later alterations**: `src/scripts/migrations/add-brsr-payload-columns.ts:15`, `src/scripts/migrations/add-brsr-payload-columns.ts:24`, `src/scripts/migrations/add-brsr-payload-columns.ts:33`, `src/scripts/migrations/add-brsr-payload-columns.ts:46`, `src/scripts/migrations/add-brsr-payload-columns.ts:55`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/models/brsr-models/GetBrsrXbrlInput.ts:30`, `src/services/brsr/brsr-payload-transformer.ts:854`; insertInto `src/services/brsr/brsr-payload-transformer.ts:1003`; updateTable `src/services/brsr/brsr-payload-transformer.ts:987`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:334 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:335 |
| `is_stale` | number | no | DB default |  | src/db/db-types.ts:336 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:337 |
| `payload_json` | JSON | no |  |  | src/db/db-types.ts:338 |
| `period_type` | string | no | DB default |  | src/db/db-types.ts:339 |
| `reporting_year` | number | no |  | SQL INT | src/db/db-types.ts:340 |
| `status` | string | no | DB default |  | src/db/db-types.ts:341 |
| `total_details_count` | number | yes | 0 | SQL INT | src/db/db-types.ts:342 |
| `total_fields_count` | number | yes | 0 | SQL INT | src/db/db-types.ts:343 |
| `total_sections_count` | number | yes | 0 | SQL INT | src/db/db-types.ts:344 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:345 |
| `version` | string | yes | '2.0' | SQL VARCHAR(20) | src/db/db-types.ts:346 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uq_brsr_payload_org_year (org_id, reporting_year)` (`src/scripts/migrations/createbrsrpayload.ts:9`)
- PK `primary key (id)` (`src/scripts/migrations/createbrsrpayload.ts:9`)

**JSON columns**: `payload_json` (shape not documented in schema)

#### `brsr_report_snapshots`

Parsed snapshot of an uploaded BRSR workbook per organization and reporting year.

- **Schema source**: `src/db/db-types.ts:363`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | DB default |  | src/db/db-types.ts:364 |
| `detail_disclosures` | JSON | yes |  | Parsed Section C detail tables | src/db/db-types.ts:368 |
| `final_review_data` | JSON | yes |  |  | src/db/db-types.ts:369 |
| `final_review_py_data` | JSON | yes |  | Previous Year comparison baseline payload | src/db/db-types.ts:373 |
| `general_disclosures` | JSON | yes |  | Parsed Section A disclosures | src/db/db-types.ts:377 |
| `id` | number | no | DB default |  | src/db/db-types.ts:378 |
| `org_id` | number | no |  |  | src/db/db-types.ts:379 |
| `principle_disclosures` | JSON | yes |  | Parsed Section C P1-P9 disclosures | src/db/db-types.ts:383 |
| `process_disclosures` | JSON | yes |  | Parsed Section B disclosures | src/db/db-types.ts:387 |
| `raw_json` | string | yes |  | Zero-loss uncompressed raw cell matrix of all sheets, formulas, and unparsed cells | src/db/db-types.ts:391 |
| `reporting_year` | number | no |  |  | src/db/db-types.ts:392 |
| `schema_version` | string | no | DB default | Template & parser schema versioning | src/db/db-types.ts:396 |
| `status` | string | yes | DB default |  | src/db/db-types.ts:397 |
| `updated_at` | datetime | yes | DB default |  | src/db/db-types.ts:398 |
| `version` | number | no | DB default | Optimistic concurrency version lock | src/db/db-types.ts:402 |

**Keys and constraints**: none declared in migrations.

**JSON columns**: `detail_disclosures`, `final_review_data`, `final_review_py_data`, `general_disclosures`, `principle_disclosures`, `process_disclosures` (shape not documented in schema)

#### `brsr_reports`

Organization BRSR disclosures and review data.

- **Schema source**: `src/db/db-types.ts:349` and DDL `migrations/2026_06_create_brsr_reports.sql:1`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: hard DELETE in code: `src/app/api/brsr/empty/route.ts:21`, `scripts/empty_brsr_reports.ts:6`
- **Code access**: selectFrom `src/models/brsr-models/BrsrReport.ts:13`, `src/models/brsr-models/BrsrReport.ts:57` (+4 more); insertInto `src/models/brsr-models/BrsrReport.ts:40`; updateTable `src/models/brsr-models/BrsrReport.ts:33`; deleteFrom `src/app/api/brsr/empty/route.ts:21`, `scripts/empty_brsr_reports.ts:6`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:350 |
| `detail_disclosures` | JSON | yes |  |  | src/db/db-types.ts:351 |
| `final_review_py_data` | JSON | yes |  |  | src/db/db-types.ts:352 |
| `general_disclosures` | JSON | yes |  |  | src/db/db-types.ts:353 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:354 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:355 |
| `principle_disclosures` | JSON | yes |  |  | src/db/db-types.ts:356 |
| `process_disclosures` | JSON | yes |  |  | src/db/db-types.ts:357 |
| `reporting_year` | number | no |  | SQL INT | src/db/db-types.ts:358 |
| `status` | string | yes | 'draft' | SQL VARCHAR(50) | src/db/db-types.ts:359 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:360 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_06_create_brsr_reports.sql:1`)

**JSON columns**: `detail_disclosures` (shape not documented in schema); `final_review_py_data` (shape not documented in schema); `general_disclosures` (shape not documented in schema); `principle_disclosures` (shape not documented in schema); `process_disclosures` (shape not documented in schema)

#### `brsr_xbrl_jobs`

XBRL generation request, output references and execution state.

- **Schema source**: `src/db/db-types.ts:405` and DDL `migrations/2026_08_create_brsr_xbrl_jobs.sql:1`
- **Later alterations**: `migrations/2026_08_create_notifications.sql:17`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: named at `src/lib/brsr-xbrl/jobRepository.ts:145`, `src/services/assistant/securityScoping.ts:164`, `scripts/delete_org_241_data.ts:172`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no |  |  | src/db/db-types.ts:406 |
| `id` | string | no |  | SQL CHAR(36) | src/db/db-types.ts:407 |
| `input_json` | JSON | no |  |  | src/db/db-types.ts:408 |
| `last_error` | string | yes |  | SQL TEXT | src/db/db-types.ts:409 |
| `locked_at` | datetime | yes |  |  | src/db/db-types.ts:410 |
| `max_retries` | number | no | 2 | SQL INT | src/db/db-types.ts:411 |
| `org_id` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:412 |
| `output_keys` | JSON | yes |  |  | src/db/db-types.ts:413 |
| `report_id` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:414 |
| `requested_by_user_id` | number | yes |  |  | src/db/db-types.ts:415 |
| `retry_count` | number | no | 0 | SQL INT | src/db/db-types.ts:416 |
| `status` | string | no |  | SQL VARCHAR(40) | src/db/db-types.ts:417 |
| `summary` | JSON | yes |  |  | src/db/db-types.ts:418 |
| `template_version` | string | no | 'v1' | SQL VARCHAR(100) | src/db/db-types.ts:419 |
| `updated_at` | datetime | no |  |  | src/db/db-types.ts:420 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_08_create_brsr_xbrl_jobs.sql:1`)

Inferred links without a declared FK: report_id -> brsr_reports.

**JSON columns**: `input_json` (shape not documented in schema); `output_keys` (shape not documented in schema); `summary` (shape not documented in schema)

#### `corporate_disclosures_question_values`

Corporate disclosure values grouped into a question packet.

- **Schema source**: `src/db/db-types.ts:433` and DDL `src/scripts/migrations/apply-question-packet-schema.ts:137`, `src/scripts/migrations/create-question-packet-tables.sql:31`
- **Org scope**: no org column; reaches an organization through submission_id -> corporate_disclosures_submissions (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted; hard DELETE in code: `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:200`, `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:430`, `src/services/question-packet/workforce-reset.ts:72`; DB cascade from parent: submission_id -> corporate_disclosures_submissions(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/models/ESG_Data_Management-models/getLinkedColumnOptions.ts:11`, `src/models/decarbonisation-models/action-supplemental-evidence.server.ts:169` (+3 more); updateTable `scripts/cleanup-corrupted-org241.ts:64`; deleteFrom `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:200`, `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:430` (+1 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:434 |
| `created_by` | number | yes | NULL | SQL INT | src/db/db-types.ts:435 |
| `deleted_at` | datetime | yes | NULL |  | src/db/db-types.ts:436 |
| `deleted_by` | number | yes | NULL | SQL INT | src/db/db-types.ts:437 |
| `id` | number | no | DB default | SQL BIGINT UNSIGNED; auto-increment | src/db/db-types.ts:438 |
| `is_deleted` | number | no | 0 | SQL TINYINT(1) | src/db/db-types.ts:439 |
| `question_code` | string | no |  | SQL VARCHAR(100) | src/db/db-types.ts:440 |
| `submission_id` | number | no |  | SQL INT | src/db/db-types.ts:441 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:442 |
| `updated_by` | number | yes | NULL | SQL INT | src/db/db-types.ts:443 |
| `values_json` | JSON | no |  |  | src/db/db-types.ts:444 |

**Keys and constraints** (from migrations):

- FK `submission_id -> corporate_disclosures_submissions(id) ON DELETE CASCADE` (`src/scripts/migrations/apply-question-packet-schema.ts:137`, `src/scripts/migrations/create-question-packet-tables.sql:31`)
- PK `PRIMARY KEY (id)` (`src/scripts/migrations/apply-question-packet-schema.ts:137`, `src/scripts/migrations/create-question-packet-tables.sql:31`)
- UQ `UNIQUE KEY uniq_corp_sub_question (submission_id, question_code)` (`src/scripts/migrations/apply-question-packet-schema.ts:137`, `src/scripts/migrations/create-question-packet-tables.sql:31`)

**JSON columns**: `values_json` (shape not documented in schema)

#### `corporate_disclosures_submission_values`

Individual corporate disclosure field values.

- **Schema source**: `src/db/db-types.ts:465` and DDL `migrations/2026_06_create_corporate_disclosures_submissions.sql:23`
- **Later alterations**: `migrations/2026_09_add_soft_delete_to_corporate_submission_values.sql:3`, `migrations/2026_09_expand_value_numeric_precision.sql:5`
- **Org scope**: no org column; reaches an organization through submission_id -> corporate_disclosures_submissions (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted; hard DELETE in code: `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:205`, `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:435`; DB cascade from parent: submission_id -> corporate_disclosures_submissions(id) ON DELETE CASCADE
- **Code access**: deleteFrom `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:205`, `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:435`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:466 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:467 |
| `deleted_by` | number | yes |  | SQL INT | src/db/db-types.ts:468 |
| `field_key` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:469 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:470 |
| `is_deleted` | number | yes | 0 | SQL TINYINT(1) | src/db/db-types.ts:471 |
| `submission_id` | number | no |  | SQL INT | src/db/db-types.ts:472 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:473 |
| `value_numeric` | decimal (string) | yes |  | SQL DECIMAL(20,4) | src/db/db-types.ts:474 |
| `value_text` | string | yes |  | SQL TEXT | src/db/db-types.ts:475 |

**Keys and constraints** (from migrations):

- FK `submission_id -> corporate_disclosures_submissions(id) ON DELETE CASCADE` (`migrations/2026_06_create_corporate_disclosures_submissions.sql:23`)
- PK `primary key (id)` (`migrations/2026_06_create_corporate_disclosures_submissions.sql:23`)

#### `corporate_disclosures_submissions`

Corporate disclosure submission header for a pillar.

- **Schema source**: `src/db/db-types.ts:447` and DDL `migrations/2026_06_create_corporate_disclosures_submissions.sql:5`
- **Later alterations**: `migrations/2026_09_add_soft_delete_to_corporate_submissions.sql:3`, `src/scripts/migrations/apply-corporate-submissions-soft-delete.ts:13`, `src/scripts/migrations/apply-corporate-submissions-soft-delete.ts:21`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted; DB cascade from parent: pillar_id -> esg_data_management_pillars(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:286`, `src/app/(user)/ESG_Data_Management/actions/getActiveSubmissionKeys.ts:36` (+36 more); insertInto `src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:161`; updateTable `src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:177`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:448 |
| `created_by` | number | yes |  | SQL INT | src/db/db-types.ts:449 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:450 |
| `deleted_by` | number | yes |  | SQL INT | src/db/db-types.ts:451 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:452 |
| `is_deleted` | number | yes | 0 | SQL TINYINT(1) | src/db/db-types.ts:453 |
| `month` | number | yes |  | SQL INT | src/db/db-types.ts:454 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:455 |
| `pillar_id` | number | no |  | SQL INT | src/db/db-types.ts:456 |
| `quarter` | string | yes |  | SQL VARCHAR(255) | src/db/db-types.ts:457 |
| `reporting_year_type` | string | yes |  |  | src/db/db-types.ts:458 |
| `status` | string | yes | 'in_progress' | SQL VARCHAR(50) | src/db/db-types.ts:459 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:460 |
| `updated_by` | number | yes |  | SQL INT | src/db/db-types.ts:461 |
| `year` | number | no |  | SQL INT | src/db/db-types.ts:462 |

**Keys and constraints** (from migrations):

- FK `pillar_id -> esg_data_management_pillars(id) ON DELETE CASCADE` (`migrations/2026_06_create_corporate_disclosures_submissions.sql:5`)
- PK `primary key (id)` (`migrations/2026_06_create_corporate_disclosures_submissions.sql:5`)

#### `esg_aggregation_jobs`

ESG aggregation job and processing status.

- **Schema source**: `src/db/db-types.ts:870` and DDL `src/scripts/migrations/apply-phase8-schema-updates.ts:37`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `attempt_count` | number | no | 0 | SQL INT | src/db/db-types.ts:871 |
| `changed_fields` | string | yes |  | SQL TEXT | src/db/db-types.ts:872 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:873 |
| `error_message` | string | yes |  | SQL TEXT | src/db/db-types.ts:874 |
| `error_stack` | string | yes |  | SQL TEXT | src/db/db-types.ts:875 |
| `framework` | string | no |  | SQL VARCHAR(50) | src/db/db-types.ts:876 |
| `id` | number | no | DB default | SQL BIGINT; auto-increment | src/db/db-types.ts:877 |
| `idempotency_token` | string | no |  | SQL VARCHAR(64) | src/db/db-types.ts:878 |
| `job_key` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:879 |
| `locked_at` | datetime | yes |  |  | src/db/db-types.ts:880 |
| `locked_by` | string | yes |  | SQL VARCHAR(100) | src/db/db-types.ts:881 |
| `max_attempts` | number | no | 3 | SQL INT | src/db/db-types.ts:882 |
| `next_run_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:883 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:884 |
| `reporting_year_type` | string | no | DB default | SQL VARCHAR(10) | src/db/db-types.ts:885 |
| `site_id` | number | yes |  | SQL INT | src/db/db-types.ts:886 |
| `status` | string | no | 'pending' | SQL VARCHAR(20) | src/db/db-types.ts:887 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:888 |
| `year` | number | no |  | SQL INT | src/db/db-types.ts:889 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY idx_idempotency (idempotency_token)` (`src/scripts/migrations/apply-phase8-schema-updates.ts:37`)
- PK `primary key (id)` (`src/scripts/migrations/apply-phase8-schema-updates.ts:37`)

Inferred links without a declared FK: site_id -> sites.

#### `esg_assessment`

Legacy ESG assessment record for a site.

- **Schema source**: `src/db/db-types.ts:892`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_code, org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted
- **Code access**: selectFrom `src/app/api/(user)/esg/assessment/insert/route.tsx:54`, `src/app/api/(user)/esg/assessment/update_status/route.tsx:21` (+15 more); insertInto `src/app/api/(user)/esg/assessment/insert/route.tsx:46`; updateTable `src/app/api/(user)/esg/assessment/delete/route.tsx:28`, `src/app/api/(user)/esg/assessment/edit/route.tsx:26` (+6 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `client_started_by` | number | no |  |  | src/db/db-types.ts:893 |
| `client_submission_by` | number | yes |  |  | src/db/db-types.ts:894 |
| `client_submission_date` | datetime | yes |  |  | src/db/db-types.ts:895 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:896 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:897 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:898 |
| `due_date` | datetime | yes |  |  | src/db/db-types.ts:899 |
| `esg_type` | string | no |  |  | src/db/db-types.ts:900 |
| `id` | number | no | DB default |  | src/db/db-types.ts:901 |
| `is_deleted` | number | no | DB default |  | src/db/db-types.ts:902 |
| `org_code` | string | no |  |  | src/db/db-types.ts:903 |
| `org_id` | number | no |  |  | src/db/db-types.ts:904 |
| `quarter` | string | yes |  |  | src/db/db-types.ts:905 |
| `report_published_by` | number | yes |  |  | src/db/db-types.ts:906 |
| `report_published_date` | datetime | yes |  |  | src/db/db-types.ts:907 |
| `report_url` | string | yes |  |  | src/db/db-types.ts:908 |
| `site_code` | string | no |  |  | src/db/db-types.ts:909 |
| `site_id` | number | no |  |  | src/db/db-types.ts:910 |
| `start_date` | datetime | no | DB default |  | src/db/db-types.ts:911 |
| `status` | "in_progress" \| "in_review" \| "published" \| "ready_for_publish" | no |  |  | src/db/db-types.ts:912 |
| `system_progress` | string | yes |  |  | src/db/db-types.ts:913 |
| `system_score` | string | yes |  |  | src/db/db-types.ts:914 |
| `system_start_date` | datetime | yes |  |  | src/db/db-types.ts:915 |
| `system_submission_by` | number | yes |  |  | src/db/db-types.ts:916 |
| `system_submission_date` | datetime | yes |  |  | src/db/db-types.ts:917 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:918 |
| `user_progress` | string | yes |  |  | src/db/db-types.ts:919 |
| `user_score` | string | yes |  |  | src/db/db-types.ts:920 |

**Keys and constraints**: none declared in migrations. Inferred links: site_id -> sites.

#### `esg_data_management_categories`

ESG category belonging to a pillar.

- **Schema source**: `src/db/db-types.ts:923` and DDL `migrations/migration_esg_data_management.sql:13`
- **Org scope**: no org column; reaches an organization through pillar_id -> esg_data_management_pillars (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted; DB cascade from parent: pillar_id -> esg_data_management_pillars(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:267`, `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:294` (+3 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `category_code` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:924 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:925 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:926 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:927 |
| `icon` | string | yes |  | SQL VARCHAR(255) | src/db/db-types.ts:928 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:929 |
| `is_deleted` | number | yes | DB default |  | src/db/db-types.ts:930 |
| `name` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:931 |
| `pillar_id` | number | no |  | SQL INT | src/db/db-types.ts:932 |
| `reference_standard` | string | yes |  | SQL VARCHAR(255) | src/db/db-types.ts:933 |
| `sort_order` | number | yes | 0 | SQL INT | src/db/db-types.ts:934 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:935 |

**Keys and constraints** (from migrations):

- FK `pillar_id -> esg_data_management_pillars(id) ON DELETE CASCADE` (`migrations/migration_esg_data_management.sql:13`)
- PK `primary key (id)` (`migrations/migration_esg_data_management.sql:13`)

#### `esg_data_management_pillars`

Top-level ESG data management pillar.

- **Schema source**: `src/db/db-types.ts:938` and DDL `migrations/migration_esg_data_management.sql:3`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted
- **Code access**: selectFrom `src/app/api/esg-dashboard/environmental/decarbonization/route.ts:60`, `src/app/api/esg-dashboard/environmental/energy/route.ts:54` (+22 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `color_code` | string | yes |  | SQL VARCHAR(50) | src/db/db-types.ts:939 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:940 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:941 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:942 |
| `description` | string | yes |  | SQL TEXT | src/db/db-types.ts:943 |
| `icon` | string | yes |  | SQL VARCHAR(255) | src/db/db-types.ts:944 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:945 |
| `is_deleted` | number | yes | DB default |  | src/db/db-types.ts:946 |
| `name` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:947 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:948 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/migration_esg_data_management.sql:3`)

#### `esg_data_management_question_values`

Site ESG values grouped into a question packet.

- **Schema source**: `src/db/db-types.ts:951` and DDL `src/scripts/migrations/apply-question-packet-schema.ts:102`, `src/scripts/migrations/create-question-packet-tables.sql:8`
- **Later alterations**: `migrations/2026_10_10_add_esg_data_management_maker_checker_columns.sql:1`
- **Org scope**: no org column; reaches an organization through submission_id -> esg_data_management_submissions (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted; hard DELETE in code: `src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:442`, `src/services/question-packet/applicability-cascade.ts:82`, `src/services/question-packet/applicability-cascade.ts:109`; DB cascade from parent: submission_id -> esg_data_management_submissions(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:335`, `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:509` (+20 more); updateTable `src/app/api/(admin)/site/delete/route.tsx:131`, `src/app/api/approvals/esg-data-management/decision/route.ts:189` (+3 more); deleteFrom `src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:442`, `src/services/question-packet/applicability-cascade.ts:82` (+3 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `approval_comment` | string | yes |  |  | src/db/db-types.ts:952 |
| `approval_status` | "approved" \| "rejected" \| "review" | no | DB default |  | src/db/db-types.ts:953 |
| `approved_at` | datetime | yes |  |  | src/db/db-types.ts:954 |
| `approved_by` | number | yes |  |  | src/db/db-types.ts:955 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:956 |
| `created_by` | number | yes | NULL | SQL INT | src/db/db-types.ts:957 |
| `deleted_at` | datetime | yes | NULL |  | src/db/db-types.ts:958 |
| `deleted_by` | number | yes | NULL | SQL INT | src/db/db-types.ts:959 |
| `id` | number | no | DB default | SQL BIGINT UNSIGNED; auto-increment | src/db/db-types.ts:960 |
| `is_deleted` | number | no | 0 | SQL TINYINT(1) | src/db/db-types.ts:961 |
| `question_code` | string | no |  | SQL VARCHAR(100) | src/db/db-types.ts:962 |
| `submission_id` | number | no |  | SQL INT | src/db/db-types.ts:963 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:964 |
| `updated_by` | number | yes | NULL | SQL INT | src/db/db-types.ts:965 |
| `values_json` | JSON | no |  |  | src/db/db-types.ts:966 |

**Keys and constraints** (from migrations):

- FK `submission_id -> esg_data_management_submissions(id) ON DELETE CASCADE` (`src/scripts/migrations/apply-question-packet-schema.ts:102`, `src/scripts/migrations/create-question-packet-tables.sql:8`)
- PK `PRIMARY KEY (id)` (`src/scripts/migrations/apply-question-packet-schema.ts:102`, `src/scripts/migrations/create-question-packet-tables.sql:8`)
- UQ `UNIQUE KEY uniq_sub_question (submission_id, question_code)` (`src/scripts/migrations/apply-question-packet-schema.ts:102`, `src/scripts/migrations/create-question-packet-tables.sql:8`)

**JSON columns**: `values_json` (shape not documented in schema)

#### `esg_data_management_sections`

Section belonging to an ESG category.

- **Schema source**: `src/db/db-types.ts:969` and DDL `migrations/migration_esg_data_management.sql:26`
- **Org scope**: no org column; reaches an organization through category_id -> esg_data_management_categories (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted; DB cascade from parent: category_id -> esg_data_management_categories(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/(user)/ESG_Data_Management/actions/previewWorkforceImpact.ts:87`, `src/app/(user)/ESG_Data_Management/actions/submit-validation-autofetch.ts:48` (+12 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `category_id` | number | no |  | SQL INT | src/db/db-types.ts:970 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:971 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:972 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:973 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:974 |
| `is_deleted` | number | yes | DB default |  | src/db/db-types.ts:975 |
| `section_code` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:976 |
| `sort_order` | number | yes | 0 | SQL INT | src/db/db-types.ts:977 |
| `sub_reference` | string | yes |  | SQL VARCHAR(255) | src/db/db-types.ts:978 |
| `title` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:979 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:980 |

**Keys and constraints** (from migrations):

- FK `category_id -> esg_data_management_categories(id) ON DELETE CASCADE` (`migrations/migration_esg_data_management.sql:26`)
- PK `primary key (id)` (`migrations/migration_esg_data_management.sql:26`)

#### `esg_data_management_submission_values`

Individual site ESG field values.

- **Schema source**: `src/db/db-types.ts:1003` and DDL `migrations/migration_esg_data_management.sql:75`
- **Later alterations**: `migrations/2026_09_expand_value_numeric_precision.sql:2`, `migrations/remove_field_key_constraint.sql:9`, `migrations/remove_field_key_constraint.sql:12`
- **Org scope**: no org column; reaches an organization through submission_id -> esg_data_management_submissions (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted; DB cascade from parent: submission_id -> esg_data_management_submissions(id) ON DELETE CASCADE
- **Code access**: updateTable `src/app/api/(admin)/site/delete/route.tsx:119`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1004 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:1005 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:1006 |
| `field_key` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1007 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1008 |
| `is_deleted` | number | yes | DB default |  | src/db/db-types.ts:1009 |
| `submission_id` | number | no |  | SQL INT | src/db/db-types.ts:1010 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1011 |
| `value_numeric` | decimal (string) | yes |  | SQL DECIMAL(18,4) | src/db/db-types.ts:1012 |
| `value_text` | string | yes |  | SQL TEXT | src/db/db-types.ts:1013 |

**Keys and constraints** (from migrations):

- FK `submission_id -> esg_data_management_submissions(id) ON DELETE CASCADE` (`migrations/migration_esg_data_management.sql:75`)
- PK `primary key (id)` (`migrations/migration_esg_data_management.sql:75`)

#### `esg_data_management_submissions`

Site ESG submission header for a pillar.

- **Schema source**: `src/db/db-types.ts:983` and DDL `migrations/migration_esg_data_management.sql:55`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted; hard DELETE in code: `src/services/question-packet/applicability-cascade.ts:121`; DB cascade from parent: pillar_id -> esg_data_management_pillars(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:297`, `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:482` (+58 more); insertInto `src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:227`; updateTable `src/app/api/(admin)/site/delete/route.tsx:108`, `src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:325` (+2 more); deleteFrom `src/services/question-packet/applicability-cascade.ts:121`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `completion_percentage` | decimal (string) | yes | 0 | SQL DECIMAL(5,2) | src/db/db-types.ts:984 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:985 |
| `created_by` | number | yes |  | SQL INT | src/db/db-types.ts:986 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:987 |
| `deleted_by` | number | yes |  | SQL INT | src/db/db-types.ts:988 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:989 |
| `is_deleted` | number | no | FALSE |  | src/db/db-types.ts:990 |
| `month` | number | yes |  | SQL INT | src/db/db-types.ts:991 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:992 |
| `pillar_id` | number | no |  | SQL INT | src/db/db-types.ts:993 |
| `quarter` | string | yes |  | SQL VARCHAR(50) | src/db/db-types.ts:994 |
| `reporting_year_type` | string | yes |  |  | src/db/db-types.ts:995 |
| `site_id` | number | no |  | SQL INT | src/db/db-types.ts:996 |
| `status` | string | yes | 'in_progress' | SQL VARCHAR(50) | src/db/db-types.ts:997 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:998 |
| `updated_by` | number | yes |  | SQL INT | src/db/db-types.ts:999 |
| `year` | number | no |  | SQL INT | src/db/db-types.ts:1000 |

**Keys and constraints** (from migrations):

- FK `pillar_id -> esg_data_management_pillars(id) ON DELETE CASCADE` (`migrations/migration_esg_data_management.sql:55`)
- PK `primary key (id)` (`migrations/migration_esg_data_management.sql:55`)

Inferred links without a declared FK: site_id -> sites.

#### `esg_entries`

ESG assessment answer and organization observations.

- **Schema source**: `src/db/db-types.ts:1016`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_code, org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, deleted_by, is_deleted
- **Code access**: selectFrom `src/app/api/(user)/esg/entries/insert/route.tsx:16`, `src/app/api/(user)/esg/entries/insert/route.tsx:126` (+18 more); insertInto `src/app/api/(user)/esg/entries/insert/route.tsx:228`; updateTable `src/app/api/(user)/esg/assessment/delete/route.tsx:36`, `src/app/api/(user)/esg/assessment/update/route.tsx:35` (+2 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `annexure` | string | yes |  |  | src/db/db-types.ts:1017 |
| `assessment_id` | number | no |  |  | src/db/db-types.ts:1018 |
| `comment` | string | no |  |  | src/db/db-types.ts:1019 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1020 |
| `created_by` | number | yes |  |  | src/db/db-types.ts:1021 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:1022 |
| `deleted_by` | number | yes |  |  | src/db/db-types.ts:1023 |
| `esg_type` | string | no |  |  | src/db/db-types.ts:1024 |
| `file_url` | string | yes |  |  | src/db/db-types.ts:1025 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1026 |
| `is_deleted` | number | no | DB default |  | src/db/db-types.ts:1027 |
| `observation` | string | yes |  |  | src/db/db-types.ts:1028 |
| `org_code` | string | no |  |  | src/db/db-types.ts:1029 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1030 |
| `organization_observation` | string | yes |  |  | src/db/db-types.ts:1031 |
| `organization_recommendation` | string | yes |  |  | src/db/db-types.ts:1032 |
| `quarter` | string | yes |  |  | src/db/db-types.ts:1033 |
| `ques_code` | string | no |  |  | src/db/db-types.ts:1034 |
| `ques_id` | number | no |  |  | src/db/db-types.ts:1035 |
| `recommendation` | string | yes |  |  | src/db/db-types.ts:1036 |
| `self_assessment_id` | number | no |  |  | src/db/db-types.ts:1037 |
| `site_code` | string | no |  |  | src/db/db-types.ts:1038 |
| `site_id` | number | no |  |  | src/db/db-types.ts:1039 |
| `start_date` | datetime | no | DB default |  | src/db/db-types.ts:1040 |
| `sub_type` | string | no |  |  | src/db/db-types.ts:1041 |
| `system_assessment_id` | number | yes |  |  | src/db/db-types.ts:1042 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1043 |
| `updated_by` | number | yes |  |  | src/db/db-types.ts:1044 |

**Keys and constraints**: none declared in migrations. Inferred links: assessment_id -> esg_assessment, site_id -> sites.

#### `esg_options`

ESG choice with translated recommendation and observation text.

- **Schema source**: `src/db/db-types.ts:1047`; no `CREATE TABLE` in the migration folders
- **Later alterations**: `migrations/2026_10_29_catalog_localization.sql:51`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/(user)/esg/assessment/fetch/route.tsx:34`, `src/models/esg-question-model/GetESGQuestion.tsx:28` (+4 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `annexure` | string | yes |  |  | src/db/db-types.ts:1048 |
| `annexure_i18n` | JSON | yes |  |  | — |
| `annexure_type` | string | yes |  |  | src/db/db-types.ts:1049 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1050 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1051 |
| `iso` | string | yes |  |  | src/db/db-types.ts:1052 |
| `iso_standards` | string | yes |  |  | src/db/db-types.ts:1053 |
| `observations` | string | yes |  |  | src/db/db-types.ts:1054 |
| `observations_i18n` | JSON | yes |  |  | — |
| `option_label` | string | no |  |  | src/db/db-types.ts:1055 |
| `option_label_i18n` | JSON | yes |  |  | — |
| `option_score` | number | no |  |  | src/db/db-types.ts:1056 |
| `option_type` | string | no |  |  | src/db/db-types.ts:1057 |
| `ques_code` | string | no |  |  | src/db/db-types.ts:1058 |
| `ques_id` | number | no |  |  | src/db/db-types.ts:1059 |
| `recommendations` | string | yes |  |  | src/db/db-types.ts:1060 |
| `recommendations_i18n` | JSON | yes |  |  | — |
| `sort_order` | number | no |  |  | src/db/db-types.ts:1061 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1062 |

**Keys and constraints**: none declared in migrations.

**JSON columns**: `annexure_i18n` (shape not documented in schema); `observations_i18n` (shape not documented in schema); `option_label_i18n` (shape not documented in schema); `recommendations_i18n` (shape not documented in schema)

#### `esg_questions`

ESG assessment question catalog.

- **Schema source**: `src/db/db-types.ts:1065`; no `CREATE TABLE` in the migration folders
- **Later alterations**: `migrations/2026_10_29_catalog_localization.sql:48`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/(user)/esg/assessment/insert/route.tsx:64`, `src/app/api/(user)/esg/entries/insert/route.tsx:56` (+11 more); insertInto `src/data/esg_question/db/insertQuestion.ts:16`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1066 |
| `description` | string | yes |  |  | src/db/db-types.ts:1067 |
| `description_i18n` | JSON | yes |  |  | — |
| `esg_type` | string | no |  |  | src/db/db-types.ts:1068 |
| `faq_link` | string | yes |  |  | src/db/db-types.ts:1069 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1070 |
| `name` | string | no |  |  | src/db/db-types.ts:1071 |
| `name_i18n` | JSON | yes |  |  | — |
| `ques_code` | string | no |  |  | src/db/db-types.ts:1072 |
| `sort_order` | number | no |  |  | src/db/db-types.ts:1073 |
| `sub_type` | string | no |  |  | src/db/db-types.ts:1074 |
| `title` | string | no |  |  | src/db/db-types.ts:1075 |
| `title_i18n` | JSON | yes |  |  | — |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1076 |

**Keys and constraints**: none declared in migrations.

**JSON columns**: `description_i18n` (shape not documented in schema); `name_i18n` (shape not documented in schema); `title_i18n` (shape not documented in schema)

#### `esg_report`

ESG assessment report record.

- **Schema source**: `src/db/db-types.ts:1079`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_code, org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/(user)/esg/report/generate/route.ts:52`, `src/app/api/(user)/esg/report/organization/insert/route.tsx:22` (+12 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `company_name` | string | no |  |  | src/db/db-types.ts:1080 |
| `conclusion` | string | yes |  |  | src/db/db-types.ts:1081 |
| `cover_image` | string | yes |  |  | src/db/db-types.ts:1082 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1083 |
| `created_by` | number | no |  |  | src/db/db-types.ts:1084 |
| `date` | datetime | yes |  |  | src/db/db-types.ts:1085 |
| `environmental_description` | string | yes |  |  | src/db/db-types.ts:1086 |
| `executive_conclusion` | string | yes |  |  | src/db/db-types.ts:1087 |
| `executive_summary` | string | yes |  |  | src/db/db-types.ts:1088 |
| `governance_description` | string | yes |  |  | src/db/db-types.ts:1089 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1090 |
| `org_code` | string | no |  |  | src/db/db-types.ts:1091 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1092 |
| `published_at` | datetime | yes |  |  | src/db/db-types.ts:1093 |
| `purpose_conclusion` | string | yes |  |  | src/db/db-types.ts:1094 |
| `quarter` | string | no |  |  | src/db/db-types.ts:1095 |
| `report_url` | string | no |  |  | src/db/db-types.ts:1096 |
| `scope_assessment` | string | yes |  |  | src/db/db-types.ts:1097 |
| `site_code` | string | yes |  |  | src/db/db-types.ts:1098 |
| `site_id` | string | yes |  |  | src/db/db-types.ts:1099 |
| `social_description` | string | yes |  |  | src/db/db-types.ts:1100 |
| `status` | "preview" \| "published" | no |  |  | src/db/db-types.ts:1101 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1102 |
| `updated_by` | number | no |  |  | src/db/db-types.ts:1103 |

**Keys and constraints**: none declared in migrations. Inferred links: site_id -> sites.

#### `esg_reporting_aggregation_values`

One reported value belonging to an ESG aggregation.

- **Schema source**: `src/db/db-types.ts:1124`; no `CREATE TABLE` in the migration folders
- **Later alterations**: `migrations/2026_09_expand_value_numeric_precision.sql:8`
- **Org scope**: no org column; reaches an organization through aggregation_id -> esg_reporting_aggregations (inferred from column names)
- **Deletion**: hard DELETE in code: `src/services/ESG_Data_aggregation/aggregation.service.ts:212`, `src/services/ESG_Data_aggregation/aggregation.service.ts:378`
- **Code access**: selectFrom `src/services/ESG_Data_aggregation/aggregation.service.ts:392`; insertInto `src/services/ESG_Data_aggregation/aggregation.service.ts:319`, `src/services/ESG_Data_aggregation/aggregation.service.ts:475`; deleteFrom `src/services/ESG_Data_aggregation/aggregation.service.ts:212`, `src/services/ESG_Data_aggregation/aggregation.service.ts:378`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `aggregation_id` | number | no |  |  | src/db/db-types.ts:1125 |
| `aggregation_method` | string | yes |  | e.g., sum, avg, boolean_or | src/db/db-types.ts:1129 |
| `created_at` | datetime | yes | DB default |  | src/db/db-types.ts:1130 |
| `field_key` | string | no |  |  | src/db/db-types.ts:1131 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1132 |
| `updated_at` | datetime | yes | DB default |  | src/db/db-types.ts:1133 |
| `value_numeric` | decimal (string) | yes |  |  | src/db/db-types.ts:1134 |
| `value_text` | string | yes |  |  | src/db/db-types.ts:1135 |

**Keys and constraints**: none declared in migrations. Inferred links: aggregation_id -> esg_reporting_aggregations.

#### `esg_reporting_aggregations`

ESG reporting aggregation header.

- **Schema source**: `src/db/db-types.ts:1106` and DDL `migrations/2026_06_create_esg_reporting_aggregations.sql:1`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/lib/site-lock/refreshOrgRollups.ts:22`, `src/services/ESG_Data_aggregation/aggregation.service.ts:182` (+2 more); insertInto `src/services/ESG_Data_aggregation/aggregation.service.ts:191`, `src/services/ESG_Data_aggregation/aggregation.service.ts:357`; updateTable `src/services/ESG_Data_aggregation/aggregation.service.ts:203`, `src/services/ESG_Data_aggregation/aggregation.service.ts:369`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1107 |
| `framework` | string | yes |  | e.g., BRSR, GRI, IFRS | src/db/db-types.ts:1111 |
| `id` | number | no |  | SQL int; auto-increment | src/db/db-types.ts:1112 |
| `org_id` | number | no |  | SQL int | src/db/db-types.ts:1113 |
| `reporting_year_type` | string | no | DB default |  | src/db/db-types.ts:1114 |
| `site_id` | number | yes | NULL | SQL int; NULL means this is the Org-level aggregate | src/db/db-types.ts:1118 |
| `status` | string | yes | 'calculated' | SQL varchar(50) | src/db/db-types.ts:1119 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1120 |
| `year` | number | no |  | SQL int | src/db/db-types.ts:1121 |

**Keys and constraints** (from migrations):

- PK `PRIMARY KEY (id)` (`migrations/2026_06_create_esg_reporting_aggregations.sql:1`)

Inferred links without a declared FK: site_id -> sites.

#### `esg_site_snapshots`

Site-level ESG snapshot and source submission references.

- **Schema source**: `src/db/db-types.ts:1138` and DDL `src/scripts/migrations/apply-duckdb-snapshot-schema.ts:7`, `src/scripts/migrations/apply-snapshot-schema.ts:97`
- **Later alterations**: `migrations/2026_12_01_kpi_snapshot_values.sql:8`, `migrations/2026_12_01_kpi_snapshot_values.sql:9`
- **Org scope**: direct column organization_id (no FK declared in migrations)
- **Deletion**: hard DELETE in code: `src/app/api/(admin)/site/delete/route.tsx:162`, `src/app/api/(admin)/site/lock/route.tsx:89`, `src/app/api/(admin)/site/unlock/route.tsx:90`
- **Code access**: selectFrom `src/app/api/(admin)/site/delete/route.tsx:56`, `src/app/api/admin/duckdb-visual/route.ts:97` (+13 more); insertInto `src/services/snapshot-service.ts:756`; updateTable `src/services/kpi-monitoring/kpi-snapshot-values-repository.ts:61`; deleteFrom `src/app/api/(admin)/site/delete/route.tsx:162`, `src/app/api/(admin)/site/lock/route.tsx:89` (+4 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `calculated_at` | datetime | no | CURRENT_TIMESTAMP | SQL DATETIME; Timestamp when snapshot was last compiled | src/db/db-types.ts:1142 |
| `data_json` | string | no |  | SQL LONGTEXT; Certified JSON snapshot booklet with all pre-aggregated ESG metrics | src/db/db-types.ts:1146 |
| `id` | number | no |  | SQL BIGINT; auto-increment | src/db/db-types.ts:1147 |
| `kpi_values` | JSON | yes |  | SQL JSON; Resolved catalogue KPI values: {revision, values} | — |
| `kpi_values_at` | datetime | yes |  | SQL DATETIME; calculated_at of the data_json the KPI values were resolved from | — |
| `organization_id` | number | no |  | SQL INT | src/db/db-types.ts:1148 |
| `period_type` | string | no | DB default | Reporting period type: FY (Financial Year) or CY (Calendar Year) | src/db/db-types.ts:1152 |
| `site_id` | number | no |  | SQL INT | src/db/db-types.ts:1153 |
| `source_submission_ids` | JSON | yes |  | SQL JSON; Array of submission IDs that contributed to this snapshot | src/db/db-types.ts:1157 |
| `year` | number | no |  | SQL INT | src/db/db-types.ts:1158 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uk_site_year_period (organization_id, site_id, year, period_type)` (`src/scripts/migrations/apply-duckdb-snapshot-schema.ts:7`)
- PK `primary key (id)` (`src/scripts/migrations/apply-duckdb-snapshot-schema.ts:7`)
- PK `PRIMARY KEY (id)` (`src/scripts/migrations/apply-snapshot-schema.ts:97`)

**JSON columns**: `kpi_values` (`{revision, values}` of resolved catalogue KPI values, `migrations/2026_12_01_kpi_snapshot_values.sql:8`), `source_submission_ids` (array of submission IDs that contributed to the snapshot, `src/db/db-types.ts:1157`)

### KPI monitoring

#### `kpi_baselines`

Dropped. KPI selection baseline; its rows were copied into `kpi_tracking`.

- **Schema source**: no longer created on main-dev; dropped by `migrations/2026_11_28_kpi_new_tables.sql:181`; main-dev `src/db/db-types.ts:1288` still declares the interface (the generated file was not regenerated after the drop)
- **Code access**: none found outside `db-types.ts` and migrations

#### `kpi_custom`

Organization-defined KPI definition.

- **Schema source**: no interface in main-dev `src/db/db-types.ts`; DDL `migrations/2026_11_28_kpi_new_tables.sql:53`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE CASCADE)
- **Deletion**: soft-delete/lifecycle columns: is_deleted; DB cascade from parent: org_id -> organizations(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/(user)/kpi-monitoring/insert-data/actions.ts:86`, `src/app/(user)/kpi-monitoring/insert-data/actions.ts:620` (+9 more); insertInto `src/services/kpi-monitoring/kpi-custom-repository.ts:108`; updateTable `src/services/kpi-monitoring/kpi-custom-repository.ts:121`, `src/services/kpi-monitoring/kpi-custom-repository.ts:261` (+1 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `category` | string | no |  | SQL VARCHAR(100) | — |
| `created_at` | datetime | no | CURRENT_TIMESTAMP | SQL DATETIME | — |
| `created_by` | number | yes |  | SQL INT | — |
| `description` | string | yes |  | SQL TEXT | — |
| `direction` | "Decrease" \| "Increase" \| "Maintain" | no |  | SQL ENUM | — |
| `id` | number | no | DB default | SQL BIGINT UNSIGNED; auto-increment | — |
| `is_deleted` | number | no | 0 | SQL TINYINT(1) | — |
| `kpi_id` | string | no |  | SQL VARCHAR(64) | — |
| `location_ids` | JSON | yes |  | SQL JSON | — |
| `name` | string | no |  | SQL VARCHAR(255) | — |
| `org_id` | number | no |  | SQL INT | — |
| `pillar` | "environment" \| "governance" \| "social" | no |  | SQL ENUM | — |
| `unit` | string | no |  | SQL VARCHAR(100) | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | SQL DATETIME | — |
| `updated_by` | number | yes |  | SQL INT | — |

**Keys and constraints** (from migrations):

- FK `org_id -> organizations(id) ON DELETE CASCADE` (`migrations/2026_11_28_kpi_new_tables.sql:53`)
- PK `PRIMARY KEY (id)` (`migrations/2026_11_28_kpi_new_tables.sql:53`)
- UQ `UNIQUE KEY uq_kpi_custom_kpi_id (kpi_id)` (`migrations/2026_11_28_kpi_new_tables.sql:53`)

**JSON columns**: `location_ids` (shape not documented in schema)

#### `kpi_custom_values`

Entered KPI actual value for a reporting year and scope.

- **Schema source**: no interface in main-dev `src/db/db-types.ts`; DDL `migrations/2026_11_28_kpi_new_tables.sql:75`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE CASCADE); site_id is null for the Organization level (FK: site_id -> sites(id) ON DELETE RESTRICT)
- **Deletion**: soft-delete/lifecycle columns: is_deleted; DB cascade from parent: org_id -> organizations(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/server/reports/kpi-roadmap/loadRoadmapContext.ts:91`, `src/services/kpi-monitoring/kpi-custom-values-repository.ts:27` (+4 more); insertInto `src/services/kpi-monitoring/kpi-custom-values-repository.ts:107`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP | SQL DATETIME | — |
| `created_by` | number | yes |  | SQL INT | — |
| `id` | number | no | DB default | SQL BIGINT UNSIGNED; auto-increment | — |
| `is_deleted` | number | no | 0 | SQL TINYINT(1) | — |
| `kpi_id` | string | no |  | SQL VARCHAR(64) | — |
| `notes` | string | yes |  | SQL TEXT | — |
| `org_id` | number | no |  | SQL INT | — |
| `reporting_year` | number | no |  | SQL INT | — |
| `reporting_year_type` | "CY" \| "FY" | no |  | SQL ENUM | — |
| `scope_site_id` | number | no |  | SQL INT; generated: coalesce(site_id,0) | — |
| `site_id` | number | yes |  | SQL INT | — |
| `unit` | string | no |  | SQL VARCHAR(64) | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | SQL DATETIME | — |
| `updated_by` | number | yes |  | SQL INT | — |
| `value` | decimal (string) | no |  | SQL DECIMAL(30,10) | — |

**Keys and constraints** (from migrations):

- FK `org_id -> organizations(id) ON DELETE CASCADE` (`migrations/2026_11_28_kpi_new_tables.sql:75`)
- FK `site_id -> sites(id) ON DELETE RESTRICT` (`migrations/2026_11_28_kpi_new_tables.sql:75`)
- PK `PRIMARY KEY (id)` (`migrations/2026_11_28_kpi_new_tables.sql:75`)
- UQ `UNIQUE KEY uq_kpi_custom_values (org_id,scope_site_id,kpi_id,reporting_year,reporting_year_type)` (`migrations/2026_11_28_kpi_new_tables.sql:75`)

#### `kpi_historical_actuals`

Dropped. Historical KPI observation with source and supersession information; its rows were copied into `kpi_custom_values`.

- **Schema source**: no longer created on main-dev; dropped by `migrations/2026_11_28_kpi_new_tables.sql:181`; main-dev `src/db/db-types.ts:1301` still declares the interface (the generated file was not regenerated after the drop)
- **Code access**: none found outside `db-types.ts` and migrations

#### `kpi_monitoring_config`

Dropped. Organization monitoring configuration; its rows were copied into `kpi_scope_settings`.

- **Schema source**: no longer created on main-dev; dropped by `migrations/2026_11_28_kpi_new_tables.sql:181`; main-dev `src/db/db-types.ts:1328` still declares the interface (the generated file was not regenerated after the drop)
- **Code access**: none found outside `db-types.ts` and migrations

#### `kpi_monitoring_horizons`

Dropped. Planning horizon belonging to a monitoring configuration; its rows were copied into `kpi_scope_settings`.

- **Schema source**: no longer created on main-dev; dropped by `migrations/2026_11_28_kpi_new_tables.sql:181`; main-dev `src/db/db-types.ts:1341` still declares the interface (the generated file was not regenerated after the drop)
- **Code access**: none found outside `db-types.ts` and migrations

#### `kpi_monitoring_reports`

Generated KPI roadmap report file per organization or site, year, language and format, with its content fingerprint and storage key.

- **Schema source**: no interface in main-dev `src/db/db-types.ts`; DDL `migrations/2026_12_02_kpi_monitoring_reports.sql:7`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE CASCADE); site_id 0 is the Organization level (no FK)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code); DB cascade from parent: org_id -> organizations(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/server/reports/kpi-roadmap/storedReport.ts:33`; insertInto `src/server/reports/kpi-roadmap/storedReport.ts:76`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP | SQL DATETIME | — |
| `fingerprint` | string | no |  | SQL CHAR(64) | — |
| `format` | "docx" \| "pdf" | no |  | SQL ENUM | — |
| `id` | number | no | DB default | SQL BIGINT UNSIGNED; auto-increment | — |
| `locale` | string | no |  | SQL VARCHAR(8) | — |
| `org_id` | number | no |  | SQL INT | — |
| `r2_key` | string | no |  | SQL VARCHAR(512) | — |
| `reporting_year` | number | no |  | SQL INT | — |
| `site_id` | number | no | 0 | SQL INT | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | SQL DATETIME | — |

**Keys and constraints** (from migrations):

- FK `org_id -> organizations(id) ON DELETE CASCADE` (`migrations/2026_12_02_kpi_monitoring_reports.sql:7`)
- PK `PRIMARY KEY (id)` (`migrations/2026_12_02_kpi_monitoring_reports.sql:7`)
- UQ `UNIQUE KEY uq_kpi_monitoring_reports (org_id,site_id,reporting_year,locale,format)` (`migrations/2026_12_02_kpi_monitoring_reports.sql:7`)

#### `kpi_scope_settings`

Newest KPI monitoring setup per organization or site: baseline year, reporting year and the target horizons as JSON.

- **Schema source**: no interface in main-dev `src/db/db-types.ts`; DDL `migrations/2026_11_28_kpi_new_tables.sql:11`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE CASCADE); site_id is null for the Organization level (FK: site_id -> sites(id) ON DELETE RESTRICT)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code); DB cascade from parent: org_id -> organizations(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/(user)/kpi-monitoring/site-list-load.ts:39`, `src/services/kpi-monitoring/kpi-configuration-service.ts:451` (+2 more); insertInto `src/services/kpi-monitoring/kpi-scope-settings-repository.ts:87`; updateTable `src/services/kpi-monitoring/kpi-configuration-service.ts:476`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `baseline_year` | number | no |  | SQL INT | — |
| `created_at` | datetime | no | CURRENT_TIMESTAMP | SQL DATETIME | — |
| `created_by` | number | yes |  | SQL INT | — |
| `horizons` | JSON | no |  | SQL JSON | — |
| `id` | number | no | DB default | SQL BIGINT UNSIGNED; auto-increment | — |
| `org_id` | number | no |  | SQL INT | — |
| `reporting_year` | number | no |  | SQL INT | — |
| `scope_site_id` | number | no |  | SQL INT; generated: coalesce(site_id,0) | — |
| `site_id` | number | yes |  | SQL INT | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | SQL DATETIME | — |
| `updated_by` | number | yes |  | SQL INT | — |

**Keys and constraints** (from migrations):

- FK `org_id -> organizations(id) ON DELETE CASCADE` (`migrations/2026_11_28_kpi_new_tables.sql:11`)
- FK `site_id -> sites(id) ON DELETE RESTRICT` (`migrations/2026_11_28_kpi_new_tables.sql:11`)
- PK `PRIMARY KEY (id)` (`migrations/2026_11_28_kpi_new_tables.sql:11`)
- UQ `UNIQUE KEY uq_kpi_scope_settings (org_id,scope_site_id)` (`migrations/2026_11_28_kpi_new_tables.sql:11`)

**JSON columns**: `horizons` (array of `{key, label?, year, locked}`; the built-in horizons `near` and `long` keep no label, `migrations/2026_11_28_kpi_new_tables.sql:98-112`)

#### `kpi_selections`

Dropped. KPI chosen for monitoring; its rows were copied into `kpi_tracking`.

- **Schema source**: no longer created on main-dev; dropped by `migrations/2026_11_28_kpi_new_tables.sql:181`; main-dev `src/db/db-types.ts:1356` still declares the interface (the generated file was not regenerated after the drop)
- **Code access**: none found outside `db-types.ts` and migrations

#### `kpi_targets`

Dropped. Target for a KPI selection; its rows were copied into `kpi_tracking`.

- **Schema source**: no longer created on main-dev; dropped by `migrations/2026_11_28_kpi_new_tables.sql:181`; main-dev `src/db/db-types.ts:1369` still declares the interface (the generated file was not regenerated after the drop)
- **Code access**: none found outside `db-types.ts` and migrations

#### `kpi_tracking`

KPI chosen for monitoring at an organization or site, with its baseline columns and targets as JSON; a removed KPI stays as a soft-deleted row.

- **Schema source**: no interface in main-dev `src/db/db-types.ts`; DDL `migrations/2026_11_28_kpi_new_tables.sql:30`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE CASCADE); site_id is null for the Organization level (FK: site_id -> sites(id) ON DELETE RESTRICT)
- **Deletion**: soft-delete/lifecycle columns: is_deleted; DB cascade from parent: org_id -> organizations(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/(user)/kpi-monitoring/insert-data/actions.ts:105`, `src/app/(user)/kpi-monitoring/insert-data/actions.ts:130` (+19 more); insertInto `src/services/kpi-monitoring/kpi-tracking-repository.ts:83`, `src/services/kpi-monitoring/kpi-tracking-repository.ts:131`; updateTable `src/services/kpi-monitoring/kpi-tracking-repository.ts:228`, `src/services/kpi-monitoring/kpi-tracking-repository.ts:255` (+3 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `baseline_notes` | string | yes |  | SQL TEXT | — |
| `baseline_value` | decimal (string) | yes |  | SQL DECIMAL(30,10) | — |
| `baseline_year` | number | yes |  | SQL INT | — |
| `created_at` | datetime | no | CURRENT_TIMESTAMP | SQL DATETIME | — |
| `created_by` | number | yes |  | SQL INT | — |
| `id` | number | no | DB default | SQL BIGINT UNSIGNED; auto-increment | — |
| `is_deleted` | number | no | 0 | SQL TINYINT(1) | — |
| `kpi_id` | string | no |  | SQL VARCHAR(64) | — |
| `org_id` | number | no |  | SQL INT | — |
| `scope_site_id` | number | no |  | SQL INT; generated: coalesce(site_id,0) | — |
| `site_id` | number | yes |  | SQL INT | — |
| `targets` | JSON | yes |  | SQL JSON | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | SQL DATETIME | — |
| `updated_by` | number | yes |  | SQL INT | — |

**Keys and constraints** (from migrations):

- FK `org_id -> organizations(id) ON DELETE CASCADE` (`migrations/2026_11_28_kpi_new_tables.sql:30`)
- FK `site_id -> sites(id) ON DELETE RESTRICT` (`migrations/2026_11_28_kpi_new_tables.sql:30`)
- PK `PRIMARY KEY (id)` (`migrations/2026_11_28_kpi_new_tables.sql:30`)
- UQ `UNIQUE KEY uq_kpi_tracking (org_id,scope_site_id,kpi_id)` (`migrations/2026_11_28_kpi_new_tables.sql:30`)

**JSON columns**: `targets` (object keyed by horizon key, each `{year, value, direction, status, notes}`, `migrations/2026_11_28_kpi_new_tables.sql:124-126`)

### Materiality assessment

#### `ma_assessments`

Materiality exercise, selected questions, weights and outputs.

- **Schema source**: no interface in main-dev `src/db/db-types.ts` (columns from the DDL and the older generated file) and DDL `migrations/materiltity asseement/08_ma_assessments.sql:1`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at
- **Code access**: selectFrom `src/models/materiality-assessment/assessments.ts:90`, `src/models/materiality-assessment/assessments.ts:122` (+14 more); insertInto `src/models/materiality-assessment/assessments.ts:218`; updateTable `src/models/materiality-assessment/assessments.ts:256`, `src/models/materiality-assessment/assessments.ts:277` (+7 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `approach` | "double" \| "single" | no | 'double' |  | — |
| `closed_at` | datetime | yes |  |  | — |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | — |
| `created_by` | number | yes |  | SQL INT | — |
| `deadline` | datetime | yes |  |  | — |
| `default_locale` | string | no | 'en' | SQL CHAR(2) | — |
| `deleted_at` | datetime | yes |  |  | — |
| `financial_year` | string | no |  | SQL VARCHAR(16) | — |
| `frameworks` | JSON | no | (JSON_ARRAY()) |  | — |
| `group_weights` | JSON | yes |  |  | — |
| `id` | number | no | DB default | SQL INT; auto-increment | — |
| `intro_message` | string | yes |  | SQL TEXT | — |
| `isic_code` | string | yes |  | SQL VARCHAR(4) | — |
| `launched_at` | datetime | yes |  |  | — |
| `org_id` | number | no |  | SQL INT | — |
| `questions` | JSON | no | (JSON_ARRAY()) |  | — |
| `reports` | JSON | yes |  |  | — |
| `results` | JSON | yes |  |  | — |
| `results_at` | datetime | yes |  |  | — |
| `status` | "active" \| "closed" \| "draft" | no | 'draft' |  | — |
| `threshold` | decimal (string) | no | 6.00 | SQL DECIMAL(4,2) | — |
| `title` | string | no |  | SQL VARCHAR(255) | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | — |
| `updated_by` | number | yes |  | SQL INT | — |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/materiltity asseement/08_ma_assessments.sql:1`)

**JSON columns**: `frameworks` (shape not documented in schema); `group_weights` (shape not documented in schema); `questions` (shape not documented in schema); `reports` (shape not documented in schema); `results` (shape not documented in schema)

#### `ma_frameworks`

Framework catalog for materiality.

- **Schema source**: no interface in main-dev `src/db/db-types.ts` (columns from the DDL and the older generated file) and DDL `migrations/materiltity asseement/03_ma_frameworks.sql:1`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: soft-delete/lifecycle columns: deleted_at
- **Code access**: selectFrom `src/lib/materiality-assessment/translation.ts:40`, `src/models/materiality-assessment/assessments.ts:104` (+12 more); insertInto `src/models/materiality-assessment/frameworks.ts:83`; updateTable `src/models/materiality-assessment/frameworks.ts:75`, `src/models/materiality-assessment/frameworks.ts:99` (+2 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `code` | string | no |  | SQL VARCHAR(16) | — |
| `deleted_at` | datetime | yes |  |  | — |
| `description` | JSON | yes |  |  | — |
| `name` | string | no |  | SQL VARCHAR(100) | — |
| `reviewed_locales` | unknown | no | '' |  | — |
| `sort_order` | number | no | 0 |  | — |
| `source_locale` | string | no | 'en' | SQL CHAR(2) | — |
| `translated_hash` | string | yes |  | SQL CHAR(64) | — |

**Keys and constraints** (from migrations):

- PK `primary key (code)` (`migrations/materiltity asseement/03_ma_frameworks.sql:1`)
- CK `CHECK (description IS NULL OR JSON_CONTAINS_PATH(description, 'one', CONCAT('$.', source_locale)))` (`migrations/materiltity asseement/03_ma_frameworks.sql:1`)

**JSON columns**: `description` (shape not documented in schema)

#### `ma_invitations`

Stakeholder invitation and survey answers.

- **Schema source**: no interface in main-dev `src/db/db-types.ts` (columns from the DDL and the older generated file) and DDL `migrations/materiltity asseement/09_ma_invitations.sql:1`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: revoked_at; DB cascade from parent: assessment_id -> ma_assessments(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/models/materiality-assessment/assessments.ts:114`, `src/models/materiality-assessment/assessments.ts:432` (+11 more); insertInto `src/models/materiality-assessment/assessments.ts:414`; updateTable `src/lib/materiality-assessment/emails.ts:85`, `src/lib/materiality-assessment/emails.ts:93` (+7 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `answers` | JSON | yes |  |  | — |
| `assessment_id` | number | no |  | SQL INT | — |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | — |
| `group_id` | number | no |  | SQL INT | — |
| `id` | number | no | DB default | SQL INT; auto-increment | — |
| `locale` | string | no |  | SQL CHAR(2) | — |
| `org_id` | number | no |  | SQL INT | — |
| `reminded_at` | datetime | yes |  |  | — |
| `reminder_count` | number | no | 0 | SQL TINYINT UNSIGNED | — |
| `revoked_at` | datetime | yes |  |  | — |
| `send_error` | string | yes |  | SQL VARCHAR(255) | — |
| `sent_at` | datetime | yes |  |  | — |
| `stakeholder_id` | number | no |  | SQL INT | — |
| `status` | "in_progress" \| "opened" \| "pending" \| "sent" \| "submitted" | no | 'pending' |  | — |
| `submitted_at` | datetime | yes |  |  | — |
| `token_hash` | string | no |  | SQL CHAR(64) | — |
| `token_version` | number | no | 1 |  | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | — |

**Keys and constraints** (from migrations):

- FK `assessment_id -> ma_assessments(id) ON DELETE CASCADE` (`migrations/materiltity asseement/09_ma_invitations.sql:1`)
- FK `stakeholder_id -> ma_stakeholders(id)` (`migrations/materiltity asseement/09_ma_invitations.sql:1`)
- UQ `UNIQUE KEY uq_ma_invitations (assessment_id, stakeholder_id)` (`migrations/materiltity asseement/09_ma_invitations.sql:1`)
- UQ `UNIQUE KEY uq_ma_invitations_token (token_hash)` (`migrations/materiltity asseement/09_ma_invitations.sql:1`)
- PK `primary key (id)` (`migrations/materiltity asseement/09_ma_invitations.sql:1`)

Inferred links without a declared FK: group_id -> ma_stakeholder_groups.

**JSON columns**: `answers` (shape not documented in schema)

#### `ma_isic_classifications`

Industry classification catalog.

- **Schema source**: no interface in main-dev `src/db/db-types.ts` (columns from the DDL and the older generated file) and DDL `migrations/materiltity asseement/01_ma_isic_classifications.sql:1`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: soft-delete/lifecycle columns: deleted_at
- **Code access**: selectFrom `src/models/materiality-assessment/classifications.ts:24`, `src/models/materiality-assessment/classifications.ts:51` (+11 more); updateTable `src/models/materiality-assessment/classifications.ts:205`, `src/models/materiality-assessment/classifications.ts:223` (+1 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `code` | string | no |  | SQL VARCHAR(4) | — |
| `deleted_at` | datetime | yes |  |  | — |
| `level` | "industry_class" \| "industry_group" \| "sector" \| "sector_group" \| "sub_sector" | no |  |  | — |
| `name` | JSON | no |  |  | — |
| `parent_code` | string | yes |  | SQL VARCHAR(4) | — |
| `reviewed_locales` | unknown | no | '' |  | — |
| `sector_group` | string | yes |  | SQL VARCHAR(4) | — |
| `sort_order` | number | no | 0 |  | — |
| `source_locale` | string | no | 'en' | SQL CHAR(2) | — |
| `translated_hash` | string | yes |  | SQL CHAR(64) | — |

**Keys and constraints** (from migrations):

- FK `parent_code -> ma_isic_classifications(code)` (`migrations/materiltity asseement/01_ma_isic_classifications.sql:1`)
- PK `primary key (code)` (`migrations/materiltity asseement/01_ma_isic_classifications.sql:1`)
- CK `CHECK (JSON_CONTAINS_PATH(name, 'one', CONCAT('$.', source_locale)))` (`migrations/materiltity asseement/01_ma_isic_classifications.sql:1`)

**JSON columns**: `name` (shape not documented in schema)

#### `ma_question_classifications`

Industry classification assigned to a materiality question.

- **Schema source**: no interface in main-dev `src/db/db-types.ts` (columns from the DDL and the older generated file) and DDL `migrations/materiltity asseement/05_ma_question_classifications.sql:1`
- **Org scope**: no org column; reaches an organization through question_id -> ma_questions (inferred from column names)
- **Deletion**: hard DELETE in code: `src/models/materiality-assessment/questions.ts:497`; DB cascade from parent: question_id -> ma_questions(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/models/materiality-assessment/questions.ts:96`, `src/models/materiality-assessment/questions.ts:111` (+2 more); insertInto `src/models/materiality-assessment/questionImport.ts:106`, `src/models/materiality-assessment/questions.ts:510` (+1 more); deleteFrom `src/models/materiality-assessment/questions.ts:497`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `isic_code` | string | no |  | SQL VARCHAR(4) | — |
| `question_id` | number | no |  | SQL INT | — |

**Keys and constraints** (from migrations):

- FK `question_id -> ma_questions(id) ON DELETE CASCADE` (`migrations/materiltity asseement/05_ma_question_classifications.sql:1`)
- FK `isic_code -> ma_isic_classifications(code)` (`migrations/materiltity asseement/05_ma_question_classifications.sql:1`)
- PK `PRIMARY KEY (question_id, isic_code)` (`migrations/materiltity asseement/05_ma_question_classifications.sql:1`)

#### `ma_questions`

Materiality question with topic, options and framework references.

- **Schema source**: no interface in main-dev `src/db/db-types.ts` (columns from the DDL and the older generated file) and DDL `migrations/materiltity asseement/04_ma_questions.sql:1`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at
- **Code access**: selectFrom `src/models/materiality-assessment/assessments.ts:313`, `src/models/materiality-assessment/assessments.ts:468` (+18 more); insertInto `src/models/materiality-assessment/questionImport.ts:93`, `src/models/materiality-assessment/questions.ts:502` (+1 more); updateTable `src/models/materiality-assessment/assessments.ts:497`, `src/models/materiality-assessment/questions.ts:496` (+2 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `code` | string | no |  | SQL VARCHAR(32) | — |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | — |
| `created_by` | number | yes |  | SQL INT | — |
| `deleted_at` | datetime | yes |  |  | — |
| `dimension` | "financial" \| "impact" | no |  |  | — |
| `frameworks` | JSON | yes |  |  | — |
| `help_text` | JSON | yes |  |  | — |
| `id` | number | no | DB default | SQL INT; auto-increment | — |
| `is_universal` | number | no | 0 | SQL TINYINT | — |
| `locked_at` | datetime | yes |  |  | — |
| `option_labels` | JSON | yes |  |  | — |
| `options` | JSON | yes |  |  | — |
| `org_id` | number | no | 0 | SQL INT | — |
| `reviewed_locales` | unknown | no | '' |  | — |
| `source_locale` | string | no | 'en' | SQL CHAR(2) | — |
| `source_question_id` | number | yes |  | SQL INT | — |
| `text` | JSON | no |  |  | — |
| `topic_id` | number | no |  | SQL INT | — |
| `translated_hash` | string | yes |  | SQL CHAR(64) | — |
| `type` | "boolean" \| "multi_choice" \| "rating" \| "single_choice" \| "text" | no |  |  | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | — |
| `updated_by` | number | yes |  | SQL INT | — |

**Keys and constraints** (from migrations):

- FK `topic_id -> ma_topics(id)` (`migrations/materiltity asseement/04_ma_questions.sql:1`)
- FK `source_question_id -> ma_questions(id)` (`migrations/materiltity asseement/04_ma_questions.sql:1`)
- UQ `UNIQUE KEY uq_ma_questions_code (org_id, code)` (`migrations/materiltity asseement/04_ma_questions.sql:1`)
- UQ `UNIQUE KEY uq_ma_questions_source (source_question_id)` (`migrations/materiltity asseement/04_ma_questions.sql:1`)
- PK `primary key (id)` (`migrations/materiltity asseement/04_ma_questions.sql:1`)
- CK `CHECK (JSON_CONTAINS_PATH(text, 'one', CONCAT('$.', source_locale)))` (`migrations/materiltity asseement/04_ma_questions.sql:1`)

**JSON columns**: `frameworks` (shape not documented in schema); `help_text` (shape not documented in schema); `option_labels` (shape not documented in schema); `options` (shape not documented in schema); `text` (shape not documented in schema)

#### `ma_stakeholder_groups`

Stakeholder grouping for materiality.

- **Schema source**: no interface in main-dev `src/db/db-types.ts` (columns from the DDL and the older generated file) and DDL `migrations/materiltity asseement/06_ma_stakeholder_groups.sql:1`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at
- **Code access**: selectFrom `src/models/materiality-assessment/stakeholderGroups.ts:20`, `src/models/materiality-assessment/stakeholders.ts:50` (+1 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `category` | "external" \| "internal" | no |  |  | — |
| `code` | string | no |  | SQL VARCHAR(64) | — |
| `deleted_at` | datetime | yes |  |  | — |
| `id` | number | no | DB default | SQL INT; auto-increment | — |
| `name` | JSON | no |  |  | — |
| `org_id` | number | no | 0 | SQL INT | — |
| `reviewed_locales` | unknown | no | '' |  | — |
| `sort_order` | number | no | 0 |  | — |
| `source_locale` | string | no | 'en' | SQL CHAR(2) | — |
| `translated_hash` | string | yes |  | SQL CHAR(64) | — |
| `weight` | decimal (string) | no | 1.00 | SQL DECIMAL(4,2) | — |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uq_ma_groups_code (org_id, code)` (`migrations/materiltity asseement/06_ma_stakeholder_groups.sql:1`)
- PK `primary key (id)` (`migrations/materiltity asseement/06_ma_stakeholder_groups.sql:1`)
- CK `CHECK (JSON_CONTAINS_PATH(name, 'one', CONCAT('$.', source_locale)))` (`migrations/materiltity asseement/06_ma_stakeholder_groups.sql:1`)

**JSON columns**: `name` (shape not documented in schema)

#### `ma_stakeholders`

Stakeholder associated with a group.

- **Schema source**: no interface in main-dev `src/db/db-types.ts` (columns from the DDL and the older generated file) and DDL `migrations/materiltity asseement/07_ma_stakeholders.sql:1`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at
- **Code access**: selectFrom `src/models/materiality-assessment/assessments.ts:394`, `src/models/materiality-assessment/stakeholderGroups.ts:26` (+6 more); insertInto `src/models/materiality-assessment/stakeholders.ts:142`, `src/models/materiality-assessment/stakeholders.ts:265`; updateTable `src/models/materiality-assessment/stakeholders.ts:133`, `src/models/materiality-assessment/stakeholders.ts:163` (+2 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | — |
| `created_by` | number | yes |  | SQL INT | — |
| `deleted_at` | datetime | yes |  |  | — |
| `email` | string | no |  | SQL VARCHAR(255) | — |
| `full_name` | string | no |  | SQL VARCHAR(255) | — |
| `group_id` | number | no |  | SQL INT | — |
| `id` | number | no | DB default | SQL INT; auto-increment | — |
| `org_id` | number | no |  | SQL INT | — |
| `organization_name` | string | yes |  | SQL VARCHAR(255) | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | — |

**Keys and constraints** (from migrations):

- FK `group_id -> ma_stakeholder_groups(id)` (`migrations/materiltity asseement/07_ma_stakeholders.sql:1`)
- UQ `UNIQUE KEY uq_ma_stakeholders_email (org_id, email)` (`migrations/materiltity asseement/07_ma_stakeholders.sql:1`)
- PK `primary key (id)` (`migrations/materiltity asseement/07_ma_stakeholders.sql:1`)

#### `ma_topics`

Materiality topic and shared framework references.

- **Schema source**: no interface in main-dev `src/db/db-types.ts` (columns from the DDL and the older generated file) and DDL `migrations/materiltity asseement/02_ma_topics.sql:1`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: soft-delete/lifecycle columns: deleted_at
- **Code access**: selectFrom `src/models/materiality-assessment/frameworks.ts:126`, `src/models/materiality-assessment/questionImport.ts:41` (+9 more); insertInto `src/models/materiality-assessment/topics.ts:156`; updateTable `src/models/materiality-assessment/topics.ts:143`, `src/models/materiality-assessment/topics.ts:182` (+2 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `code` | string | no |  | SQL VARCHAR(64) | — |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | — |
| `created_by` | number | yes |  | SQL INT | — |
| `deleted_at` | datetime | yes |  |  | — |
| `description` | JSON | yes |  |  | — |
| `frameworks` | JSON | no | (JSON_ARRAY()) |  | — |
| `id` | number | no | DB default | SQL INT; auto-increment | — |
| `name` | JSON | no |  |  | — |
| `pillar` | "E" \| "EC" \| "G" \| "S" | no |  |  | — |
| `reviewed_locales` | unknown | no | '' |  | — |
| `short_name` | JSON | yes |  |  | — |
| `sort_order` | number | no | 0 |  | — |
| `source_locale` | string | no | 'en' | SQL CHAR(2) | — |
| `translated_hash` | string | yes |  | SQL CHAR(64) | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | — |
| `updated_by` | number | yes |  | SQL INT | — |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uq_ma_topics_code (code)` (`migrations/materiltity asseement/02_ma_topics.sql:1`)
- PK `primary key (id)` (`migrations/materiltity asseement/02_ma_topics.sql:1`)
- CK `CHECK (JSON_CONTAINS_PATH(name, 'one', CONCAT('$.', source_locale)))` (`migrations/materiltity asseement/02_ma_topics.sql:1`)

**JSON columns**: `description` (shape not documented in schema); `frameworks` (shape not documented in schema); `name` (shape not documented in schema); `short_name` (shape not documented in schema)

#### `materiality_frameworks`

Earlier materiality framework catalog.

- **Schema source**: `src/db/db-types.ts:1408` and DDL `migrations/2026_07_consolidated_materiality_tables.sql:17`
- **Later alterations**: `migrations/2026_07_add_is_delete_to_materiality_frameworks.sql:3`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1409 |
| `description` | string | yes |  | SQL VARCHAR(500) | src/db/db-types.ts:1410 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1411 |
| `is_default` | number | yes | 0 | SQL TINYINT(1) | src/db/db-types.ts:1412 |
| `name` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1413 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_07_consolidated_materiality_tables.sql:17`)
- UQ `unique (name)` (`migrations/2026_07_consolidated_materiality_tables.sql:17`)

#### `materiality_question_frameworks`

Earlier materiality question to framework association.

- **Schema source**: `src/db/db-types.ts:1416` and DDL `migrations/2026_06_create_materiality_question_frameworks.sql:3`, `migrations/2026_07_consolidated_materiality_tables.sql:56`
- **Later alterations**: `migrations/2026_06_create_materiality_surveys.sql:15`
- **Org scope**: no org column; reaches an organization through question_id -> materiality_questions (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: is_delete; DB cascade from parent: question_id -> materiality_questions(id) ON DELETE CASCADE
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1417 |
| `framework_value` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1418 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1419 |
| `is_delete` | number | yes | FALSE |  | src/db/db-types.ts:1420 |
| `question_id` | number | no |  | SQL INT | src/db/db-types.ts:1421 |

**Keys and constraints** (from migrations):

- FK `question_id -> materiality_questions(id) ON DELETE CASCADE` (`migrations/2026_06_create_materiality_question_frameworks.sql:3`, `migrations/2026_07_consolidated_materiality_tables.sql:56`)
- UQ `UNIQUE KEY unique_question_framework (question_id, framework_value)` (`migrations/2026_06_create_materiality_question_frameworks.sql:3`, `migrations/2026_07_consolidated_materiality_tables.sql:56`)
- PK `primary key (id)` (`migrations/2026_06_create_materiality_question_frameworks.sql:3`, `migrations/2026_07_consolidated_materiality_tables.sql:56`)

#### `materiality_question_sectors`

Earlier materiality question to sector association.

- **Schema source**: `src/db/db-types.ts:1440` and DDL `migrations/2026_06_create_materiality_questions.sql:16`, `migrations/2026_07_consolidated_materiality_tables.sql:45`
- **Later alterations**: `migrations/2026_06_create_materiality_surveys.sql:11`
- **Org scope**: no org column; reaches an organization through question_id -> materiality_questions (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: is_delete; DB cascade from parent: question_id -> materiality_questions(id) ON DELETE CASCADE
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1441 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1442 |
| `is_delete` | number | yes | FALSE |  | src/db/db-types.ts:1443 |
| `question_id` | number | no |  | SQL INT | src/db/db-types.ts:1444 |
| `sector_value` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1445 |
| `sub_sector_value` | string | yes |  |  | src/db/db-types.ts:1446 |

**Keys and constraints** (from migrations):

- FK `question_id -> materiality_questions(id) ON DELETE CASCADE` (`migrations/2026_06_create_materiality_questions.sql:16`, `migrations/2026_07_consolidated_materiality_tables.sql:45`)
- UQ `UNIQUE KEY unique_question_sector (question_id, sector_value)` (`migrations/2026_06_create_materiality_questions.sql:16`, `migrations/2026_07_consolidated_materiality_tables.sql:45`)
- PK `primary key (id)` (`migrations/2026_06_create_materiality_questions.sql:16`, `migrations/2026_07_consolidated_materiality_tables.sql:45`)

#### `materiality_questions`

Earlier materiality question catalog.

- **Schema source**: `src/db/db-types.ts:1424` and DDL `migrations/2026_06_create_materiality_questions.sql:3`, `migrations/2026_07_consolidated_materiality_tables.sql:27`
- **Later alterations**: `migrations/2026_06_create_materiality_surveys.sql:6`, `migrations/2026_07_create_materiality_topics.sql:15`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, is_active, is_delete
- **Code access**: no application code; one-off scripts only: `src/scripts/scratch_check_survey7.ts:9`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1425 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:1426 |
| `helper_text` | string | yes |  | SQL TEXT | src/db/db-types.ts:1427 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1428 |
| `is_active` | number | yes | TRUE |  | src/db/db-types.ts:1429 |
| `is_delete` | number | yes | FALSE |  | src/db/db-types.ts:1430 |
| `is_required` | number | yes | TRUE |  | src/db/db-types.ts:1431 |
| `options` | JSON | yes |  |  | src/db/db-types.ts:1432 |
| `org_id` | number | yes |  | SQL INT | src/db/db-types.ts:1433 |
| `question_text` | string | no |  | SQL TEXT | src/db/db-types.ts:1434 |
| `question_type` | string | no |  | SQL VARCHAR(50) | src/db/db-types.ts:1435 |
| `topic_id` | number | yes |  | SQL INT | src/db/db-types.ts:1436 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1437 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_06_create_materiality_questions.sql:3`, `migrations/2026_07_consolidated_materiality_tables.sql:27`)
- FK `topic_id -> materiality_topics(id) ON DELETE SET NULL` (`migrations/2026_07_consolidated_materiality_tables.sql:27`)

**JSON columns**: `options` (shape not documented in schema)

#### `materiality_stakeholders`

Earlier stakeholder directory.

- **Schema source**: `src/db/db-types.ts:1449` and DDL `migrations/2026_06_create_materiality_stakeholders.sql:3`, `migrations/2026_07_consolidated_materiality_tables.sql:95`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: is_delete
- **Code access**: no application code; one-off scripts only: `src/scripts/clone-org-data.ts:170`, `src/scripts/migrate/backfill-audit-log-context.ts:128`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1450 |
| `email` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1451 |
| `full_name` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1452 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1453 |
| `influence_level` | string | no |  | SQL VARCHAR(50) | src/db/db-types.ts:1454 |
| `is_delete` | number | yes | FALSE |  | src/db/db-types.ts:1455 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:1456 |
| `stakeholder_group` | string | no |  | SQL VARCHAR(100) | src/db/db-types.ts:1457 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1458 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_06_create_materiality_stakeholders.sql:3`, `migrations/2026_07_consolidated_materiality_tables.sql:95`)

#### `materiality_survey_answers`

Individual answer belonging to a survey response.

- **Schema source**: `src/db/db-types.ts:1461` and DDL `migrations/2026_06_create_materiality_surveys.sql:65`, `migrations/2026_07_consolidated_materiality_tables.sql:155`
- **Later alterations**: `migrations/2026_06_29_create_org_materiality_questions.sql:43`, `migrations/2026_06_29_create_org_materiality_questions.sql:56`
- **Org scope**: no org column; reaches an organization through question_id -> materiality_survey_questions, response_id -> materiality_survey_responses (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: is_delete; DB cascade from parent: response_id -> materiality_survey_responses(id) ON DELETE CASCADE
- **Code access**: no application code; one-off scripts only: `src/scripts/clone-org-data.ts:161`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `answer_value` | JSON | no |  |  | src/db/db-types.ts:1462 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1463 |
| `is_delete` | number | yes | FALSE |  | src/db/db-types.ts:1464 |
| `org_question_id` | number | yes |  | SQL INT | src/db/db-types.ts:1465 |
| `question_id` | number | yes |  | SQL INT | src/db/db-types.ts:1466 |
| `response_id` | number | no |  | SQL INT | src/db/db-types.ts:1467 |

**Keys and constraints** (from migrations):

- FK `response_id -> materiality_survey_responses(id) ON DELETE CASCADE` (`migrations/2026_06_create_materiality_surveys.sql:65`, `migrations/2026_07_consolidated_materiality_tables.sql:155`)
- PK `primary key (id)` (`migrations/2026_06_create_materiality_surveys.sql:65`, `migrations/2026_07_consolidated_materiality_tables.sql:155`)

Inferred links without a declared FK: question_id -> materiality_survey_questions.

**JSON columns**: `answer_value` (shape not documented in schema)

#### `materiality_survey_questions`

Question selected for an earlier survey with optional overrides.

- **Schema source**: `src/db/db-types.ts:1470` and DDL `migrations/2026_06_create_materiality_surveys.sql:37`, `migrations/2026_07_consolidated_materiality_tables.sql:126`
- **Later alterations**: `migrations/2026_06_29_create_org_materiality_questions.sql:20`
- **Org scope**: no org column; reaches an organization through question_id -> materiality_questions, survey_id -> materiality_surveys (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: is_delete; DB cascade from parent: survey_id -> materiality_surveys(id) ON DELETE CASCADE; question_id -> materiality_questions(id) ON DELETE CASCADE
- **Code access**: no application code; one-off scripts only: `src/scripts/clone-org-data.ts:166`, `src/scripts/scratch_check_survey7.ts:8`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1471 |
| `is_delete` | number | yes | FALSE |  | src/db/db-types.ts:1472 |
| `is_required` | number | yes |  |  | src/db/db-types.ts:1473 |
| `order_index` | number | no |  | SQL INT | src/db/db-types.ts:1474 |
| `org_question_id` | number | yes |  | SQL INT | src/db/db-types.ts:1475 |
| `override_options` | JSON | yes |  |  | src/db/db-types.ts:1476 |
| `override_text` | string | yes |  | SQL TEXT | src/db/db-types.ts:1477 |
| `question_id` | number | yes |  | SQL INT | src/db/db-types.ts:1478 |
| `survey_id` | number | no |  | SQL INT | src/db/db-types.ts:1479 |

**Keys and constraints** (from migrations):

- FK `survey_id -> materiality_surveys(id) ON DELETE CASCADE` (`migrations/2026_06_create_materiality_surveys.sql:37`, `migrations/2026_07_consolidated_materiality_tables.sql:126`)
- FK `question_id -> materiality_questions(id) ON DELETE CASCADE` (`migrations/2026_06_create_materiality_surveys.sql:37`, `migrations/2026_07_consolidated_materiality_tables.sql:126`)
- UQ `UNIQUE KEY unique_survey_question (survey_id, question_id)` (`migrations/2026_06_create_materiality_surveys.sql:37`, `migrations/2026_07_consolidated_materiality_tables.sql:126`)
- PK `primary key (id)` (`migrations/2026_06_create_materiality_surveys.sql:37`, `migrations/2026_07_consolidated_materiality_tables.sql:126`)

**JSON columns**: `override_options` (shape not documented in schema)

#### `materiality_survey_responses`

Earlier survey response header.

- **Schema source**: `src/db/db-types.ts:1482` and DDL `migrations/2026_06_create_materiality_surveys.sql:52`, `migrations/2026_07_consolidated_materiality_tables.sql:142`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: is_delete; DB cascade from parent: survey_id -> materiality_surveys(id) ON DELETE CASCADE
- **Code access**: no application code; one-off scripts only: `src/scripts/clone-org-data.ts:162`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1483 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1484 |
| `is_delete` | number | yes | FALSE |  | src/db/db-types.ts:1485 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:1486 |
| `respondent_email` | string | yes |  | SQL VARCHAR(255) | src/db/db-types.ts:1487 |
| `respondent_type` | string | yes |  | SQL VARCHAR(100) | src/db/db-types.ts:1488 |
| `submitted_at` | datetime | yes |  |  | src/db/db-types.ts:1489 |
| `survey_id` | number | no |  | SQL INT | src/db/db-types.ts:1490 |

**Keys and constraints** (from migrations):

- FK `survey_id -> materiality_surveys(id) ON DELETE CASCADE` (`migrations/2026_06_create_materiality_surveys.sql:52`, `migrations/2026_07_consolidated_materiality_tables.sql:142`)
- PK `primary key (id)` (`migrations/2026_06_create_materiality_surveys.sql:52`, `migrations/2026_07_consolidated_materiality_tables.sql:142`)

#### `materiality_surveys`

Earlier survey definition.

- **Schema source**: `src/db/db-types.ts:1493` and DDL `migrations/2026_06_create_materiality_surveys.sql:20`, `migrations/2026_07_consolidated_materiality_tables.sql:109`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: is_delete
- **Code access**: no application code; one-off scripts only: `src/scripts/clone-org-data.ts:167`, `src/scripts/migrate/backfill-audit-log-context.ts:120`, `src/scripts/scratch_check_survey7.ts:40`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `approach` | string | yes |  |  | src/db/db-types.ts:1494 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1495 |
| `deadline` | datetime | yes |  |  | src/db/db-types.ts:1496 |
| `est_completion_min` | number | no |  | SQL INT | src/db/db-types.ts:1497 |
| `financial_year` | string | no |  | SQL VARCHAR(50) | src/db/db-types.ts:1498 |
| `frameworks` | string | yes |  |  | src/db/db-types.ts:1499 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1500 |
| `is_delete` | number | yes | FALSE |  | src/db/db-types.ts:1501 |
| `language` | string | no | 'English' | SQL VARCHAR(50) | src/db/db-types.ts:1502 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:1503 |
| `sector` | string | no |  | SQL VARCHAR(100) | src/db/db-types.ts:1504 |
| `status` | "closed" \| "draft" \| "published" | yes | 'draft' |  | src/db/db-types.ts:1505 |
| `sub_sector` | string | yes |  |  | src/db/db-types.ts:1506 |
| `target_audience` | string | no |  | SQL VARCHAR(100) | src/db/db-types.ts:1507 |
| `title` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1508 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1509 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_06_create_materiality_surveys.sql:20`, `migrations/2026_07_consolidated_materiality_tables.sql:109`)

#### `materiality_topics`

Earlier materiality topic.

- **Schema source**: `src/db/db-types.ts:1512` and DDL `migrations/2026_07_consolidated_materiality_tables.sql:5`, `migrations/2026_07_create_materiality_topics.sql:3`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: soft-delete/lifecycle columns: is_active, is_delete
- **Code access**: no application code; one-off scripts only: `src/scripts/scratch_check_survey7.ts:11`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1513 |
| `description` | string | yes |  | SQL TEXT | src/db/db-types.ts:1514 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1515 |
| `is_active` | number | yes | TRUE |  | src/db/db-types.ts:1516 |
| `is_delete` | number | yes | FALSE |  | src/db/db-types.ts:1517 |
| `name` | string | no |  | SQL VARCHAR(255) | src/db/db-types.ts:1518 |
| `pillar` | string | no |  |  | src/db/db-types.ts:1519 |
| `short_name` | string | yes |  |  | src/db/db-types.ts:1520 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1521 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_07_consolidated_materiality_tables.sql:5`, `migrations/2026_07_create_materiality_topics.sql:3`)

#### `org_materiality_question_frameworks`

Framework association for an organization-specific materiality question.

- **Schema source**: `src/db/db-types.ts:1601` and DDL `migrations/2026_06_29_create_org_materiality_question_frameworks.sql:1`, `migrations/2026_07_consolidated_materiality_tables.sql:85`
- **Org scope**: no org column; reaches an organization through question_id -> org_materiality_questions (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: is_delete; DB cascade from parent: question_id -> org_materiality_questions(id) ON DELETE CASCADE
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1602 |
| `framework_value` | string | no |  | SQL VARCHAR(50) | src/db/db-types.ts:1603 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1604 |
| `is_delete` | number | yes | 0 | SQL TINYINT(1) | src/db/db-types.ts:1605 |
| `question_id` | number | no |  | SQL INT | src/db/db-types.ts:1606 |

**Keys and constraints** (from migrations):

- FK `question_id -> org_materiality_questions(id) ON DELETE CASCADE` (`migrations/2026_06_29_create_org_materiality_question_frameworks.sql:1`, `migrations/2026_07_consolidated_materiality_tables.sql:85`)
- PK `primary key (id)` (`migrations/2026_06_29_create_org_materiality_question_frameworks.sql:1`, `migrations/2026_07_consolidated_materiality_tables.sql:85`)

#### `org_materiality_questions`

Organization-specific materiality question.

- **Schema source**: `src/db/db-types.ts:1609` and DDL `migrations/2026_06_29_create_org_materiality_questions.sql:2`, `migrations/2026_07_consolidated_materiality_tables.sql:67`
- **Later alterations**: `migrations/2026_07_create_materiality_topics.sql:20`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: deleted_at, is_active, is_delete
- **Code access**: no application code; one-off scripts only: `src/scripts/scratch_check_survey7.ts:10`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1610 |
| `deleted_at` | datetime | yes |  |  | src/db/db-types.ts:1611 |
| `helper_text` | string | yes |  | SQL TEXT | src/db/db-types.ts:1612 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:1613 |
| `is_active` | number | yes | 1 | SQL TINYINT(1) | src/db/db-types.ts:1614 |
| `is_delete` | number | yes | 0 | SQL TINYINT(1) | src/db/db-types.ts:1615 |
| `is_required` | number | yes | 1 | SQL TINYINT(1) | src/db/db-types.ts:1616 |
| `options` | JSON | yes |  |  | src/db/db-types.ts:1617 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:1618 |
| `question_text` | string | no |  | SQL TEXT | src/db/db-types.ts:1619 |
| `question_type` | string | no |  | SQL VARCHAR(50) | src/db/db-types.ts:1620 |
| `topic_id` | number | yes |  | SQL INT | src/db/db-types.ts:1621 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1622 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_06_29_create_org_materiality_questions.sql:2`, `migrations/2026_07_consolidated_materiality_tables.sql:67`)
- FK `topic_id -> materiality_topics(id) ON DELETE SET NULL` (`migrations/2026_07_consolidated_materiality_tables.sql:67`)

**JSON columns**: `options` (shape not documented in schema)

### Decarbonisation

#### `decarbonisation_action_ai_revisions`

Retired. AI action revision with owner, reviewer and preceding revision.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1286` renames it to `_retired_decarbonisation_action_ai_revisions_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_action_item_edits`

Edits and translations for an action plan item.

- **Schema source**: no interface in main-dev `src/db/db-types.ts`; DDL `migrations/2026_11_decarbonisation_lever_edits.sql:66`
- **Also created by**: `migrations/2026_11_decarbonisation_create_final_schema.sql:435`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE RESTRICT)
- **Deletion**: hard DELETE in code: `src/models/decarbonisation-models/action-plan-items.service.ts:1623`
- **Code access**: named at `src/models/decarbonisation-models/action-plan-items.service.ts:530`, `src/services/decarbonisation/localized-lever.service.ts:16`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `annual_reduction_tco2e` | decimal (string) | yes |  | SQL DECIMAL(30,6) | — |
| `description` | string | no |  | SQL VARCHAR(1000) | — |
| `difficulty` | "HIGH" \| "LOW" \| "MEDIUM" | no |  | SQL ENUM | — |
| `id` | number | no | DB default | SQL BIGINT UNSIGNED; auto-increment | — |
| `item_id` | number | no |  | SQL BIGINT UNSIGNED | — |
| `org_id` | number | no |  | SQL INT | — |
| `planned_end_date` | datetime | yes |  | SQL DATE | — |
| `planned_start_date` | datetime | yes |  | SQL DATE | — |
| `reduction_percent` | decimal (string) | yes |  | SQL DECIMAL(18,12) | — |
| `target_id` | number | no |  | SQL INT | — |
| `timeline` | "YEARS_0_2" \| "YEARS_3_5" \| "YEARS_6_10" | no |  | SQL ENUM | — |
| `title` | string | no |  | SQL VARCHAR(100) | — |
| `translations` | JSON | yes |  | SQL JSON | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) | SQL DATETIME(3) | — |
| `updated_by` | number | no |  | SQL INT | — |
| `version` | number | no | 1 | SQL INT UNSIGNED | — |

**Keys and constraints** (from migrations):

- FK `item_id -> decarbonisation_action_plan_items(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)
- FK `org_id -> organizations(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)
- FK `target_id -> decarbonisation_targets(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)
- FK `updated_by -> users(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)
- PK `PRIMARY KEY (id)` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)
- UQ `UNIQUE KEY uq_action_item_edit_item (item_id)` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)
- CK `CHECK ((((planned_start_date is null) and (planned_end_date is null)) or ((planned_start_date is not null) and (planned_end_date is not null) and (planned_end_date >= planned_start_date))))` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)
- CK `CHECK (((annual_reduction_tco2e is null) or (annual_reduction_tco2e >= 0)))` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)
- CK `CHECK (((reduction_percent is null) or (reduction_percent between 0 and 100)))` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)
- CK `CHECK ((char_length(trim(description)) > 0))` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)
- CK `CHECK ((char_length(trim(title)) > 0))` (`migrations/2026_11_decarbonisation_lever_edits.sql:66`)

**JSON columns**: `translations` (cached translations of the user text, same shape as `decarbonisation_action_plan_items.translations` per `migrations/2026_11_decarbonisation_lever_edits.sql:17-18`)

#### `decarbonisation_action_plan_items`

Generated or selected action plan item and contribution metadata.

- **Schema source**: `src/db/db-types.ts:529` and DDL `migrations/2026_11_decarbonisation_create_final_schema.sql:362`
- **Later alterations**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:758`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE RESTRICT)
- **Deletion**: soft-delete/lifecycle columns: deleted_at
- **Code access**: named at `src/models/decarbonisation-models/action-plan-items.service.ts:516`, `src/models/decarbonisation-models/target.service.ts:1206`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `action_type` | "CATALOG" \| "DYNAMIC" | no |  |  | src/db/db-types.ts:530 |
| `assumptions` | string | yes | NULL | SQL varchar(1000) | src/db/db-types.ts:531 |
| `calculation_method` | string | yes | NULL | SQL varchar(100) | src/db/db-types.ts:532 |
| `catalog_action_code` | string | yes | NULL | SQL varchar(100) | src/db/db-types.ts:533 |
| `catalog_version` | string | yes | NULL | SQL varchar(32) | src/db/db-types.ts:534 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:535 |
| `created_by` | number | no |  | SQL int | src/db/db-types.ts:536 |
| `deleted_at` | datetime | yes | NULL |  | src/db/db-types.ts:537 |
| `difficulty` | "HIGH" \| "LOW" \| "MEDIUM" | no |  |  | src/db/db-types.ts:538 |
| `emission_months` | JSON | yes | NULL |  | src/db/db-types.ts:539 |
| `generation_id` | string | no |  | SQL char(36) | src/db/db-types.ts:540 |
| `generation_state` | "ACTIVE" \| "DRAFT" | no |  |  | src/db/db-types.ts:541 |
| `generation_year` | number | no |  |  | src/db/db-types.ts:542 |
| `id` | number | no | DB default | SQL bigint unsigned; auto-increment | src/db/db-types.ts:543 |
| `is_selected` | number | no | '0' | SQL tinyint(1) | src/db/db-types.ts:544 |
| `item_index` | number | no |  | SQL int unsigned | src/db/db-types.ts:545 |
| `live_state` | string | yes |  | SQL varchar(6) | src/db/db-types.ts:546 |
| `org_id` | number | no |  | SQL int | src/db/db-types.ts:547 |
| `overlap_flags` | JSON | yes | NULL |  | src/db/db-types.ts:548 |
| `planned_end_date` | datetime | yes | NULL |  | src/db/db-types.ts:549 |
| `planned_start_date` | datetime | yes | NULL |  | src/db/db-types.ts:550 |
| `planning_priority` | "HIGH" \| "LOW" \| "MEDIUM" | yes | NULL |  | src/db/db-types.ts:551 |
| `recommendation` | string | no |  | SQL text | src/db/db-types.ts:552 |
| `reduction_basis` | "AI_ESTIMATE" | yes | NULL |  | src/db/db-types.ts:553 |
| `reduction_percent` | decimal (string) | yes | NULL | SQL decimal(18,12) | src/db/db-types.ts:554 |
| `reduction_period_end` | datetime | yes | NULL |  | src/db/db-types.ts:555 |
| `reduction_period_start` | datetime | yes | NULL |  | src/db/db-types.ts:556 |
| `reduction_tco2e` | decimal (string) | yes | NULL | SQL decimal(65,30) | src/db/db-types.ts:557 |
| `represented_months` | JSON | yes | NULL |  | src/db/db-types.ts:558 |
| `scope` | "GENERAL" \| "SCOPE_1" \| "SCOPE_2" \| "SCOPE_3" | no |  |  | src/db/db-types.ts:559 |
| `selected_at` | datetime | yes | NULL |  | src/db/db-types.ts:560 |
| `selected_by` | number | yes | NULL | SQL int | src/db/db-types.ts:561 |
| `source_base_year` | number | yes | NULL |  | src/db/db-types.ts:562 |
| `source_binding_type` | "GENERIC" \| "SOURCE_BOUND" | yes | NULL |  | src/db/db-types.ts:563 |
| `source_code` | string | yes | NULL | SQL varchar(16) | src/db/db-types.ts:564 |
| `source_emissions_tco2e` | decimal (string) | yes | NULL | SQL decimal(65,30) | src/db/db-types.ts:565 |
| `source_group` | string | yes | NULL | SQL varchar(64) | src/db/db-types.ts:566 |
| `source_method` | string | yes | NULL | SQL varchar(32) | src/db/db-types.ts:567 |
| `source_ref` | string | yes | NULL | SQL varchar(100) | src/db/db-types.ts:568 |
| `source_reporting_period` | "CY" \| "FY" | yes | NULL |  | src/db/db-types.ts:569 |
| `source_target_version` | number | yes | NULL | SQL int | src/db/db-types.ts:570 |
| `suggestion_description` | string | yes | NULL | SQL varchar(1000) | src/db/db-types.ts:571 |
| `target_id` | number | no |  | SQL int | src/db/db-types.ts:572 |
| `timeline` | "YEARS_0_2" \| "YEARS_3_5" \| "YEARS_6_10" | no |  |  | src/db/db-types.ts:573 |
| `translations` | JSON | yes | NULL |  | — |

**Keys and constraints** (from migrations):

- FK `created_by -> users(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- FK `org_id -> organizations(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- FK `selected_by -> users(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- FK `target_id -> decarbonisation_targets(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- PK `PRIMARY KEY (id)` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- UQ `UNIQUE KEY uq_action_plan_generation_item (org_id,target_id,generation_id,item_index)` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- UQ `UNIQUE KEY uq_action_plan_live_state_item (org_id,target_id,live_state,item_index)` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- CK `CHECK ((((action_type = _utf8mb4'CATALOG') and (catalog_action_code is not null) and (char_length(trim(catalog_action_code)) > 0) and regexp_like(catalog_action_code,_utf8mb4'[^[:space:]]') and (catalog_version is not null) and (char_length(trim(catalog_version)) > 0) and regexp_like(catalog_version,_utf8mb4'[^[:space:]]')) or ((action_type = _utf8mb4'DYNAMIC') and (catalog_action_code is null) and (catalog_version is null))))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- CK `CHECK ((generation_year > 0))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- CK `CHECK (((((planning_priority is null) and (planned_start_date is null) and (planned_end_date is null)) or ((planned_start_date is not null) and (planned_end_date is not null) and (planned_end_date >= planned_start_date))) is true))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- CK `CHECK (((char_length(trim(recommendation)) > 0) and regexp_like(recommendation,_utf8mb4'[^[:space:]]')))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- CK `CHECK ((((reduction_tco2e is null) and (reduction_basis is null) and (reduction_period_start is null) and (reduction_period_end is null)) or ((reduction_tco2e is not null) and (reduction_tco2e >= 0) and (reduction_basis is not null) and (reduction_basis = _utf8mb4'AI_ESTIMATE') and (reduction_period_start is not null) and (reduction_period_end is not null) and (reduction_period_end >= reduction_period_start))))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- CK `CHECK ((((is_selected = 0) and (selected_at is null) and (selected_by is null)) or ((is_selected = 1) and (selected_at is not null) and (selected_by is not null) and (generation_state = _utf8mb4'ACTIVE'))))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)
- CK `CHECK (((((source_binding_type is null) and (scope in (_utf8mb4'SCOPE_1',_utf8mb4'SCOPE_2',_utf8mb4'SCOPE_3')) and (source_ref is null) and (suggestion_description is null) and (source_group is null) and (source_code is null) and (source_method is null) and (calculation_method is null) and (source_target_version is null) and (source_base_year is null) and (source_reporting_period is null) and (emission_months is null) and (represented_months is null) and (assumptions is null) and (reduction_percent is null) and (source_emissions_tco2e is null) and (overlap_flags is null)) or ((source_binding_type = _utf8mb4'SOURCE_BOUND') and (action_type = _utf8mb4'DYNAMIC') and (scope in (_utf8mb4'SCOPE_1',_utf8mb4'SCOPE_2',_utf8mb4'SCOPE_3')) and (source_ref is not null) and (char_length(trim(source_ref)) > 0) and (suggestion_description is not null) and (char_length(trim(suggestion_description)) > 0) and (source_group is not null) and (char_length(trim(source_group)) > 0) and (source_code is not null) and (char_length(trim(source_code)) > 0) and (source_method is not null) and (char_length(trim(source_method)) > 0) and (source_target_version is not null) and (source_target_version > 0) and (source_base_year is not null) and (source_base_year > 0) and (source_reporting_period is not null) and (emission_months is not null) and (json_type(emission_months) = _utf8mb4'ARRAY') and (represented_months is not null) and (json_type(represented_months) = _utf8mb4'ARRAY') and (json_length(represented_months) > 0) and (assumptions is not null) and (overlap_flags is not null) and (json_type(overlap_flags) = _utf8mb4'ARRAY') and ((source_emissions_tco2e is null) or (source_emissions_tco2e >= 0)) and (((reduction_percent is null) and (reduction_tco2e is null)) or ((reduction_percent is not null) and (reduction_percent between 0 and 100) and (source_emissions_tco2e is not null) and (reduction_tco2e is not null) and (char_length(trim(assumptions)) > 0) and (reduction_tco2e <= source_emissions_tco2e)))) or ((source_binding_type = _utf8mb4'GENERIC') and (action_type = _utf8mb4'DYNAMIC') and (scope = _utf8mb4'GENERAL') and (suggestion_description is not null) and (char_length(trim(suggestion_description)) > 0) and regexp_like(suggestion_description,_utf8mb4'[^[:space:]]') and (source_ref is null) and (source_group is null) and (source_code is null) and (source_method is null) and (calculation_method is null) and (source_target_version is null) and (source_base_year is null) and (source_reporting_period is null) and (emission_months is null) and (represented_months is null) and (assumptions is null) and (reduction_percent is null) and (source_emissions_tco2e is null) and (overlap_flags is null) and (reduction_tco2e is null) and (reduction_basis is null) and (reduction_period_start is null) and (reduction_period_end is null))) is true))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:362`)

**JSON columns**: `emission_months` (shape not documented in schema); `overlap_flags` (shape not documented in schema); `represented_months` (shape not documented in schema); `translations` (shape not documented in schema)

#### `decarbonisation_action_plan_revisions`

Version of a generated action plan and its planning snapshot.

- **Schema source**: `src/db/db-types.ts:576` and DDL `migrations/2026_11_decarbonisation_create_final_schema.sql:326`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE RESTRICT)
- **Deletion**: trigger trg_action_plan_revisions_no_delete guards DELETE (Action plan revision history is append-only) `migrations/2026_11_decarbonisation_create_final_schema.sql:516`; trigger trg_action_plan_revisions_no_delete guards DELETE (Action plan revision history is append-only) `migrations/2026_11_decarbonisation_upgrade_existing.sql:1135`
- **Code access**: named at `src/models/decarbonisation-models/action-plan-items.service.ts:436`, `src/models/decarbonisation-models/target.service.ts:1212`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:577 |
| `created_by` | number | no |  | SQL int | src/db/db-types.ts:578 |
| `event_type` | "ACTIVATED" \| "CONTINUED" \| "FAILED" \| "GENERATED" \| "SELECTION_SAVED" | no |  |  | src/db/db-types.ts:579 |
| `failure_code` | string | yes | NULL | SQL varchar(100) | src/db/db-types.ts:580 |
| `generation_id` | string | no |  | SQL char(36) | src/db/db-types.ts:581 |
| `group_outcomes` | JSON | yes | NULL |  | src/db/db-types.ts:582 |
| `id` | number | no | DB default | SQL bigint unsigned; auto-increment | src/db/db-types.ts:583 |
| `org_id` | number | no |  | SQL int | src/db/db-types.ts:584 |
| `planning_snapshot` | JSON | yes | NULL |  | src/db/db-types.ts:585 |
| `revision` | number | no |  | SQL int unsigned | src/db/db-types.ts:586 |
| `run_status` | "AVAILABLE" \| "PARTIAL" \| "UNAVAILABLE" | yes | NULL |  | src/db/db-types.ts:587 |
| `selected_item_ids` | JSON | yes | NULL |  | src/db/db-types.ts:588 |
| `source_context_fingerprint` | string | yes | NULL | SQL char(64) | src/db/db-types.ts:589 |
| `target_id` | number | no |  | SQL int | src/db/db-types.ts:590 |
| `target_version` | number | no |  | SQL int | src/db/db-types.ts:591 |
| `target_year_contributions` | JSON | yes | NULL |  | src/db/db-types.ts:592 |

**Keys and constraints** (from migrations):

- FK `created_by -> users(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_create_final_schema.sql:326`)
- FK `org_id -> organizations(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_create_final_schema.sql:326`)
- FK `target_id -> decarbonisation_targets(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_create_final_schema.sql:326`)
- PK `PRIMARY KEY (id)` (`migrations/2026_11_decarbonisation_create_final_schema.sql:326`)
- UQ `UNIQUE KEY uq_action_plan_revision (org_id,target_id,generation_id,revision)` (`migrations/2026_11_decarbonisation_create_final_schema.sql:326`)
- CK `CHECK (((planning_snapshot is null) or (json_type(planning_snapshot) = _utf8mb4'ARRAY')))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:326`)
- CK `CHECK (((revision > 0) and (target_version > 0)))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:326`)
- CK `CHECK ((((event_type = _utf8mb4'GENERATED') and (run_status in (_utf8mb4'AVAILABLE',_utf8mb4'PARTIAL')) and (group_outcomes is not null) and (json_type(group_outcomes) = _utf8mb4'ARRAY') and (selected_item_ids is null) and (failure_code is null)) or ((event_type = _utf8mb4'FAILED') and (run_status = _utf8mb4'UNAVAILABLE') and (group_outcomes is not null) and (json_type(group_outcomes) = _utf8mb4'ARRAY') and (selected_item_ids is null) and (failure_code is not null) and (char_length(trim(failure_code)) > 0)) or ((event_type in (_utf8mb4'ACTIVATED',_utf8mb4'SELECTION_SAVED')) and (run_status is null) and (group_outcomes is null) and (selected_item_ids is not null) and (json_type(selected_item_ids) = _utf8mb4'ARRAY') and (failure_code is null)) or ((event_type = _utf8mb4'CONTINUED') and (run_status in (_utf8mb4'AVAILABLE',_utf8mb4'PARTIAL',_utf8mb4'UNAVAILABLE')) and (group_outcomes is not null) and (json_type(group_outcomes) = _utf8mb4'ARRAY') and (selected_item_ids is null) and (failure_code is null))))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:326`)
- CK `CHECK (((source_context_fingerprint is null) or regexp_like(source_context_fingerprint,_utf8mb4'^[0-9a-f]{64}$',_utf8mb4'c')))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:326`)
- CK `CHECK (((target_year_contributions is null) or (json_type(target_year_contributions) = _utf8mb4'ARRAY')))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:326`)

**JSON columns**: `group_outcomes` (shape not documented in schema); `planning_snapshot` (shape not documented in schema); `selected_item_ids` (shape not documented in schema); `target_year_contributions` (shape not documented in schema)

#### `decarbonisation_action_revision_content`

Retired. Content attached to an AI action revision.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1285` renames it to `_retired_decarbonisation_action_revision_content_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_action_scenarios`

Retired. Action scenario with project and source snapshots.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1287` renames it to `_retired_decarbonisation_action_scenarios_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_custom_actions`

Organization-authored action for a target.

- **Schema source**: no interface in main-dev `src/db/db-types.ts`; DDL `migrations/2026_11_decarbonisation_lever_edits.sql:100`
- **Also created by**: `migrations/2026_11_decarbonisation_create_final_schema.sql:473`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id) ON DELETE RESTRICT)
- **Deletion**: soft-delete/lifecycle columns: deleted_at
- **Code access**: named at `src/models/decarbonisation-models/action-plan-items.service.ts:543`, `src/services/decarbonisation/localized-lever.service.ts:16`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `annual_reduction_tco2e` | decimal (string) | no |  | SQL DECIMAL(30,6) | — |
| `created_at` | datetime | no | CURRENT_TIMESTAMP(3) | SQL DATETIME(3) | — |
| `created_by` | number | no |  | SQL INT | — |
| `deleted_at` | datetime | yes |  | SQL DATETIME(3) | — |
| `description` | string | yes |  | SQL VARCHAR(1000) | — |
| `difficulty` | "HIGH" \| "LOW" \| "MEDIUM" | no |  | SQL ENUM | — |
| `id` | number | no | DB default | SQL BIGINT UNSIGNED; auto-increment | — |
| `is_selected` | number | no | 0 | SQL TINYINT(1) | — |
| `org_id` | number | no |  | SQL INT | — |
| `planned_end_date` | datetime | yes |  | SQL DATE | — |
| `planned_start_date` | datetime | yes |  | SQL DATE | — |
| `scope` | "SCOPE_1" \| "SCOPE_2" \| "SCOPE_3" | no |  | SQL ENUM | — |
| `target_id` | number | no |  | SQL INT | — |
| `timeline` | "YEARS_0_2" \| "YEARS_3_5" \| "YEARS_6_10" | no |  | SQL ENUM | — |
| `title` | string | no |  | SQL VARCHAR(100) | — |
| `translations` | JSON | yes |  | SQL JSON | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) | SQL DATETIME(3) | — |
| `updated_by` | number | no |  | SQL INT | — |
| `version` | number | no | 1 | SQL INT UNSIGNED | — |

**Keys and constraints** (from migrations):

- FK `created_by -> users(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_lever_edits.sql:100`)
- FK `org_id -> organizations(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_lever_edits.sql:100`)
- FK `target_id -> decarbonisation_targets(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_lever_edits.sql:100`)
- FK `updated_by -> users(id) ON DELETE RESTRICT` (`migrations/2026_11_decarbonisation_lever_edits.sql:100`)
- PK `PRIMARY KEY (id)` (`migrations/2026_11_decarbonisation_lever_edits.sql:100`)
- CK `CHECK ((((planned_start_date is null) and (planned_end_date is null)) or ((planned_start_date is not null) and (planned_end_date is not null) and (planned_end_date >= planned_start_date))))` (`migrations/2026_11_decarbonisation_lever_edits.sql:100`)
- CK `CHECK ((annual_reduction_tco2e >= 0))` (`migrations/2026_11_decarbonisation_lever_edits.sql:100`)
- CK `CHECK ((char_length(trim(title)) > 0))` (`migrations/2026_11_decarbonisation_lever_edits.sql:100`)

**JSON columns**: `translations` (cached translations of the user text, same shape as `decarbonisation_action_plan_items.translations` per `migrations/2026_11_decarbonisation_lever_edits.sql:17-18`)

#### `decarbonisation_project_assessments`

Retired. Project assessment with inputs, validation and calculation evidence.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1288` renames it to `_retired_decarbonisation_project_assessments_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_readiness_checklists`

Per-user readiness selections for a target version.

- **Schema source**: `src/db/db-types.ts:595` and DDL `migrations/2026_11_decarbonisation_create_final_schema.sql:306`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: DB cascade from parent: target_id -> decarbonisation_targets(id) ON DELETE CASCADE
- **Code access**: named at `src/models/decarbonisation-models/readiness-checklist.server.ts:15`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `org_id` | number | no |  | SQL int | src/db/db-types.ts:596 |
| `revision` | number | no | '1' | SQL int | src/db/db-types.ts:597 |
| `selected_items` | JSON | no |  |  | src/db/db-types.ts:598 |
| `site_id` | number | yes | NULL | SQL int | src/db/db-types.ts:599 |
| `target_id` | number | no |  | SQL int | src/db/db-types.ts:600 |
| `target_version` | number | no |  | SQL int | src/db/db-types.ts:601 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:602 |
| `user_id` | number | no |  | SQL int | src/db/db-types.ts:603 |

**Keys and constraints** (from migrations):

- FK `target_id -> decarbonisation_targets(id) ON DELETE CASCADE` (`migrations/2026_11_decarbonisation_create_final_schema.sql:306`)
- PK `PRIMARY KEY (org_id,user_id,target_id,target_version)` (`migrations/2026_11_decarbonisation_create_final_schema.sql:306`)
- CK `CHECK (((json_type(selected_items) = _utf8mb4'ARRAY') and (json_length(selected_items) <= 10)))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:306`)
- CK `CHECK ((revision > 0))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:306`)

Inferred links without a declared FK: site_id -> sites, user_id -> sa_supplier_users.

**JSON columns**: `selected_items` (shape not documented in schema)

#### `decarbonisation_revisions`

Change history for a decarbonisation entity.

- **Schema source**: `src/db/db-types.ts:606` and DDL `migrations/2026_11_decarbonisation_create_final_schema.sql:233`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/models/decarbonisation-models/revision.repository.ts:42`, `src/models/decarbonisation-models/revision.repository.ts:54`; insertInto `src/models/decarbonisation-models/action-plan-items.service.ts:1513`, `src/models/decarbonisation-models/revision.repository.ts:24`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `actor_name_snapshot` | string | yes | NULL | SQL varchar(255) | src/db/db-types.ts:607 |
| `actor_role_snapshot` | string | yes | NULL | SQL varchar(100) | src/db/db-types.ts:608 |
| `actor_user_id` | number | no |  | SQL int | src/db/db-types.ts:609 |
| `after_snapshot` | JSON | yes | NULL |  | src/db/db-types.ts:610 |
| `before_snapshot` | JSON | yes | NULL |  | src/db/db-types.ts:611 |
| `changed_fields` | JSON | yes | NULL |  | src/db/db-types.ts:612 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:613 |
| `entity_id` | number | no |  | SQL int; Primary key of the mutated entity | src/db/db-types.ts:617 |
| `entity_type` | "ACTION_PLAN" \| "READINESS_ITEM" \| "ROADMAP_ITEM" \| "TARGET" \| "TARGET_GROUP" | no |  |  | src/db/db-types.ts:618 |
| `id` | number | no |  | SQL int; auto-increment | src/db/db-types.ts:619 |
| `operation` | "ARCHIVED" \| "CREATED" \| "RESTORED" \| "UPDATED" | no |  |  | src/db/db-types.ts:620 |
| `org_id` | number | no |  | SQL int; Organization context for tenant scoping | src/db/db-types.ts:624 |
| `site_id` | number | yes | NULL | SQL int; Site context if the entity is site-scoped | src/db/db-types.ts:628 |
| `source` | string | no | DB default |  | src/db/db-types.ts:629 |
| `version` | number | no |  | SQL int; Version of the entity after this change | src/db/db-types.ts:633 |

**Keys and constraints** (from migrations):

- PK `PRIMARY KEY (id)` (`migrations/2026_11_decarbonisation_create_final_schema.sql:233`)

**JSON columns**: `after_snapshot` (shape not documented in schema); `before_snapshot` (shape not documented in schema); `changed_fields` (shape not documented in schema)

#### `decarbonisation_sbti_assessment_checks`

Retired. Actual and required evidence for one target assessment check.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1289` renames it to `_retired_decarbonisation_sbti_assessment_checks_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_sbti_assessments`

Retired. Science-based target assessment and captured evidence.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1290` renames it to `_retired_decarbonisation_sbti_assessments_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_sbti_scope3_evidence`

Retired. Scope 3 evidence history for a target.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1291` renames it to `_retired_decarbonisation_sbti_scope3_evidence_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_selected_actions`

Retired. Action selection, ownership and prior selection.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1292` renames it to `_retired_decarbonisation_selected_actions_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_submission_contexts`

Retired. Submission context history for a target.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1293` renames it to `_retired_decarbonisation_submission_contexts_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_target_baselines`

Retired. Baseline associated with a target.

- **Schema source**: no `CREATE TABLE` in the migration folders; main-dev `src/db/db-types.ts:636` still declares the interface (stale generated types)
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1284` renames it to `_retired_decarbonisation_target_baselines_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_target_group_scopes`

Retired. Scope membership of a target group.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1282` renames it to `_retired_decarbonisation_target_group_scopes_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_target_groups`

Retired. Grouping under a target.

- **Schema source**: no `CREATE TABLE` in the migration folders; main-dev `src/db/db-types.ts:676` still declares the interface (stale generated types)
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1283` renames it to `_retired_decarbonisation_target_groups_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `decarbonisation_targets`

Organization target with baseline and goal settings.

- **Schema source**: `src/db/db-types.ts:694` and DDL `migrations/2026_11_decarbonisation_create_final_schema.sql:261`
- **Later alterations**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:505`, `migrations/2026_11_decarbonisation_upgrade_existing.sql:555`, `migrations/2026_12_05_decarbonisation_widen_target_baseline.sql:21`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/models/decarbonisation-models/target.repository.ts:11`, `src/models/decarbonisation-models/target.repository.ts:24` (+3 more); insertInto `src/models/decarbonisation-models/target.repository.ts:177`; updateTable `src/models/decarbonisation-models/target.repository.ts:205`, `src/models/decarbonisation-models/target.repository.ts:228` (+2 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `base_year` | number | no |  | SQL smallint; Baseline year the reduction is measured from | src/db/db-types.ts:698 |
| `baseline_captured_at` | datetime | no | CURRENT_TIMESTAMP | SQL timestamp; Timestamp when baseline was originally captured | src/db/db-types.ts:702 |
| `baseline_captured_through_month` | number | yes | NULL | SQL tinyint unsigned; Cutoff month (1-12) for provisional baseline | src/db/db-types.ts:706 |
| `baseline_captured_through_year` | number | yes | NULL | SQL smallint unsigned; Cutoff year for provisional baseline | src/db/db-types.ts:710 |
| `baseline_reporting_period` | "CY" \| "FY" | no | DB default | Baseline reporting period: Calendar Year or Financial Year | src/db/db-types.ts:714 |
| `baseline_scope1_emissions` | decimal (string) | yes |  | Scope 1 emissions at baseline in tCO2e; NULL means unavailable; SQL DECIMAL(30,6) | src/db/db-types.ts:718 |
| `baseline_scope2_emissions` | decimal (string) | yes |  | Scope 2 emissions at baseline in tCO2e; NULL means unavailable; SQL DECIMAL(30,6) | src/db/db-types.ts:722 |
| `baseline_scope3_emissions` | decimal (string) | yes |  | Scope 3 emissions at baseline in tCO2e; NULL means unavailable; SQL DECIMAL(30,6) | src/db/db-types.ts:726 |
| `baseline_source_type` | string | no | DB default | Emission factor source selection at baseline | src/db/db-types.ts:730 |
| `baseline_status` | "FINALIZED" \| "PROVISIONAL" | no | DB default | Baseline status: PROVISIONAL or FINALIZED | src/db/db-types.ts:734 |
| `baseline_total_emissions` | decimal (string) | yes |  | Total emissions at baseline in tCO2e; NULL means unavailable; SQL DECIMAL(30,6) | src/db/db-types.ts:738 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP | SQL timestamp | src/db/db-types.ts:739 |
| `created_by` | number | no |  | SQL int; User ID who created the record | src/db/db-types.ts:743 |
| `id` | number | no |  | SQL int; auto-increment | src/db/db-types.ts:744 |
| `name` | string | yes |  | Optional display name for this target | src/db/db-types.ts:748 |
| `org_id` | number | no |  | SQL int; Organization this target belongs to | src/db/db-types.ts:752 |
| `sbti_framework_version` | string | yes |  | SBTi framework version used for a later assessment | src/db/db-types.ts:756 |
| `scenario` | string | yes |  | Optional planning scenario label | src/db/db-types.ts:760 |
| `scope1_2_reduction_pct` | decimal (string) | yes |  | Combined Scope 1+2 target reduction percentage (NULL = not targeted) | src/db/db-types.ts:764 |
| `scope1_reduction_pct` | decimal (string) | yes |  | Separate Scope 1 target reduction percentage (NULL = not targeted) | src/db/db-types.ts:768 |
| `scope2_reduction_pct` | decimal (string) | yes |  | Separate Scope 2 target reduction percentage (NULL = not targeted) | src/db/db-types.ts:772 |
| `scope3_reduction_pct` | decimal (string) | yes |  | Scope 3 target reduction percentage (NULL = not targeted) | src/db/db-types.ts:776 |
| `site_id` | number | yes | NULL | SQL int; NULL = organization-level target, populated = site-level target | src/db/db-types.ts:780 |
| `status` | "ACTIVE" \| "ARCHIVED" \| "DRAFT" | no | DB default | Lifecycle status of the target | src/db/db-types.ts:784 |
| `target_type` | "ABSOLUTE" \| "INTENSITY" | no | DB default | Absolute reduction target or intensity-based | src/db/db-types.ts:788 |
| `target_year` | number | no |  | SQL smallint; Year by which the reduction must be achieved | src/db/db-types.ts:792 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP | SQL timestamp | src/db/db-types.ts:793 |
| `updated_by` | number | yes | NULL | SQL int; User ID who last updated the record | src/db/db-types.ts:797 |
| `version` | number | no | '1' | SQL int; Incremented on every write for optimistic locking | src/db/db-types.ts:801 |

**Keys and constraints** (from migrations):

- PK `PRIMARY KEY (id)` (`migrations/2026_11_decarbonisation_create_final_schema.sql:261`)
- CK `CHECK (((scope1_2_reduction_pct is not null) or (scope1_reduction_pct is not null) or (scope2_reduction_pct is not null) or (scope3_reduction_pct is not null)))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:261`)
- CK `CHECK (((baseline_captured_through_month is null) or (baseline_captured_through_month between 1 and 12)))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:261`)
- CK `CHECK (((scope1_2_reduction_pct is null) or ((scope1_reduction_pct is null) and (scope2_reduction_pct is null))))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:261`)
- CK `CHECK (((baseline_status = _utf8mb4'FINALIZED') or ((baseline_captured_through_year is not null) and (baseline_captured_through_month is not null))))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:261`)
- CK `CHECK ((((scope1_2_reduction_pct is null) or (scope1_2_reduction_pct between 0.000 and 100.000)) and ((scope1_reduction_pct is null) or (scope1_reduction_pct between 0.000 and 100.000)) and ((scope2_reduction_pct is null) or (scope2_reduction_pct between 0.000 and 100.000)) and ((scope3_reduction_pct is null) or (scope3_reduction_pct between 0.000 and 100.000))))` (`migrations/2026_11_decarbonisation_create_final_schema.sql:261`)

### Supplier assessment

#### `sa_actions`

Supplier corrective action linked to an assessment and question.

- **Schema source**: `src/db/db-types.ts:1847` and DDL `migrations/2026_10_create_supplier_assessment.sql:206`, `migrations/supplier-assessment/13_sa_actions.sql:3`
- **Later alterations**: `migrations/2026_11_20_supplier_translations.sql:23`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/models/supplier-models/Actions.ts:51`, `src/models/supplier-models/Actions.ts:133` (+3 more); insertInto `src/models/supplier-models/Actions.ts:149`; updateTable `src/models/supplier-models/Actions.ts:219`, `src/models/supplier-models/Actions.ts:245` (+3 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `action_text` | string | no |  | SQL text | src/db/db-types.ts:1848 |
| `assessment_id` | number | no |  | SQL int | src/db/db-types.ts:1849 |
| `closed_at` | datetime | yes | NULL |  | src/db/db-types.ts:1850 |
| `closed_by` | number | yes | NULL | SQL int | src/db/db-types.ts:1851 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1852 |
| `created_by` | number | no |  | SQL int | src/db/db-types.ts:1853 |
| `due_date` | datetime | no |  |  | src/db/db-types.ts:1854 |
| `extension_days` | number | yes | NULL | SQL tinyint | src/db/db-types.ts:1855 |
| `extension_reason` | string | yes |  | SQL text | src/db/db-types.ts:1856 |
| `extension_status` | "approved" \| "declined" \| "pending" | yes | NULL |  | src/db/db-types.ts:1857 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:1858 |
| `org_id` | number | no |  | SQL int | src/db/db-types.ts:1859 |
| `question_id` | number | no |  | SQL int | src/db/db-types.ts:1860 |
| `responded_at` | datetime | yes | NULL |  | src/db/db-types.ts:1861 |
| `response_comment` | string | yes |  | SQL text | src/db/db-types.ts:1862 |
| `review_note` | string | yes |  | SQL text | src/db/db-types.ts:1863 |
| `severity` | "critical" \| "major" \| "minor" | no |  |  | src/db/db-types.ts:1864 |
| `status` | "closed" \| "evidence_submitted" \| "open" \| "reopened" | no | 'open' |  | src/db/db-types.ts:1865 |
| `translations` | JSON | yes | NULL |  | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1866 |

**Keys and constraints** (from migrations):

- FK `assessment_id -> sa_assessments(id)` (`migrations/2026_10_create_supplier_assessment.sql:206`, `migrations/supplier-assessment/13_sa_actions.sql:3`)
- FK `question_id -> sa_questions(id)` (`migrations/2026_10_create_supplier_assessment.sql:206`, `migrations/supplier-assessment/13_sa_actions.sql:3`)
- UQ `UNIQUE KEY uq_sa_actions (assessment_id, question_id)` (`migrations/2026_10_create_supplier_assessment.sql:206`)
- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:206`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/13_sa_actions.sql:3`)
- UQ `UNIQUE KEY uq_sa_actions (assessment_id,question_id)` (`migrations/supplier-assessment/13_sa_actions.sql:3`)

**JSON columns**: `translations` (shape not documented in schema)

#### `sa_answers`

Supplier response with selected options or grid answers.

- **Schema source**: `src/db/db-types.ts:1869` and DDL `migrations/2026_10_create_supplier_assessment.sql:188`, `migrations/supplier-assessment/12_sa_answers.sql:3`
- **Later alterations**: `migrations/2026_10_25_supplier_question_types.sql:14`, `migrations/2026_10_25_supplier_question_types.sql:20`, `migrations/2026_11_20_supplier_translations.sql:22`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/supplier-portal/assessments/[ref]/submit/route.ts:28`, `src/models/supplier-models/Actions.ts:138` (+4 more); insertInto `src/models/supplier-models/Assessments.ts:272`, `src/models/supplier-models/Files.ts:85`; updateTable `src/models/supplier-models/Actions.ts:210`, `src/models/supplier-models/Assessments.ts:324` (+1 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `assessment_id` | number | no |  | SQL int | src/db/db-types.ts:1870 |
| `comment` | string | yes |  | SQL text | src/db/db-types.ts:1871 |
| `grid_answers` | JSON | yes | NULL |  | src/db/db-types.ts:1872 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:1873 |
| `option_id` | number | yes | NULL | SQL int | src/db/db-types.ts:1874 |
| `option_ids` | JSON | yes | NULL |  | src/db/db-types.ts:1875 |
| `org_id` | number | no |  | SQL int | src/db/db-types.ts:1876 |
| `question_id` | number | no |  | SQL int | src/db/db-types.ts:1877 |
| `review_note` | string | yes |  | SQL text | src/db/db-types.ts:1878 |
| `translations` | JSON | yes | NULL |  | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1879 |
| `value_number` | decimal (string) | yes | NULL | SQL decimal(18,4) | src/db/db-types.ts:1880 |
| `value_text` | string | yes |  | SQL text | src/db/db-types.ts:1881 |
| `verdict` | "accept" \| "partial" \| "reject" | yes | NULL |  | src/db/db-types.ts:1882 |

**Keys and constraints** (from migrations):

- FK `assessment_id -> sa_assessments(id)` (`migrations/2026_10_create_supplier_assessment.sql:188`, `migrations/supplier-assessment/12_sa_answers.sql:3`)
- FK `question_id -> sa_questions(id)` (`migrations/2026_10_create_supplier_assessment.sql:188`)
- FK `option_id -> sa_question_options(id)` (`migrations/2026_10_create_supplier_assessment.sql:188`)
- UQ `UNIQUE KEY uq_sa_answers (assessment_id, question_id)` (`migrations/2026_10_create_supplier_assessment.sql:188`)
- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:188`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/12_sa_answers.sql:3`)
- UQ `UNIQUE KEY uq_sa_answers (assessment_id,question_id)` (`migrations/supplier-assessment/12_sa_answers.sql:3`)

**JSON columns**: `grid_answers` (shape not documented in schema); `option_ids` (shape not documented in schema); `translations` (shape not documented in schema)

#### `sa_assessments`

Supplier assessment and scores for a campaign and questionnaire.

- **Schema source**: `src/db/db-types.ts:1885` and DDL `migrations/2026_10_create_supplier_assessment.sql:153`, `migrations/supplier-assessment/11_sa_assessments.sql:3`
- **Later alterations**: `migrations/2026_10_25_supplier_question_types.sql:26`, `migrations/2026_10_28_supplier_baseline_score.sql:2`, `migrations/2026_10_29_supplier_pillars.sql:26`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id))
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/(user)/supplier-assessment/send/page.tsx:13`, `src/app/api/supplier-assessment/suppliers/[ref]/resend-login/route.ts:21` (+11 more); insertInto `src/models/supplier-models/Campaigns.ts:133`; updateTable `src/models/supplier-models/Actions.ts:163`, `src/models/supplier-models/Actions.ts:171` (+6 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `answered_count` | number | no | '0' |  | src/db/db-types.ts:1886 |
| `auto_score` | decimal (string) | yes | NULL | SQL decimal(5,2) | src/db/db-types.ts:1887 |
| `band` | string | yes | NULL | SQL varchar(30) | src/db/db-types.ts:1888 |
| `baseline_score` | decimal (string) | yes | NULL | SQL decimal(5,2) | src/db/db-types.ts:1896 |
| `campaign_id` | number | no |  | SQL int | src/db/db-types.ts:1889 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1890 |
| `due_date` | datetime | no |  |  | src/db/db-types.ts:1891 |
| `gap_codes` | JSON | yes | NULL |  | src/db/db-types.ts:1892 |
| `gap_count` | number | yes | NULL |  | src/db/db-types.ts:1893 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:1894 |
| `org_id` | number | no |  | SQL int | src/db/db-types.ts:1895 |
| `pillar_scores` | JSON | yes | NULL |  | src/db/db-types.ts:1897 |
| `pillar_weights` | JSON | yes | NULL |  | src/db/db-types.ts:1898 |
| `question_count` | number | no |  |  | src/db/db-types.ts:1899 |
| `questionnaire_id` | number | no |  | SQL int | src/db/db-types.ts:1900 |
| `red_flag_level` | "critical" \| "major" | yes | NULL |  | src/db/db-types.ts:1901 |
| `reviewed_at` | datetime | yes | NULL |  | src/db/db-types.ts:1902 |
| `reviewed_by` | number | yes | NULL | SQL int | src/db/db-types.ts:1903 |
| `started_at` | datetime | yes | NULL |  | src/db/db-types.ts:1904 |
| `status` | "action_plan_sent" \| "closed" \| "in_progress" \| "invited" \| "submitted" | no | 'invited' |  | src/db/db-types.ts:1905 |
| `submitted_at` | datetime | yes | NULL |  | src/db/db-types.ts:1906 |
| `supplier_id` | number | no |  | SQL int | src/db/db-types.ts:1907 |
| `theme_scores` | JSON | yes | NULL |  | src/db/db-types.ts:1908 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1909 |
| `validated_score` | decimal (string) | yes | NULL | SQL decimal(5,2) | src/db/db-types.ts:1910 |

**Keys and constraints** (from migrations):

- FK `org_id -> organizations(id)` (`migrations/2026_10_create_supplier_assessment.sql:153`, `migrations/supplier-assessment/11_sa_assessments.sql:3`)
- FK `supplier_id -> sa_suppliers(id)` (`migrations/2026_10_create_supplier_assessment.sql:153`, `migrations/supplier-assessment/11_sa_assessments.sql:3`)
- FK `campaign_id -> sa_campaigns(id)` (`migrations/2026_10_create_supplier_assessment.sql:153`, `migrations/supplier-assessment/11_sa_assessments.sql:3`)
- FK `questionnaire_id -> sa_questionnaires(id)` (`migrations/2026_10_create_supplier_assessment.sql:153`, `migrations/supplier-assessment/11_sa_assessments.sql:3`)
- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:153`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/11_sa_assessments.sql:3`)

**JSON columns**: `gap_codes` (shape not documented in schema); `pillar_scores` (shape not documented in schema); `pillar_weights` (shape not documented in schema); `theme_scores` (shape not documented in schema)

#### `sa_campaigns`

Supplier invitation campaign for a questionnaire.

- **Schema source**: `src/db/db-types.ts:1913` and DDL `migrations/2026_10_create_supplier_assessment.sql:137`, `migrations/supplier-assessment/10_sa_campaigns.sql:3`
- **Later alterations**: `migrations/2026_11_20_supplier_translations.sql:24`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id))
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/supplier-assessment/campaigns/[ref]/remind/route.ts:16`, `src/models/supplier-models/Campaigns.ts:73` (+4 more); insertInto `src/models/supplier-models/Campaigns.ts:79`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1914 |
| `created_by` | number | no |  | SQL int | src/db/db-types.ts:1915 |
| `due_date` | datetime | no |  |  | src/db/db-types.ts:1916 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:1917 |
| `message` | string | yes |  | SQL text | src/db/db-types.ts:1918 |
| `name` | string | no |  | SQL varchar(255) | src/db/db-types.ts:1919 |
| `org_id` | number | no |  | SQL int | src/db/db-types.ts:1920 |
| `questionnaire_id` | number | no |  | SQL int | src/db/db-types.ts:1921 |
| `translations` | JSON | yes | NULL |  | — |

**Keys and constraints** (from migrations):

- FK `org_id -> organizations(id)` (`migrations/2026_10_create_supplier_assessment.sql:137`, `migrations/supplier-assessment/10_sa_campaigns.sql:3`)
- FK `questionnaire_id -> sa_questionnaires(id)` (`migrations/2026_10_create_supplier_assessment.sql:137`, `migrations/supplier-assessment/10_sa_campaigns.sql:3`)
- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:137`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/10_sa_campaigns.sql:3`)

**JSON columns**: `translations` (shape not documented in schema)

#### `sa_files`

Supplier evidence associated with an answer or action.

- **Schema source**: `src/db/db-types.ts:1924` and DDL `migrations/2026_10_create_supplier_assessment.sql:233`, `migrations/supplier-assessment/14_sa_files.sql:3`
- **Later alterations**: `migrations/2026_10_27_supplier_evidence_row.sql:3`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: hard DELETE in code: `src/models/supplier-models/Files.ts:139`, `src/models/supplier-models/Files.ts:156`
- **Code access**: selectFrom `src/models/supplier-models/Actions.ts:73`, `src/models/supplier-models/Assessments.ts:95` (+2 more); insertInto `src/models/supplier-models/Files.ts:96`, `src/models/supplier-models/Files.ts:117`; deleteFrom `src/models/supplier-models/Files.ts:139`, `src/models/supplier-models/Files.ts:156`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `action_id` | number | yes | NULL | SQL int | src/db/db-types.ts:1925 |
| `answer_id` | number | yes | NULL | SQL int | src/db/db-types.ts:1926 |
| `assessment_id` | number | no |  | SQL int | src/db/db-types.ts:1927 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1928 |
| `file_key` | string | no |  | SQL varchar(500) | src/db/db-types.ts:1929 |
| `file_name` | string | no |  | SQL varchar(255) | src/db/db-types.ts:1930 |
| `file_size` | number | no |  | SQL int unsigned | src/db/db-types.ts:1931 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:1932 |
| `org_id` | number | no |  | SQL int | src/db/db-types.ts:1933 |
| `row_id` | number | yes | NULL |  | src/db/db-types.ts:1934 |
| `uploaded_by` | number | no |  | SQL int | src/db/db-types.ts:1935 |

**Keys and constraints** (from migrations):

- FK `assessment_id -> sa_assessments(id)` (`migrations/2026_10_create_supplier_assessment.sql:233`, `migrations/supplier-assessment/14_sa_files.sql:3`)
- FK `answer_id -> sa_answers(id)` (`migrations/2026_10_create_supplier_assessment.sql:233`, `migrations/supplier-assessment/14_sa_files.sql:3`)
- FK `action_id -> sa_actions(id)` (`migrations/2026_10_create_supplier_assessment.sql:233`, `migrations/supplier-assessment/14_sa_files.sql:3`)
- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:233`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/14_sa_files.sql:3`)

#### `sa_org_suppliers`

Organization to supplier relationship.

- **Schema source**: `src/db/db-types.ts:1938` and DDL `migrations/2026_10_create_supplier_assessment.sql:28`, `migrations/supplier-assessment/08_sa_org_suppliers.sql:3`
- **Org scope**: direct column org_id (FK: org_id -> organizations(id))
- **Deletion**: soft-delete/lifecycle columns: is_deleted
- **Code access**: selectFrom `src/models/supplier-models/Actions.ts:96`, `src/models/supplier-models/Campaigns.ts:63` (+8 more); insertInto `src/models/supplier-models/Suppliers.ts:177`; updateTable `src/models/supplier-models/Campaigns.ts:111`, `src/models/supplier-models/SupplierPortal.ts:43` (+3 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `annual_spend` | decimal (string) | yes | NULL | SQL decimal(18,2) | src/db/db-types.ts:1939 |
| `category` | string | no |  | SQL varchar(100) | src/db/db-types.ts:1940 |
| `certifications` | string | yes | NULL | SQL varchar(500) | src/db/db-types.ts:1941 |
| `consent_at` | datetime | yes | NULL |  | src/db/db-types.ts:1942 |
| `contact_email` | string | no |  | SQL varchar(255) | src/db/db-types.ts:1943 |
| `contact_name` | string | no |  | SQL varchar(255) | src/db/db-types.ts:1944 |
| `contact_phone` | string | yes | NULL | SQL varchar(50) | src/db/db-types.ts:1945 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1946 |
| `created_by` | number | yes | NULL | SQL int | src/db/db-types.ts:1947 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:1948 |
| `is_deleted` | number | no | '0' | SQL tinyint | src/db/db-types.ts:1949 |
| `notes` | string | yes |  | SQL text | src/db/db-types.ts:1950 |
| `org_id` | number | no |  | SQL int | src/db/db-types.ts:1951 |
| `products` | string | yes | NULL | SQL varchar(500) | src/db/db-types.ts:1952 |
| `risk` | "high" \| "low" \| "medium" | no |  |  | src/db/db-types.ts:1953 |
| `supplier_id` | number | no |  | SQL int | src/db/db-types.ts:1954 |
| `tier` | "tier_1" \| "tier_2" | yes | NULL |  | src/db/db-types.ts:1955 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1956 |

**Keys and constraints** (from migrations):

- FK `org_id -> organizations(id)` (`migrations/2026_10_create_supplier_assessment.sql:28`, `migrations/supplier-assessment/08_sa_org_suppliers.sql:3`)
- FK `supplier_id -> sa_suppliers(id)` (`migrations/2026_10_create_supplier_assessment.sql:28`, `migrations/supplier-assessment/08_sa_org_suppliers.sql:3`)
- UQ `UNIQUE KEY uq_sa_org_suppliers (org_id, supplier_id)` (`migrations/2026_10_create_supplier_assessment.sql:28`)
- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:28`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/08_sa_org_suppliers.sql:3`)
- UQ `UNIQUE KEY uq_sa_org_suppliers (org_id,supplier_id)` (`migrations/supplier-assessment/08_sa_org_suppliers.sql:3`)

#### `sa_pillars`

Supplier questionnaire pillar.

- **Schema source**: `src/db/db-types.ts:2051` and DDL `migrations/2026_10_29_supplier_pillars.sql:2`, `migrations/supplier-assessment/01_sa_pillars.sql:3`
- **Later alterations**: `migrations/2026_11_20_supplier_translations.sql:9`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/admin/supplier-assessment/pillars/[ref]/route.ts:21`, `src/models/supplier-models/Pillars.ts:12` (+3 more); updateTable `src/models/supplier-models/Pillars.ts:31`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `code` | string | no |  | SQL char(1) | src/db/db-types.ts:2052 |
| `id` | number | no |  | SQL tinyint unsigned | src/db/db-types.ts:2053 |
| `name` | string | no |  | SQL varchar(50) | src/db/db-types.ts:2054 |
| `sort_order` | number | no |  | SQL tinyint unsigned | src/db/db-types.ts:2055 |
| `translations` | JSON | yes | NULL |  | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:2056 |
| `updated_by` | number | yes | NULL | SQL int | src/db/db-types.ts:2057 |
| `weight` | number | no |  | SQL tinyint unsigned | src/db/db-types.ts:2058 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uq_sa_pillars_code (code)` (`migrations/2026_10_29_supplier_pillars.sql:2`, `migrations/supplier-assessment/01_sa_pillars.sql:3`)
- PK `primary key (id)` (`migrations/2026_10_29_supplier_pillars.sql:2`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/01_sa_pillars.sql:3`)

**JSON columns**: `translations` (shape not documented in schema)

#### `sa_question_options`

Answer option for a supplier question.

- **Schema source**: `src/db/db-types.ts:1979` and DDL `migrations/2026_10_create_supplier_assessment.sql:98`, `migrations/supplier-assessment/04_sa_question_options.sql:3`
- **Later alterations**: `migrations/2026_11_20_supplier_translations.sql:7`
- **Org scope**: no org column; reaches an organization through question_id -> sa_questionnaire_questions (inferred from column names)
- **Deletion**: hard DELETE in code: `src/models/supplier-models/Questions.ts:449`
- **Code access**: selectFrom `src/models/supplier-models/Questionnaires.ts:73`, `src/models/supplier-models/Questions.ts:121` (+2 more); insertInto `src/models/supplier-models/Questions.ts:382`, `src/models/supplier-models/Questions.ts:459`; updateTable `src/models/supplier-models/Questions.ts:457`, `scripts/seed-supplier-translations.ts:65` (+1 more); deleteFrom `src/models/supplier-models/Questions.ts:449`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:1980 |
| `label` | string | no |  | SQL varchar(255) | src/db/db-types.ts:1981 |
| `meaning` | string | yes |  | SQL text | src/db/db-types.ts:1982 |
| `points` | decimal (string) | yes | NULL | SQL decimal(4,1) | src/db/db-types.ts:1983 |
| `question_id` | number | no |  | SQL int | src/db/db-types.ts:1984 |
| `red_flag` | "critical" \| "major" | yes | NULL |  | src/db/db-types.ts:1985 |
| `sort_order` | number | no | '0' |  | src/db/db-types.ts:1986 |
| `translations` | JSON | yes | NULL |  | — |

**Keys and constraints** (from migrations):

- FK `question_id -> sa_questions(id)` (`migrations/2026_10_create_supplier_assessment.sql:98`, `migrations/supplier-assessment/04_sa_question_options.sql:3`)
- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:98`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/04_sa_question_options.sql:3`)

**JSON columns**: `translations` (shape not documented in schema)

#### `sa_questionnaire_questions`

Question membership in a questionnaire.

- **Schema source**: `src/db/db-types.ts:1959` and DDL `migrations/2026_10_create_supplier_assessment.sql:126`, `migrations/supplier-assessment/06_sa_questionnaire_questions.sql:3`
- **Org scope**: no org column; reaches an organization through question_id -> sa_questions, questionnaire_id -> sa_questionnaires (inferred from column names)
- **Deletion**: hard DELETE in code: `src/models/supplier-models/Questionnaires.ts:181`
- **Code access**: selectFrom `src/app/admin/supplier-assessment/client-question-creation/[orgId]/page.tsx:20`, `src/app/admin/supplier-assessment/question-bank/page.tsx:13` (+5 more); insertInto `src/models/supplier-models/Questionnaires.ts:183`; deleteFrom `src/models/supplier-models/Questionnaires.ts:181`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `question_id` | number | no |  | SQL int | src/db/db-types.ts:1960 |
| `questionnaire_id` | number | no |  | SQL int | src/db/db-types.ts:1961 |
| `sort_order` | number | no | '0' |  | src/db/db-types.ts:1962 |

**Keys and constraints** (from migrations):

- FK `questionnaire_id -> sa_questionnaires(id)` (`migrations/2026_10_create_supplier_assessment.sql:126`, `migrations/supplier-assessment/06_sa_questionnaire_questions.sql:3`)
- FK `question_id -> sa_questions(id)` (`migrations/2026_10_create_supplier_assessment.sql:126`, `migrations/supplier-assessment/06_sa_questionnaire_questions.sql:3`)
- PK `PRIMARY KEY (questionnaire_id, question_id)` (`migrations/2026_10_create_supplier_assessment.sql:126`)
- PK `PRIMARY KEY (questionnaire_id,question_id)` (`migrations/supplier-assessment/06_sa_questionnaire_questions.sql:3`)

#### `sa_questionnaires`

Supplier questionnaire.

- **Schema source**: `src/db/db-types.ts:1965` and DDL `migrations/2026_10_create_supplier_assessment.sql:111`, `migrations/supplier-assessment/05_sa_questionnaires.sql:3`
- **Later alterations**: `migrations/2026_11_20_supplier_translations.sql:12`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: is_active
- **Code access**: selectFrom `src/app/api/supplier-assessment/campaigns/route.ts:37`, `src/lib/supplier-assessment/translation.ts:218` (+6 more); insertInto `src/models/supplier-models/Questionnaires.ts:194`; updateTable `src/models/supplier-models/Questionnaires.ts:224`, `src/models/supplier-models/Questionnaires.ts:253`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `code` | string | yes | NULL | SQL varchar(30) | src/db/db-types.ts:1966 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1967 |
| `created_by` | number | yes | NULL | SQL int | src/db/db-types.ts:1968 |
| `description` | string | yes |  | SQL text | src/db/db-types.ts:1969 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:1970 |
| `is_active` | number | no | '1' | SQL tinyint | src/db/db-types.ts:1971 |
| `name` | string | no |  | SQL varchar(255) | src/db/db-types.ts:1972 |
| `org_id` | number | no | '0' | SQL int | src/db/db-types.ts:1973 |
| `source` | "built" \| "growlity" \| "uploaded" | no |  |  | src/db/db-types.ts:1974 |
| `source_locale` | string | no | 'en' | SQL char(2) | — |
| `translated_hash` | string | yes | NULL | SQL char(64) | — |
| `translations` | JSON | yes | NULL |  | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:1975 |
| `updated_by` | number | yes | NULL | SQL int | src/db/db-types.ts:1976 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:111`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/05_sa_questionnaires.sql:3`)

**JSON columns**: `translations` (shape not documented in schema)

#### `sa_questions`

Supplier question, evidence and conditional display settings.

- **Schema source**: `src/db/db-types.ts:1989` and DDL `migrations/2026_10_create_supplier_assessment.sql:70`, `migrations/supplier-assessment/03_sa_questions.sql:3`
- **Later alterations**: `migrations/2026_10_25_supplier_question_types.sql:3`, `migrations/2026_10_26_supplier_required_level.sql:2`, `migrations/2026_10_30_supplier_evidence_documents.sql:5`, `migrations/2026_11_20_supplier_translations.sql:6`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: is_active
- **Code access**: selectFrom `src/app/admin/supplier-assessment/client-questions/page.tsx:15`, `src/app/admin/supplier-assessment/themes/page.tsx:13` (+15 more); insertInto `src/models/supplier-models/Questions.ts:366`; updateTable `src/models/supplier-models/Questions.ts:436`, `src/models/supplier-models/Questions.ts:467` (+2 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `code` | string | no |  | SQL varchar(30) | src/db/db-types.ts:1990 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:1991 |
| `created_by` | number | yes | NULL | SQL int | src/db/db-types.ts:1992 |
| `documents` | JSON | yes | NULL |  | src/db/db-types.ts:1993 |
| `evidence_example` | string | yes | NULL | SQL varchar(255) | src/db/db-types.ts:1994 |
| `evidence_required` | number | no | '0' | SQL tinyint | src/db/db-types.ts:1995 |
| `fix` | string | yes |  | SQL text | src/db/db-types.ts:1996 |
| `guidance` | string | yes |  | SQL text | src/db/db-types.ts:1997 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:1998 |
| `is_active` | number | no | '1' | SQL tinyint | src/db/db-types.ts:1999 |
| `org_id` | number | no | '0' | SQL int | src/db/db-types.ts:2000 |
| `refs` | JSON | yes | NULL |  | src/db/db-types.ts:2001 |
| `required_level` | number | no | '2' | SQL tinyint | src/db/db-types.ts:2002 |
| `rows` | JSON | yes | NULL |  | src/db/db-types.ts:2003 |
| `service_key` | string | yes | NULL | SQL varchar(30) | src/db/db-types.ts:2004 |
| `show_if_option_id` | number | yes | NULL | SQL int | src/db/db-types.ts:2005 |
| `show_if_question_id` | number | yes | NULL | SQL int | src/db/db-types.ts:2006 |
| `show_if_row_id` | number | yes | NULL |  | src/db/db-types.ts:2007 |
| `sort_order` | number | no | '0' |  | src/db/db-types.ts:2008 |
| `source_question_id` | number | yes | NULL | SQL int | src/db/db-types.ts:2009 |
| `text` | string | no |  | SQL text | src/db/db-types.ts:2010 |
| `theme_id` | number | no |  | SQL int | src/db/db-types.ts:2011 |
| `tier` | "custom" \| "screening" \| "standard" | no |  |  | src/db/db-types.ts:2012 |
| `translations` | JSON | yes | NULL |  | — |
| `type` | "choice" \| "grid" \| "multi" \| "number" \| "text" | no | 'choice' |  | src/db/db-types.ts:2013 |
| `unit` | string | yes | NULL | SQL varchar(50) | src/db/db-types.ts:2014 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:2015 |
| `updated_by` | number | yes | NULL | SQL int | src/db/db-types.ts:2016 |
| `why` | string | yes |  | SQL text | src/db/db-types.ts:2017 |

**Keys and constraints** (from migrations):

- FK `theme_id -> sa_themes(id)` (`migrations/2026_10_create_supplier_assessment.sql:70`, `migrations/supplier-assessment/03_sa_questions.sql:3`)
- UQ `UNIQUE KEY uq_sa_questions_code (org_id, code)` (`migrations/2026_10_create_supplier_assessment.sql:70`)
- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:70`)
- FK `show_if_question_id -> sa_questions(id)` (`migrations/supplier-assessment/03_sa_questions.sql:3`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/03_sa_questions.sql:3`)
- UQ `UNIQUE KEY uq_sa_questions_code (org_id,code)` (`migrations/supplier-assessment/03_sa_questions.sql:3`)

**JSON columns**: `documents` (shape not documented in schema); `refs` (shape not documented in schema); `rows` (shape not documented in schema); `translations` (shape not documented in schema)

#### `sa_supplier_users`

User membership of a supplier.

- **Schema source**: `src/db/db-types.ts:2031` and DDL `migrations/2026_10_create_supplier_assessment.sql:17`, `migrations/supplier-assessment/09_sa_supplier_users.sql:3`
- **Later alterations**: `migrations/2026_11_20_supplier_translations.sql:18`
- **Org scope**: no org column; reaches an organization through supplier_id -> sa_suppliers, user_id -> users (inferred from column names)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/lib/supplier-assessment/emails.ts:235`, `src/models/supplier-models/Campaigns.ts:104` (+3 more); insertInto `src/models/supplier-models/Campaigns.ts:53`; updateTable `src/app/api/supplier-portal/locale/route.ts:18`, `src/models/supplier-models/SupplierPortal.ts:61`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:2032 |
| `locale` | string | yes | NULL | SQL char(2) | — |
| `password_set_at` | datetime | yes | NULL |  | src/db/db-types.ts:2033 |
| `supplier_id` | number | no |  | SQL int | src/db/db-types.ts:2034 |
| `user_id` | number | no |  | SQL int | src/db/db-types.ts:2035 |

**Keys and constraints** (from migrations):

- FK `user_id -> users(id)` (`migrations/2026_10_create_supplier_assessment.sql:17`, `migrations/supplier-assessment/09_sa_supplier_users.sql:3`)
- FK `supplier_id -> sa_suppliers(id)` (`migrations/2026_10_create_supplier_assessment.sql:17`, `migrations/supplier-assessment/09_sa_supplier_users.sql:3`)
- PK `primary key (user_id)` (`migrations/2026_10_create_supplier_assessment.sql:17`)
- PK `PRIMARY KEY (user_id)` (`migrations/supplier-assessment/09_sa_supplier_users.sql:3`)

#### `sa_suppliers`

Supplier master record.

- **Schema source**: `src/db/db-types.ts:2020` and DDL `migrations/2026_10_create_supplier_assessment.sql:4`, `migrations/supplier-assessment/07_sa_suppliers.sql:3`
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/(supplier)/supplier/(portal)/layout.tsx:18`, `src/models/supplier-models/Suppliers.ts:107`; insertInto `src/models/supplier-models/Suppliers.ts:156`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `city` | string | yes | NULL | SQL varchar(150) | src/db/db-types.ts:2021 |
| `country` | string | no |  | SQL varchar(100) | src/db/db-types.ts:2022 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:2023 |
| `created_by` | number | yes | NULL | SQL int | src/db/db-types.ts:2024 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:2025 |
| `name` | string | no |  | SQL varchar(255) | src/db/db-types.ts:2026 |
| `registration_no` | string | no |  | SQL varchar(100) | src/db/db-types.ts:2027 |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:2028 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uq_sa_suppliers_reg (registration_no, country)` (`migrations/2026_10_create_supplier_assessment.sql:4`)
- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:4`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/07_sa_suppliers.sql:3`)
- UQ `UNIQUE KEY uq_sa_suppliers_reg (registration_no,country)` (`migrations/supplier-assessment/07_sa_suppliers.sql:3`)

#### `sa_themes`

Theme under a supplier pillar.

- **Schema source**: `src/db/db-types.ts:2038` and DDL `migrations/2026_10_create_supplier_assessment.sql:54`, `migrations/supplier-assessment/02_sa_themes.sql:3`
- **Later alterations**: `migrations/2026_10_29_supplier_pillars.sql:18`, `migrations/2026_10_29_supplier_pillars.sql:20`, `migrations/2026_11_20_supplier_translations.sql:8`
- **Org scope**: no org column; reaches an organization through pillar_id -> sa_pillars (inferred from column names)
- **Deletion**: soft-delete/lifecycle columns: is_active
- **Code access**: selectFrom `src/app/api/admin/supplier-assessment/themes/[ref]/route.ts:29`, `src/models/supplier-models/Themes.ts:17` (+3 more); insertInto `src/models/supplier-models/Themes.ts:46`; updateTable `src/models/supplier-models/Themes.ts:58`, `src/models/supplier-models/Themes.ts:66`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `code` | string | no |  | SQL varchar(10) | src/db/db-types.ts:2039 |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | src/db/db-types.ts:2040 |
| `created_by` | number | yes | NULL | SQL int | src/db/db-types.ts:2041 |
| `id` | number | no | DB default | SQL int; auto-increment | src/db/db-types.ts:2042 |
| `is_active` | number | no | '1' | SQL tinyint | src/db/db-types.ts:2043 |
| `name` | string | no |  | SQL varchar(100) | src/db/db-types.ts:2044 |
| `pillar_id` | number | no |  | SQL tinyint unsigned | src/db/db-types.ts:2045 |
| `sort_order` | number | no | '0' |  | src/db/db-types.ts:2046 |
| `translations` | JSON | yes | NULL |  | — |
| `updated_at` | datetime | no | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:2047 |
| `updated_by` | number | yes | NULL | SQL int | src/db/db-types.ts:2048 |

**Keys and constraints** (from migrations):

- UQ `UNIQUE KEY uq_sa_themes_code (code)` (`migrations/2026_10_create_supplier_assessment.sql:54`, `migrations/supplier-assessment/02_sa_themes.sql:3`)
- PK `primary key (id)` (`migrations/2026_10_create_supplier_assessment.sql:54`)
- FK `pillar_id -> sa_pillars(id)` (`migrations/supplier-assessment/02_sa_themes.sql:3`)
- PK `PRIMARY KEY (id)` (`migrations/supplier-assessment/02_sa_themes.sql:3`)

**JSON columns**: `translations` (shape not documented in schema)

#### `sa_translation_jobs`

Translation task for a supplier entity.

- **Schema source**: no interface in main-dev `src/db/db-types.ts` (columns from the DDL and the older generated file) and DDL `migrations/2026_11_20_supplier_translations.sql:28`, `migrations/supplier-assessment/15_sa_translation_jobs.sql:3`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: hard DELETE in code: `src/lib/supplier-assessment/translation.ts:375`, `src/lib/supplier-assessment/translation.ts:399`
- **Code access**: selectFrom `src/lib/supplier-assessment/translation.ts:305`, `src/lib/supplier-assessment/translation.ts:387`; insertInto `src/lib/supplier-assessment/translation.ts:280`; updateTable `src/lib/supplier-assessment/translation.ts:378`; deleteFrom `src/lib/supplier-assessment/translation.ts:375`, `src/lib/supplier-assessment/translation.ts:399`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `attempts` | number | no | '0' | SQL tinyint unsigned | — |
| `created_at` | datetime | no | CURRENT_TIMESTAMP |  | — |
| `entity` | "action" \| "answer" \| "campaign" | no |  |  | — |
| `entity_id` | number | no |  | SQL int | — |
| `fields` | unknown | no |  |  | — |
| `org_id` | number | no |  | SQL int | — |
| `source_locale` | string | no |  | SQL char(2) | — |

**Keys and constraints** (from migrations):

- PK `PRIMARY KEY (entity, entity_id)` (`migrations/2026_11_20_supplier_translations.sql:28`)
- PK `PRIMARY KEY (entity,entity_id)` (`migrations/supplier-assessment/15_sa_translation_jobs.sql:3`)

### AI assistant

#### `ai_active_models`

Activated AI model and its fine-tuning lineage.

- **Schema source**: `src/db/db-types.ts:78` and DDL `migrations/2026_05_self_learning.sql:105`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: DB cascade from parent: fine_tune_job_id -> ai_fine_tuning_jobs(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/services/assistant/modelRegistry.ts:16`, `src/services/assistant/modelRegistry.ts:27`; insertInto `src/app/api/assistant/status-check/route.ts:138`, `src/services/assistant/modelRegistry.ts:62`; updateTable `src/services/assistant/modelRegistry.ts:52`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `activated_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:79 |
| `deprecated_at` | datetime | yes |  |  | src/db/db-types.ts:80 |
| `eval_accuracy` | decimal (string) | yes |  | SQL DECIMAL(5,4) | src/db/db-types.ts:81 |
| `eval_completeness` | decimal (string) | yes |  | SQL DECIMAL(5,4) | src/db/db-types.ts:82 |
| `eval_relevance` | decimal (string) | yes |  | SQL DECIMAL(5,4) | src/db/db-types.ts:83 |
| `fine_tune_job_id` | number | no |  | SQL INT; FK to ai_fine_tuning_jobs.id | src/db/db-types.ts:87 |
| `id` | number | no |  | SQL INT; auto-increment | src/db/db-types.ts:88 |
| `model_id` | string | no |  | OpenAI fine-tuned model ID (ft:gpt-4o-mini-...) | src/db/db-types.ts:92 |
| `org_id` | number | yes |  | SQL INT; NULL = global model for all orgs | src/db/db-types.ts:96 |
| `status` | "active" \| "deprecated" \| "testing" | no | 'active' |  | src/db/db-types.ts:97 |

**Keys and constraints** (from migrations):

- FK `fine_tune_job_id -> ai_fine_tuning_jobs(id) ON DELETE CASCADE` (`migrations/2026_05_self_learning.sql:105`)
- PK `primary key (id)` (`migrations/2026_05_self_learning.sql:105`)

#### `ai_chat_messages`

Conversation turn belonging to an assistant session.

- **Schema source**: `src/db/db-types.ts:100` and DDL `migrations/2026_05_self_learning.sql:20`
- **Later alterations**: `migrations/2026_05_self_learning.sql:38`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: DB cascade from parent: session_id -> ai_chat_sessions(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/api/assistant/chat/sessions/route.ts:27`, `src/models/assistant/getChatMessage.ts:9` (+5 more); insertInto `src/models/assistant/saveChatMessage.ts:31`; updateTable `src/models/assistant/saveFeedback.ts:13`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `content` | string | no |  |  | src/db/db-types.ts:101 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:102 |
| `feedback_at` | datetime | yes |  | When feedback was given | src/db/db-types.ts:106 |
| `feedback_rating` | "down" \| "up" | yes |  | User thumbs feedback | src/db/db-types.ts:110 |
| `feedback_reason` | string | yes |  | Selected reason for thumbs down | src/db/db-types.ts:114 |
| `feedback_text` | string | yes |  | User-provided correction text | src/db/db-types.ts:118 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:119 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:120 |
| `role` | "assistant" \| "user" | no |  |  | src/db/db-types.ts:121 |
| `session_id` | string | no |  | SQL VARCHAR(100) | src/db/db-types.ts:122 |
| `user_id` | number | no |  | SQL INT | src/db/db-types.ts:123 |

**Keys and constraints** (from migrations):

- FK `session_id -> ai_chat_sessions(id) ON DELETE CASCADE` (`migrations/2026_05_self_learning.sql:20`)
- PK `primary key (id)` (`migrations/2026_05_self_learning.sql:20`)

Inferred links without a declared FK: user_id -> sa_supplier_users.

#### `ai_chat_sessions`

User conversation and its title.

- **Schema source**: `src/db/db-types.ts:126` and DDL `migrations/2026_05_self_learning.sql:10`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: hard DELETE in code: `src/app/api/assistant/chat/sessions/route.ts:79`
- **Code access**: selectFrom `src/app/api/assistant/chat/sessions/route.ts:14`; insertInto `src/models/assistant/saveChatMessage.ts:10`; deleteFrom `src/app/api/assistant/chat/sessions/route.ts:79`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:127 |
| `id` | string | no |  | SQL VARCHAR(100) | src/db/db-types.ts:128 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:129 |
| `title` | string | yes | 'New Chat' | SQL VARCHAR(255) | src/db/db-types.ts:130 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:131 |
| `user_id` | number | no |  | SQL INT | src/db/db-types.ts:132 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_05_self_learning.sql:10`)

Inferred links without a declared FK: user_id -> sa_supplier_users.

#### `ai_corrections`

Correction attached to a session or message, with retrieval metadata.

- **Schema source**: `src/db/db-types.ts:135` and DDL `migrations/2026_05_self_learning.sql:50`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: hard DELETE in code: `src/models/assistant/deleteCorrection.ts:5`; DB cascade from parent: message_id -> ai_chat_messages(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/admin/ai-corrections/page.tsx:27`, `src/app/api/assistant/eval-weekly/route.ts:24` (+12 more); insertInto `src/services/assistant/correctionStore.ts:148`; updateTable `src/models/assistant/promoteCorrection.ts:5`, `src/services/assistant/correctionStore.ts:117`; deleteFrom `src/models/assistant/deleteCorrection.ts:5`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `corrected_text` | string | no |  |  | src/db/db-types.ts:136 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:137 |
| `embedding` | JSON | yes |  | SQL JSON; OpenAI embedding array (1536 floats) | src/db/db-types.ts:141 |
| `feedback_reason` | string | yes |  |  | src/db/db-types.ts:142 |
| `id` | number | no |  | SQL INT; auto-increment | src/db/db-types.ts:143 |
| `message_id` | number | no |  | SQL INT; FK to ai_chat_messages.id | src/db/db-types.ts:147 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:148 |
| `original_text` | string | no |  | SQL LONGTEXT | src/db/db-types.ts:149 |
| `promoted_at` | datetime | yes |  | SQL TIMESTAMP | src/db/db-types.ts:150 |
| `promoted_by` | number | yes |  | SQL INT; Admin user_id who promoted | src/db/db-types.ts:154 |
| `scope` | "global" \| "org" | no | DB default |  | src/db/db-types.ts:155 |
| `session_id` | string | no |  |  | src/db/db-types.ts:156 |
| `usage_count` | number | yes | 0 | SQL INT; Times used in RAG retrieval | src/db/db-types.ts:160 |
| `user_question` | string | no |  |  | src/db/db-types.ts:161 |

**Keys and constraints** (from migrations):

- FK `message_id -> ai_chat_messages(id) ON DELETE CASCADE` (`migrations/2026_05_self_learning.sql:50`)
- PK `primary key (id)` (`migrations/2026_05_self_learning.sql:50`)

#### `ai_data_sharing_consents`

Retired. History of approvals for sharing categories of AI data.

- **Schema source**: no `CREATE TABLE` in the migration folders; not declared in main-dev `src/db/db-types.ts`
- **Retired in**: `migrations/2026_11_decarbonisation_upgrade_existing.sql:1294` renames it to `_retired_ai_data_sharing_consents_20261130` after dropping its foreign keys; the fresh-install `migrations/2026_11_decarbonisation_create_final_schema.sql` never creates it
- **Code access**: none found outside `db-types.ts` and migrations

#### `ai_eval_results`

Evaluation outcomes for an AI model or training run.

- **Schema source**: `src/db/db-types.ts:164` and DDL `migrations/2026_05_self_learning.sql:91`
- **Later alterations**: `migrations/2026_05_self_learning.sql:148`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: selectFrom `src/app/api/assistant/status-check/route.ts:51`, `src/models/assistant/listEvalResults.ts:5`; insertInto `src/services/assistant/evalRunner.ts:93`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `details` | JSON | yes |  | SQL JSON; Per-question breakdown | src/db/db-types.ts:168 |
| `fine_tune_job_id` | number | yes |  |  | src/db/db-types.ts:169 |
| `id` | number | no |  | SQL INT; auto-increment | src/db/db-types.ts:170 |
| `metric_name` | string | no |  | accuracy, completeness, relevance | src/db/db-types.ts:174 |
| `metric_value` | decimal (string) | no |  | SQL DECIMAL(10,4) | src/db/db-types.ts:175 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:176 |
| `run_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:177 |
| `run_type` | "manual" \| "post_fine_tune" \| "pre_fine_tune" \| "weekly" | no |  |  | src/db/db-types.ts:178 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_05_self_learning.sql:91`)

#### `ai_fine_tuning_jobs`

Fine-tuning run, provider identifiers and lifecycle.

- **Schema source**: `src/db/db-types.ts:181` and DDL `migrations/2026_05_self_learning.sql:73`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: status value marks end of life ("cancelled" \| "failed" \| "queued" \| "running" \| "succeeded")
- **Code access**: selectFrom `src/app/api/assistant/status-check/route.ts:101`, `src/models/assistant/getCorrectionStats.ts:23` (+3 more); insertInto `src/services/assistant/fineTuneTrigger.ts:51`; updateTable `src/app/api/assistant/status-check/route.ts:17`, `src/app/api/assistant/status-check/route.ts:28` (+2 more)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `completed_at` | datetime | yes |  |  | src/db/db-types.ts:182 |
| `correction_count` | number | no | 0 | SQL INT | src/db/db-types.ts:183 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:184 |
| `error_message` | string | yes |  | SQL TEXT | src/db/db-types.ts:185 |
| `id` | number | no | DB default | SQL INT; auto-increment | src/db/db-types.ts:186 |
| `openai_job_id` | string | no |  | OpenAI fine-tuning job ID | src/db/db-types.ts:190 |
| `openai_model_id` | string | yes |  | Resulting fine-tuned model ID | src/db/db-types.ts:194 |
| `org_id` | number | yes |  | SQL INT; NULL = global fine-tune | src/db/db-types.ts:198 |
| `status` | "cancelled" \| "failed" \| "queued" \| "running" \| "succeeded" | no | 'queued' |  | src/db/db-types.ts:199 |
| `triggered_by` | "manual" \| "threshold" | no |  |  | src/db/db-types.ts:200 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_05_self_learning.sql:73`)

#### `ai_knowledge_chunks`

Searchable segment of an assistant knowledge document.

- **Schema source**: `src/db/db-types.ts:203` and DDL `migrations/2026_06_knowledge_base.sql:24`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: DB cascade from parent: doc_id -> ai_knowledge_docs(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/services/assistant/knowledgeStore.ts:155`, `src/services/assistant/knowledgeStore.ts:432`; insertInto `src/services/assistant/knowledgeStore.ts:297`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `chunk_index` | number | no |  | SQL INT UNSIGNED; 0-based chunk order within the document | src/db/db-types.ts:207 |
| `chunk_text` | string | no |  | SQL TEXT; The text content of this chunk | src/db/db-types.ts:211 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP | SQL TIMESTAMP | src/db/db-types.ts:212 |
| `doc_id` | number | no |  | SQL INT | src/db/db-types.ts:213 |
| `embedding` | JSON | yes |  | SQL JSON; OpenAI text-embedding-3-small vector (1536 floats) | src/db/db-types.ts:217 |
| `id` | number | no |  | SQL INT; auto-increment | src/db/db-types.ts:218 |
| `org_id` | number | yes |  | SQL INT | src/db/db-types.ts:219 |
| `token_count` | number | yes |  | SQL INT UNSIGNED; Estimated token count for context window management | src/db/db-types.ts:223 |

**Keys and constraints** (from migrations):

- FK `doc_id -> ai_knowledge_docs(id) ON DELETE CASCADE` (`migrations/2026_06_knowledge_base.sql:24`)
- PK `primary key (id)` (`migrations/2026_06_knowledge_base.sql:24`)

#### `ai_knowledge_docs`

Knowledge source document and indexing metadata.

- **Schema source**: `src/db/db-types.ts:226` and DDL `migrations/2026_06_knowledge_base.sql:5`
- **Later alterations**: `migrations/2026_07_add_source_url_to_knowledge_docs.sql:5`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: hard DELETE in code: `src/services/assistant/knowledgeStore.ts:383`, `src/services/assistant/knowledgeStore.ts:388`
- **Code access**: selectFrom `src/app/api/admin/knowledge/route.ts:147`, `src/services/assistant/knowledgeStore.ts:261` (+3 more); insertInto `src/services/assistant/knowledgeStore.ts:245`; updateTable `src/services/assistant/knowledgeStore.ts:310`, `src/services/assistant/knowledgeStore.ts:319`; deleteFrom `src/services/assistant/knowledgeStore.ts:383`, `src/services/assistant/knowledgeStore.ts:388`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `chunk_count` | number | no | 0 | SQL INT UNSIGNED | src/db/db-types.ts:227 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP |  | src/db/db-types.ts:228 |
| `created_by` | number | no |  | SQL INT; Admin user_id who uploaded | src/db/db-types.ts:232 |
| `error_message` | string | yes |  | SQL TEXT; Error detail if status=error | src/db/db-types.ts:236 |
| `file_name` | string | no |  | Original uploaded filename | src/db/db-types.ts:240 |
| `file_size` | number | no |  | SQL INT UNSIGNED; File size in bytes | src/db/db-types.ts:244 |
| `file_type` | "csv" \| "pdf" \| "xls" \| "xlsx" | no |  |  | src/db/db-types.ts:245 |
| `file_url` | string | yes |  | Optional storage URL for the original file | src/db/db-types.ts:249 |
| `id` | number | no |  | SQL INT; auto-increment | src/db/db-types.ts:250 |
| `org_id` | number | yes |  | SQL INT; NULL = global doc available to all orgs | src/db/db-types.ts:254 |
| `source_url` | string | yes |  | Original article URL (used for growlity.com synced content) | src/db/db-types.ts:258 |
| `status` | "active" \| "error" \| "processing" | no | DB default |  | src/db/db-types.ts:259 |
| `title` | string | no |  | Display title for the document | src/db/db-types.ts:263 |
| `updated_at` | datetime | yes | CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP |  | src/db/db-types.ts:264 |

**Keys and constraints** (from migrations):

- PK `primary key (id)` (`migrations/2026_06_knowledge_base.sql:5`)

#### `ai_preference_pairs`

Chosen and rejected assistant responses for the same preference example.

- **Schema source**: `src/db/db-types.ts:267` and DDL `migrations/2026_05_self_learning.sql:124`
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: DB cascade from parent: chosen_message_id -> ai_chat_messages(id) ON DELETE CASCADE; rejected_message_id -> ai_chat_messages(id) ON DELETE CASCADE
- **Code access**: selectFrom `src/app/api/assistant/fine-tune/route.ts:32`, `src/services/assistant/fineTuneTrigger.ts:22` (+2 more); insertInto `src/services/assistant/preferenceStore.ts:50`

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `chosen_message_id` | number | no |  | SQL INT; FK to ai_chat_messages.id (thumbs-up) | src/db/db-types.ts:271 |
| `chosen_text` | string | no |  | SQL LONGTEXT; The thumbs-up response (preferred) | src/db/db-types.ts:275 |
| `created_at` | datetime | yes | CURRENT_TIMESTAMP | SQL TIMESTAMP | src/db/db-types.ts:276 |
| `id` | number | no |  | SQL INT; auto-increment | src/db/db-types.ts:277 |
| `org_id` | number | no |  | SQL INT | src/db/db-types.ts:278 |
| `rejected_message_id` | number | no |  | SQL INT; FK to ai_chat_messages.id (thumbs-down) | src/db/db-types.ts:282 |
| `rejected_text` | string | no |  | SQL LONGTEXT; The thumbs-down original response | src/db/db-types.ts:286 |
| `scope` | "global" \| "org" | no | 'org' |  | src/db/db-types.ts:287 |
| `session_id` | string | no |  | SQL VARCHAR(100) | src/db/db-types.ts:288 |
| `usage_count` | number | yes | 0 | SQL INT | src/db/db-types.ts:289 |
| `user_question` | string | no |  |  | src/db/db-types.ts:290 |

**Keys and constraints** (from migrations):

- FK `chosen_message_id -> ai_chat_messages(id) ON DELETE CASCADE` (`migrations/2026_05_self_learning.sql:124`)
- FK `rejected_message_id -> ai_chat_messages(id) ON DELETE CASCADE` (`migrations/2026_05_self_learning.sql:124`)
- PK `primary key (id)` (`migrations/2026_05_self_learning.sql:124`)

Inferred links without a declared FK: session_id -> ai_chat_sessions.

### PolicyCraft

#### `policycraft_cover_assets`

PolicyCraft cover asset.

- **Schema source**: `src/db/db-types.ts:1625`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: archived_at
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `archived_at` | datetime | yes |  |  | src/db/db-types.ts:1626 |
| `byte_size` | number | no |  |  | src/db/db-types.ts:1627 |
| `content` | Buffer | no |  |  | src/db/db-types.ts:1628 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1629 |
| `created_by_user_id` | number | no |  |  | src/db/db-types.ts:1630 |
| `height` | number | no |  |  | src/db/db-types.ts:1631 |
| `id` | string | no |  |  | src/db/db-types.ts:1632 |
| `mime_type` | string | no |  |  | src/db/db-types.ts:1633 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1634 |
| `sha256` | string | no |  |  | src/db/db-types.ts:1635 |
| `width` | number | no |  |  | src/db/db-types.ts:1636 |

**Keys and constraints**: none declared in migrations.

#### `policycraft_cover_templates`

PolicyCraft cover template and composition.

- **Schema source**: `src/db/db-types.ts:1639`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: archived_at
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `archived_at` | datetime | yes |  |  | src/db/db-types.ts:1640 |
| `composition_json` | JSON | no |  |  | src/db/db-types.ts:1641 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1642 |
| `created_by_user_id` | number | no |  |  | src/db/db-types.ts:1643 |
| `id` | string | no |  |  | src/db/db-types.ts:1644 |
| `lock_version` | number | no | DB default |  | src/db/db-types.ts:1645 |
| `name` | string | no |  |  | src/db/db-types.ts:1646 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1647 |
| `policy_type` | string | yes |  |  | src/db/db-types.ts:1648 |
| `preview_asset_id` | string | yes |  |  | src/db/db-types.ts:1649 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1650 |

**Keys and constraints**: none declared in migrations.

**JSON columns**: `composition_json` (shape not documented in schema)

#### `policycraft_documents`

PolicyCraft document and imported policy data.

- **Schema source**: `src/db/db-types.ts:1653`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: archived_at
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `archived_at` | datetime | yes |  |  | src/db/db-types.ts:1654 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1655 |
| `created_by_user_id` | number | no |  |  | src/db/db-types.ts:1656 |
| `current_step` | string | no |  |  | src/db/db-types.ts:1657 |
| `id` | string | no |  |  | src/db/db-types.ts:1658 |
| `imported_policy_json` | JSON | yes |  |  | src/db/db-types.ts:1659 |
| `lock_version` | number | no | DB default |  | src/db/db-types.ts:1660 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1661 |
| `policy_json` | JSON | no |  |  | src/db/db-types.ts:1662 |
| `policy_type` | string | no |  |  | src/db/db-types.ts:1663 |
| `schema_version` | number | no | DB default |  | src/db/db-types.ts:1664 |
| `title` | string | no |  |  | src/db/db-types.ts:1665 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1666 |
| `updated_by_user_id` | number | no |  |  | src/db/db-types.ts:1667 |

**Keys and constraints**: none declared in migrations.

**JSON columns**: `imported_policy_json` (shape not documented in schema); `policy_json` (shape not documented in schema)

#### `policycraft_manager_invitations`

PolicyCraft invitation covering one or more organizations.

- **Schema source**: `src/db/db-types.ts:1670`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `accepted_at` | datetime | yes |  |  | src/db/db-types.ts:1671 |
| `cancelled_at` | datetime | yes |  |  | src/db/db-types.ts:1672 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1673 |
| `delivery_status` | "failed" \| "pending" \| "sent" | no | DB default |  | src/db/db-types.ts:1674 |
| `email` | string | no |  |  | src/db/db-types.ts:1675 |
| `existing_user_id` | number | yes |  |  | src/db/db-types.ts:1676 |
| `expires_at` | datetime | no |  |  | src/db/db-types.ts:1677 |
| `id` | string | no |  |  | src/db/db-types.ts:1678 |
| `invited_by_user_id` | number | no |  |  | src/db/db-types.ts:1679 |
| `name` | string | no |  |  | src/db/db-types.ts:1680 |
| `organization_ids_json` | JSON | no |  |  | src/db/db-types.ts:1681 |
| `token_hash` | string | no |  |  | src/db/db-types.ts:1682 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1683 |

**Keys and constraints**: none declared in migrations.

**JSON columns**: `organization_ids_json` (shape not documented in schema)

#### `policycraft_manager_organizations`

PolicyCraft manager assignment.

- **Schema source**: `src/db/db-types.ts:1686`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: active
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `active` | number | no | DB default |  | src/db/db-types.ts:1687 |
| `assigned_by_user_id` | number | yes |  |  | src/db/db-types.ts:1688 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1689 |
| `manager_user_id` | number | no |  |  | src/db/db-types.ts:1690 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1691 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1692 |

**Keys and constraints**: none declared in migrations. No `id` column.

#### `policycraft_manager_progress`

PolicyCraft manager progress by document.

- **Schema source**: `src/db/db-types.ts:1695`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1696 |
| `document_id` | string | no |  |  | src/db/db-types.ts:1697 |
| `document_version` | number | no |  |  | src/db/db-types.ts:1698 |
| `filled_sections` | number | no |  |  | src/db/db-types.ts:1699 |
| `manager_user_id` | number | no |  |  | src/db/db-types.ts:1700 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1701 |
| `percentage` | number | no |  |  | src/db/db-types.ts:1702 |
| `policy_type` | string | no |  |  | src/db/db-types.ts:1703 |
| `saved_at` | datetime | no |  |  | src/db/db-types.ts:1704 |
| `sections_json` | JSON | no |  |  | src/db/db-types.ts:1705 |
| `title` | string | no |  |  | src/db/db-types.ts:1706 |
| `total_sections` | number | no |  |  | src/db/db-types.ts:1707 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1708 |

**Keys and constraints**: none declared in migrations. Inferred links: document_id -> policycraft_documents. No `id` column.

**JSON columns**: `sections_json` (shape not documented in schema)

#### `policycraft_manuals`

PolicyCraft manual and imported context.

- **Schema source**: `src/db/db-types.ts:1711`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: soft-delete/lifecycle columns: archived_at
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `archived_at` | datetime | yes |  |  | src/db/db-types.ts:1712 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1713 |
| `created_by_user_id` | number | no |  |  | src/db/db-types.ts:1714 |
| `current_stage` | string | no |  |  | src/db/db-types.ts:1715 |
| `id` | string | no |  |  | src/db/db-types.ts:1716 |
| `imported_context_json` | JSON | yes |  |  | src/db/db-types.ts:1717 |
| `kind` | "handbook" \| "sop" | no |  |  | src/db/db-types.ts:1718 |
| `lock_version` | number | no | DB default |  | src/db/db-types.ts:1719 |
| `manual_json` | JSON | no |  |  | src/db/db-types.ts:1720 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1721 |
| `page_count` | number | yes |  |  | src/db/db-types.ts:1722 |
| `schema_version` | number | no | DB default |  | src/db/db-types.ts:1723 |
| `title` | string | no |  |  | src/db/db-types.ts:1724 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1725 |
| `updated_by_user_id` | number | no |  |  | src/db/db-types.ts:1726 |

**Keys and constraints**: none declared in migrations.

**JSON columns**: `imported_context_json` (shape not documented in schema); `manual_json` (shape not documented in schema)

#### `policycraft_organization_migration_state`

PolicyCraft organization migration state.

- **Schema source**: `src/db/db-types.ts:1729`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `completed_at` | datetime | yes |  |  | src/db/db-types.ts:1730 |
| `marker` | string | no |  |  | src/db/db-types.ts:1731 |

**Keys and constraints**: none declared in migrations. No `id` column.

#### `policycraft_organization_profiles`

PolicyCraft profile payload.

- **Schema source**: `src/db/db-types.ts:1734`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1735 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1736 |
| `profile_json` | JSON | no |  |  | src/db/db-types.ts:1737 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1738 |

**Keys and constraints**: none declared in migrations. No `id` column.

**JSON columns**: `profile_json` (shape not documented in schema)

#### `policycraft_organizations`

PolicyCraft organization with ESG organization reference.

- **Schema source**: `src/db/db-types.ts:1741`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column and no recognised parent: global/shared data or scoped by another key (see columns)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1742 |
| `esg_org_id` | number | yes |  |  | src/db/db-types.ts:1743 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1744 |
| `lock_version` | number | no | DB default |  | src/db/db-types.ts:1745 |
| `source` | "esg" \| "standalone" | no |  |  | src/db/db-types.ts:1746 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1747 |

**Keys and constraints**: none declared in migrations.

#### `policycraft_task_events`

PolicyCraft task event.

- **Schema source**: `src/db/db-types.ts:1750`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `actor_role` | "admin" \| "manager" | no |  |  | src/db/db-types.ts:1751 |
| `actor_user_id` | number | no |  |  | src/db/db-types.ts:1752 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1753 |
| `details_json` | JSON | yes |  |  | src/db/db-types.ts:1754 |
| `event_type` | string | no |  |  | src/db/db-types.ts:1755 |
| `id` | number | no | DB default |  | src/db/db-types.ts:1756 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1757 |
| `task_id` | string | no |  |  | src/db/db-types.ts:1758 |

**Keys and constraints**: none declared in migrations. Inferred links: task_id -> policycraft_tasks.

**JSON columns**: `details_json` (shape not documented in schema)

#### `policycraft_tasks`

PolicyCraft task and assignee.

- **Schema source**: `src/db/db-types.ts:1761`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: status value marks end of life ("assigned" \| "cancelled" \| "completed" \| "in_progress")
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `assigned_manager_user_id` | number | no |  |  | src/db/db-types.ts:1762 |
| `cancelled_at` | datetime | yes |  |  | src/db/db-types.ts:1763 |
| `completed_at` | datetime | yes |  |  | src/db/db-types.ts:1764 |
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1765 |
| `created_by_admin_user_id` | number | no |  |  | src/db/db-types.ts:1766 |
| `document_id` | string | yes |  |  | src/db/db-types.ts:1767 |
| `due_at` | datetime | no |  |  | src/db/db-types.ts:1768 |
| `id` | string | no |  |  | src/db/db-types.ts:1769 |
| `instructions` | string | no |  |  | src/db/db-types.ts:1770 |
| `lock_version` | number | no | DB default |  | src/db/db-types.ts:1771 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1772 |
| `policy_type` | string | no |  |  | src/db/db-types.ts:1773 |
| `started_at` | datetime | yes |  |  | src/db/db-types.ts:1774 |
| `status` | "assigned" \| "cancelled" \| "completed" \| "in_progress" | no | DB default |  | src/db/db-types.ts:1775 |
| `title` | string | no |  |  | src/db/db-types.ts:1776 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1777 |

**Keys and constraints**: none declared in migrations. Inferred links: document_id -> policycraft_documents.

#### `policycraft_user_access`

PolicyCraft access grant.

- **Schema source**: `src/db/db-types.ts:1780`; no `CREATE TABLE` in the migration folders
- **Org scope**: no org column; reaches an organization through user_id -> sa_supplier_users (inferred from column names)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `created_at` | datetime | no | DB default |  | src/db/db-types.ts:1781 |
| `created_by_user_id` | number | yes |  |  | src/db/db-types.ts:1782 |
| `role` | "admin" \| "manager" | no |  |  | src/db/db-types.ts:1783 |
| `status` | "active" \| "disabled" | no | DB default |  | src/db/db-types.ts:1784 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1785 |
| `user_id` | number | no |  |  | src/db/db-types.ts:1786 |

**Keys and constraints**: none declared in migrations. Inferred links: user_id -> sa_supplier_users. No `id` column.

#### `policycraft_user_signatures`

PolicyCraft document signature.

- **Schema source**: `src/db/db-types.ts:1789`; no `CREATE TABLE` in the migration folders
- **Org scope**: direct column org_id (no FK declared in migrations)
- **Deletion**: none observed (no soft-delete column, no hard DELETE in application code)
- **Code access**: none found outside `db-types.ts` and migrations (apparent unused table)

| Column | Type | Null | Default | Notes | Line |
|---|---|---|---|---|---|
| `content` | Buffer | no |  |  | src/db/db-types.ts:1790 |
| `document_id` | string | no |  |  | src/db/db-types.ts:1791 |
| `org_id` | number | no |  |  | src/db/db-types.ts:1792 |
| `updated_at` | datetime | no | DB default |  | src/db/db-types.ts:1793 |
| `user_id` | number | no |  |  | src/db/db-types.ts:1794 |

**Keys and constraints**: none declared in migrations. Inferred links: document_id -> policycraft_documents, user_id -> sa_supplier_users. No `id` column.

## DDL-only tables

Tables with a `CREATE TABLE` in a migration but no entry in `db-types.ts` and no section above; treat them as removed, renamed or never applied. Tables that have a DDL block and no interface but are documented above (the new KPI tables, the Decarbonisation lever tables, the materiality `ma_*` family, `sa_translation_jobs`) are not repeated here.

- `esg_data_management_fields`: created at `migrations/migration_esg_data_management.sql:38`; dropped at `migrations/remove_field_key_constraint.sql:15`

## Apparent unused tables

No application-code reference (kysely call or quoted/SQL name) outside `db-types.ts`, migrations and one-off scripts. Presence in the generated types does not prove the table exists in a given database: the committed file is behind the migrations.

- **Platform, accounts and administration**: `site_assessment_metadata`

- **ESG data management and reporting**: `brsr_report_snapshots`, `esg_aggregation_jobs`
- **Materiality assessment**: `materiality_frameworks`, `materiality_question_frameworks`, `materiality_question_sectors`, `materiality_questions` (scripts only), `materiality_stakeholders` (scripts only), `materiality_survey_answers` (scripts only), `materiality_survey_questions` (scripts only), `materiality_survey_responses` (scripts only), `materiality_surveys` (scripts only), `materiality_topics` (scripts only), `org_materiality_question_frameworks`, `org_materiality_questions` (scripts only)
- **PolicyCraft**: `policycraft_cover_assets`, `policycraft_cover_templates`, `policycraft_documents`, `policycraft_manager_invitations`, `policycraft_manager_organizations`, `policycraft_manager_progress`, `policycraft_manuals`, `policycraft_organization_migration_state`, `policycraft_organization_profiles`, `policycraft_organizations`, `policycraft_task_events`, `policycraft_tasks`, `policycraft_user_access`, `policycraft_user_signatures`

Exceptions to read with care: `site_assessment_metadata` is named, but never queried, in the site-lock plugin map (`src/lib/site-lock/plugin.ts:41`) and the assistant scoping map (`src/services/assistant/securityScoping.ts:124`, which scopes it by `org_id` and site). `brsr_report_snapshots` and `esg_aggregation_jobs` have no reference at all outside the generated types and migrations. The retired tables listed in their own sections are not repeated here; `developer_users` is used only through untyped `as any` queries (`src/app/developer/login/actions.ts:27`).

## Tables without any migration DDL

These live tables have no `CREATE TABLE` in the three migration folders (they appear in `db-types.ts`), so column defaults, keys and indexes are unknown beyond what the generated types show: `account`, `audit_logs`, `brsr_generation_payloads`, `brsr_report_snapshots`, `contact_us`, `countries`, `developer_users`, `entries`, `esg_assessment`, `esg_entries`, `esg_options`, `esg_questions`, `esg_report`, `esg_reporting_aggregation_values`, `ghg_protocol_entries`, `login_logs`, `logs`, `organizations`, `policycraft_cover_assets`, `policycraft_cover_templates`, `policycraft_documents`, `policycraft_manager_invitations`, `policycraft_manager_organizations`, `policycraft_manager_progress`, `policycraft_manuals`, `policycraft_organization_migration_state`, `policycraft_organization_profiles`, `policycraft_organizations`, `policycraft_task_events`, `policycraft_tasks`, `policycraft_user_access`, `policycraft_user_signatures`, `questions`, `resource_category`, `resource_faq`, `resource_type`, `session`, `site_assessment_metadata`, `sites`, `states`, `ui_translations_v2`, `users`, `verification`.

## Open questions

- The committed `src/db/db-types.ts` on main-dev is behind the migrations. It has no interface for `kpi_scope_settings`, `kpi_tracking`, `kpi_custom`, `kpi_custom_values`, `kpi_monitoring_reports`, `decarbonisation_action_item_edits`, `decarbonisation_custom_actions`, the nine `ma_*` tables or `sa_translation_jobs`; it omits columns the migrations add (the `*_i18n` columns on `esg_questions` and `esg_options`, the supplier `translations` columns, `esg_site_snapshots.kpi_values`) and types the i18n columns of `questions` as plain strings; and it still declares tables that migrations dropped or renamed (the seven old KPI tables, `decarbonisation_target_baselines`, `decarbonisation_target_groups`). Which migrations ran in production is not decidable from the repository.
- `questions.name`, `title`, `label` and `description` are JSON after `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql`, but the reader tolerates plain strings (`src/lib/db/i18n-sql.ts:30-35`) and the committed types say `string`; whether production still holds plain-text rows is not decidable from the repository.
- JSON column shapes are documented only where a schema comment exists. For every other JSON column the shape must be taken from the module spec that owns the table.
- Tables listed under apparent unused may still be read through raw SQL assembled from variables, by the assistant service, or by external tools; confirm with the owning team before treating any as removable.
- Foreign keys exist only where a migration declares them. Many relationships are inferred from column names, so referential integrity in the live database is unverified.
- The decarbonisation upgrade renames 13 legacy tables to `_retired_<name>_20261130` instead of dropping them (`migrations/2026_11_decarbonisation_upgrade_existing.sql:1282-1294`), and its header says to drop those copies in a later release. No migration in the folders drops them, so whether the renamed copies still exist in production is not decidable from the repository.
- `migrations/2026_11_28_kpi_new_tables.sql` copies only active KPI rows (`is_deleted = 0`, and for actuals `is_superseded = 0`) into the four new tables and then drops the seven old ones (`:99-140`, `:181`). Superseded and deleted history, the per-KPI baseline and target rows (folded into `kpi_tracking.targets` JSON) and the `kpi_monitoring_horizons` rows (folded into `kpi_scope_settings.horizons` JSON) have no other home afterwards; whether production ran the migration is not decidable from the repository.
- `kpi_custom_values.reporting_year_type` is an ENUM (`FY`, `CY`) and `kpi_custom.pillar` is lower-case (`environment`, `social`, `governance`); the copy lowercases the old value with `LOWER(pillar)` (`migrations/2026_11_28_kpi_new_tables.sql:134`).
- `brsr_report_snapshots` is typed in `src/db/db-types.ts:363` but no migration creates it and no application code reads or writes it; whether it exists in production is unknown.
- The two `ui_translations` tables (`ui_translations`, `ui_translations_v2`) and the two materiality families (`materiality_*`, `ma_*`) look like old and new generations; which family is live per feature is stated in the module specs, not in the schema.
- Quoted names such as `logs` also occur as ordinary words; the code-access evidence for such short names should be read from the cited line.

## Sources

- `src/db/db-types.ts` (committed generated schema types, main-dev `d4a35ffd2`)
- `migrations/` (including the KPI, Decarbonisation and snapshot migrations of 2026-10-30 to 2026-12-05), `migrations/supplier-assessment/`, `migrations/materiltity asseement/`, `scripts/migrations/`, `src/scripts/migrations/` (the KPI `apply-*` scripts there no longer exist on main-dev)
- application code under `src/` searched for table names (counts and first citations per table above)

