# Jobs and schedules

## Scheduled work

Expressions are the configured schedules. Execution history and deployment timezone are outside this evidence.

|Area|Effect|Evidence|
|---|---|---|
| Reports | Remove aged PDF objects on `0 0 * * *` | `vercel.json:16`, `vercel.json:17`, `src/app/api/cleanup-pdfs/route.ts:45` |
| AI assistant | Run weekly evaluations on `0 6 * * 1` | `vercel.json:20`, `vercel.json:21`, `src/app/api/assistant/eval-weekly/route.ts:32` |
| Growlity | Synchronize content on `0 3 * * *` | `vercel.json:24`, `vercel.json:25`, `src/app/api/growlity-sync/route.ts:14` |
| Reports | Purge old report job rows and delete aged BRSR upload files on `0 2 * * *` | `vercel.json:28`, `vercel.json:29`, `src/app/api/cron/report-jobs-cleanup/route.ts:19` |
| Materiality | Close expired assessments on `5 0 * * *` | `vercel.json:32`, `vercel.json:33`, `src/app/api/cron/materiality-auto-close/route.ts:12` |
| Supplier | Retry typed-text translation on `*/15 * * * *` | `vercel.json:36`, `vercel.json:37`, `src/app/api/cron/supplier-translations/route.ts:12` |

* PDF cleanup lists reports/temp/ and reports/jobs/ once each. Objects without a last-modified time survive. Only ages strictly over 24 hours qualify. A single batch delete returns the number deleted and any errors. No continuation loop is visible. DECIDE whether objects beyond the first result page should be covered. (src/app/api/cleanup-pdfs/route.ts:21, src/app/api/cleanup-pdfs/route.ts:25, src/app/api/cleanup-pdfs/route.ts:44, src/app/api/cleanup-pdfs/route.ts:53, src/app/api/cleanup-pdfs/route.ts:65)
* Job cleanup deletes report job rows created over one day ago, regardless of status. It then deletes files in the local public/uploads/brsr folder whose modification time is over 24 hours old. A missing folder is skipped, a file that cannot be removed is logged and skipped, and the result returns both counts. (src/app/api/cron/report-jobs-cleanup/route.ts:19, src/app/api/cron/report-jobs-cleanup/route.ts:28, src/app/api/cron/report-jobs-cleanup/route.ts:38, src/app/api/cron/report-jobs-cleanup/route.ts:42, src/app/api/cron/report-jobs-cleanup/route.ts:53)
* Weekly evaluation skips deleted organizations and those without corrections. Each remaining organization is evaluated in turn under the label weekly. Only nonempty samples are reported, with accuracy, completeness, relevance and sample size. A failure in one organization is recorded in the error list and the run continues. (src/app/api/assistant/eval-weekly/route.ts:16, src/app/api/assistant/eval-weekly/route.ts:23, src/app/api/assistant/eval-weekly/route.ts:32, src/app/api/assistant/eval-weekly/route.ts:43)
* Materiality closure targets active, undeleted assessments whose deadline date is before the current UTC date, so an assessment stays open through its deadline day. Each closure runs in a transaction that marks it closed with a closing time and recalculates results. Successful closures are counted and domain errors, such as an admin closing it first, are tolerated. Other errors interrupt the run. (src/models/materiality-assessment/assessments.ts:85, src/models/materiality-assessment/assessments.ts:508, src/models/materiality-assessment/assessments.ts:524, src/models/materiality-assessment/assessments.ts:535)
* Supplier retry examines the oldest 50 jobs older than two minutes with fewer than five attempts. Jobs for organizations that disabled translation are dropped. Remaining work is grouped by entity and the result counts retries and drops. An incomplete run increments the attempt counter. At five a failure is logged and the row stays but is no longer selected. (src/lib/supplier-assessment/translation.ts:262, src/lib/supplier-assessment/translation.ts:378, src/lib/supplier-assessment/translation.ts:385, src/lib/supplier-assessment/translation.ts:396, src/lib/supplier-assessment/translation.ts:403)
* Content sync reads blog posts, case studies, webinars and publications from the public growlity.com WordPress interface, 100 per page, and stops listing a type silently on the first failed page. It skips articles whose title or address mentions materiality, skips any whose source address is already stored, and counts content under 50 characters as an error. New articles are stored as organization-independent knowledge documents titled with a type label. Failed articles are retried once at the end after a pause. Documents removed from the site are not removed here. The route allows up to 300 seconds. (src/services/growlity/syncService.ts:28, src/services/growlity/syncService.ts:33, src/services/growlity/syncService.ts:40, src/services/growlity/syncService.ts:48, src/services/growlity/syncService.ts:71, src/services/growlity/syncService.ts:98, src/services/growlity/scraper.ts:1, src/services/growlity/scraper.ts:60, src/app/api/growlity-sync/route.ts:5)
* Authorization of the scheduled routes. Content sync always requires the bearer secret. Cleanup of PDFs and job cleanup enforce it only when the secret is configured, so they are open when it is not. Weekly evaluation, materiality closure and supplier retry refuse every call when it is not configured. (src/app/api/growlity-sync/route.ts:9, src/app/api/cleanup-pdfs/route.ts:10, src/app/api/cron/report-jobs-cleanup/route.ts:12, src/app/api/assistant/eval-weekly/route.ts:8, src/app/api/cron/materiality-auto-close/route.ts:7, src/app/api/cron/supplier-translations/route.ts:7)
* No scheduled workflow exists in the repository. The preview workflow runs only on pull requests to main-dev. The quality-gate workflow runs on pull requests to main-dev and main and on pushes to main-dev. (.github/workflows/ci.yml:4, .github/workflows/ci.yml:9, .github/workflows/vercel-preview.yml:4)

