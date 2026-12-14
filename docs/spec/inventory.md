# Product inventory

491 files. page 173, action 17, api 301. **0 unassigned, 0 duplicates.** Unassigned files — none. Includes route.tsx.

Run `python tools/inventory.py --check` from this directory. Each file has one primary owner. Shared dependencies may also be used elsewhere. The table lists source families and directly named tables found within those families. Indirect access and dynamic queries require the detailed specs.

|Module|Pages|APIs|Actions|Models and services|Tables|Jobs|External services|
|---|---:|---:|---:|---|---|---|---|
|[remove](#remove)|2|3|0|See entry points|—|—|—|
|[approvals](#approvals)|7|8|0|models/approval-models|audit_logs, esg_data_management_question_values, esg_data_management_submissions, sites, users|—|[S12](#services-12)|
|[audit](#audit)|3|15|0|models/log-models|audit_log_archives, audit_logs, corporate_disclosures_submissions, esg_data_management_sections, esg_data_management_submissions, esg_questions, growlity_admin_role, organizations, questions, session, sites, users|[J60](#jobs-60), [J117](#jobs-117)|[S30](#services-30)|
|[permissions](#permissions)|6|17|0|lib/feature-access|account, growlity_admin_role, growlity_admin_user_permission, organization_frameworks, organizations, session, users|—|[S6](#services-6)|
|[accounts](#accounts)|8|5|0|lib/impersonation, lib/startImpersonation.ts, models/user-models|account, growlity_admin_role, growlity_admin_user_permission, organizations, session, sites, users|—|[S4](#services-4)|
|[materiality](#materiality)|31|47|0|lib/materiality-assessment, models/materiality-assessment, server/ai, server/docx|ma_assessments, ma_frameworks, ma_invitations, ma_isic_classifications, ma_question_classifications, ma_questions, ma_stakeholder_groups, ma_stakeholders, ma_topics, organizations, sites|[J5](#jobs-5), [J17](#jobs-17), [J18](#jobs-18), [J19](#jobs-19), [J22](#jobs-22)|[S18](#services-18)|
|[suppliers](#suppliers)|30|44|0|lib/supplier-assessment, models/supplier-models, services/assistant|account, corporate_disclosures_submissions, countries, esg_data_management_pillars, esg_data_management_submissions, organizations, sa_actions, sa_answers, sa_assessments, sa_campaigns, sa_files, sa_org_suppliers, sa_pillars, sa_question_options, sa_questionnaire_questions, sa_questionnaires, sa_questions, sa_supplier_users, sa_suppliers, sa_themes, sa_translation_jobs, sites, users|[J6](#jobs-6), [J16](#jobs-16), [J20](#jobs-20), [J21](#jobs-21), [J116](#jobs-116)|[S19](#services-19)|
|[decarbonisation](#decarbonisation)|4|15|1|models/decarbonisation-models, server/decarbonisation, server/docx, services/assistant, services/decarbonisation|corporate_disclosures_question_values, corporate_disclosures_submissions, countries, decarbonisation_revisions, decarbonisation_targets, emission_factor_values, entries, esg_data_management_question_values, esg_data_management_submissions, exceptional_emission_factors, ghg_protocol_entries, org_intensity_metrics, organizations, questions, session, site_operational_metrics, sites, users|—|[S20](#services-20)|
|[brsr](#brsr)|3|13|0|lib/brsr-xbrl, models/brsr-models, services/brsr|brsr_generation_payloads, brsr_reports, corporate_disclosures_submissions, esg_data_management_question_values, esg_data_management_submissions, esg_site_snapshots, org_intensity_metrics, organizations, sites|[J10](#jobs-10), [J11](#jobs-11), [J12](#jobs-12)|[S16](#services-16), [S17](#services-17)|
|[assistant](#assistant)|3|14|0|models/assistant, server/ai, services/assistant|ai_active_models, ai_chat_messages, ai_chat_sessions, ai_corrections, ai_eval_results, ai_fine_tuning_jobs, ai_knowledge_chunks, ai_knowledge_docs, ai_preference_pairs, organizations, users|[J2](#jobs-2), [J13](#jobs-13), [J14](#jobs-14), [J62](#jobs-62)|[S27](#services-27), [S28](#services-28)|
|[kpi](#kpi)|4|3|2|lib/kpi-roadmap, models/ESG_Data_Management-models, server/docx, server/pdf, server/reports, services/kpi-monitoring|corporate_disclosures_question_values, corporate_disclosures_submissions, developer_esg_mappings, esg_data_management_categories, esg_data_management_pillars, esg_data_management_question_values, esg_data_management_sections, esg_data_management_submissions, esg_site_snapshots, kpi_custom, kpi_custom_values, kpi_monitoring_reports, kpi_scope_settings, kpi_tracking, ma_assessments, ma_frameworks, organization_frameworks, organizations, sites, users|—|[S21](#services-21)|
|[factors](#factors)|1|6|0|models/exceptional-emission-factors|emission_factor_values, emission_factors, exceptional_emission_factors, formdefinitions, formversions, questions|[J26](#jobs-26), [J27](#jobs-27), [J65](#jobs-65), [J66](#jobs-66), [J67](#jobs-67), [J68](#jobs-68), [J69](#jobs-69), [J70](#jobs-70), [J71](#jobs-71), [J72](#jobs-72), [J73](#jobs-73), [J74](#jobs-74), [J75](#jobs-75), [J76](#jobs-76), [J77](#jobs-77), [J78](#jobs-78), [J79](#jobs-79), [J80](#jobs-80), [J81](#jobs-81), [J82](#jobs-82), [J83](#jobs-83), [J84](#jobs-84), [J85](#jobs-85), [J86](#jobs-86), [J87](#jobs-87), [J88](#jobs-88), [J89](#jobs-89), [J90](#jobs-90), [J91](#jobs-91), [J92](#jobs-92), [J93](#jobs-93), [J94](#jobs-94), [J95](#jobs-95), [J96](#jobs-96), [J97](#jobs-97), [J98](#jobs-98), [J99](#jobs-99), [J100](#jobs-100), [J101](#jobs-101), [J102](#jobs-102), [J103](#jobs-103), [J104](#jobs-104), [J105](#jobs-105), [J106](#jobs-106), [J107](#jobs-107), [J108](#jobs-108), [J109](#jobs-109), [J110](#jobs-110), [J111](#jobs-111), [J112](#jobs-112), [J113](#jobs-113), [J114](#jobs-114), [J115](#jobs-115)|[S9](#services-9)|
|[intensity](#intensity)|1|3|0|models/intensity-models, models/org-intensity-metrics-models, services/intensity-calculator|entries, ghg_protocol_entries, org_intensity_metrics, organizations, site_operational_metrics, sites|—|—|
|[operations](#operations)|0|4|0|models/operational-metrics-models|site_operational_metrics, sites|—|—|
|[notifications](#notifications)|1|4|0|lib/notifications, models/admin-models|notifications, organizations|—|[S26](#services-26)|
|[translations](#translations)|0|1|0|models/translation-models, services/translation|ui_translations, ui_translations_v2|[J23](#jobs-23), [J24](#jobs-24), [J25](#jobs-25), [J43](#jobs-43), [J44](#jobs-44), [J45](#jobs-45), [J52](#jobs-52), [J53](#jobs-53), [J54](#jobs-54), [J64](#jobs-64), [J118](#jobs-118), [J119](#jobs-119)|[S29](#services-29)|
|[resources](#resources)|6|1|1|models/resource-models|contact_us, resource_category, resource_faq, resource_type|—|[S31](#services-31)|
|[sync](#sync)|2|4|1|services/growlity|developer_users|[J3](#jobs-3)|[S32](#services-32)|
|[question-builder](#question-builder)|1|2|0|See entry points|emission_factor_values, formdefinitions, formversions|[J37](#jobs-37), [J38](#jobs-38)|[S10](#services-10)|
|[score](#score)|9|13|2|models/esg-assessment-models, models/esg-entries-models, models/esg-question-model, models/esg-report-models, models/esg-summary-models, models/organization-models, services/esg-score-report|esg_assessment, esg_entries, esg_options, esg_questions, esg_report, organizations, sites, users|—|[S15](#services-15)|
|[reports](#reports)|10|13|0|models/report-models, server/docx, server/pdf, server/pptx, server/reports, services/pdf|corporate_disclosures_question_values, corporate_disclosures_submissions, entries, esg_data_management_question_values, esg_data_management_submission_values, esg_data_management_submissions, esg_report, esg_reporting_aggregation_values, esg_reporting_aggregations, ghg_protocol_entries, ma_isic_classifications, organizations, questions, report_jobs, sites|[J1](#jobs-1), [J4](#jobs-4), [J7](#jobs-7), [J8](#jobs-8), [J9](#jobs-9), [J121](#jobs-121)|[S22](#services-22), [S23](#services-23), [S24](#services-24)|
|[esg](#esg)|12|29|7|models/ESG_Data_Management-models, services/ESG_Data_Management, services/ESG_Data_aggregation, services/es_data_management_calculation|audit_logs, corporate_disclosures_question_values, corporate_disclosures_submission_values, corporate_disclosures_submissions, entries, esg_data_management_categories, esg_data_management_pillars, esg_data_management_question_values, esg_data_management_sections, esg_data_management_submissions, esg_reporting_aggregation_values, esg_reporting_aggregations, ghg_protocol_entries, org_intensity_metrics, organization_frameworks, organizations, site_operational_metrics, sites, users|[J40](#jobs-40), [J46](#jobs-46), [J47](#jobs-47), [J48](#jobs-48), [J49](#jobs-49), [J50](#jobs-50), [J51](#jobs-51)|[S14](#services-14)|
|[files](#files)|4|3|0|models/attachments-models|entries, esg_assessment, esg_entries, esg_report, ghg_protocol_entries, organizations, sites|[J28](#jobs-28), [J29](#jobs-29), [J30](#jobs-30), [J55](#jobs-55), [J56](#jobs-56), [J57](#jobs-57), [J58](#jobs-58), [J59](#jobs-59)|[S25](#services-25)|
|[dashboard](#dashboard)|2|1|0|See entry points|entries, ghg_protocol_entries, organizations, questions, sites|—|[S13](#services-13)|
|[calculation](#calculation)|7|2|1|lib/cache, models/energy-models, models/summary-models, services/analytics, services/duckdb-service.ts, services/snapshot-service.ts|corporate_disclosures_submissions, entries, esg_data_management_pillars, esg_data_management_submissions, esg_site_snapshots, ghg_protocol_entries, org_intensity_metrics, organization_frameworks, organizations, questions, site_fuel_cv_overrides, sites|[J39](#jobs-39), [J61](#jobs-61)|[S11](#services-11)|
|[entries](#entries)|4|14|1|models/entries-models, models/question-models, services/database-form-engine|audit_logs, emission_factor_values, entries, formdefinitions, formversions, ghg_protocol_entries, questions, sites, users|[J31](#jobs-31), [J32](#jobs-32), [J33](#jobs-33), [J34](#jobs-34), [J35](#jobs-35), [J36](#jobs-36), [J63](#jobs-63), [J120](#jobs-120)|[S8](#services-8)|
|[sites](#sites)|3|7|0|lib/site-lock, models/site-models|entries, esg_data_management_question_values, esg_data_management_submission_values, esg_data_management_submissions, esg_reporting_aggregations, esg_site_snapshots, ghg_protocol_entries, organization_frameworks, organizations, sites, users|[J15](#jobs-15), [J41](#jobs-41), [J42](#jobs-42)|[S7](#services-7)|
|[organizations](#organizations)|5|10|1|lib/organization-frameworks.ts, models/admin-models, models/organization-models, server/organization|account, countries, growlity_admin_role, notifications, organization_frameworks, organizations, session, sites, states, users|—|[S5](#services-5)|
|[navigation](#navigation)|4|0|0|See entry points|—|—|—|

## remove

Removal candidates only. Experimental previews and fictional demo routes are separated from the live product. Test and Sentry sample routes exercise development behavior. Confirm dependencies before retiring them.

|Kind|Method or screen|Source|
|---|---|---|
|page| `/experimental/kpi-monitoring`| `src/app/(user)/experimental/kpi-monitoring/page.tsx:3` |
|api|GET `/api/sentry-example-api`| `src/app/api/sentry-example-api/route.ts:9` |
|api|GET `/api/test`| `src/app/api/test/route.ts:4` |
|api|GET `/api/test-schema`| `src/app/api/test-schema/route.ts:4` |
|page| `/sentry-example-page`| `src/app/sentry-example-page/page.tsx:14` |

## approvals

|Kind|Method or screen|Source|
|---|---|---|
|page| `/approval/esg-data-management/[site_token]/[pillar]`| `src/app/(user)/approval/esg-data-management/[site_token]/[pillar]/page.tsx:3` |
|page| `/approval/esg-data-management/[site_token]`| `src/app/(user)/approval/esg-data-management/[site_token]/page.tsx:3` |
|page| `/approval/esg-data-management`| `src/app/(user)/approval/esg-data-management/page.tsx:3` |
|page| `/approval/ghg-emission/[site_token]`| `src/app/(user)/approval/ghg-emission/[site_token]/page.tsx:3` |
|page| `/approval/ghg-emission`| `src/app/(user)/approval/ghg-emission/page.tsx:3` |
|page| `/approval/pending-review`| `src/app/(user)/approval/pending-review/page.tsx:9` |
|page| `/admin/approvals`| `src/app/admin/approvals/page.tsx:9` |
|api|POST `/api/admin/change-requests/[id]/decision`| `src/app/api/admin/change-requests/[id]/decision/route.ts:8` |
|api|GET `/api/admin/change-requests/[id]`| `src/app/api/admin/change-requests/[id]/route.ts:8` |
|api|GET `/api/admin/change-requests`| `src/app/api/admin/change-requests/route.ts:6` |
|api|GET `/api/approvals/esg-data-management/[packetId]`| `src/app/api/approvals/esg-data-management/[packetId]/route.ts:12` |
|api|POST `/api/approvals/esg-data-management/decision`| `src/app/api/approvals/esg-data-management/decision/route.ts:37` |
|api|GET `/api/approvals/esg-data-management`| `src/app/api/approvals/esg-data-management/route.ts:22` |
|api|POST `/api/approvals/ghg-emissions/decision`| `src/app/api/approvals/ghg-emissions/decision/route.ts:33` |
|api|GET `/api/approvals/ghg-emissions`| `src/app/api/approvals/ghg-emissions/route.ts:207` |

Table references — audit_logs (`src/app/api/approvals/esg-data-management/[packetId]/route.ts:56`), esg_data_management_question_values (`src/app/api/approvals/esg-data-management/decision/route.ts:291`), esg_data_management_submissions (`src/app/api/approvals/esg-data-management/decision/route.ts:82`), sites (`src/app/api/approvals/ghg-emissions/route.ts:244`), users (`src/app/api/approvals/esg-data-management/[packetId]/route.ts:57`)

## audit

|Kind|Method or screen|Source|
|---|---|---|
|page| `/audit-logs`| `src/app/(user)/audit-logs/page.tsx:7` |
|page| `/admin/admin-logs`| `src/app/admin/admin-logs/page.tsx:5` |
|page| `/admin/audit-logs`| `src/app/admin/audit-logs/page.tsx:5` |
|api|GET `/api/admin/admin-logs/[id]`| `src/app/api/admin/admin-logs/[id]/route.ts:8` |
|api|GET `/api/admin/admin-logs/filter-options`| `src/app/api/admin/admin-logs/filter-options/route.ts:7` |
|api|GET `/api/admin/admin-logs`| `src/app/api/admin/admin-logs/route.ts:7` |
|api|GET `/api/admin/audit-logs/[id]`| `src/app/api/admin/audit-logs/[id]/route.ts:11` |
|api|GET `/api/admin/audit-logs/actors/[userId]/summary`| `src/app/api/admin/audit-logs/actors/[userId]/summary/route.ts:7` |
|api|GET `/api/admin/audit-logs/archives/[archiveId]`| `src/app/api/admin/audit-logs/archives/[archiveId]/route.ts:10` |
|api|GET `/api/admin/audit-logs/export`| `src/app/api/admin/audit-logs/export/route.ts:12` |
|api|GET `/api/admin/audit-logs/filter-options`| `src/app/api/admin/audit-logs/filter-options/route.ts:7` |
|api|GET `/api/admin/audit-logs`| `src/app/api/admin/audit-logs/route.ts:7` |
|api|GET `/api/admin/dashboard/login-activity`| `src/app/api/admin/dashboard/login-activity/route.ts:31` |
|api|GET `/api/user/audit-logs/[id]`| `src/app/api/user/audit-logs/[id]/route.ts:10` |
|api|GET `/api/user/audit-logs/actors/[userId]/summary`| `src/app/api/user/audit-logs/actors/[userId]/summary/route.ts:7` |
|api|GET `/api/user/audit-logs/export`| `src/app/api/user/audit-logs/export/route.ts:11` |
|api|GET `/api/user/audit-logs/filter-options`| `src/app/api/user/audit-logs/filter-options/route.ts:7` |
|api|GET `/api/user/audit-logs`| `src/app/api/user/audit-logs/route.ts:7` |

Table references — audit_log_archives (`src/scripts/archive-audit-logs.ts:174`), audit_logs (`src/scripts/archive-audit-logs.ts:182`), corporate_disclosures_submissions (`src/models/log-models/esgDmAudit.ts:53`), esg_data_management_sections (`src/models/log-models/queryAuditLogs.ts:224`), esg_data_management_submissions (`src/models/log-models/esgDmAudit.ts:63`), esg_questions (`src/models/log-models/queryAuditLogs.ts:223`), growlity_admin_role (`src/models/log-models/queryAuditLogs.ts:493`), organizations (`src/models/log-models/queryAuditLogs.ts:590`), questions (`src/models/log-models/queryAuditLogs.ts:222`), session (`src/models/log-models/getAuditActor.ts:28`), sites (`src/models/log-models/queryAuditLogs.ts:659`), users (`src/models/log-models/queryAuditLogs.ts:492`)

## permissions

|Kind|Method or screen|Source|
|---|---|---|
|page| `/feature-unavailable`| `src/app/(user)/feature-unavailable/page.tsx:4` |
|page| `/users`| `src/app/(user)/users/page.tsx:46` |
|page| `/admin/access-denied`| `src/app/admin/access-denied/page.tsx:1` |
|page| `/admin/access-requests`| `src/app/admin/access-requests/page.tsx:7` |
|page| `/admin/role-management`| `src/app/admin/role-management/page.tsx:4` |
|page| `/admin/user`| `src/app/admin/user/page.tsx:53` |
|api|POST `/api/user/delete`| `src/app/api/(admin)/user/delete/route.tsx:13` |
|api|POST `/api/user/insert`| `src/app/api/(admin)/user/insert/route.tsx:16` |
|api|POST `/api/user/update`| `src/app/api/(admin)/user/update/route.tsx:13` |
|api|POST `/api/org-users/insert`| `src/app/api/(user)/org-users/insert/route.tsx:13` |
|api|GET `/api/org-users/list`| `src/app/api/(user)/org-users/list/route.tsx:7` |
|api|POST `/api/org-users/update`| `src/app/api/(user)/org-users/update/route.tsx:9` |
|api|GET `/api/admin/get-org-user`| `src/app/api/admin/get-org-user/route.ts:5` |
|api|POST `/api/admin/org-access-requests/[id]/cancel`| `src/app/api/admin/org-access-requests/[id]/cancel/route.ts:8` |
|api|POST `/api/admin/org-access-requests/[id]/decision`| `src/app/api/admin/org-access-requests/[id]/decision/route.ts:27` |
|api|GET,POST `/api/admin/org-access-requests`| `src/app/api/admin/org-access-requests/route.ts:16` |
|api|GET `/api/admin/organization-feature-access`| `src/app/api/admin/organization-feature-access/route.ts:7` |
|api|GET `/api/admin/role-management/staff`| `src/app/api/admin/role-management/staff/route.ts:6` |
|api|PUT `/api/admin/role-management/users/[userId]/permissions`| `src/app/api/admin/role-management/users/[userId]/permissions/route.ts:19` |
|api|DELETE,GET,PUT `/api/admin/role-management/users/[userId]`| `src/app/api/admin/role-management/users/[userId]/route.ts:10` |
|api|GET,POST `/api/admin/role-management/users`| `src/app/api/admin/role-management/users/route.ts:11` |
|api|GET `/api/feature-access`| `src/app/api/feature-access/route.ts:8` |
|api|GET `/api/user/organization-members`| `src/app/api/user/organization-members/route.ts:15` |

Table references — account (`src/app/api/admin/role-management/users/route.ts:102`), growlity_admin_role (`src/app/api/admin/role-management/users/route.ts:169`), growlity_admin_user_permission (`src/app/api/admin/role-management/users/route.ts:176`), organization_frameworks (`src/lib/feature-access/frameworkDashboards.ts:34`), organizations (`src/scripts/migrations/backfill-organization-feature-access.ts:8`), session (`src/app/api/admin/role-management/users/[userId]/route.ts:116`), users (`src/app/api/user/organization-members/route.ts:69`)

## accounts

|Kind|Method or screen|Source|
|---|---|---|
|page| `/choose-panel`| `src/app/(auth)/choose-panel/page.tsx:12` |
|page| `/login`| `src/app/(auth)/login/page.tsx:4` |
|page| `/reset-password/[token]`| `src/app/(auth)/reset-password/[token]/page.tsx:5` |
|page| `/reset-password`| `src/app/(auth)/reset-password/page.tsx:5` |
|page| `/user/setting`| `src/app/(user)/user/setting/page.tsx:33` |
|page| `/admin/user/setting`| `src/app/admin/user/setting/page.tsx:35` |
|api|POST `/api/user/change-name`| `src/app/api/(admin)/user/change-name/route.tsx:11` |
|api|POST `/api/user/change-password`| `src/app/api/(admin)/user/change-password/route.tsx:14` |
|api|GET `/api/admin/exit-impersonation`| `src/app/api/admin/exit-impersonation/route.ts:5` |
|api|GET,POST `/api/auth/[...all]`| `src/app/api/auth/[...all]/route.ts:4` |
|api|GET `/api/auth/session-status`| `src/app/api/auth/session-status/route.ts:5` |
|page| `/no-assign`| `src/app/no-assign/page.tsx:6` |
|page| `/`| `src/app/page.tsx:9` |

Table references — account (`src/app/api/(admin)/user/change-password/route.tsx:107`), growlity_admin_role (`src/models/user-models/AdminAccess.ts:67`), growlity_admin_user_permission (`src/models/user-models/AdminAccess.ts:68`), organizations (`src/app/no-assign/page.tsx:72`), session (`src/models/user-models/AuthUser.ts:41`), sites (`src/app/page.tsx:60`), users (`src/models/user-models/UserDetail.tsx:7`)

## materiality

|Kind|Method or screen|Source|
|---|---|---|
|page| `/materiality-assessment/activity`| `src/app/(user)/materiality-assessment/activity/page.tsx:5` |
|page| `/materiality-assessment/assessments/[id]/launch`| `src/app/(user)/materiality-assessment/assessments/[id]/launch/page.tsx:13` |
|page| `/materiality-assessment/assessments/[id]`| `src/app/(user)/materiality-assessment/assessments/[id]/page.tsx:10` |
|page| `/materiality-assessment/assessments/[id]/questions`| `src/app/(user)/materiality-assessment/assessments/[id]/questions/page.tsx:38` |
|page| `/materiality-assessment/assessments/[id]/responses`| `src/app/(user)/materiality-assessment/assessments/[id]/responses/page.tsx:17` |
|page| `/materiality-assessment/assessments/[id]/results`| `src/app/(user)/materiality-assessment/assessments/[id]/results/page.tsx:4` |
|page| `/materiality-assessment/assessments/[id]/settings`| `src/app/(user)/materiality-assessment/assessments/[id]/settings/page.tsx:10` |
|page| `/materiality-assessment/assessments/new`| `src/app/(user)/materiality-assessment/assessments/new/page.tsx:9` |
|page| `/materiality-assessment/dashboard`| `src/app/(user)/materiality-assessment/dashboard/page.tsx:3` |
|page| `/materiality-assessment/library`| `src/app/(user)/materiality-assessment/library/page.tsx:29` |
|page| `/materiality-assessment/matrix`| `src/app/(user)/materiality-assessment/matrix/page.tsx:3` |
|page| `/materiality-assessment`| `src/app/(user)/materiality-assessment/page.tsx:3` |
|page| `/materiality-assessment/responses/[invitation]`| `src/app/(user)/materiality-assessment/responses/[invitation]/page.tsx:9` |
|page| `/materiality-assessment/stakeholders/groups`| `src/app/(user)/materiality-assessment/stakeholders/groups/page.tsx:5` |
|page| `/materiality-assessment/stakeholders`| `src/app/(user)/materiality-assessment/stakeholders/page.tsx:3` |
|page| `/materiality-assessment/surveys`| `src/app/(user)/materiality-assessment/surveys/page.tsx:9` |
|page| `/reports/materiality-assessment/[code]`| `src/app/(user)/reports/materiality-assessment/[code]/page.tsx:15` |
|page| `/reports/materiality-assessment`| `src/app/(user)/reports/materiality-assessment/page.tsx:11` |
|page| `/admin/materiality-assessment/frameworks`| `src/app/admin/materiality-assessment/frameworks/page.tsx:3` |
|page| `/admin/materiality-assessment/org-questions`| `src/app/admin/materiality-assessment/org-questions/page.tsx:19` |
|page| `/admin/materiality-assessment`| `src/app/admin/materiality-assessment/page.tsx:4` |
|page| `/admin/materiality-assessment/questions/[id]`| `src/app/admin/materiality-assessment/questions/[id]/page.tsx:22` |
|page| `/admin/materiality-assessment/questions/import`| `src/app/admin/materiality-assessment/questions/import/page.tsx:8` |
|page| `/admin/materiality-assessment/questions/new`| `src/app/admin/materiality-assessment/questions/new/page.tsx:7` |
|page| `/admin/materiality-assessment/questions`| `src/app/admin/materiality-assessment/questions/page.tsx:24` |
|page| `/admin/materiality-assessment/stakeholder-groups`| `src/app/admin/materiality-assessment/stakeholder-groups/page.tsx:10` |
|page| `/admin/materiality-assessment/topics`| `src/app/admin/materiality-assessment/topics/page.tsx:3` |
|page| `/admin/materiality-assessment/translations`| `src/app/admin/materiality-assessment/translations/page.tsx:19` |
|api|POST `/api/admin/materiality-assessment/classifications/[code]/restore`| `src/app/api/admin/materiality-assessment/classifications/[code]/restore/route.ts:6` |
|api|DELETE,GET,PATCH `/api/admin/materiality-assessment/classifications/[code]`| `src/app/api/admin/materiality-assessment/classifications/[code]/route.ts:19` |
|api|GET `/api/admin/materiality-assessment/classifications`| `src/app/api/admin/materiality-assessment/classifications/route.ts:14` |
|api|POST `/api/admin/materiality-assessment/frameworks/[code]/restore`| `src/app/api/admin/materiality-assessment/frameworks/[code]/restore/route.ts:6` |
|api|DELETE,GET,PATCH `/api/admin/materiality-assessment/frameworks/[code]`| `src/app/api/admin/materiality-assessment/frameworks/[code]/route.ts:9` |
|api|GET,POST `/api/admin/materiality-assessment/frameworks`| `src/app/api/admin/materiality-assessment/frameworks/route.ts:8` |
|api|POST `/api/admin/materiality-assessment/org-questions/[id]/copy`| `src/app/api/admin/materiality-assessment/org-questions/[id]/copy/route.ts:16` |
|api|GET `/api/admin/materiality-assessment/org-questions`| `src/app/api/admin/materiality-assessment/org-questions/route.ts:16` |
|api|POST `/api/admin/materiality-assessment/questions/[id]/restore`| `src/app/api/admin/materiality-assessment/questions/[id]/restore/route.ts:6` |
|api|DELETE,GET,PATCH `/api/admin/materiality-assessment/questions/[id]`| `src/app/api/admin/materiality-assessment/questions/[id]/route.ts:10` |
|api|POST `/api/admin/materiality-assessment/questions/import`| `src/app/api/admin/materiality-assessment/questions/import/route.ts:11` |
|api|GET,POST `/api/admin/materiality-assessment/questions`| `src/app/api/admin/materiality-assessment/questions/route.ts:21` |
|api|GET `/api/admin/materiality-assessment/stakeholder-groups`| `src/app/api/admin/materiality-assessment/stakeholder-groups/route.ts:7` |
|api|POST `/api/admin/materiality-assessment/topics/[id]/restore`| `src/app/api/admin/materiality-assessment/topics/[id]/restore/route.ts:6` |
|api|DELETE,GET,PATCH `/api/admin/materiality-assessment/topics/[id]`| `src/app/api/admin/materiality-assessment/topics/[id]/route.ts:10` |
|api|GET,POST `/api/admin/materiality-assessment/topics`| `src/app/api/admin/materiality-assessment/topics/route.ts:9` |
|api|PUT `/api/admin/materiality-assessment/translations/[table]/[id]`| `src/app/api/admin/materiality-assessment/translations/[table]/[id]/route.ts:31` |
|api|GET `/api/admin/materiality-assessment/translations`| `src/app/api/admin/materiality-assessment/translations/route.ts:22` |
|api|GET `/api/cron/materiality-auto-close`| `src/app/api/cron/materiality-auto-close/route.ts:5` |
|api|POST `/api/materiality-assessment/assessments/[id]/close`| `src/app/api/materiality-assessment/assessments/[id]/close/route.ts:6` |
|api|POST `/api/materiality-assessment/assessments/[id]/invitations/remind`| `src/app/api/materiality-assessment/assessments/[id]/invitations/remind/route.ts:14` |
|api|GET,POST `/api/materiality-assessment/assessments/[id]/invitations`| `src/app/api/materiality-assessment/assessments/[id]/invitations/route.ts:25` |
|api|POST `/api/materiality-assessment/assessments/[id]/launch`| `src/app/api/materiality-assessment/assessments/[id]/launch/route.ts:8` |
|api|PUT `/api/materiality-assessment/assessments/[id]/questions`| `src/app/api/materiality-assessment/assessments/[id]/questions/route.ts:12` |
|api|POST `/api/materiality-assessment/assessments/[id]/recalculate`| `src/app/api/materiality-assessment/assessments/[id]/recalculate/route.ts:6` |
|api|POST `/api/materiality-assessment/assessments/[id]/reopen`| `src/app/api/materiality-assessment/assessments/[id]/reopen/route.ts:6` |
|api|POST `/api/materiality-assessment/assessments/[id]/report/pdf`| `src/app/api/materiality-assessment/assessments/[id]/report/pdf/route.ts:15` |
|api|GET `/api/materiality-assessment/assessments/[id]/report`| `src/app/api/materiality-assessment/assessments/[id]/report/route.ts:13` |
|api|POST `/api/materiality-assessment/assessments/[id]/restore`| `src/app/api/materiality-assessment/assessments/[id]/restore/route.ts:6` |
|api|GET `/api/materiality-assessment/assessments/[id]/results`| `src/app/api/materiality-assessment/assessments/[id]/results/route.ts:6` |
|api|DELETE,GET,PATCH `/api/materiality-assessment/assessments/[id]`| `src/app/api/materiality-assessment/assessments/[id]/route.ts:9` |
|api|GET,POST `/api/materiality-assessment/assessments`| `src/app/api/materiality-assessment/assessments/route.ts:13` |
|api|GET `/api/materiality-assessment/classifications`| `src/app/api/materiality-assessment/classifications/route.ts:10` |
|api|GET `/api/materiality-assessment/frameworks`| `src/app/api/materiality-assessment/frameworks/route.ts:5` |
|api|POST `/api/materiality-assessment/invitations/[id]/resend`| `src/app/api/materiality-assessment/invitations/[id]/resend/route.ts:7` |
|api|DELETE `/api/materiality-assessment/invitations/[id]`| `src/app/api/materiality-assessment/invitations/[id]/route.ts:6` |
|api|POST `/api/materiality-assessment/questions/[id]/restore`| `src/app/api/materiality-assessment/questions/[id]/restore/route.ts:6` |
|api|DELETE,PATCH `/api/materiality-assessment/questions/[id]`| `src/app/api/materiality-assessment/questions/[id]/route.ts:11` |
|api|POST `/api/materiality-assessment/questions/import`| `src/app/api/materiality-assessment/questions/import/route.ts:8` |
|api|GET,POST `/api/materiality-assessment/questions`| `src/app/api/materiality-assessment/questions/route.ts:23` |
|api|GET `/api/materiality-assessment/stakeholder-groups`| `src/app/api/materiality-assessment/stakeholder-groups/route.ts:7` |
|api|POST `/api/materiality-assessment/stakeholders/[id]/restore`| `src/app/api/materiality-assessment/stakeholders/[id]/restore/route.ts:6` |
|api|DELETE,PATCH `/api/materiality-assessment/stakeholders/[id]`| `src/app/api/materiality-assessment/stakeholders/[id]/route.ts:9` |
|api|POST `/api/materiality-assessment/stakeholders/import`| `src/app/api/materiality-assessment/stakeholders/import/route.ts:6` |
|api|GET,POST `/api/materiality-assessment/stakeholders`| `src/app/api/materiality-assessment/stakeholders/route.ts:14` |
|api|GET `/api/materiality-assessment/topics`| `src/app/api/materiality-assessment/topics/route.ts:6` |
|api|PUT `/api/materiality-survey/[token]/answers`| `src/app/api/materiality-survey/[token]/answers/route.ts:18` |
|page| `/survey/fill`| `src/app/survey/fill/page.tsx:8` |
|page| `/survey/materiality/[token]`| `src/app/survey/materiality/[token]/page.tsx:26` |
|page| `/survey/materiality/preview/[ref]`| `src/app/survey/materiality/preview/[ref]/page.tsx:13` |

Table references — ma_assessments (`src/models/materiality-assessment/survey.ts:283`), ma_frameworks (`src/models/materiality-assessment/topics.ts:113`), ma_invitations (`src/models/materiality-assessment/survey.ts:242`), ma_isic_classifications (`src/models/materiality-assessment/reports.ts:235`), ma_question_classifications (`src/models/materiality-assessment/questions.ts:620`), ma_questions (`src/models/materiality-assessment/topics.ts:203`), ma_stakeholder_groups (`src/models/materiality-assessment/stakeholders.ts:291`), ma_stakeholders (`src/models/materiality-assessment/survey.ts:55`), ma_topics (`src/models/materiality-assessment/topics.ts:218`), organizations (`src/models/materiality-assessment/survey.ts:284`), sites (`src/models/materiality-assessment/reports.ts:230`)

## suppliers

|Kind|Method or screen|Source|
|---|---|---|
|page| `/supplier/actions`| `src/app/(supplier)/supplier/(portal)/actions/page.tsx:8` |
|page| `/supplier/assessments/[ref]`| `src/app/(supplier)/supplier/(portal)/assessments/[ref]/page.tsx:9` |
|page| `/supplier`| `src/app/(supplier)/supplier/(portal)/page.tsx:8` |
|page| `/supplier/results`| `src/app/(supplier)/supplier/(portal)/results/page.tsx:14` |
|page| `/supplier/welcome`| `src/app/(supplier)/supplier/welcome/page.tsx:6` |
|page| `/supplier-assessment/actions`| `src/app/(user)/supplier-assessment/actions/page.tsx:5` |
|page| `/supplier-assessment/campaigns`| `src/app/(user)/supplier-assessment/campaigns/page.tsx:5` |
|page| `/supplier-assessment/dashboard`| `src/app/(user)/supplier-assessment/dashboard/page.tsx:6` |
|page| `/supplier-assessment/how-it-works`| `src/app/(user)/supplier-assessment/how-it-works/page.tsx:6` |
|page| `/supplier-assessment`| `src/app/(user)/supplier-assessment/page.tsx:3` |
|page| `/supplier-assessment/question-bank`| `src/app/(user)/supplier-assessment/question-bank/page.tsx:6` |
|page| `/supplier-assessment/questionnaires/[ref]`| `src/app/(user)/supplier-assessment/questionnaires/[ref]/page.tsx:8` |
|page| `/supplier-assessment/questionnaires/builder`| `src/app/(user)/supplier-assessment/questionnaires/builder/page.tsx:8` |
|page| `/supplier-assessment/questionnaires`| `src/app/(user)/supplier-assessment/questionnaires/page.tsx:5` |
|page| `/supplier-assessment/reviews/[ref]`| `src/app/(user)/supplier-assessment/reviews/[ref]/page.tsx:9` |
|page| `/supplier-assessment/reviews`| `src/app/(user)/supplier-assessment/reviews/page.tsx:5` |
|page| `/supplier-assessment/send`| `src/app/(user)/supplier-assessment/send/page.tsx:8` |
|page| `/supplier-assessment/suppliers/[ref]`| `src/app/(user)/supplier-assessment/suppliers/[ref]/page.tsx:11` |
|page| `/supplier-assessment/suppliers/import`| `src/app/(user)/supplier-assessment/suppliers/import/page.tsx:5` |
|page| `/supplier-assessment/suppliers`| `src/app/(user)/supplier-assessment/suppliers/page.tsx:5` |
|page| `/admin/supplier-assessment/client-question-creation/[orgId]/import`| `src/app/admin/supplier-assessment/client-question-creation/[orgId]/import/page.tsx:7` |
|page| `/admin/supplier-assessment/client-question-creation/[orgId]`| `src/app/admin/supplier-assessment/client-question-creation/[orgId]/page.tsx:9` |
|page| `/admin/supplier-assessment/client-question-creation`| `src/app/admin/supplier-assessment/client-question-creation/page.tsx:6` |
|page| `/admin/supplier-assessment/client-questions`| `src/app/admin/supplier-assessment/client-questions/page.tsx:8` |
|page| `/admin/supplier-assessment`| `src/app/admin/supplier-assessment/page.tsx:3` |
|page| `/admin/supplier-assessment/question-bank/import`| `src/app/admin/supplier-assessment/question-bank/import/page.tsx:5` |
|page| `/admin/supplier-assessment/question-bank`| `src/app/admin/supplier-assessment/question-bank/page.tsx:7` |
|page| `/admin/supplier-assessment/questionnaires/builder`| `src/app/admin/supplier-assessment/questionnaires/builder/page.tsx:8` |
|page| `/admin/supplier-assessment/questionnaires`| `src/app/admin/supplier-assessment/questionnaires/page.tsx:6` |
|page| `/admin/supplier-assessment/themes`| `src/app/admin/supplier-assessment/themes/page.tsx:8` |
|api|POST `/api/admin/supplier-assessment/client-questions/[ref]/copy`| `src/app/api/admin/supplier-assessment/client-questions/[ref]/copy/route.ts:16` |
|api|PATCH `/api/admin/supplier-assessment/orgs/[orgId]/questions/[ref]`| `src/app/api/admin/supplier-assessment/orgs/[orgId]/questions/[ref]/route.ts:6` |
|api|POST `/api/admin/supplier-assessment/orgs/[orgId]/questions/import`| `src/app/api/admin/supplier-assessment/orgs/[orgId]/questions/import/route.ts:5` |
|api|POST `/api/admin/supplier-assessment/orgs/[orgId]/questions`| `src/app/api/admin/supplier-assessment/orgs/[orgId]/questions/route.ts:5` |
|api|PATCH `/api/admin/supplier-assessment/pillars/[ref]`| `src/app/api/admin/supplier-assessment/pillars/[ref]/route.ts:11` |
|api|POST `/api/admin/supplier-assessment/questionnaires/[ref]/duplicate`| `src/app/api/admin/supplier-assessment/questionnaires/[ref]/duplicate/route.ts:6` |
|api|PATCH `/api/admin/supplier-assessment/questionnaires/[ref]`| `src/app/api/admin/supplier-assessment/questionnaires/[ref]/route.ts:7` |
|api|POST `/api/admin/supplier-assessment/questionnaires`| `src/app/api/admin/supplier-assessment/questionnaires/route.ts:6` |
|api|PATCH `/api/admin/supplier-assessment/questions/[ref]`| `src/app/api/admin/supplier-assessment/questions/[ref]/route.ts:7` |
|api|POST `/api/admin/supplier-assessment/questions/import`| `src/app/api/admin/supplier-assessment/questions/import/route.ts:6` |
|api|POST `/api/admin/supplier-assessment/questions`| `src/app/api/admin/supplier-assessment/questions/route.ts:6` |
|api|PATCH `/api/admin/supplier-assessment/themes/[ref]`| `src/app/api/admin/supplier-assessment/themes/[ref]/route.ts:14` |
|api|POST `/api/admin/supplier-assessment/themes`| `src/app/api/admin/supplier-assessment/themes/route.ts:10` |
|api|GET `/api/cron/supplier-translations`| `src/app/api/cron/supplier-translations/route.ts:5` |
|api|GET `/api/esg-dashboard/environmental/supplier-env`| `src/app/api/esg-dashboard/environmental/supplier-env/route.ts:8` |
|api|POST `/api/supplier-assessment/actions/[ref]/close`| `src/app/api/supplier-assessment/actions/[ref]/close/route.ts:15` |
|api|POST `/api/supplier-assessment/actions/[ref]/extension`| `src/app/api/supplier-assessment/actions/[ref]/extension/route.ts:13` |
|api|POST `/api/supplier-assessment/actions/[ref]/reopen`| `src/app/api/supplier-assessment/actions/[ref]/reopen/route.ts:14` |
|api|POST `/api/supplier-assessment/assessments/[ref]/accept-evidenced`| `src/app/api/supplier-assessment/assessments/[ref]/accept-evidenced/route.ts:8` |
|api|POST `/api/supplier-assessment/assessments/[ref]/actions`| `src/app/api/supplier-assessment/assessments/[ref]/actions/route.ts:25` |
|api|POST `/api/supplier-assessment/assessments/[ref]/approve`| `src/app/api/supplier-assessment/assessments/[ref]/approve/route.ts:8` |
|api|PATCH `/api/supplier-assessment/assessments/[ref]/verdicts`| `src/app/api/supplier-assessment/assessments/[ref]/verdicts/route.ts:16` |
|api|POST `/api/supplier-assessment/campaigns/[ref]/remind`| `src/app/api/supplier-assessment/campaigns/[ref]/remind/route.ts:7` |
|api|POST `/api/supplier-assessment/campaigns`| `src/app/api/supplier-assessment/campaigns/route.ts:21` |
|api|GET `/api/supplier-assessment/files/[ref]`| `src/app/api/supplier-assessment/files/[ref]/route.ts:7` |
|api|POST `/api/supplier-assessment/questionnaires/[ref]/duplicate`| `src/app/api/supplier-assessment/questionnaires/[ref]/duplicate/route.ts:5` |
|api|PATCH `/api/supplier-assessment/questionnaires/[ref]`| `src/app/api/supplier-assessment/questionnaires/[ref]/route.ts:6` |
|api|POST `/api/supplier-assessment/questionnaires`| `src/app/api/supplier-assessment/questionnaires/route.ts:5` |
|api|POST `/api/supplier-assessment/suppliers/[ref]/resend-login`| `src/app/api/supplier-assessment/suppliers/[ref]/resend-login/route.ts:9` |
|api|DELETE,PATCH `/api/supplier-assessment/suppliers/[ref]`| `src/app/api/supplier-assessment/suppliers/[ref]/route.ts:10` |
|api|POST `/api/supplier-assessment/suppliers/bulk`| `src/app/api/supplier-assessment/suppliers/bulk/route.ts:29` |
|api|GET `/api/supplier-assessment/suppliers/lookup`| `src/app/api/supplier-assessment/suppliers/lookup/route.ts:5` |
|api|POST `/api/supplier-assessment/suppliers`| `src/app/api/supplier-assessment/suppliers/route.ts:10` |
|api|POST `/api/supplier-portal/actions/[ref]/extension`| `src/app/api/supplier-portal/actions/[ref]/extension/route.ts:17` |
|api|POST `/api/supplier-portal/actions/[ref]/respond`| `src/app/api/supplier-portal/actions/[ref]/respond/route.ts:19` |
|api|POST `/api/supplier-portal/actions/[ref]/upload-url`| `src/app/api/supplier-portal/actions/[ref]/upload-url/route.ts:7` |
|api|PUT `/api/supplier-portal/assessments/[ref]/answers`| `src/app/api/supplier-portal/assessments/[ref]/answers/route.ts:18` |
|api|POST `/api/supplier-portal/assessments/[ref]/files`| `src/app/api/supplier-portal/assessments/[ref]/files/route.ts:13` |
|api|POST `/api/supplier-portal/assessments/[ref]/files/upload-url`| `src/app/api/supplier-portal/assessments/[ref]/files/upload-url/route.ts:7` |
|api|POST `/api/supplier-portal/assessments/[ref]/submit`| `src/app/api/supplier-portal/assessments/[ref]/submit/route.ts:11` |
|api|POST `/api/supplier-portal/consent`| `src/app/api/supplier-portal/consent/route.ts:11` |
|api|DELETE,GET `/api/supplier-portal/files/[ref]`| `src/app/api/supplier-portal/files/[ref]/route.ts:7` |
|api|POST `/api/supplier-portal/locale`| `src/app/api/supplier-portal/locale/route.ts:10` |
|api|POST `/api/supplier-portal/password`| `src/app/api/supplier-portal/password/route.ts:11` |

Table references — account (`src/models/supplier-models/SupplierPortal.ts:56`), corporate_disclosures_submissions (`src/app/api/esg-dashboard/environmental/supplier-env/route.ts:279`), countries (`src/models/supplier-models/Suppliers.ts:144`), esg_data_management_pillars (`src/app/api/esg-dashboard/environmental/supplier-env/route.ts:57`), esg_data_management_submissions (`src/app/api/esg-dashboard/environmental/supplier-env/route.ts:72`), organizations (`src/models/supplier-models/SupplierPortal.ts:70`), sa_actions (`src/models/supplier-models/Dashboard.ts:43`), sa_answers (`src/scripts/migrate/supplier-rescore.ts:48`), sa_assessments (`src/scripts/migrate/supplier-rescore.ts:53`), sa_campaigns (`src/models/supplier-models/Questions.ts:223`), sa_files (`src/models/supplier-models/Files.ts:165`), sa_org_suppliers (`src/scripts/migrate/supplier-categories-general.ts:38`), sa_pillars (`src/scripts/setup/seed-supplier-topics.ts:33`), sa_question_options (`src/scripts/setup/seed-supplier-ssa.ts:255`), sa_questionnaire_questions (`src/models/supplier-models/Questions.ts:486`), sa_questionnaires (`src/scripts/setup/seed-supplier-ssa.ts:289`), sa_questions (`src/scripts/setup/seed-supplier-bank.ts:2681`), sa_supplier_users (`src/models/supplier-models/SupplierUser.ts:22`), sa_suppliers (`src/models/supplier-models/Suppliers.ts:156`), sa_themes (`src/scripts/setup/seed-supplier-topics.ts:46`), sa_translation_jobs (`src/lib/supplier-assessment/translation.ts:399`), sites (`src/app/api/esg-dashboard/environmental/supplier-env/route.ts:47`), users (`src/models/supplier-models/SupplierUser.ts:21`)

## decarbonisation

|Kind|Method or screen|Source|
|---|---|---|
|page| `/decarbonisation/[siteToken]/[tab]`| `src/app/(user)/decarbonisation/[siteToken]/[tab]/page.tsx:6` |
|page| `/decarbonisation/[siteToken]`| `src/app/(user)/decarbonisation/[siteToken]/page.tsx:9` |
|page| `/decarbonisation/targets/[[...slug]]`| `src/app/(user)/decarbonisation/targets/[[...slug]]/page.tsx:9` |
|action| `server action`| `src/app/(user)/decarbonisation/targets/actions.ts:1` |
|page| `/reports/decarbonisation/[siteToken]`| `src/app/(user)/reports/decarbonisation/[siteToken]/page.tsx:14` |
|api|POST `/api/user/decarbonisation/management-summary/export`| `src/app/api/user/decarbonisation/management-summary/export/route.ts:21` |
|api|GET `/api/user/decarbonisation/management-summary`| `src/app/api/user/decarbonisation/management-summary/route.ts:15` |
|api|GET,POST `/api/user/decarbonisation/targets/[id]/action-plan`| `src/app/api/user/decarbonisation/targets/[id]/action-plan/route.ts:19` |
|api|POST `/api/user/decarbonisation/targets/[id]/action-plan/translations`| `src/app/api/user/decarbonisation/targets/[id]/action-plan/translations/route.ts:16` |
|api|POST `/api/user/decarbonisation/targets/[id]/activate`| `src/app/api/user/decarbonisation/targets/[id]/activate/route.ts:10` |
|api|POST `/api/user/decarbonisation/targets/[id]/baseline/finalize`| `src/app/api/user/decarbonisation/targets/[id]/baseline/finalize/route.ts:10` |
|api|GET,POST `/api/user/decarbonisation/targets/[id]/baseline`| `src/app/api/user/decarbonisation/targets/[id]/baseline/route.ts:10` |
|api|GET `/api/user/decarbonisation/targets/[id]/monthly-inventory`| `src/app/api/user/decarbonisation/targets/[id]/monthly-inventory/route.ts:13` |
|api|GET,PUT `/api/user/decarbonisation/targets/[id]/personal-checklist`| `src/app/api/user/decarbonisation/targets/[id]/personal-checklist/route.ts:16` |
|api|GET `/api/user/decarbonisation/targets/[id]/revisions`| `src/app/api/user/decarbonisation/targets/[id]/revisions/route.ts:7` |
|api|DELETE,GET,PATCH `/api/user/decarbonisation/targets/[id]`| `src/app/api/user/decarbonisation/targets/[id]/route.ts:10` |
|api|GET `/api/user/decarbonisation/targets/baseline`| `src/app/api/user/decarbonisation/targets/baseline/route.ts:8` |
|api|GET `/api/user/decarbonisation/targets/minimum-reference`| `src/app/api/user/decarbonisation/targets/minimum-reference/route.ts:9` |
|api|GET `/api/user/decarbonisation/targets/physical-activity`| `src/app/api/user/decarbonisation/targets/physical-activity/route.ts:8` |
|api|GET,POST `/api/user/decarbonisation/targets`| `src/app/api/user/decarbonisation/targets/route.ts:8` |

Table references — corporate_disclosures_question_values (`src/models/decarbonisation-models/target.service.ts:1539`), corporate_disclosures_submissions (`src/models/decarbonisation-models/target.service.ts:1540`), countries (`src/models/decarbonisation-models/organization-clock.ts:35`), decarbonisation_revisions (`src/models/decarbonisation-models/revision.repository.ts:54`), decarbonisation_targets (`src/services/decarbonisation/generation-orchestration.server.ts:421`), emission_factor_values (`src/models/decarbonisation-models/action-source-evidence.server.ts:101`), entries (`src/models/decarbonisation-models/target.service.ts:927`), esg_data_management_question_values (`src/models/decarbonisation-models/action-supplemental-evidence.server.ts:125`), esg_data_management_submissions (`src/models/decarbonisation-models/action-supplemental-evidence.server.ts:126`), exceptional_emission_factors (`src/models/decarbonisation-models/action-source-evidence.server.ts:159`), ghg_protocol_entries (`src/models/decarbonisation-models/target.service.ts:941`), org_intensity_metrics (`src/models/decarbonisation-models/action-supplemental-evidence.server.ts:243`), organizations (`src/services/decarbonisation/generation-orchestration.server.ts:318`), questions (`src/models/decarbonisation-models/target.service.ts:943`), session (`src/services/decarbonisation/generation-orchestration.server.ts:282`), site_operational_metrics (`src/models/decarbonisation-models/target.service.ts:235`), sites (`src/services/decarbonisation/generation-orchestration.server.ts:313`), users (`src/services/decarbonisation/generation-orchestration.server.ts:282`)

## brsr

|Kind|Method or screen|Source|
|---|---|---|
|page| `/brsr/data-upload`| `src/app/(user)/brsr/data-upload/page.tsx:10` |
|page| `/brsr/overview`| `src/app/(user)/brsr/overview/page.tsx:39` |
|page| `/brsr/review`| `src/app/(user)/brsr/review/page.tsx:10` |
|api|GET `/api/brsr/comparison`| `src/app/api/brsr/comparison/route.ts:6` |
|api|POST `/api/brsr/empty`| `src/app/api/brsr/empty/route.ts:9` |
|api|GET `/api/brsr/get`| `src/app/api/brsr/get/route.ts:7` |
|api|GET,POST `/api/brsr/report/generate`| `src/app/api/brsr/report/generate/route.ts:9` |
|api|POST `/api/brsr/save`| `src/app/api/brsr/save/route.ts:7` |
|api|POST `/api/brsr/upload`| `src/app/api/brsr/upload/route.ts:10` |
|api|GET `/api/brsr/xbrl/jobs/[jobId]/download`| `src/app/api/brsr/xbrl/jobs/[jobId]/download/route.ts:7` |
|api|GET `/api/brsr/xbrl/jobs/[jobId]`| `src/app/api/brsr/xbrl/jobs/[jobId]/route.ts:6` |
|api|POST `/api/brsr/xbrl/jobs`| `src/app/api/brsr/xbrl/jobs/route.ts:8` |
|api|POST `/api/internal/brsr-xbrl/jobs/[jobId]/complete`| `src/app/api/internal/brsr-xbrl/jobs/[jobId]/complete/route.ts:15` |
|api|POST `/api/internal/brsr-xbrl/jobs/[jobId]/fail`| `src/app/api/internal/brsr-xbrl/jobs/[jobId]/fail/route.ts:6` |
|api|GET `/api/internal/brsr-xbrl/next-job`| `src/app/api/internal/brsr-xbrl/next-job/route.ts:5` |
|api|POST `/api/internal/brsr-xbrl/reconcile`| `src/app/api/internal/brsr-xbrl/reconcile/route.ts:5` |

Table references — brsr_generation_payloads (`src/services/brsr/brsr-payload-transformer.ts:1003`), brsr_reports (`src/services/brsr/brsr-payload-transformer.ts:421`), corporate_disclosures_submissions (`src/services/brsr/brsr-payload-transformer.ts:315`), esg_data_management_question_values (`src/services/brsr/brsr-payload-transformer.ts:193`), esg_data_management_submissions (`src/services/brsr/brsr-payload-transformer.ts:192`), esg_site_snapshots (`src/services/brsr/brsr-payload-transformer.ts:383`), org_intensity_metrics (`src/services/brsr/brsr-payload-transformer.ts:352`), organizations (`src/services/brsr/brsr-payload-transformer.ts:151`), sites (`src/services/brsr/brsr-payload-transformer.ts:157`)

## assistant

|Kind|Method or screen|Source|
|---|---|---|
|page| `/admin/ai-corrections`| `src/app/admin/ai-corrections/page.tsx:17` |
|page| `/admin/ai-settings`| `src/app/admin/ai-settings/page.tsx:2` |
|api|GET `/api/admin/knowledge/presigned-url`| `src/app/api/admin/knowledge/presigned-url/route.ts:6` |
|api|DELETE,GET,POST `/api/admin/knowledge`| `src/app/api/admin/knowledge/route.ts:8` |
|api|POST `/api/assistant/chat`| `src/app/api/assistant/chat/route.ts:90` |
|api|DELETE,GET `/api/assistant/chat/sessions`| `src/app/api/assistant/chat/sessions/route.ts:6` |
|api|GET `/api/assistant/context/esg-summary`| `src/app/api/assistant/context/esg-summary/route.ts:7` |
|api|GET `/api/assistant/context/ghg-summary`| `src/app/api/assistant/context/ghg-summary/route.ts:7` |
|api|GET `/api/assistant/context/scopes`| `src/app/api/assistant/context/scopes/route.ts:7` |
|api|DELETE,GET,PATCH `/api/assistant/corrections`| `src/app/api/assistant/corrections/route.ts:12` |
|api|GET `/api/assistant/eval/results`| `src/app/api/assistant/eval/results/route.ts:6` |
|api|POST `/api/assistant/eval/run`| `src/app/api/assistant/eval/run/route.ts:6` |
|api|GET `/api/assistant/eval-weekly`| `src/app/api/assistant/eval-weekly/route.ts:6` |
|api|POST `/api/assistant/feedback`| `src/app/api/assistant/feedback/route.ts:10` |
|api|POST `/api/assistant/fine-tune`| `src/app/api/assistant/fine-tune/route.ts:11` |
|api|POST `/api/assistant/status-check`| `src/app/api/assistant/status-check/route.ts:98` |
|page| `/detached-chat`| `src/app/detached-chat/page.tsx:15` |

Table references — ai_active_models (`src/services/assistant/modelRegistry.ts:62`), ai_chat_messages (`src/services/assistant/preferenceStore.ts:39`), ai_chat_sessions (`src/models/assistant/saveChatMessage.ts:10`), ai_corrections (`src/services/assistant/fineTuneTrigger.ts:149`), ai_eval_results (`src/services/assistant/evalRunner.ts:93`), ai_fine_tuning_jobs (`src/services/assistant/fineTuneTrigger.ts:138`), ai_knowledge_chunks (`src/services/assistant/knowledgeStore.ts:432`), ai_knowledge_docs (`src/services/assistant/knowledgeStore.ts:415`), ai_preference_pairs (`src/services/assistant/preferenceStore.ts:70`), organizations (`src/services/assistant/knowledgeStore.ts:351`), users (`src/app/api/assistant/chat/route.ts:104`)

## kpi

|Kind|Method or screen|Source|
|---|---|---|
|action| `server action`| `src/app/(user)/kpi-monitoring/actions.ts:1` |
|action| `server action`| `src/app/(user)/kpi-monitoring/insert-data/actions.ts:1` |
|page| `/kpi-monitoring/library/[[...location]]`| `src/app/(user)/kpi-monitoring/library/[[...location]]/page.tsx:8` |
|page| `/kpi-monitoring/my-kpis/[[...location]]`| `src/app/(user)/kpi-monitoring/my-kpis/[[...location]]/page.tsx:12` |
|page| `/kpi-monitoring`| `src/app/(user)/kpi-monitoring/page.tsx:28` |
|page| `/reports/kpi/[[...location]]`| `src/app/(user)/reports/kpi/[[...location]]/page.tsx:15` |
|api|GET `/api/export-kpi-report-docx`| `src/app/api/export-kpi-report-docx/route.ts:5` |
|api|GET `/api/kpi-report-preview/file`| `src/app/api/kpi-report-preview/file/route.ts:4` |
|api|GET `/api/kpi-report-preview`| `src/app/api/kpi-report-preview/route.ts:4` |

Table references — corporate_disclosures_question_values (`src/scripts/esg-sections/convert-kpi-monitored-fields.ts:156`), corporate_disclosures_submissions (`src/scripts/esg-sections/convert-kpi-monitored-fields.ts:139`), developer_esg_mappings (`src/services/kpi-monitoring/kpi-report-data-adapter.ts:465`), esg_data_management_categories (`src/app/(user)/kpi-monitoring/insert-data/actions.ts:963`), esg_data_management_pillars (`src/app/(user)/kpi-monitoring/insert-data/actions.ts:964`), esg_data_management_question_values (`src/app/(user)/kpi-monitoring/insert-data/actions.ts:469`), esg_data_management_sections (`src/app/(user)/kpi-monitoring/insert-data/actions.ts:962`), esg_data_management_submissions (`src/app/(user)/kpi-monitoring/insert-data/actions.ts:443`), esg_site_snapshots (`src/services/kpi-monitoring/kpi-snapshot-values-repository.ts:61`), kpi_custom (`src/services/kpi-monitoring/kpi-custom-repository.ts:313`), kpi_custom_values (`src/services/kpi-monitoring/kpi-report-data-adapter.ts:502`), kpi_monitoring_reports (`src/server/reports/kpi-roadmap/storedReport.ts:76`), kpi_scope_settings (`src/services/kpi-monitoring/kpi-tracking-repository.ts:356`), kpi_tracking (`src/services/kpi-monitoring/kpi-tracking-repository.ts:525`), ma_assessments (`src/server/reports/kpi-roadmap/loadRoadmapContext.ts:37`), ma_frameworks (`src/server/reports/kpi-roadmap/loadRoadmapContext.ts:50`), organization_frameworks (`src/app/(user)/kpi-monitoring/insert-data/actions.ts:822`), organizations (`src/services/kpi-monitoring/kpi-report-data-adapter.ts:223`), sites (`src/services/kpi-monitoring/kpi-report-data-adapter.ts:248`), users (`src/server/reports/kpi-roadmap/loadRoadmapContext.ts:106`)

## factors

|Kind|Method or screen|Source|
|---|---|---|
|page| `/admin/emission-factors`| `src/app/admin/emission-factors/page.tsx:136` |
|api|DELETE,GET,PUT `/api/exceptional-factors/[id]`| `src/app/api/(admin)/exceptional-factors/[id]/route.ts:15` |
|api|GET,POST `/api/exceptional-factors`| `src/app/api/(admin)/exceptional-factors/route.ts:17` |
|api|PUT `/api/admin/emission-factor-values/[id]`| `src/app/api/admin/emission-factor-values/[id]/route.ts:35` |
|api|POST `/api/admin/emission-factors/bulk-clone`| `src/app/api/admin/emission-factors/bulk-clone/route.ts:10` |
|api|POST `/api/admin/emission-factors/bulk-import`| `src/app/api/admin/emission-factors/bulk-import/route.ts:20` |
|api|GET `/api/admin/emission-factors/template`| `src/app/api/admin/emission-factors/template/route.ts:6` |

Table references — emission_factor_values (`src/scripts/migrations/sync-emission-factors-to-json.ts:51`), emission_factors (`src/scripts/migrations/migrate-emission-factors.ts:206`), exceptional_emission_factors (`src/models/exceptional-emission-factors/update.ts:81`), formdefinitions (`src/scripts/emission_factor_migration_script/emission-factor-all-2026.ts:189`), formversions (`src/scripts/emission_factor_migration_script/emission-factor-all-2026.ts:358`), questions (`src/app/admin/emission-factors/page.tsx:25`)

## intensity

|Kind|Method or screen|Source|
|---|---|---|
|page| `/intensity-metrics`| `src/app/(user)/intensity-metrics/page.tsx:66` |
|api|GET `/api/intensity-metrics/calculate`| `src/app/api/intensity-metrics/calculate/route.ts:16` |
|api|POST `/api/org-intensity-metrics/create`| `src/app/api/org-intensity-metrics/create/route.ts:22` |
|api|PUT `/api/org-intensity-metrics/update`| `src/app/api/org-intensity-metrics/update/route.ts:7` |

Table references — entries (`src/services/intensity-calculator/index.ts:255`), ghg_protocol_entries (`src/services/intensity-calculator/index.ts:443`), org_intensity_metrics (`src/services/intensity-calculator/index.ts:341`), organizations (`src/services/intensity-calculator/index.ts:445`), site_operational_metrics (`src/services/intensity-calculator/index.ts:334`), sites (`src/services/intensity-calculator/index.ts:444`)

## operations

|Kind|Method or screen|Source|
|---|---|---|
|api|POST `/api/operational-metrics/create`| `src/app/api/operational-metrics/create/route.ts:10` |
|api|DELETE `/api/operational-metrics/delete`| `src/app/api/operational-metrics/delete/route.ts:11` |
|api|GET `/api/operational-metrics/get`| `src/app/api/operational-metrics/get/route.ts:13` |
|api|PATCH,PUT `/api/operational-metrics/update`| `src/app/api/operational-metrics/update/route.ts:29` |

Table references — site_operational_metrics (`src/models/operational-metrics-models/update.ts:20`), sites (`src/models/operational-metrics-models/get.ts:25`)

## notifications

|Kind|Method or screen|Source|
|---|---|---|
|page| `/notifications`| `src/app/(user)/notifications/page.tsx:3` |
|api|POST `/api/admin/notifications/[notificationId]/read`| `src/app/api/admin/notifications/[notificationId]/read/route.ts:8` |
|api|DELETE,GET `/api/admin/notifications`| `src/app/api/admin/notifications/route.ts:11` |
|api|POST `/api/notifications/[notificationId]/read`| `src/app/api/notifications/[notificationId]/read/route.ts:6` |
|api|DELETE,GET `/api/notifications`| `src/app/api/notifications/route.ts:9` |

Table references — notifications (`src/models/admin-models/AdminNotifications.ts:125`), organizations (`src/models/admin-models/AdminNotifications.ts:47`)

## translations

|Kind|Method or screen|Source|
|---|---|---|
|api|POST `/api/user/locale`| `src/app/api/user/locale/route.ts:8` |

Table references — ui_translations (`src/models/translation-models/translation-model.ts:166`), ui_translations_v2 (`src/models/translation-models/translation-model.ts:157`)

## resources

|Kind|Method or screen|Source|
|---|---|---|
|page| `/help`| `src/app/(user)/help/page.tsx:5` |
|page| `/resources/[...slug]`| `src/app/(user)/resources/[...slug]/page.tsx:30` |
|page| `/resources`| `src/app/(user)/resources/page.tsx:7` |
|page| `/admin/resources/[...slug]`| `src/app/admin/resources/[...slug]/page.tsx:30` |
|page| `/admin/resources`| `src/app/admin/resources/page.tsx:7` |
|api|POST `/api/help/insert`| `src/app/api/(user)/help/insert/route.tsx:12` |
|page| `/help-docs/[...slug]`| `src/app/help-docs/[...slug]/page.tsx:4` |
|action| `server action`| `src/models/resource-models/GetResourcesCategory.tsx:1` |

Table references — contact_us (`src/app/api/(user)/help/insert/route.tsx:56`), resource_category (`src/models/resource-models/GetResourcesCategory.tsx:19`), resource_faq (`src/models/resource-models/GetResourcesCategory.tsx:30`), resource_type (`src/models/resource-models/GetResourcesCategory.tsx:8`)

## sync

|Kind|Method or screen|Source|
|---|---|---|
|api|GET,POST `/api/admin/growlity-sync`| `src/app/api/admin/growlity-sync/route.ts:9` |
|api|GET,POST `/api/developer/mappings`| `src/app/api/developer/mappings/route.ts:5` |
|api|POST `/api/developer/mappings/sync`| `src/app/api/developer/mappings/sync/route.ts:24` |
|api|GET `/api/growlity-sync`| `src/app/api/growlity-sync/route.ts:5` |
|action| `server action`| `src/app/developer/login/actions.ts:1` |
|page| `/developer/login`| `src/app/developer/login/page.tsx:7` |
|page| `/developer/mappings`| `src/app/developer/mappings/page.tsx:5` |

Table references — developer_users (`src/app/developer/login/actions.ts:27`)

## question-builder

|Kind|Method or screen|Source|
|---|---|---|
|page| `/admin/question-builder`| `src/app/admin/question-builder/page.tsx:85` |
|api|GET,POST `/api/admin/form-versions`| `src/app/api/admin/form-versions/route.ts:17` |
|api|GET `/api/admin/question-structure`| `src/app/api/admin/question-structure/route.tsx:7` |

Table references — emission_factor_values (`src/app/api/admin/form-versions/route.ts:182`), formdefinitions (`src/app/api/admin/form-versions/route.ts:89`), formversions (`src/app/api/admin/form-versions/route.ts:115`)

## score

|Kind|Method or screen|Source|
|---|---|---|
|page| `/esg-score/esg-score-report-pdf`| `src/app/(esg-score)/esg-score/esg-score-report-pdf/page.tsx:62` |
|page| `/esg/assessment`| `src/app/(user)/esg/assessment/page.tsx:15` |
|page| `/esg/assessment/summary`| `src/app/(user)/esg/assessment/summary/page.tsx:16` |
|page| `/esg/report`| `src/app/(user)/esg/report/page.tsx:11` |
|page| `/esg/sites`| `src/app/(user)/esg/sites/page.tsx:11` |
|page| `/admin/organization/esg/[sites]/assessment`| `src/app/admin/organization/esg/[sites]/assessment/page.tsx:17` |
|page| `/admin/organization/esg/[sites]/assessment/summary`| `src/app/admin/organization/esg/[sites]/assessment/summary/page.tsx:17` |
|page| `/admin/organization/esg/[sites]`| `src/app/admin/organization/esg/[sites]/page.tsx:12` |
|page| `/admin/organization/esg/[sites]/report`| `src/app/admin/organization/esg/[sites]/report/page.tsx:11` |
|api|POST `/api/esg/assessment/delete`| `src/app/api/(user)/esg/assessment/delete/route.tsx:8` |
|api|POST `/api/esg/assessment/edit`| `src/app/api/(user)/esg/assessment/edit/route.tsx:7` |
|api|POST `/api/esg/assessment/fetch`| `src/app/api/(user)/esg/assessment/fetch/route.tsx:10` |
|api|POST `/api/esg/assessment/insert`| `src/app/api/(user)/esg/assessment/insert/route.tsx:8` |
|api|POST `/api/esg/assessment/update`| `src/app/api/(user)/esg/assessment/update/route.tsx:7` |
|api|POST `/api/esg/assessment/update_status`| `src/app/api/(user)/esg/assessment/update_status/route.tsx:11` |
|api|POST `/api/esg/entries/insert`| `src/app/api/(user)/esg/entries/insert/route.tsx:25` |
|api|POST `/api/esg/report/generate`| `src/app/api/(user)/esg/report/generate/route.ts:20` |
|api|POST `/api/esg/report/insert`| `src/app/api/(user)/esg/report/insert/route.tsx:37` |
|api|POST `/api/esg/report/organization/insert`| `src/app/api/(user)/esg/report/organization/insert/route.tsx:12` |
|api|POST `/api/esg/report/preview`| `src/app/api/(user)/esg/report/preview/route.tsx:8` |
|api|POST `/api/esg/report/update`| `src/app/api/(user)/esg/report/update/route.tsx:12` |
|api|GET `/api/esg-framework-pillars`| `src/app/api/esg-framework-pillars/route.ts:6` |
|action| `server action`| `src/models/esg-assessment-models/GetEditAssessmentQuarterList.tsx:1` |
|action| `server action`| `src/models/organization-models/GetESGsites.tsx:1` |

Table references — esg_assessment (`src/models/organization-models/GetESGsites.tsx:8`), esg_entries (`src/models/esg-summary-models/GetTypeWiseSummaryEntries.tsx:26`), esg_options (`src/models/esg-summary-models/GetTypeWiseSummaryEntries.tsx:83`), esg_questions (`src/scripts/temp/list-esg-questions.ts:5`), esg_report (`src/models/esg-report-models/GetGeneratedReportList.tsx:90`), organizations (`src/models/esg-report-models/GetGeneratedReportList.tsx:51`), sites (`src/models/organization-models/GetESGsites.tsx:17`), users (`src/app/api/(user)/esg/report/organization/insert/route.tsx:32`)

## reports

|Kind|Method or screen|Source|
|---|---|---|
|page| `/report-pdf`| `src/app/(report-pdf)/report-pdf/page.tsx:15` |
|page| `/esg-data-management/report/[site_token]`| `src/app/(user)/esg-data-management/report/[site_token]/page.tsx:7` |
|page| `/esg-data-management/report`| `src/app/(user)/esg-data-management/report/page.tsx:6` |
|page| `/ESG_Data_Management/report`| `src/app/(user)/ESG_Data_Management/report/page.tsx:11` |
|page| `/ghg-emission/report/[site_token]`| `src/app/(user)/ghg-emission/report/[site_token]/page.tsx:9` |
|page| `/ghg-emission/report/allsites`| `src/app/(user)/ghg-emission/report/allsites/page.tsx:6` |
|page| `/ghg-emission/report`| `src/app/(user)/ghg-emission/report/page.tsx:6` |
|page| `/report`| `src/app/(user)/report/page.tsx:231` |
|page| `/reports`| `src/app/(user)/reports/page.tsx:16` |
|api|POST `/api/pdf/generate`| `src/app/api/(user)/pdf/generate/route.tsx:6` |
|api|POST `/api/report/client-ready/generate`| `src/app/api/(user)/report/client-ready/generate/route.ts:32` |
|api|GET `/api/report/client-ready/options`| `src/app/api/(user)/report/client-ready/options/route.ts:12` |
|api|POST `/api/report/export`| `src/app/api/(user)/report/export/route.tsx:57` |
|api|GET,POST `/api/report/export-excel`| `src/app/api/(user)/report/export-excel/route.tsx:155` |
|api|POST `/api/report/generate`| `src/app/api/(user)/report/generate/route.tsx:9` |
|api|GET `/api/report-pdf`| `src/app/api/(user)/report-pdf/route.tsx:6` |
|api|GET,POST `/api/admin/cron/cleanup-reports`| `src/app/api/admin/cron/cleanup-reports/route.ts:9` |
|api|GET `/api/cleanup-pdfs`| `src/app/api/cleanup-pdfs/route.ts:5` |
|api|GET `/api/cron/report-jobs-cleanup`| `src/app/api/cron/report-jobs-cleanup/route.ts:7` |
|api|GET `/api/ESG_Data_Management/v1/report`| `src/app/api/ESG_Data_Management/v1/report/route.ts:7` |
|api|GET,POST `/api/export-dashboard-pdf`| `src/app/api/export-dashboard-pdf/route.ts:13` |
|api|GET `/api/reports/download`| `src/app/api/reports/download/route.ts:12` |
|page| `/reports/[...slug]`| `src/app/reports/[...slug]/page.tsx:4` |

Table references — corporate_disclosures_question_values (`src/utils/report-cache-helper.ts:150`), corporate_disclosures_submissions (`src/utils/report-cache-helper.ts:149`), entries (`src/server/pptx/ghg-client-ready-report.ts:316`), esg_data_management_question_values (`src/utils/report-cache-helper.ts:99`), esg_data_management_submission_values (`src/scripts/cleanup-stale-aggregations.ts:83`), esg_data_management_submissions (`src/utils/report-cache-helper.ts:98`), esg_report (`src/app/api/reports/download/route.ts:35`), esg_reporting_aggregation_values (`src/scripts/cleanup-stale-aggregations.ts:51`), esg_reporting_aggregations (`src/scripts/cleanup-stale-aggregations.ts:78`), ghg_protocol_entries (`src/utils/report-cache-helper.ts:175`), ma_isic_classifications (`src/server/reports/esg-word/loadReportInput.ts:20`), organizations (`src/server/reports/esg-word/loadReportInput.ts:45`), questions (`src/models/report-models/GetReportSummary.tsx:124`), report_jobs (`src/server/reports/esg-word/job.ts:104`), sites (`src/server/reports/esg-word/job.ts:52`)

## esg

|Kind|Method or screen|Source|
|---|---|---|
|page| `/corporate-disclosures/[pillar_slug]/[category_slug]/[section_slug]`| `src/app/(user)/corporate-disclosures/[pillar_slug]/[category_slug]/[section_slug]/page.tsx:16` |
|page| `/esg-data-management/[site_token]/[pillar_slug]/[category_slug]/[section_slug]`| `src/app/(user)/esg-data-management/[site_token]/[pillar_slug]/[category_slug]/[section_slug]/page.tsx:20` |
|page| `/esg-data-management/corporate-disclosures/[pillar_slug]/[category_slug]/[section_slug]`| `src/app/(user)/esg-data-management/corporate-disclosures/[pillar_slug]/[category_slug]/[section_slug]/page.tsx:18` |
|page| `/esg-data-management/dashboard/[[...slug]]`| `src/app/(user)/esg-data-management/dashboard/[[...slug]]/page.tsx:13` |
|action| `server action`| `src/app/(user)/ESG_Data_Management/actions/getActiveSubmissionKeys.ts:1` |
|action| `server action`| `src/app/(user)/ESG_Data_Management/actions/getmethod.ts:1` |
|action| `server action`| `src/app/(user)/ESG_Data_Management/actions/getPillarRedirect.ts:1` |
|action| `server action`| `src/app/(user)/ESG_Data_Management/actions/getpreviousunit.ts:1` |
|action| `server action`| `src/app/(user)/ESG_Data_Management/actions/previewWorkforceImpact.ts:1` |
|action| `server action`| `src/app/(user)/ESG_Data_Management/actions/submit-validation-autofetch.ts:1` |
|action| `server action`| `src/app/(user)/ESG_Data_Management/actions/submit-validation-corporate.ts:1` |
|page| `/ESG_Data_Management/corporate-disclosures/[pillar_id]/[category_id]/[question_code]`| `src/app/(user)/ESG_Data_Management/corporate-disclosures/[pillar_id]/[category_id]/[question_code]/page.tsx:9` |
|page| `/ESG_Data_Management/corporate-disclosures`| `src/app/(user)/ESG_Data_Management/corporate-disclosures/page.tsx:5` |
|page| `/ESG_Data_Management/data-management/[pillar_id]/[category_id]/[question_code]`| `src/app/(user)/ESG_Data_Management/data-management/[pillar_id]/[category_id]/[question_code]/page.tsx:11` |
|page| `/ESG_Data_Management/data-management/[pillar_id]/[category_id]`| `src/app/(user)/ESG_Data_Management/data-management/[pillar_id]/[category_id]/page.tsx:6` |
|page| `/ESG_Data_Management/data-management/[pillar_id]`| `src/app/(user)/ESG_Data_Management/data-management/[pillar_id]/page.tsx:4` |
|page| `/ESG_Data_Management/data-management`| `src/app/(user)/ESG_Data_Management/data-management/page.tsx:4` |
|page| `/ESG_Data_Management/Esg_data_Assesmnent_form`| `src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/page.tsx:4` |
|page| `/ESG_Data_Management/sites`| `src/app/(user)/ESG_Data_Management/sites/page.tsx:97` |
|api|GET `/api/esg-dashboard/environmental/decarbonization`| `src/app/api/esg-dashboard/environmental/decarbonization/route.ts:8` |
|api|GET `/api/esg-dashboard/environmental/energy`| `src/app/api/esg-dashboard/environmental/energy/route.ts:10` |
|api|GET `/api/esg-dashboard/environmental/environment`| `src/app/api/esg-dashboard/environmental/environment/route.ts:19` |
|api|GET `/api/esg-dashboard/environmental/ghg-air-emissions`| `src/app/api/esg-dashboard/environmental/ghg-air-emissions/route.ts:27` |
|api|GET `/api/esg-dashboard/environmental/materials`| `src/app/api/esg-dashboard/environmental/materials/route.ts:8` |
|api|GET `/api/esg-dashboard/environmental/waste`| `src/app/api/esg-dashboard/environmental/waste/route.ts:8` |
|api|GET `/api/esg-dashboard/environmental/water`| `src/app/api/esg-dashboard/environmental/water/route.ts:8` |
|api|GET `/api/esg-dashboard/governance/board-governance`| `src/app/api/esg-dashboard/governance/board-governance/route.ts:8` |
|api|GET `/api/esg-dashboard/governance/economic`| `src/app/api/esg-dashboard/governance/economic/route.ts:8` |
|api|GET `/api/esg-dashboard/governance/fair-ethical`| `src/app/api/esg-dashboard/governance/fair-ethical/route.ts:8` |
|api|GET `/api/esg-dashboard/governance/privacy-data-security`| `src/app/api/esg-dashboard/governance/privacy-data-security/route.ts:8` |
|api|GET `/api/esg-dashboard/governance`| `src/app/api/esg-dashboard/governance/route.ts:8` |
|api|GET `/api/esg-dashboard/governance/stakeholder-engagement`| `src/app/api/esg-dashboard/governance/stakeholder-engagement/route.ts:8` |
|api|GET `/api/esg-dashboard/social/csr-local`| `src/app/api/esg-dashboard/social/csr-local/route.ts:8` |
|api|GET `/api/esg-dashboard/social/diversity`| `src/app/api/esg-dashboard/social/diversity/route.ts:8` |
|api|GET `/api/esg-dashboard/social/employment`| `src/app/api/esg-dashboard/social/employment/route.ts:8` |
|api|GET `/api/esg-dashboard/social/human-rights`| `src/app/api/esg-dashboard/social/human-rights/route.ts:8` |
|api|GET `/api/esg-dashboard/social/labour-mgmt`| `src/app/api/esg-dashboard/social/labour-mgmt/route.ts:8` |
|api|GET `/api/esg-dashboard/social/learning-dev`| `src/app/api/esg-dashboard/social/learning-dev/route.ts:8` |
|api|GET `/api/esg-dashboard/social/OccHealthSafety`| `src/app/api/esg-dashboard/social/OccHealthSafety/route.ts:8` |
|api|GET `/api/esg-dashboard/social`| `src/app/api/esg-dashboard/social/route.ts:8` |
|api|GET,POST `/api/esg-data-report-docx`| `src/app/api/esg-data-report-docx/route.ts:13` |
|api|GET `/api/ESG_Data_Management/v1/revisions/question`| `src/app/api/ESG_Data_Management/v1/revisions/question/route.ts:12` |
|api|GET `/api/ESG_Data_Management/v1/schema`| `src/app/api/ESG_Data_Management/v1/schema/route.ts:8` |
|api|GET `/api/ESG_Data_Management/v1/submissions/[submissionId]/revisions`| `src/app/api/ESG_Data_Management/v1/submissions/[submissionId]/revisions/route.ts:97` |
|api|POST `/api/ESG_Data_Management/v1/submissions/delete`| `src/app/api/ESG_Data_Management/v1/submissions/delete/route.ts:11` |
|api|GET `/api/ESG_Data_Management/v1/submissions/detail`| `src/app/api/ESG_Data_Management/v1/submissions/detail/route.ts:9` |
|api|GET `/api/ESG_Data_Management/v1/submissions/list`| `src/app/api/ESG_Data_Management/v1/submissions/list/route.ts:8` |
|api|POST `/api/ESG_Data_Management/v1/submissions/save`| `src/app/api/ESG_Data_Management/v1/submissions/save/route.ts:23` |

Table references — audit_logs (`src/app/api/ESG_Data_Management/v1/submissions/[submissionId]/revisions/route.ts:172`), corporate_disclosures_question_values (`src/models/ESG_Data_Management-models/getLinkedColumnOptions.ts:11`), corporate_disclosures_submission_values (`src/models/ESG_Data_Management-models/DeleteESG_Data_ManagementSubmission.tsx:435`), corporate_disclosures_submissions (`src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:177`), entries (`src/models/ESG_Data_Management-models/GetESG_Data_ManagementDefaultValues.ts:605`), esg_data_management_categories (`src/services/ESG_Data_Management/esg-submission-service.ts:107`), esg_data_management_pillars (`src/services/ESG_Data_Management/esg-submission-service.ts:108`), esg_data_management_question_values (`src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:514`), esg_data_management_sections (`src/services/ESG_Data_Management/esg-submission-service.ts:106`), esg_data_management_submissions (`src/services/ESG_Data_aggregation/aggregation.service.ts:127`), esg_reporting_aggregation_values (`src/services/ESG_Data_aggregation/aggregation.service.ts:475`), esg_reporting_aggregations (`src/services/ESG_Data_aggregation/aggregation.service.ts:393`), ghg_protocol_entries (`src/models/ESG_Data_Management-models/GetESG_Data_ManagementDefaultValues.ts:612`), org_intensity_metrics (`src/models/ESG_Data_Management-models/getReportingCurrency.ts:38`), organization_frameworks (`src/services/ESG_Data_aggregation/aggregation.service.ts:341`), organizations (`src/models/ESG_Data_Management-models/OrgScope3Method.ts:31`), site_operational_metrics (`src/models/ESG_Data_Management-models/getReportingCurrency.ts:19`), sites (`src/services/ESG_Data_Management/esg-submission-service.ts:74`), users (`src/models/ESG_Data_Management-models/ApprovalPackets.ts:38`)

## files

|Kind|Method or screen|Source|
|---|---|---|
|page| `/admin/attachments`| `src/app/admin/attachments/page.tsx:10` |
|api|GET `/api/attachments/download`| `src/app/api/attachments/download/route.ts:26` |
|api|GET `/api/document/download`| `src/app/api/document/download/route.ts:10` |
|api|POST `/api/pdf/extract-text`| `src/app/api/pdf/extract-text/route.ts:6` |
|page| `/attachments/[...slug]`| `src/app/attachments/[...slug]/page.tsx:10` |
|page| `/document/ghg/[...key]`| `src/app/document/ghg/[...key]/page.tsx:10` |
|page| `/file/[...slug]`| `src/app/file/[...slug]/page.tsx:8` |

Table references — entries (`src/app/api/document/download/route.ts:19`), esg_assessment (`src/models/attachments-models/GetAttachments.tsx:71`), esg_entries (`src/app/document/ghg/[...key]/page.tsx:94`), esg_report (`src/app/api/attachments/download/route.ts:63`), ghg_protocol_entries (`src/app/document/ghg/[...key]/page.tsx:103`), organizations (`src/models/attachments-models/GetAttachments.tsx:46`), sites (`src/models/attachments-models/GetAttachments.tsx:114`)

## dashboard

|Kind|Method or screen|Source|
|---|---|---|
|page| `/dashboard`| `src/app/(user)/dashboard/page.tsx:37` |
|page| `/ghg-emission/dashboard/[[...slug]]`| `src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:9` |
|api|GET `/api/ghg-dashboard`| `src/app/api/ghg-dashboard/route.ts:7` |

Table references — entries (`src/app/api/ghg-dashboard/route.ts:50`), ghg_protocol_entries (`src/app/api/ghg-dashboard/route.ts:77`), organizations (`src/app/api/ghg-dashboard/route.ts:52`), questions (`src/app/api/ghg-dashboard/route.ts:53`), sites (`src/app/api/ghg-dashboard/route.ts:78`)

## calculation

|Kind|Method or screen|Source|
|---|---|---|
|action| `server action`| `src/app/(user)/assessment/energy/actions/cv-settings-actions.ts:1` |
|page| `/ghg-emission/[site_token]/[scope_slug]/summary`| `src/app/(user)/ghg-emission/[site_token]/[scope_slug]/summary/page.tsx:3` |
|page| `/ghg-emission/[site_token]/energy`| `src/app/(user)/ghg-emission/[site_token]/energy/page.tsx:15` |
|page| `/sites/[siteId]/assessment/energy/[year]/[month]`| `src/app/(user)/sites/[siteId]/assessment/energy/[year]/[month]/page.tsx:18` |
|page| `/sites/[siteId]/assessment/energy`| `src/app/(user)/sites/[siteId]/assessment/energy/page.tsx:14` |
|page| `/sites/[siteId]/assessment/scope-summary/[year]/[month]`| `src/app/(user)/sites/[siteId]/assessment/scope-summary/[year]/[month]/page.tsx:26` |
|page| `/sites/[siteId]/assessment/summary/[year]/[month]`| `src/app/(user)/sites/[siteId]/assessment/summary/[year]/[month]/page.tsx:22` |
|page| `/admin/duckdb-analytics`| `src/app/admin/duckdb-analytics/page.tsx:131` |
|api|GET `/api/assessment/energy`| `src/app/api/(user)/assessment/energy/route.tsx:13` |
|api|GET,POST `/api/admin/duckdb-visual`| `src/app/api/admin/duckdb-visual/route.ts:9` |

Table references — corporate_disclosures_submissions (`src/services/snapshot-service.ts:311`), entries (`src/models/summary-models/GetGHGDashboardData.ts:83`), esg_data_management_pillars (`src/models/summary-models/GetGHGAirEmissionDashboardData.ts:211`), esg_data_management_submissions (`src/services/snapshot-service.ts:415`), esg_site_snapshots (`src/services/snapshot-service.ts:857`), ghg_protocol_entries (`src/models/summary-models/GetGHGDashboardData.ts:106`), org_intensity_metrics (`src/services/snapshot-service.ts:488`), organization_frameworks (`src/services/snapshot-service.ts:784`), organizations (`src/services/snapshot-service.ts:81`), questions (`src/models/summary-models/GetGHGDashboardData.ts:108`), site_fuel_cv_overrides (`src/models/energy-models/siteFuelCVOverrides.ts:156`), sites (`src/services/snapshot-service.ts:339`)

## entries

|Kind|Method or screen|Source|
|---|---|---|
|page| `/ghg-emission/[site_token]/[scope_slug]/[category_slug]`| `src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/page.tsx:19` |
|page| `/ghg-emission/[site_token]/scope-3/[category_slug]/[methodology_slug]`| `src/app/(user)/ghg-emission/[site_token]/scope-3/[category_slug]/[methodology_slug]/page.tsx:18` |
|page| `/sites/[siteId]/assessment/[question]/[year]/[month]`| `src/app/(user)/sites/[siteId]/assessment/[question]/[year]/[month]/page.tsx:16` |
|action| `server action`| `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:1` |
|api|POST `/api/assessment/delete`| `src/app/api/(user)/assessment/delete/route.tsx:12` |
|api|GET `/api/assessment/download`| `src/app/api/(user)/assessment/download/route.tsx:7` |
|api|POST `/api/assessment/skip`| `src/app/api/(user)/assessment/skip/route.tsx:12` |
|api|GET `/api/download-template`| `src/app/api/(user)/download-template/route.ts:10` |
|api|POST `/api/assessment/v2/bulk-delete`| `src/app/api/assessment/v2/bulk-delete/route.ts:14` |
|api|POST `/api/assessment/v2/bulk-insert`| `src/app/api/assessment/v2/bulk-insert/route.ts:3` |
|api|POST `/api/assessment/v2/delete`| `src/app/api/assessment/v2/delete/route.ts:14` |
|api|POST `/api/assessment/v2/insert`| `src/app/api/assessment/v2/insert/route.ts:22` |
|api|GET `/api/assessment/v2/revisions/[entryId]`| `src/app/api/assessment/v2/revisions/[entryId]/route.ts:11` |
|api|GET `/api/assessment/v2/revisions/question`| `src/app/api/assessment/v2/revisions/question/route.ts:12` |
|api|POST `/api/assessment/v2/skip`| `src/app/api/assessment/v2/skip/route.ts:14` |
|api|POST `/api/assessment/v2/update`| `src/app/api/assessment/v2/update/route.ts:22` |
|api|GET `/api/ghg-protocol/metadata`| `src/app/api/ghg-protocol/metadata/route.ts:7` |
|api|GET `/api/questions/by-scope`| `src/app/api/questions/by-scope/route.ts:10` |
|page| `/form/[id]`| `src/app/form/[id]/page.tsx:4` |

Table references — audit_logs (`src/app/api/assessment/v2/revisions/question/route.ts:102`), emission_factor_values (`src/scripts/ghg-protocol/sync-q8-to-c1-factors.ts:63`), entries (`src/models/question-models/GetScopeQuestions.tsx:68`), formdefinitions (`src/services/database-form-engine/getFormSchemaForYear.ts:11`), formversions (`src/services/database-form-engine/getFormSchemaForYear.ts:10`), ghg_protocol_entries (`src/models/question-models/get.ts:144`), questions (`src/models/question-models/GetScopeQuestions.tsx:54`), sites (`src/models/entries-models/get.ts:38`), users (`src/app/api/assessment/v2/revisions/question/route.ts:103`)

## sites

|Kind|Method or screen|Source|
|---|---|---|
|page| `/sites`| `src/app/(user)/sites/page.tsx:71` |
|api|POST `/api/site/delete`| `src/app/api/(admin)/site/delete/route.tsx:16` |
|api|POST `/api/site/insert`| `src/app/api/(admin)/site/insert/route.tsx:12` |
|api|POST `/api/site/lock`| `src/app/api/(admin)/site/lock/route.tsx:21` |
|api|POST `/api/site/unlock`| `src/app/api/(admin)/site/unlock/route.tsx:22` |
|api|POST `/api/site/update`| `src/app/api/(admin)/site/update/route.tsx:14` |
|api|GET `/api/site/get`| `src/app/api/site/get/route.ts:8` |
|api|POST `/api/site/update-facility-area`| `src/app/api/site/update-facility-area/route.ts:7` |
|page| `/lock-sites`| `src/app/lock-sites/page.tsx:7` |
|page| `/site-locked`| `src/app/site-locked/page.tsx:7` |

Table references — entries (`src/app/api/(admin)/site/delete/route.tsx:145`), esg_data_management_question_values (`src/app/api/(admin)/site/delete/route.tsx:131`), esg_data_management_submission_values (`src/app/api/(admin)/site/delete/route.tsx:119`), esg_data_management_submissions (`src/lib/site-lock/refreshOrgRollups.ts:16`), esg_reporting_aggregations (`src/lib/site-lock/refreshOrgRollups.ts:22`), esg_site_snapshots (`src/lib/site-lock/refreshOrgRollups.ts:10`), ghg_protocol_entries (`src/app/api/(admin)/site/delete/route.tsx:153`), organization_frameworks (`src/lib/site-lock/refreshOrgRollups.ts:30`), organizations (`src/app/site-locked/page.tsx:37`), sites (`src/utils/site-token-resolver.ts:43`), users (`src/app/site-locked/page.tsx:81`)

## organizations

|Kind|Method or screen|Source|
|---|---|---|
|page| `/setting/[tab]`| `src/app/(user)/setting/[tab]/page.tsx:116` |
|page| `/setting`| `src/app/(user)/setting/page.tsx:3` |
|page| `/admin/organization/[sites]`| `src/app/admin/organization/[sites]/page.tsx:51` |
|page| `/admin/organization/create`| `src/app/admin/organization/create/page.tsx:17` |
|page| `/admin/organization`| `src/app/admin/organization/page.tsx:55` |
|api|POST `/api/organization/delete`| `src/app/api/(admin)/organization/delete/route.tsx:10` |
|api|POST `/api/organization/framework`| `src/app/api/(admin)/organization/framework/route.ts:21` |
|api|GET `/api/organization/image`| `src/app/api/(admin)/organization/image/route.ts:4` |
|api|POST `/api/organization/insert`| `src/app/api/(admin)/organization/insert/route.tsx:29` |
|api|POST `/api/organization/update`| `src/app/api/(admin)/organization/update/route.tsx:65` |
|api|POST `/api/organization/validate-logo`| `src/app/api/(admin)/organization/validate-logo/route.ts:6` |
|api|POST `/api/countries`| `src/app/api/(utils)/countries/route.tsx:6` |
|api|POST `/api/states`| `src/app/api/(utils)/states/route.tsx:6` |
|api|POST `/api/organization/logo`| `src/app/api/organization/logo/route.ts:17` |
|api|POST `/api/organization/measurement-year`| `src/app/api/organization/measurement-year/route.ts:14` |
|action| `server action`| `src/models/organization-models/GetCountries.tsx:1` |

Table references — account (`src/app/api/(admin)/organization/update/route.tsx:417`), countries (`src/models/organization-models/GetCountries.tsx:8`), growlity_admin_role (`src/models/admin-models/OrganizationAudit.ts:136`), notifications (`src/models/admin-models/OrganizationAudit.ts:146`), organization_frameworks (`src/models/organization-models/GetOrganizationFrameworks.ts:48`), organizations (`src/models/organization-models/GetOrgMeasurementYear.ts:5`), session (`src/app/api/(admin)/organization/delete/route.tsx:55`), sites (`src/models/organization-models/GetSites.tsx:11`), states (`src/app/api/(utils)/states/route.tsx:11`), users (`src/models/organization-models/GetOrganizations.tsx:26`)

## navigation

|Kind|Method or screen|Source|
|---|---|---|
|page| `/coming-soon`| `src/app/(pages)/coming-soon/page.tsx:5` |
|page| `/error-screen`| `src/app/(pages)/error-screen/page.tsx:6` |
|page| `/admin/dashboard`| `src/app/admin/dashboard/page.tsx:129` |
|page| `/admin`| `src/app/admin/page.tsx:7` |

## Jobs

|Area|Operation or service|Evidence|
|---|---|---|
|<a id="jobs-1"></a>J1  Reports | Remove aged PDF objects on `0 0 * * *` | `vercel.json:16`, `vercel.json:17`, `src/app/api/cleanup-pdfs/route.ts:45` |
|<a id="jobs-2"></a>J2  AI assistant | Run weekly evaluations on `0 6 * * 1` | `vercel.json:20`, `vercel.json:21`, `src/app/api/assistant/eval-weekly/route.ts:32` |
|<a id="jobs-3"></a>J3  Growlity | Synchronize content on `0 3 * * *` | `vercel.json:24`, `vercel.json:25`, `src/app/api/growlity-sync/route.ts:14` |
|<a id="jobs-4"></a>J4  Reports | Purge old report locks and check BRSR uploads on `0 2 * * *` | `vercel.json:28`, `vercel.json:29`, `src/app/api/cron/report-jobs-cleanup/route.ts:19` |
|<a id="jobs-5"></a>J5  Materiality | Close expired assessments on `5 0 * * *` | `vercel.json:32`, `vercel.json:33`, `src/app/api/cron/materiality-auto-close/route.ts:12` |
|<a id="jobs-6"></a>J6  Supplier | Retry typed-text translation on `*/15 * * * *` | `vercel.json:36`, `vercel.json:37`, `src/app/api/cron/supplier-translations/route.ts:12` |
|<a id="jobs-7"></a>J7  Reports | Clean expired reports on explicit request. Separate from the six schedules above | `src/app/api/admin/cron/cleanup-reports/route.ts:36`, `src/app/api/admin/cron/cleanup-reports/route.ts:70` |
|<a id="jobs-8"></a>J8  Reports | Render and upload dashboard PDF on export | `src/app/api/export-dashboard-pdf/route.ts:211` |
|<a id="jobs-9"></a>J9  Reports | Run ESG Word job on export | `src/app/api/esg-data-report-docx/route.ts:70` |
|<a id="jobs-10"></a>J10  BRSR | Start PDF generation on request | `src/app/api/brsr/report/generate/route.ts:32` |
|<a id="jobs-11"></a>J11  BRSR | Queue XBRL request and let a worker claim a job | `src/app/api/brsr/xbrl/jobs/route.ts:58`, `src/app/api/internal/brsr-xbrl/next-job/route.ts:13` |
|<a id="jobs-12"></a>J12  BRSR | Worker delivers completed report, marks failure or reconciles pending jobs | `src/app/api/internal/brsr-xbrl/jobs/[jobId]/complete/route.ts:94`, `src/app/api/internal/brsr-xbrl/jobs/[jobId]/fail/route.ts:33`, `src/app/api/internal/brsr-xbrl/reconcile/route.ts:13` |
|<a id="jobs-13"></a>J13  AI assistant | Check for automatic fine-tuning after feedback | `src/app/api/assistant/feedback/route.ts:83` |
|<a id="jobs-14"></a>J14  AI assistant | Check training status and evaluate for promotion on request | `src/app/api/assistant/status-check/route.ts:98`, `src/app/api/assistant/status-check/route.ts:172` |
|<a id="jobs-15"></a>J15  Sites | Refresh organization rollups after lock or unlock | `src/app/api/(admin)/site/lock/route.tsx:116`, `src/app/api/(admin)/site/unlock/route.tsx:113` |
|<a id="jobs-16"></a>J16  Supplier | Translate submitted answers, action responses and extension text | `src/app/api/supplier-portal/assessments/[ref]/submit/route.ts:44`, `src/app/api/supplier-portal/actions/[ref]/respond/route.ts:65`, `src/app/api/supplier-portal/actions/[ref]/extension/route.ts:48` |
|<a id="jobs-17"></a>J17  Materiality | Translate organization questions after create, edit or import when enabled | `src/app/api/materiality-assessment/questions/route.ts:49`, `src/app/api/materiality-assessment/questions/[id]/route.ts:24`, `src/app/api/materiality-assessment/questions/import/route.ts:21` |
|<a id="jobs-18"></a>J18  Materiality | Translate admin questions after create, edit, import or copy | `src/app/api/admin/materiality-assessment/questions/route.ts:43`, `src/app/api/admin/materiality-assessment/questions/[id]/route.ts:31`, `src/app/api/admin/materiality-assessment/questions/import/route.ts:20`, `src/app/api/admin/materiality-assessment/org-questions/[id]/copy/route.ts:26` |
|<a id="jobs-19"></a>J19  Materiality | Translate admin topics, frameworks and classifications on changes | `src/app/api/admin/materiality-assessment/topics/route.ts:30`, `src/app/api/admin/materiality-assessment/topics/[id]/route.ts:31`, `src/app/api/admin/materiality-assessment/frameworks/route.ts:30`, `src/app/api/admin/materiality-assessment/frameworks/[code]/route.ts:31`, `src/app/api/admin/materiality-assessment/classifications/[code]/route.ts:40` |
|<a id="jobs-20"></a>J20  Supplier | Deliver queued messages, optionally after translation | `src/lib/supplier-assessment/emails.ts:224`, `src/lib/supplier-assessment/emails.ts:229` |
|<a id="jobs-21"></a>J21  Supplier | Translate eligible questionnaire on create, change or copy | `src/lib/supplier-assessment/bankHandlers.ts:195`, `src/lib/supplier-assessment/bankHandlers.ts:240`, `src/lib/supplier-assessment/bankHandlers.ts:264` |
|<a id="jobs-22"></a>J22  Materiality | Deliver invitations and reminders after the request | `src/lib/materiality-assessment/emails.ts:109` |
|<a id="jobs-23"></a>J23  Translation | Maintenance command `audit:locales` targeting `scripts/audit-all-locales.js` | `package.json:16` |
|<a id="jobs-24"></a>J24  Translation | Maintenance command `audit:code-i18n` targeting `scripts/audit-code-i18n.ts` | `package.json:17` |
|<a id="jobs-25"></a>J25  Translation | Maintenance command `audit:i18n` | `package.json:18` |
|<a id="jobs-26"></a>J26  Emission factors | Maintenance command `migrate:emission-factors` targeting `src/scripts/backfill-emission-factor-values.ts` | `package.json:21` |
|<a id="jobs-27"></a>J27  Emission factors | Maintenance command `sync:emission-factors` targeting `src/scripts/sync-emission-factors-to-json.ts` **Target missing in checkout** | `package.json:22` |
|<a id="jobs-28"></a>J28  Storage | Maintenance command `migrate:to-r2` targeting `scripts/migrate-to-r2.ts` **Target missing in checkout** | `package.json:23` |
|<a id="jobs-29"></a>J29  Storage | Maintenance command `migrate:to-r2:dry-run` targeting `scripts/migrate-to-r2.ts` **Target missing in checkout** | `package.json:24` |
|<a id="jobs-30"></a>J30  Storage | Maintenance command `migrate:to-r2:skip-existing` targeting `scripts/migrate-to-r2.ts` **Target missing in checkout** | `package.json:25` |
|<a id="jobs-31"></a>J31  GHG assessment | Maintenance command `migrate:entries` targeting `scripts/migrate-entries-format.ts` **Target missing in checkout** | `package.json:26` |
|<a id="jobs-32"></a>J32  GHG assessment | Maintenance command `migrate:entries:dry-run` targeting `scripts/migrate-entries-format.ts` **Target missing in checkout** | `package.json:27` |
|<a id="jobs-33"></a>J33  GHG assessment | Maintenance command `migrate:q16` targeting `scripts/migrate-q16-only.ts` | `package.json:28` |
|<a id="jobs-34"></a>J34  GHG assessment | Maintenance command `migrate:q16:dry-run` targeting `scripts/migrate-q16-only.ts` | `package.json:29` |
|<a id="jobs-35"></a>J35  GHG assessment | Maintenance command `migrate:freight` targeting `scripts/migrate-q13-q18-only.ts` | `package.json:30` |
|<a id="jobs-36"></a>J36  GHG assessment | Maintenance command `migrate:freight:dry-run` targeting `scripts/migrate-q13-q18-only.ts` | `package.json:31` |
|<a id="jobs-37"></a>J37  Question builder | Maintenance command `seed:form-engine` targeting `src/scripts/setup/seed-form-engine.ts` | `package.json:32` |
|<a id="jobs-38"></a>J38  Question builder | Maintenance command `setup:form-engine` targeting `src/scripts/setup/setup-form-engine.ts` **Target missing in checkout** | `package.json:33` |
|<a id="jobs-39"></a>J39  GHG calculation | Maintenance command `migrate:aggregations` targeting `src/scripts/backfill-aggregations.ts` | `package.json:34` |
|<a id="jobs-40"></a>J40  ESG data | Maintenance command `migrate:social-yearly` targeting `src/scripts/migrate/social-monthly-to-yearly.ts` | `package.json:35` |
|<a id="jobs-41"></a>J41  Sites | Maintenance command `migrate:deleted-site-entries` targeting `src/scripts/migrate/delete-entries-of-deleted-sites.ts` | `package.json:36` |
|<a id="jobs-42"></a>J42  Sites | Maintenance command `migrate:deleted-site-entries:dry-run` targeting `src/scripts/migrate/delete-entries-of-deleted-sites.ts` | `package.json:37` |
|<a id="jobs-43"></a>J43  Translation | Maintenance command `migrate:ghg-questions-i18n` targeting `scripts/migrations/apply-ghg-questions-i18n.ts` | `package.json:38` |
|<a id="jobs-44"></a>J44  Translation | Maintenance command `migrate:catalog-localization` targeting `scripts/migrations/apply-catalog-localization.ts` | `package.json:39` |
|<a id="jobs-45"></a>J45  Translation | Maintenance command `seed:catalog-localization` targeting `scripts/seed-catalog-localization.ts` | `package.json:40` |
|<a id="jobs-46"></a>J46  ESG data | Maintenance command `migrate:question-packets` targeting `src/scripts/migrations/apply-question-packet-schema.ts` | `package.json:41` |
|<a id="jobs-47"></a>J47  ESG data | Maintenance command `backfill:question-packets` targeting `src/scripts/migrations/backfill-question-packets.ts` | `package.json:42` |
|<a id="jobs-48"></a>J48  ESG data | Maintenance command `backfill:question-packets:dry-run` targeting `src/scripts/migrations/backfill-question-packets.ts` | `package.json:43` |
|<a id="jobs-49"></a>J49  ESG data | Maintenance command `verify:question-packets` targeting `src/scripts/testing/verify-packet-migration-parity.ts` **Target missing in checkout** | `package.json:44` |
|<a id="jobs-50"></a>J50  ESG data | Maintenance command `archive:legacy-tables` targeting `src/scripts/migrations/archive-legacy-submission-values.ts` | `package.json:45` |
|<a id="jobs-51"></a>J51  ESG data | Maintenance command `archive:legacy-tables:dry-run` targeting `src/scripts/migrations/archive-legacy-submission-values.ts` | `package.json:46` |
|<a id="jobs-52"></a>J52  Translation | Maintenance command `i18n:check:materiality` targeting `scripts/i18n/check-materiality-keys.ts` | `package.json:47` |
|<a id="jobs-53"></a>J53  Translation | Maintenance command `i18n:check:esg-config` targeting `scripts/i18n/check-esg-config-translations.ts` | `package.json:48` |
|<a id="jobs-54"></a>J54  Translation | Maintenance command `i18n:translate:materiality-content` targeting `scripts/translate-materiality-content.ts` | `package.json:49` |
|<a id="jobs-55"></a>J55  Storage | Move reports, attachments and help files to object storage. Alternate script path on operator invocation | `src/scripts/migrate-to-r2.ts:150` |
|<a id="jobs-56"></a>J56  Storage | Configure report expiry policy on operator invocation | `src/scripts/r2/setup-report-lifecycle.ts:21` |
|<a id="jobs-57"></a>J57  Storage | Clean expired reports manually on operator invocation | `src/scripts/r2/cleanup-expired-reports.ts:42` |
|<a id="jobs-58"></a>J58  Storage | Inspect bucket on operator invocation | `src/scripts/r2/inspect-bucket.ts:5` |
|<a id="jobs-59"></a>J59  Storage | Migrate legacy covers on operator invocation | `src/scripts/r2/migrate-legacy-cover-images.ts:6` |
|<a id="jobs-60"></a>J60  Audit | Archive audit records by financial year on operator invocation | `src/scripts/archive-audit-logs.ts:134` |
|<a id="jobs-61"></a>J61  GHG calculation | Check or clear stale aggregations on operator invocation | `src/scripts/cleanup-stale-aggregations.ts:4` |
|<a id="jobs-62"></a>J62  AI assistant | Manual fine-tuning utility on operator invocation | `src/scripts/fine-tune.ts:25` |
|<a id="jobs-63"></a>J63  GHG assessment | Generate protocol workbook templates on operator invocation | `scripts/generate-ghg-protocol.ts:68` |
|<a id="jobs-64"></a>J64  Translation | Audit translation keys on operator invocation | `scripts/audit-translations.js:1` |
|<a id="jobs-65"></a>J65  Emission factors | Manual factor migration on operator invocation | `src/scripts/migrate-emission-factors.ts:23` |
|<a id="jobs-66"></a>J66  Emission factors | Manual factor tool `emission-factor-all-2022`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/emission-factor-all-2022.ts:178` |
|<a id="jobs-67"></a>J67  Emission factors | Manual factor tool `emission-factor-all-2023`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/emission-factor-all-2023.ts:178` |
|<a id="jobs-68"></a>J68  Emission factors | Manual factor tool `emission-factor-all-2024`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/emission-factor-all-2024.ts:178` |
|<a id="jobs-69"></a>J69  Emission factors | Manual factor tool `emission-factor-all-2025`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/emission-factor-all-2025.ts:178` |
|<a id="jobs-70"></a>J70  Emission factors | Manual factor tool `emission-factor-all-2026`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/emission-factor-all-2026.ts:178` |
|<a id="jobs-71"></a>J71  Emission factors | Manual factor tool `process-q4-q19-2022-csv`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/process-q4-q19-2022-csv.ts:38` |
|<a id="jobs-72"></a>J72  Emission factors | Manual factor tool `process-q4-q19-2023-csv`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/process-q4-q19-2023-csv.ts:38` |
|<a id="jobs-73"></a>J73  Emission factors | Manual factor tool `process-q4-q19-2024-csv`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/process-q4-q19-2024-csv.ts:38` |
|<a id="jobs-74"></a>J74  Emission factors | Manual factor tool `process-q4-q19-2025-csv`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/process-q4-q19-2025-csv.ts:38` |
|<a id="jobs-75"></a>J75  Emission factors | Manual factor tool `process-q4-q19-2026-csv`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/process-q4-q19-2026-csv.ts:38` |
|<a id="jobs-76"></a>J76  Emission factors | Manual factor tool `sync-c6-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-c6-all-years.ts:13` |
|<a id="jobs-77"></a>J77  Emission factors | Manual factor tool `sync-q1-to-fuel-methods-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q1-to-fuel-methods-all-years.ts:20` |
|<a id="jobs-78"></a>J78  Emission factors | Manual factor tool `sync-q13-to-c4-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q13-to-c4-all-years.ts:12` |
|<a id="jobs-79"></a>J79  Emission factors | Manual factor tool `sync-q16-to-c7-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q16-to-c7-all-years.ts:12` |
|<a id="jobs-80"></a>J80  Emission factors | Manual factor tool `sync-q18-to-c9-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q18-to-c9-all-years.ts:12` |
|<a id="jobs-81"></a>J81  Emission factors | Manual factor tool `sync-q8-to-c1-2022`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q8-to-c1-2022.ts:15` |
|<a id="jobs-82"></a>J82  Emission factors | Manual factor tool `sync-q8-to-c1-2023`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q8-to-c1-2023.ts:15` |
|<a id="jobs-83"></a>J83  Emission factors | Manual factor tool `sync-q8-to-c1-2024`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q8-to-c1-2024.ts:15` |
|<a id="jobs-84"></a>J84  Emission factors | Manual factor tool `sync-q8-to-c1-2025`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q8-to-c1-2025.ts:15` |
|<a id="jobs-85"></a>J85  Emission factors | Manual factor tool `sync-q8-to-c1-2026`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q8-to-c1-2026.ts:15` |
|<a id="jobs-86"></a>J86  Emission factors | Manual factor tool `sync-q9-to-c12-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q9-to-c12-all-years.ts:12` |
|<a id="jobs-87"></a>J87  Emission factors | Manual factor tool `verify-all-excel-files-with-db`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/verify-all-excel-files-with-db.ts:62` |
|<a id="jobs-88"></a>J88  Emission factors | Manual factor tool `verify-c1-c15-db`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/verify-c1-c15-db.ts:25` |
|<a id="jobs-89"></a>J89  Emission factors | Manual factor tool `verify-csv-2022-with-db`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/verify-csv-2022-with-db.ts:65` |
|<a id="jobs-90"></a>J90  Emission factors | Manual factor tool `compare-files`. Current usage unconfirmed | `src/scripts/ghg-protocol/compare-files.ts:4` |
|<a id="jobs-91"></a>J91  Emission factors | Manual factor tool `compare-years`. Current usage unconfirmed | `src/scripts/ghg-protocol/compare-years.ts:3` |
|<a id="jobs-92"></a>J92  Emission factors | Manual factor tool `process-c2-data`. Current usage unconfirmed | `src/scripts/ghg-protocol/process-c2-data.ts:1` |
|<a id="jobs-93"></a>J93  Emission factors | Manual factor tool `push-all-factors-2020-2025`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-all-factors-2020-2025.ts:7` |
|<a id="jobs-94"></a>J94  Emission factors | Manual factor tool `push-all-years-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-all-years-factors.ts:7` |
|<a id="jobs-95"></a>J95  Emission factors | Manual factor tool `push-c1-average-factors-2026`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c1-average-factors-2026.ts:7` |
|<a id="jobs-96"></a>J96  Emission factors | Manual factor tool `push-c1-spend-factors-2026`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c1-spend-factors-2026.ts:7` |
|<a id="jobs-97"></a>J97  Emission factors | Manual factor tool `push-c12-waste-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c12-waste-factors.ts:7` |
|<a id="jobs-98"></a>J98  Emission factors | Manual factor tool `push-c2-spend-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c2-spend-based-factors.ts:7` |
|<a id="jobs-99"></a>J99  Emission factors | Manual factor tool `push-c3-average-data-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c3-average-data-factors.ts:7` |
|<a id="jobs-100"></a>J100  Emission factors | Manual factor tool `push-c4-distance-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c4-distance-based-factors.ts:7` |
|<a id="jobs-101"></a>J101  Emission factors | Manual factor tool `push-c4-fuel-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c4-fuel-based-factors.ts:7` |
|<a id="jobs-102"></a>J102  Emission factors | Manual factor tool `push-c4-spend-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c4-spend-based-factors.ts:7` |
|<a id="jobs-103"></a>J103  Emission factors | Manual factor tool `push-c5-waste-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c5-waste-factors.ts:7` |
|<a id="jobs-104"></a>J104  Emission factors | Manual factor tool `push-c6-distance-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c6-distance-based-factors.ts:7` |
|<a id="jobs-105"></a>J105  Emission factors | Manual factor tool `push-c6-fuel-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c6-fuel-based-factors.ts:7` |
|<a id="jobs-106"></a>J106  Emission factors | Manual factor tool `push-c6-spend-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c6-spend-based-factors.ts:7` |
|<a id="jobs-107"></a>J107  Emission factors | Manual factor tool `push-c7-average-data-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c7-average-data-factors.ts:7` |
|<a id="jobs-108"></a>J108  Emission factors | Manual factor tool `push-c7-distance-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c7-distance-based-factors.ts:7` |
|<a id="jobs-109"></a>J109  Emission factors | Manual factor tool `push-c7-fuel-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c7-fuel-based-factors.ts:7` |
|<a id="jobs-110"></a>J110  Emission factors | Manual factor tool `push-c9-distance-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c9-distance-based-factors.ts:7` |
|<a id="jobs-111"></a>J111  Emission factors | Manual factor tool `push-c9-fuel-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c9-fuel-based-factors.ts:7` |
|<a id="jobs-112"></a>J112  Emission factors | Manual factor tool `push-c9-spend-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c9-spend-based-factors.ts:7` |
|<a id="jobs-113"></a>J113  Emission factors | Manual factor tool `push-spend-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-spend-based-factors.ts:8` |
|<a id="jobs-114"></a>J114  Emission factors | Manual factor tool `sync-c2-years`. Current usage unconfirmed | `src/scripts/ghg-protocol/sync-c2-years.ts:1` |
|<a id="jobs-115"></a>J115  Emission factors | Manual factor tool `sync-q8-to-c1-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/sync-q8-to-c1-factors.ts:8` |
|<a id="jobs-116"></a>J116  Supplier | Recalculate supplier scores manually | `src/scripts/migrate/supplier-rescore.ts:18` |
|<a id="jobs-117"></a>J117  Audit | Backfill audit context manually | `src/scripts/migrate/backfill-audit-log-context.ts:225` |
|<a id="jobs-118"></a>J118  Translation | Translate supplier questions, themes, pillars and questionnaires manually | `scripts/translate-supplier-content.ts:112` |
|<a id="jobs-119"></a>J119  Translation | Generate catalog translations manually | `scripts/generate-catalog-localization.ts:25` |
|<a id="jobs-120"></a>J120  GHG assessment | Batch-generate Scope 1 and Scope 2 templates manually | `scripts/excel-generators/scope1-2/batch-generator.ts:16` |
|<a id="jobs-121"></a>J121  Reports | Generate Excel templates manually | `scripts/generate-excel.ts:565` |

## Services

|Area|Operation or service|Evidence|
|---|---|---|
|<a id="services-1"></a>S1  Platform | MySQL stores shared application records | `src/db/database.tsx:1`, `src/db/database.tsx:18` |
|<a id="services-2"></a>S2  Platform | Sentry browser error monitoring, plus server and edge configuration | `src/instrumentation-client.ts:9`, `sentry.server.config.ts:9`, `sentry.edge.config.ts:10` |
|<a id="services-3"></a>S3  Platform | Google Tag Manager on the application shell | `src/app/layout.tsx:65` |
|<a id="services-4"></a>S4  Accounts & auth | IP-API lookup for session IP details and shared mail delivery for password resets | `src/lib/auth.ts:373`, `src/utils/get-ip-details.tsx:4`, `src/lib/auth.ts:156`, `src/lib/auth.ts:173` |
|<a id="services-5"></a>S5  Organizations & org settings | Cloudflare R2 for organization logos and shared mail for account setup or changes | `src/app/api/organization/logo/route.ts:63`, `src/app/api/(admin)/organization/insert/route.tsx:354`, `src/app/api/(admin)/organization/update/route.tsx:465` |
|<a id="services-6"></a>S6  Users & roles & permissions & feature access | Shared mail for user creation and role administration | `src/app/api/(admin)/user/insert/route.tsx:158`, `src/app/api/(user)/org-users/insert/route.tsx:154`, `src/app/api/admin/role-management/users/route.ts:126` |
|<a id="services-7"></a>S7  Sites | Redis snapshot invalidation on lock, unlock and deletion | `src/lib/cache/site-snapshot-cache.ts:11`, `src/app/api/(admin)/site/lock/route.tsx:115`, `src/app/api/(admin)/site/unlock/route.tsx:112`, `src/app/api/(admin)/site/delete/route.tsx:193` |
|<a id="services-8"></a>S8  GHG assessment | R2 entry attachments and Redis workbook template cache | `src/app/api/assessment/v2/insert/route.ts:116`, `src/app/api/assessment/v2/update/route.ts:125`, `src/app/api/(user)/download-template/route.ts:36`, `src/lib/cache/excel-template-cache.ts:25` |
|<a id="services-9"></a>S9  Emission factors | Redis workbook cache invalidation after bulk import and cloning | `src/app/api/admin/emission-factors/bulk-import/route.ts:290`, `src/app/api/admin/emission-factors/bulk-clone/route.ts:197`, `src/lib/cache/excel-template-cache.ts:25` |
|<a id="services-10"></a>S10  Question builder | Redis template cache invalidation for form versions | `src/app/api/admin/form-versions/route.ts:214`, `src/lib/cache/excel-template-cache.ts:25` |
|<a id="services-11"></a>S11  GHG calculation | Redis snapshot reads and invalidation. Embedded DuckDB runs administrator snapshot queries and site rankings | `src/services/snapshot-service.ts:835`, `src/services/snapshot-service.ts:817`, `src/services/duckdb-service.ts:14`, `src/app/api/admin/duckdb-visual/route.ts:120`, `src/app/api/admin/duckdb-visual/route.ts:121` |
|<a id="services-12"></a>S12  Approvals | Redis site snapshot invalidation following ESG decisions | `src/app/api/approvals/esg-data-management/decision/route.ts:330`, `src/lib/cache/site-snapshot-cache.ts:111` |
|<a id="services-13"></a>S13  GHG dashboard | R2 stores dashboard PDF and serves signed downloads | `src/app/api/export-dashboard-pdf/route.ts:116`, `src/app/api/export-dashboard-pdf/route.ts:117` |
|<a id="services-14"></a>S14  ESG data | Redis snapshot-backed defaults, reporting and submission invalidation | `src/models/ESG_Data_Management-models/GetESG_Data_ManagementDefaultValues.ts:83`, `src/models/ESG_Data_Management-models/GetESGReportData.ts:41`, `src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:672`, `src/services/snapshot-service.ts:835` |
|<a id="services-15"></a>S15  ESG framework pillars & ESG score | R2 evidence and score PDF storage. Shared email for assessment status and reports | `src/app/api/(user)/esg/entries/insert/route.tsx:94`, `src/services/esg-score-report/generate.ts:113`, `src/app/api/(user)/esg/assessment/update_status/route.tsx:70`, `src/app/api/(user)/esg/report/insert/route.tsx:482` |
|<a id="services-16"></a>S16  BRSR | Redis-backed snapshot values and R2-hosted PDF and XBRL outputs | `src/services/brsr/brsr-general-disclosures-service.ts:262`, `src/services/snapshot-service.ts:835`, `src/app/api/brsr/report/generate/generate-brsr-pdf-worker.ts:3492`, `src/lib/brsr-xbrl/storage.ts:33`, `src/lib/brsr-xbrl/storage.ts:45` |
|<a id="services-17"></a>S17  BRSR | Separate XBRL worker claims jobs, returns outputs or reports failure. Reconciliation endpoint handles pending work | `src/app/api/internal/brsr-xbrl/next-job/route.ts:13`, `src/app/api/internal/brsr-xbrl/jobs/[jobId]/complete/route.ts:94`, `src/app/api/internal/brsr-xbrl/jobs/[jobId]/fail/route.ts:33`, `src/app/api/internal/brsr-xbrl/reconcile/route.ts:13` |
|<a id="services-18"></a>S18  Materiality | Google Cloud Translation for survey text and shared email for invitations | `src/lib/materiality-assessment/translation.ts:101`, `src/services/translation/translation-service.ts:360`, `src/lib/materiality-assessment/emails.ts:115` |
|<a id="services-19"></a>S19  Supplier | Google Cloud Translation, shared supplier email delivery and R2 evidence for both portal and assessment viewers | `src/lib/supplier-assessment/translation.ts:94`, `src/services/translation/translation-service.ts:360`, `src/lib/supplier-assessment/emails.ts:249`, `src/app/api/supplier-portal/files/[ref]/route.ts:16`, `src/app/api/supplier-assessment/files/[ref]/route.ts:18` |
|<a id="services-20"></a>S20  Decarbonisation | OpenAI or Anthropic Claude action generation; the model name decides the vendor. Google Cloud Translation for action text | `src/services/decarbonisation/generation-orchestration.server.ts:96`, `src/services/decarbonisation/action-ai-provider.ts:6`, `src/services/decarbonisation/action-translation.service.ts:493`, `src/services/translation/translation-service.ts:360` |
|<a id="services-21"></a>S21  KPI monitoring | Redis-backed site snapshot values | `src/kpi-monitoring/kpi-value-resolver.ts:1446`, `src/services/snapshot-service.ts:835`, `src/lib/cache/site-snapshot-cache.ts:64` |
|<a id="services-22"></a>S22  Reports | R2 downloads and optional remote Chromium package retrieval for hosted PDF generation | `src/app/api/reports/download/route.ts:76`, `src/server/pdf/generator.ts:36`, `src/server/pdf/generator.ts:43`, `src/server/pdf/generator.ts:48` |
|<a id="services-23"></a>S23  Reports | OpenAI or Anthropic text generation for GHG, ESG and materiality Word reports and GHG label translation | `src/server/ai/providers/index.ts:10`, `src/server/ai/providers/index.ts:11`, `src/server/ai/ghg-word-report/narratives.ts:824`, `src/server/ai/esg-word-report/narratives.ts:66`, `src/server/ai/materiality-word-report/narratives.ts:128`, `src/server/ai/ghg-word-report/translateLabels.ts:70` |
|<a id="services-24"></a>S24  Reports | OpenAI cover images for GHG, ESG and materiality documents | `src/server/docx/ghgClientReadyCover.ts:227`, `src/server/ai/esg-word-report/coverArtwork.ts:35`, `src/server/ai/providers/index.ts:15`, `src/server/ai/materiality-word-report/coverArtwork.ts:31` |
|<a id="services-25"></a>S25  Storage | Cloudflare R2 object operations and signed attachment URLs | `src/utils/r2.ts:68`, `src/utils/r2-storage.ts:143`, `src/app/api/attachments/download/route.ts:103` |
|<a id="services-26"></a>S26  Notifications & emails | Shared mail uses Mailtrap SMTP when configured outside production, otherwise ZeptoMail HTTP delivery | `src/utils/send-mail.tsx:91`, `src/utils/send-mail.tsx:207`, `src/utils/send-mail.tsx:450`, `src/utils/send-mail.tsx:457` |
|<a id="services-27"></a>S27  AI assistant | OpenAI and Anthropic chat responses, OpenAI knowledge and correction embeddings, R2 knowledge attachments | `src/services/assistant/providers/openaiProvider.ts:446`, `src/services/assistant/providers/claudeProvider.ts:451`, `src/services/assistant/knowledgeStore.ts:58`, `src/services/assistant/correctionStore.ts:54`, `src/app/api/admin/knowledge/presigned-url/route.ts:26` |
|<a id="services-28"></a>S28  AI assistant | OpenAI evaluations and fine-tuning job submission | `src/services/assistant/evalRunner.ts:26`, `src/services/assistant/fineTuneTrigger.ts:112` |
|<a id="services-29"></a>S29  Translation | Google Cloud Translation text and batch requests with Redis background work locks | `src/services/translation/translation-service.ts:218`, `src/services/translation/translation-service.ts:360`, `src/services/translation/background-translator.ts:11`, `src/services/translation/background-translator.ts:28` |
|<a id="services-30"></a>S30  Audit | R2 signed archive downloads | `src/app/api/admin/audit-logs/archives/[archiveId]/route.ts:41` |
|<a id="services-31"></a>S31  Resources & help | R2 help attachments and shared email for requests | `src/app/api/(user)/help/insert/route.tsx:32`, `src/app/api/(user)/help/insert/route.tsx:61` |
|<a id="services-32"></a>S32  Growlity | Growlity website articles, case studies, webinars and publications feed assistant knowledge | `src/services/growlity/scraper.ts:18`, `src/services/growlity/scraper.ts:84`, `src/services/growlity/scraper.ts:88`, `src/services/growlity/scraper.ts:92`, `src/services/growlity/scraper.ts:96`, `src/services/growlity/syncService.ts:71` |
