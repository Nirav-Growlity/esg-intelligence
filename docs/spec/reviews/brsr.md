# Review: brsr.md

Reviewer: independent, fresh. Selection method: claims listed in document order across Actors, Operations (O1-O14), Calculations and Reports; every second claim was read at source in D:/esgtech-main-dev (read only) until 15 were done, then 8 extra were read. No live requests, no secrets opened (only env variable names were read).

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|BRSR needs stored role `org_admin`, active, same org, else 403 or redirect|src/proxy.tsx:144-159|CONFIRMED|
|2|Feature state must be `enabled` for each required key, else 403 "Feature unavailable"|src/proxy.tsx:161-175|CONFIRMED, role-`admin` skip at :161 added to open question 5|
|3|Route to feature key mapping (preview vs download, `/download` GET)|src/lib/feature-access/routes.ts:157-159, :194|CONFIRMED|
|4|Upload: year default, "No file uploaded", no server type or size check|src/app/api/brsr/upload/route.ts:12-29|CONFIRMED, NaN year gap added|
|5|Fifteen named detail sheets|upload/route.ts:66-92|CONFIRMED (8 + 7 counted)|
|6|Add-Row detail sheet and principle sheet logic, hidden sheets, final_review_py_data shapes|upload/route.ts:94-214|CONFIRMED|
|7|Save then payload regeneration, failure only logged, messages|upload/route.ts:225-254|CONFIRMED|
|8|Empty report: delete, template, Q25 enrich, `final_review_py_data = []`, no payload rebuild|src/app/api/brsr/empty/route.ts:20-50|CONFIRMED|
|9|Save route year handling; "UI does not send year?"|src/app/api/brsr/save/route.ts:21; src/components/brsr/StructuredBrsrView.tsx:192-195|CONTRADICTED: UI sends current year (fixed, open question 3 closed)|
|10|Get report, re-enrichment, "Report not found"|src/app/api/brsr/get/route.ts:14-39|CONFIRMED|
|11|XLSM job create: 400/404/202/500 messages, `max_retries` 2, template version, impersonation null requester|src/app/api/brsr/xbrl/jobs/route.ts:22-80; src/lib/brsr-xbrl/jobRepository.ts:156-183|CONFIRMED|
|12|Job input from newest payload and report row, `reportId` fallback|src/models/brsr-models/GetBrsrXbrlInput.ts:23-67|CONFIRMED|
|13|Worker/cron bearer secrets, constant-time compare, missing secret rejects|src/lib/brsr-xbrl/workerAuth.ts:3-28|CONFIRMED|
|14|Complete protocol: 413, 404, state rules, validations, notification, transaction|src/app/api/internal/brsr-xbrl/jobs/[jobId]/complete/route.ts:21-118; jobRepository.ts:238-318; validation.ts:29-77|CONFIRMED, 401, race 409 and 500 messages missing (added)|
|15|Fail and reconcile: retry rule, notification only on `failed`, 10 min timeout|jobRepository.ts:320-451|CONFIRMED|
|16|PDF POST/GET flow and messages|src/app/api/brsr/report/generate/route.ts:11-82|CONFIRMED, GET 401/403 and POST no-org 403 missing (added)|
|17|Cleanup cron deletes uploads older than 24 h|src/app/api/cron/report-jobs-cleanup/route.ts:25-49|CONFIRMED, incomplete: also deletes `report_jobs` rows and skips auth if `CRON_SECRET` unset (added)|
|18|"vercel.json lists only the cleanup cron" (open question 2)|vercel.json:14-39|CONTRADICTED: six crons, none for reconcile (reworded)|
|19|Percentage normalisation C2|src/services/brsr/transformer/normalize-utils.ts:33-52|CONFIRMED, non-numeric pass-through added|
|20|Dropdown fallback to first option, cite `:129`|normalize-utils.ts:134|CONTRADICTED on line only: first-option return is line 134 (fixed in C3 and edge cases)|
|21|Payload version v2.0, hash change increments minor, audit entry, row status|src/services/brsr/brsr-payload-transformer.ts:848-936, :982-1023|CONFIRMED|
|22|Staleness: 1000 ms, three policies, missing snapshot rebuilt|brsr-payload-transformer.ts:190-255|CONFIRMED|
|23|Overview: current year, `isFilled`, Section C excludes detail sheets, en-GB date, coverage rules|src/app/(user)/brsr/overview/page.tsx:19-37, :49-72|CONFIRMED|
|24|Comparison PY source choice and P4/P7 exclusion|src/models/brsr-models/GetBrsrComparison.ts:2561-2595|CONFIRMED, string-compare quirk added|
|25|Days payable and coverage percentage|src/app/api/brsr/report/generate/generate-brsr-pdf-worker.ts:182-187, :866-873|CONFIRMED|
|26|Q25 value formatting `toFixed(2)`|src/services/brsr/brsr-general-disclosures-service.ts:309-316|CONFIRMED|
|27|UI-only 20 MB and extension limit|src/app/(user)/brsr/data-upload/page.tsx:62-65, :143-145|CONFIRMED|