## On demand and background work

The separate report purge accepts a numeric maximum age in hours, default 24, and silently uses 24 for any non-number. It is allowed for the bearer or x-cron-secret header, otherwise only a super administrator. GET behaves as POST. It scans every report prefix with paging and deletes only report keys outside protected folders, falling back to one-by-one deletion when a batch fails. A dry run omits deletion and the cleanup audit but still reports the would-delete count as deleted. Real runs record the age and statistics under a system actor named Scheduled report cleanup, or the admin. No schedule for it exists in the repository, so any external caller is unconfirmed. (src/app/api/admin/cron/cleanup-reports/route.ts:11, src/app/api/admin/cron/cleanup-reports/route.ts:33, src/app/api/admin/cron/cleanup-reports/route.ts:42, src/app/api/admin/cron/cleanup-reports/route.ts:70, src/utils/r2-storage.ts:559, src/utils/r2-storage.ts:599, src/utils/r2-storage.ts:629, src/utils/r2-storage.ts:644)

The BRSR reconcile route has no schedule in the repository and uses its own secret. It requeues jobs stuck processing past the timeout, 10 minutes unless configured, or fails them once retries are exhausted with a failure notice. It also finalizes jobs waiting for notification with a ready notice. (src/app/api/internal/brsr-xbrl/reconcile/route.ts:8, src/lib/brsr-xbrl/workerAuth.ts:26, src/lib/brsr-xbrl/jobRepository.ts:363, src/lib/brsr-xbrl/jobRepository.ts:391, src/lib/brsr-xbrl/jobRepository.ts:415)

Administrators with the AI settings view permission can run the content sync on demand, optionally as a full re-sync that deletes all synchronized documents first, and the run is audited. (src/app/api/admin/growlity-sync/route.ts:12, src/app/api/admin/growlity-sync/route.ts:18, src/app/api/admin/growlity-sync/route.ts:25, src/services/growlity/syncService.ts:182)

