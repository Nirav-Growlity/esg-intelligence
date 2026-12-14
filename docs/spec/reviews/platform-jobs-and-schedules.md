# Review: _platform/jobs-and-schedules.md

Reviewer: fresh independent. Method: 15 claims picked by taking every document claim that names a distinct rule, then keeping the first 15 in document order that carry a checkable behavior (no random seed; document order). Sources read at the cited line in D:/esgtech-main-dev. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Six crons with the listed expressions|vercel.json:16-38|Confirmed. No other cron entries. No schedule in .github/workflows/ci.yml:3-6 or .github/workflows/vercel-preview.yml:3-6 (pull_request only)|
|2|PDF cleanup lists reports/temp/ and reports/jobs/|src/app/api/cleanup-pdfs/route.ts:21|Confirmed|
|3|Each prefix listed once, no continuation|src/app/api/cleanup-pdfs/route.ts:24-33|Confirmed. No MaxKeys or token, so only the first page per prefix|
|4|Objects without LastModified survive|src/app/api/cleanup-pdfs/route.ts:44|Confirmed|
|5|Strictly over 24 hours|src/app/api/cleanup-pdfs/route.ts:45|Confirmed|
|6|Single batch delete returns count and errors|src/app/api/cleanup-pdfs/route.ts:53-66|Confirmed|
|7|Job cleanup removes report_jobs older than one day regardless of status|src/app/api/cron/report-jobs-cleanup/route.ts:18-21|Confirmed, no status filter|
|8|BRSR uploads "checked"|src/app/api/cron/report-jobs-cleanup/route.ts:28-41|WRONG wording: files older than 24 h by mtime are deleted from public/uploads/brsr on the local filesystem|
|9|Failed file removal skipped, both counts returned|src/app/api/cron/report-jobs-cleanup/route.ts:42-44, 51-56|Confirmed|
|10|Weekly eval skips deleted orgs and orgs without corrections|src/app/api/assistant/eval-weekly/route.ts:16, 23-29|Confirmed|
|11|Nonempty samples contribute four metrics|src/app/api/assistant/eval-weekly/route.ts:33-41|Confirmed. Per-org errors are collected, not fatal (:43-45)|
|12|Materiality closure targets active undeleted past deadline; tolerates domain errors only|src/models/materiality-assessment/assessments.ts:524-542, 85|Confirmed. Past deadline means a.deadline < UTC_DATE(), date only|
|13|Supplier retry: oldest 50, older than two minutes, fewer than five attempts|src/lib/supplier-assessment/translation.ts:386-393|Confirmed|
|14|Jobs of orgs that disabled translation are dropped; result counts|src/lib/supplier-assessment/translation.ts:395-406|Confirmed|
|15|Manual purge: numeric hours default 24, dry run skips deletion and audit|src/app/api/admin/cron/cleanup-reports/route.ts:33-44|Confirmed. Non-number silently becomes 24|
|16|Content sync imports website material into knowledge|src/services/growlity/syncService.ts:71|Confirmed but far too thin, see corrections|
|17|migrate:q16 and migrate:freight listed beside their dry-run twins|package.json:28-31|INCOMPLETE: live commands pass --live, dry-run twins omit it and the scripts default to dry run (scripts/migrate-q16-only.ts:28, scripts/migrate-q13-q18-only.ts:32)|

17 claims checked, 15 fully confirmed or confirmed with additions, 2 corrected.

## Missing behavior and corrections (applied in the spec)

1. Authorization of the scheduled routes was absent. cleanup-pdfs and report-jobs-cleanup enforce the bearer secret only when CRON_SECRET is set (src/app/api/cleanup-pdfs/route.ts:10-15, src/app/api/cron/report-jobs-cleanup/route.ts:12). growlity-sync always compares to the bearer (src/app/api/growlity-sync/route.ts:9). eval-weekly, materiality-auto-close and supplier-translations reject when the secret is unset (src/app/api/assistant/eval-weekly/route.ts:8, src/app/api/cron/materiality-auto-close/route.ts:7, src/app/api/cron/supplier-translations/route.ts:7).
2. Job cleanup effect row said "check BRSR uploads". It deletes them.
3. Content sync detail missing: WordPress endpoints, quarantine of materiality, skip when source URL exists, 50-character minimum, one retry pass, global documents, no removals, 300 s limit, plus an admin trigger with full re-sync (src/app/api/admin/growlity-sync/route.ts:12-33).
4. Reports cleanup route: auth alternatives, GET alias, audit actor, shared implementation that paginates, protects prefixes and falls back to per-file deletes (src/utils/r2-storage.ts:559-645). Dry run reports the would-delete count as deleted (src/utils/r2-storage.ts:644). It is not in vercel.json, so no schedule evidence; the system actor label "Scheduled report cleanup" (src/app/api/admin/cron/cleanup-reports/route.ts:43) implies an external caller. Unconfirmed.
5. BRSR reconcile: no schedule in vercel.json. Own secret BRSR_CRON_SECRET (src/lib/brsr-xbrl/workerAuth.ts:26-28). Behavior of reconcileJobs: requeue or fail stale processing jobs after BRSR_JOB_TIMEOUT_MINUTES (default 10), finalize completed_pending_notify (src/lib/brsr-xbrl/jobRepository.ts:363-437).
6. Materiality closure runs the single-assessment close in a transaction and recalculates results (src/models/materiality-assessment/assessments.ts:508-520).
7. Supplier retry: attempts counter, give up logged at five, jobs left in place (src/lib/supplier-assessment/translation.ts:378-379).
8. Maintenance commands: replacement files exist for three missing targets (src/scripts/migrate-to-r2.ts, src/scripts/migrations/migrate-to-r2.ts, src/scripts/migrations/sync-emission-factors-to-json.ts). No replacement found for migrate:entries, setup:form-engine, verify:question-packets.

## Residual gaps

Deployment timezone and execution history. Whether an external scheduler calls the reports cleanup and BRSR reconcile. Whether first-page-only PDF cleanup is intended.

## main-dev update (d4a35ffd2)

Source now `D:/esgtech-maindev`. Drift list: 1 of 119 cited files (`export-dashboard-pdf/route.ts`).

Re-verified: `vercel.json` is unchanged, so the six crons and their routes stand. No cron route was added or removed under `src/app/api/cron` or `src/app/api/admin/cron`. Every cited script and route file exists on main-dev.

Changed: `package.json` cites shifted (+3 for lines 16-22, +5 for lines 23-49). `export-dashboard-pdf/route.ts:211` is now `:220`. The route now closes the browser in a `finally` and waits for the KPI dashboard to be ready before printing (`route.ts:37-39`). CI note: the quality-gate workflow now also runs on pushes to main-dev (`.github/workflows/ci.yml:9`).

Added: on-demand KPI report build and preview status routes (`export-kpi-report-docx`, `kpi-report-preview`); rebuild of organization totals after approvals are turned on (`organization/update/route.tsx:450-452`); commands `sync:kpi-frameworks` and `backfill:kpi-values`.

Removed: the five `apply-kpi-*` migration scripts and `export-kpi-report-deck` were never cited here.

Gaps: one-time data conversion scripts under `src/scripts/esg-sections/` are treated as one-offs and not listed. Environment names are recorded in the integrations doc.