## Corrections applied to brsr.md

1. O5 and open question 3: editor sends the current calendar year; closed.
2. O2: non-numeric `year` is not validated in upload, empty or get.
3. O7 step 2: exact truthy and string-`"[]"` test, with the parsed-empty-array fallback skip; new open question 12.
4. O8: POST 403 without org, GET 401/403/500 bodies and response shape.
5. O13 complete: 401 first, 413 order, 409 race message, 500 message.
6. O14: schedule `0 2 * * *`, `report_jobs` deletion, cron auth skipped when `CRON_SECRET` unset.
7. C2 and C3: non-numeric percentage pass-through, "NA" literal, no-options and untrimmed text rules, `"null"` strings, line cites.
8. Open question 2 reworded from vercel.json; open question 5 sharpened to `src/proxy.tsx:161` versus `:155`.

## Residual gaps

- Open questions 1 (external C# worker), 4 (DDL history), 6-11 are not answerable from this repo.
- GetBrsrComparison.ts allow-lists (O7 step 4-5), the mapping files, parser branch details (O2 parser rules) and the PDF page map were not re-read line by line.
- BrsrPrinciplesForm and BrsrDashboard screen copy not re-read beyond the overview page.

## main-dev update (d4a35ffd2)

Source is now `D:/esgtech-maindev`. Drift list: 8 cited files changed.

Re-verified against main-dev:
- `layout.tsx`, `StructuredBrsrView.tsx`, `BrsrPrinciplesForm.tsx`: class-name-only changes, same line counts. Shell steps, the save toast, `year: new Date().getFullYear()` (`StructuredBrsrView.tsx:195`) and the hidden fields `p2_eq1_185`/`p2_eq1_186` (`BrsrPrinciplesForm.tsx:22`) hold. Citations kept.
- `routes.ts`: BRSR mapping unchanged but shifted to `:166-168` and `/brsr` pages to `:208`.
- `proxy.tsx`: org-admin gate now `:145-160`, feature-state gate `:162-175`; role test `:162`, stored-role query `:153-156`. The decarbonisation message now also covers `decarbonization.*` child keys; the BRSR behaviour and message are unchanged.
- `catalog.ts`: basic plan still locks `reports.brsr`, now `:292-295`.
- `SaveESG_Data_ManagementSubmission.tsx`: payload rebuild trigger moved `:684` to `:654` after the KPI supersession block was removed. No BRSR behaviour change.

Changed:
- Line cites above. Purpose line now says paths are relative to the main-dev snapshot.
- Open question 5: cites moved; noted that the proxy skips the admin-access lookup only for `is_impersonate` sessions (`proxy.tsx:50-52`).

Added:
- New payload-rebuild trigger: turning approvals on rebuilds the org rollup after the response (`organization/update/route.tsx:449-453`).

Removed: nothing. No BRSR files were added or removed on main-dev.

Gaps: the other 50 cited files are not in the drift list and were not re-read. Open question 2 (vercel.json crons) was left unchanged because the cron check is recorded in the jobs doc log.