|Area|Effect|Evidence|
|---|---|---|
| Reports | Clean expired reports on explicit request. Separate from the six schedules above | `src/app/api/admin/cron/cleanup-reports/route.ts:36`, `src/app/api/admin/cron/cleanup-reports/route.ts:70` |
| Reports | Render and upload dashboard PDF on export | `src/app/api/export-dashboard-pdf/route.ts:220` |
| KPI monitoring | Build the KPI roadmap report on request as Word or PDF. The file is stored and reused until the report data or the code that draws it changes; the preview first asks a status route whether the stored file is current | `src/app/api/export-kpi-report-docx/route.ts:7`, `src/app/api/kpi-report-preview/route.ts:4`, `src/app/api/kpi-report-preview/file/route.ts:4`, `src/server/reports/kpi-roadmap/response.ts:156`, `src/server/reports/kpi-roadmap/response.ts:186` |
| Reports | Run ESG Word job on export | `src/app/api/esg-data-report-docx/route.ts:70` |
| BRSR | Start PDF generation on request | `src/app/api/brsr/report/generate/route.ts:32` |
| BRSR | Queue XBRL request and let a worker claim a job | `src/app/api/brsr/xbrl/jobs/route.ts:58`, `src/app/api/internal/brsr-xbrl/next-job/route.ts:13` |
| BRSR | Worker delivers completed report, marks failure or reconciles pending jobs | `src/app/api/internal/brsr-xbrl/jobs/[jobId]/complete/route.ts:94`, `src/app/api/internal/brsr-xbrl/jobs/[jobId]/fail/route.ts:33`, `src/app/api/internal/brsr-xbrl/reconcile/route.ts:13` |
| AI assistant | Check for automatic fine-tuning after feedback | `src/app/api/assistant/feedback/route.ts:83` |
| AI assistant | Check training status and evaluate for promotion on request | `src/app/api/assistant/status-check/route.ts:98`, `src/app/api/assistant/status-check/route.ts:172` |
| Sites | Refresh organization rollups after lock or unlock | `src/app/api/(admin)/site/lock/route.tsx:116`, `src/app/api/(admin)/site/unlock/route.tsx:113` |
| Organization settings | Rebuild organization totals after the response when approvals are turned on | `src/app/api/(admin)/organization/update/route.tsx:450`, `src/app/api/(admin)/organization/update/route.tsx:452` |
| Supplier | Translate submitted answers, action responses and extension text | `src/app/api/supplier-portal/assessments/[ref]/submit/route.ts:44`, `src/app/api/supplier-portal/actions/[ref]/respond/route.ts:65`, `src/app/api/supplier-portal/actions/[ref]/extension/route.ts:48` |
| Materiality | Translate organization questions after create, edit or import when enabled | `src/app/api/materiality-assessment/questions/route.ts:49`, `src/app/api/materiality-assessment/questions/[id]/route.ts:24`, `src/app/api/materiality-assessment/questions/import/route.ts:21` |
| Materiality | Translate admin questions after create, edit, import or copy | `src/app/api/admin/materiality-assessment/questions/route.ts:43`, `src/app/api/admin/materiality-assessment/questions/[id]/route.ts:31`, `src/app/api/admin/materiality-assessment/questions/import/route.ts:20`, `src/app/api/admin/materiality-assessment/org-questions/[id]/copy/route.ts:26` |
| Materiality | Translate admin topics, frameworks and classifications on changes | `src/app/api/admin/materiality-assessment/topics/route.ts:30`, `src/app/api/admin/materiality-assessment/topics/[id]/route.ts:31`, `src/app/api/admin/materiality-assessment/frameworks/route.ts:30`, `src/app/api/admin/materiality-assessment/frameworks/[code]/route.ts:31`, `src/app/api/admin/materiality-assessment/classifications/[code]/route.ts:40` |
| Supplier | Deliver queued messages, optionally after translation | `src/lib/supplier-assessment/emails.ts:224`, `src/lib/supplier-assessment/emails.ts:229` |
| Supplier | Translate eligible questionnaire on create, change or copy | `src/lib/supplier-assessment/bankHandlers.ts:195`, `src/lib/supplier-assessment/bankHandlers.ts:240`, `src/lib/supplier-assessment/bankHandlers.ts:264` |
| Materiality | Deliver invitations and reminders after the request | `src/lib/materiality-assessment/emails.ts:109` |

## Maintenance commands and candidates

A listed command establishes configuration only. Missing targets and unconfirmed utilities are excluded from assumed production work. The q16 and freight commands without dry-run in the name pass --live, and their dry-run twins omit it because those scripts default to a dry run. Replacement files exist for three missing targets: `src/scripts/migrate-to-r2.ts` and `src/scripts/migrations/migrate-to-r2.ts` for the storage commands, and `src/scripts/migrations/sync-emission-factors-to-json.ts` for `sync:emission-factors`. No file of the missing name or an obvious replacement was found for `migrate:entries`, `setup:form-engine` or `verify:question-packets`. (package.json:33, package.json:34, package.json:35, package.json:36, scripts/migrate-q16-only.ts:28, scripts/migrate-q13-q18-only.ts:32)

