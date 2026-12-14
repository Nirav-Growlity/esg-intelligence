| Reports | Remove aged PDF objects on `0 0 * * *` | `vercel.json:16`, `vercel.json:17`, `src/app/api/cleanup-pdfs/route.ts:45` |
| AI assistant | Run weekly evaluations on `0 6 * * 1` | `vercel.json:20`, `vercel.json:21`, `src/app/api/assistant/eval-weekly/route.ts:32` |
| Growlity | Synchronize content on `0 3 * * *` | `vercel.json:24`, `vercel.json:25`, `src/app/api/growlity-sync/route.ts:14` |
| Reports | Purge old report locks and check BRSR uploads on `0 2 * * *` | `vercel.json:28`, `vercel.json:29`, `src/app/api/cron/report-jobs-cleanup/route.ts:19` |
| Materiality | Close expired assessments on `5 0 * * *` | `vercel.json:32`, `vercel.json:33`, `src/app/api/cron/materiality-auto-close/route.ts:12` |
| Supplier | Retry typed-text translation on `*/15 * * * *` | `vercel.json:36`, `vercel.json:37`, `src/app/api/cron/supplier-translations/route.ts:12` |
| Reports | Clean expired reports on explicit request. Separate from the six schedules above | `src/app/api/admin/cron/cleanup-reports/route.ts:36`, `src/app/api/admin/cron/cleanup-reports/route.ts:70` |
| Reports | Render and upload dashboard PDF on export | `src/app/api/export-dashboard-pdf/route.ts:211` |
| Reports | Run ESG Word job on export | `src/app/api/esg-data-report-docx/route.ts:70` |
| BRSR | Start PDF generation on request | `src/app/api/brsr/report/generate/route.ts:32` |
| BRSR | Queue XBRL request and let a worker claim a job | `src/app/api/brsr/xbrl/jobs/route.ts:58`, `src/app/api/internal/brsr-xbrl/next-job/route.ts:13` |
| BRSR | Worker delivers completed report, marks failure or reconciles pending jobs | `src/app/api/internal/brsr-xbrl/jobs/[jobId]/complete/route.ts:94`, `src/app/api/internal/brsr-xbrl/jobs/[jobId]/fail/route.ts:33`, `src/app/api/internal/brsr-xbrl/reconcile/route.ts:13` |
| AI assistant | Check for automatic fine-tuning after feedback | `src/app/api/assistant/feedback/route.ts:83` |
| AI assistant | Check training status and evaluate for promotion on request | `src/app/api/assistant/status-check/route.ts:98`, `src/app/api/assistant/status-check/route.ts:172` |
| Sites | Refresh organization rollups after lock or unlock | `src/app/api/(admin)/site/lock/route.tsx:116`, `src/app/api/(admin)/site/unlock/route.tsx:113` |
| Supplier | Translate submitted answers, action responses and extension text | `src/app/api/supplier-portal/assessments/[ref]/submit/route.ts:44`, `src/app/api/supplier-portal/actions/[ref]/respond/route.ts:65`, `src/app/api/supplier-portal/actions/[ref]/extension/route.ts:48` |
| Materiality | Translate organization questions after create, edit or import when enabled | `src/app/api/materiality-assessment/questions/route.ts:49`, `src/app/api/materiality-assessment/questions/[id]/route.ts:24`, `src/app/api/materiality-assessment/questions/import/route.ts:21` |
| Materiality | Translate admin questions after create, edit, import or copy | `src/app/api/admin/materiality-assessment/questions/route.ts:43`, `src/app/api/admin/materiality-assessment/questions/[id]/route.ts:31`, `src/app/api/admin/materiality-assessment/questions/import/route.ts:20`, `src/app/api/admin/materiality-assessment/org-questions/[id]/copy/route.ts:26` |
| Materiality | Translate admin topics, frameworks and classifications on changes | `src/app/api/admin/materiality-assessment/topics/route.ts:30`, `src/app/api/admin/materiality-assessment/topics/[id]/route.ts:31`, `src/app/api/admin/materiality-assessment/frameworks/route.ts:30`, `src/app/api/admin/materiality-assessment/frameworks/[code]/route.ts:31`, `src/app/api/admin/materiality-assessment/classifications/[code]/route.ts:40` |
| Supplier | Deliver queued messages, optionally after translation | `src/lib/supplier-assessment/emails.ts:224`, `src/lib/supplier-assessment/emails.ts:229` |
| Supplier | Translate eligible questionnaire on create, change or copy | `src/lib/supplier-assessment/bankHandlers.ts:195`, `src/lib/supplier-assessment/bankHandlers.ts:240`, `src/lib/supplier-assessment/bankHandlers.ts:264` |
| Materiality | Deliver invitations and reminders after the request | `src/lib/materiality-assessment/emails.ts:109` |
| Translation | Maintenance command `audit:locales` targeting `scripts/audit-all-locales.js` | `package.json:16` |
| Translation | Maintenance command `audit:code-i18n` targeting `scripts/audit-code-i18n.ts` | `package.json:17` |
| Translation | Maintenance command `audit:i18n` | `package.json:18` |
| Emission factors | Maintenance command `migrate:emission-factors` targeting `src/scripts/backfill-emission-factor-values.ts` | `package.json:21` |
| Emission factors | Maintenance command `sync:emission-factors` targeting `src/scripts/sync-emission-factors-to-json.ts` **Target missing in checkout** | `package.json:22` |
| Storage | Maintenance command `migrate:to-r2` targeting `scripts/migrate-to-r2.ts` **Target missing in checkout** | `package.json:23` |
| Storage | Maintenance command `migrate:to-r2:dry-run` targeting `scripts/migrate-to-r2.ts` **Target missing in checkout** | `package.json:24` |
| Storage | Maintenance command `migrate:to-r2:skip-existing` targeting `scripts/migrate-to-r2.ts` **Target missing in checkout** | `package.json:25` |
| GHG assessment | Maintenance command `migrate:entries` targeting `scripts/migrate-entries-format.ts` **Target missing in checkout** | `package.json:26` |
| GHG assessment | Maintenance command `migrate:entries:dry-run` targeting `scripts/migrate-entries-format.ts` **Target missing in checkout** | `package.json:27` |
| GHG assessment | Maintenance command `migrate:q16` targeting `scripts/migrate-q16-only.ts` | `package.json:28` |
| GHG assessment | Maintenance command `migrate:q16:dry-run` targeting `scripts/migrate-q16-only.ts` | `package.json:29` |
| GHG assessment | Maintenance command `migrate:freight` targeting `scripts/migrate-q13-q18-only.ts` | `package.json:30` |
| GHG assessment | Maintenance command `migrate:freight:dry-run` targeting `scripts/migrate-q13-q18-only.ts` | `package.json:31` |
| Question builder | Maintenance command `seed:form-engine` targeting `src/scripts/setup/seed-form-engine.ts` | `package.json:32` |
| Question builder | Maintenance command `setup:form-engine` targeting `src/scripts/setup/setup-form-engine.ts` **Target missing in checkout** | `package.json:33` |
| GHG calculation | Maintenance command `migrate:aggregations` targeting `src/scripts/backfill-aggregations.ts` | `package.json:34` |
| ESG data | Maintenance command `migrate:social-yearly` targeting `src/scripts/migrate/social-monthly-to-yearly.ts` | `package.json:35` |
| Sites | Maintenance command `migrate:deleted-site-entries` targeting `src/scripts/migrate/delete-entries-of-deleted-sites.ts` | `package.json:36` |
| Sites | Maintenance command `migrate:deleted-site-entries:dry-run` targeting `src/scripts/migrate/delete-entries-of-deleted-sites.ts` | `package.json:37` |
| Translation | Maintenance command `migrate:ghg-questions-i18n` targeting `scripts/migrations/apply-ghg-questions-i18n.ts` | `package.json:38` |
| Translation | Maintenance command `migrate:catalog-localization` targeting `scripts/migrations/apply-catalog-localization.ts` | `package.json:39` |
| Translation | Maintenance command `seed:catalog-localization` targeting `scripts/seed-catalog-localization.ts` | `package.json:40` |
| ESG data | Maintenance command `migrate:question-packets` targeting `src/scripts/migrations/apply-question-packet-schema.ts` | `package.json:41` |
| ESG data | Maintenance command `backfill:question-packets` targeting `src/scripts/migrations/backfill-question-packets.ts` | `package.json:42` |
| ESG data | Maintenance command `backfill:question-packets:dry-run` targeting `src/scripts/migrations/backfill-question-packets.ts` | `package.json:43` |
| ESG data | Maintenance command `verify:question-packets` targeting `src/scripts/testing/verify-packet-migration-parity.ts` **Target missing in checkout** | `package.json:44` |
| ESG data | Maintenance command `archive:legacy-tables` targeting `src/scripts/migrations/archive-legacy-submission-values.ts` | `package.json:45` |
| ESG data | Maintenance command `archive:legacy-tables:dry-run` targeting `src/scripts/migrations/archive-legacy-submission-values.ts` | `package.json:46` |
| Translation | Maintenance command `i18n:check:materiality` targeting `scripts/i18n/check-materiality-keys.ts` | `package.json:47` |
| Translation | Maintenance command `i18n:check:esg-config` targeting `scripts/i18n/check-esg-config-translations.ts` | `package.json:48` |
| Translation | Maintenance command `i18n:translate:materiality-content` targeting `scripts/translate-materiality-content.ts` | `package.json:49` |
| Storage | Move reports, attachments and help files to object storage. Alternate script path on operator invocation | `src/scripts/migrate-to-r2.ts:150` |
| Storage | Configure report expiry policy on operator invocation | `src/scripts/r2/setup-report-lifecycle.ts:21` |
| Storage | Clean expired reports manually on operator invocation | `src/scripts/r2/cleanup-expired-reports.ts:42` |
| Storage | Inspect bucket on operator invocation | `src/scripts/r2/inspect-bucket.ts:5` |
| Storage | Migrate legacy covers on operator invocation | `src/scripts/r2/migrate-legacy-cover-images.ts:6` |
| Audit | Archive audit records by financial year on operator invocation | `src/scripts/archive-audit-logs.ts:134` |
| GHG calculation | Check or clear stale aggregations on operator invocation | `src/scripts/cleanup-stale-aggregations.ts:4` |
| AI assistant | Manual fine-tuning utility on operator invocation | `src/scripts/fine-tune.ts:25` |
| GHG assessment | Generate protocol workbook templates on operator invocation | `scripts/generate-ghg-protocol.ts:68` |
| Translation | Audit translation keys on operator invocation | `scripts/audit-translations.js:1` |
| Emission factors | Manual factor migration on operator invocation | `src/scripts/migrate-emission-factors.ts:23` |
| Emission factors | Manual factor tool `emission-factor-all-2022`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/emission-factor-all-2022.ts:178` |
| Emission factors | Manual factor tool `emission-factor-all-2023`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/emission-factor-all-2023.ts:178` |
| Emission factors | Manual factor tool `emission-factor-all-2024`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/emission-factor-all-2024.ts:178` |
| Emission factors | Manual factor tool `emission-factor-all-2025`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/emission-factor-all-2025.ts:178` |
| Emission factors | Manual factor tool `emission-factor-all-2026`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/emission-factor-all-2026.ts:178` |
| Emission factors | Manual factor tool `process-q4-q19-2022-csv`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/process-q4-q19-2022-csv.ts:38` |
| Emission factors | Manual factor tool `process-q4-q19-2023-csv`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/process-q4-q19-2023-csv.ts:38` |
| Emission factors | Manual factor tool `process-q4-q19-2024-csv`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/process-q4-q19-2024-csv.ts:38` |
| Emission factors | Manual factor tool `process-q4-q19-2025-csv`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/process-q4-q19-2025-csv.ts:38` |
| Emission factors | Manual factor tool `process-q4-q19-2026-csv`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/process-q4-q19-2026-csv.ts:38` |
| Emission factors | Manual factor tool `sync-c6-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-c6-all-years.ts:13` |
| Emission factors | Manual factor tool `sync-q1-to-fuel-methods-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q1-to-fuel-methods-all-years.ts:20` |
| Emission factors | Manual factor tool `sync-q13-to-c4-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q13-to-c4-all-years.ts:12` |
| Emission factors | Manual factor tool `sync-q16-to-c7-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q16-to-c7-all-years.ts:12` |
| Emission factors | Manual factor tool `sync-q18-to-c9-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q18-to-c9-all-years.ts:12` |
| Emission factors | Manual factor tool `sync-q8-to-c1-2022`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q8-to-c1-2022.ts:15` |
| Emission factors | Manual factor tool `sync-q8-to-c1-2023`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q8-to-c1-2023.ts:15` |
| Emission factors | Manual factor tool `sync-q8-to-c1-2024`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q8-to-c1-2024.ts:15` |
| Emission factors | Manual factor tool `sync-q8-to-c1-2025`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q8-to-c1-2025.ts:15` |
| Emission factors | Manual factor tool `sync-q8-to-c1-2026`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q8-to-c1-2026.ts:15` |
| Emission factors | Manual factor tool `sync-q9-to-c12-all-years`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/sync-q9-to-c12-all-years.ts:12` |
| Emission factors | Manual factor tool `verify-all-excel-files-with-db`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/verify-all-excel-files-with-db.ts:62` |
| Emission factors | Manual factor tool `verify-c1-c15-db`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/verify-c1-c15-db.ts:25` |
| Emission factors | Manual factor tool `verify-csv-2022-with-db`. Current usage unconfirmed | `src/scripts/emission_factor_migration_script/verify-csv-2022-with-db.ts:65` |
| Emission factors | Manual factor tool `compare-files`. Current usage unconfirmed | `src/scripts/ghg-protocol/compare-files.ts:4` |
| Emission factors | Manual factor tool `compare-years`. Current usage unconfirmed | `src/scripts/ghg-protocol/compare-years.ts:3` |
| Emission factors | Manual factor tool `process-c2-data`. Current usage unconfirmed | `src/scripts/ghg-protocol/process-c2-data.ts:1` |
| Emission factors | Manual factor tool `push-all-factors-2020-2025`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-all-factors-2020-2025.ts:7` |
| Emission factors | Manual factor tool `push-all-years-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-all-years-factors.ts:7` |
| Emission factors | Manual factor tool `push-c1-average-factors-2026`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c1-average-factors-2026.ts:7` |
| Emission factors | Manual factor tool `push-c1-spend-factors-2026`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c1-spend-factors-2026.ts:7` |
| Emission factors | Manual factor tool `push-c12-waste-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c12-waste-factors.ts:7` |
| Emission factors | Manual factor tool `push-c2-spend-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c2-spend-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c3-average-data-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c3-average-data-factors.ts:7` |
| Emission factors | Manual factor tool `push-c4-distance-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c4-distance-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c4-fuel-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c4-fuel-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c4-spend-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c4-spend-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c5-waste-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c5-waste-factors.ts:7` |
| Emission factors | Manual factor tool `push-c6-distance-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c6-distance-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c6-fuel-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c6-fuel-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c6-spend-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c6-spend-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c7-average-data-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c7-average-data-factors.ts:7` |
| Emission factors | Manual factor tool `push-c7-distance-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c7-distance-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c7-fuel-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c7-fuel-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c9-distance-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c9-distance-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c9-fuel-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c9-fuel-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-c9-spend-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-c9-spend-based-factors.ts:7` |
| Emission factors | Manual factor tool `push-spend-based-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/push-spend-based-factors.ts:8` |
| Emission factors | Manual factor tool `sync-c2-years`. Current usage unconfirmed | `src/scripts/ghg-protocol/sync-c2-years.ts:1` |
| Emission factors | Manual factor tool `sync-q8-to-c1-factors`. Current usage unconfirmed | `src/scripts/ghg-protocol/sync-q8-to-c1-factors.ts:8` |
| Supplier | Recalculate supplier scores manually | `src/scripts/migrate/supplier-rescore.ts:18` |
| Audit | Backfill audit context manually | `src/scripts/migrate/backfill-audit-log-context.ts:225` |
| Translation | Translate supplier questions, themes, pillars and questionnaires manually | `scripts/translate-supplier-content.ts:112` |
| Translation | Generate catalog translations manually | `scripts/generate-catalog-localization.ts:25` |
| GHG assessment | Batch-generate Scope 1 and Scope 2 templates manually | `scripts/excel-generators/scope1-2/batch-generator.ts:16` |
| Reports | Generate Excel templates manually | `scripts/generate-excel.ts:565` |