|Area|Effect|Evidence|
|---|---|---|
| Translation | Maintenance command `audit:locales` targeting `scripts/audit-all-locales.js` | `package.json:19` |
| Translation | Maintenance command `audit:code-i18n` targeting `scripts/audit-code-i18n.ts` | `package.json:20` |
| Translation | Maintenance command `audit:i18n` | `package.json:21` |
| Emission factors | Maintenance command `migrate:emission-factors` targeting `src/scripts/backfill-emission-factor-values.ts` | `package.json:24` |
| Emission factors | Maintenance command `sync:emission-factors` targeting `src/scripts/sync-emission-factors-to-json.ts` **Target missing in checkout** | `package.json:25` |
| KPI monitoring | Maintenance command `sync:kpi-frameworks` targeting `src/scripts/kpi/rebuild-kpi-catalog-frameworks.ts` | `package.json:26` |
| KPI monitoring | Maintenance command `backfill:kpi-values` targeting `src/scripts/kpi/backfill-kpi-snapshot-values.ts` | `package.json:27` |
| Storage | Maintenance command `migrate:to-r2` targeting `scripts/migrate-to-r2.ts` **Target missing in checkout** | `package.json:28` |
| Storage | Maintenance command `migrate:to-r2:dry-run` targeting `scripts/migrate-to-r2.ts` **Target missing in checkout** | `package.json:29` |
| Storage | Maintenance command `migrate:to-r2:skip-existing` targeting `scripts/migrate-to-r2.ts` **Target missing in checkout** | `package.json:30` |
| GHG assessment | Maintenance command `migrate:entries` targeting `scripts/migrate-entries-format.ts` **Target missing in checkout** | `package.json:31` |
| GHG assessment | Maintenance command `migrate:entries:dry-run` targeting `scripts/migrate-entries-format.ts` **Target missing in checkout** | `package.json:32` |
| GHG assessment | Maintenance command `migrate:q16` targeting `scripts/migrate-q16-only.ts` | `package.json:33` |
| GHG assessment | Maintenance command `migrate:q16:dry-run` targeting `scripts/migrate-q16-only.ts` | `package.json:34` |
| GHG assessment | Maintenance command `migrate:freight` targeting `scripts/migrate-q13-q18-only.ts` | `package.json:35` |
| GHG assessment | Maintenance command `migrate:freight:dry-run` targeting `scripts/migrate-q13-q18-only.ts` | `package.json:36` |
| Question builder | Maintenance command `seed:form-engine` targeting `src/scripts/setup/seed-form-engine.ts` | `package.json:37` |
| Question builder | Maintenance command `setup:form-engine` targeting `src/scripts/setup/setup-form-engine.ts` **Target missing in checkout** | `package.json:38` |
| GHG calculation | Maintenance command `migrate:aggregations` targeting `src/scripts/backfill-aggregations.ts` | `package.json:39` |
| ESG data | Maintenance command `migrate:social-yearly` targeting `src/scripts/migrate/social-monthly-to-yearly.ts` | `package.json:40` |
| Sites | Maintenance command `migrate:deleted-site-entries` targeting `src/scripts/migrate/delete-entries-of-deleted-sites.ts` | `package.json:41` |
| Sites | Maintenance command `migrate:deleted-site-entries:dry-run` targeting `src/scripts/migrate/delete-entries-of-deleted-sites.ts` | `package.json:42` |
| Translation | Maintenance command `migrate:ghg-questions-i18n` targeting `scripts/migrations/apply-ghg-questions-i18n.ts` | `package.json:43` |
| Translation | Maintenance command `migrate:catalog-localization` targeting `scripts/migrations/apply-catalog-localization.ts` | `package.json:44` |
| Translation | Maintenance command `seed:catalog-localization` targeting `scripts/seed-catalog-localization.ts` | `package.json:45` |
| ESG data | Maintenance command `migrate:question-packets` targeting `src/scripts/migrations/apply-question-packet-schema.ts` | `package.json:46` |
| ESG data | Maintenance command `backfill:question-packets` targeting `src/scripts/migrations/backfill-question-packets.ts` | `package.json:47` |
| ESG data | Maintenance command `backfill:question-packets:dry-run` targeting `src/scripts/migrations/backfill-question-packets.ts` | `package.json:48` |
| ESG data | Maintenance command `verify:question-packets` targeting `src/scripts/testing/verify-packet-migration-parity.ts` **Target missing in checkout** | `package.json:49` |
| ESG data | Maintenance command `archive:legacy-tables` targeting `src/scripts/migrations/archive-legacy-submission-values.ts` | `package.json:50` |
| ESG data | Maintenance command `archive:legacy-tables:dry-run` targeting `src/scripts/migrations/archive-legacy-submission-values.ts` | `package.json:51` |
| Translation | Maintenance command `i18n:check:materiality` targeting `scripts/i18n/check-materiality-keys.ts` | `package.json:52` |
| Translation | Maintenance command `i18n:check:esg-config` targeting `scripts/i18n/check-esg-config-translations.ts` | `package.json:53` |
| Translation | Maintenance command `i18n:translate:materiality-content` targeting `scripts/translate-materiality-content.ts` | `package.json:54` |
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

## Open questions

Which unconfirmed factor utilities still supply live catalogs? Which of `migrate:entries`, `setup:form-engine` and `verify:question-packets` have replacements? Is the first-page cleanup limit intentional? Is the open-when-unset secret on PDF and job cleanup intended? What external scheduler, if any, calls the reports purge and the BRSR reconcile route? What deployment timezone do the schedules use? Is the BRSR upload folder on durable storage, given the daily cleanup acts on a local path?
