# Open questions and decisions

291 open questions and 227 DECIDE items, collected from every spec. Each heading links to the section it came from. Answers belong in the source spec; rerun `tools/openQuestions.py` to refresh this file.

## accounts

### Decide ([accounts.md#edge-cases-and-quirks](accounts.md#edge-cases-and-quirks))

1. **DECIDE**: `/login`'s layout treats any user with an admin role id as staff, while `/` and the picker require a full staff context (active, valid and active role). `src/app/(auth)/login/layout.tsx:32`–`src/app/(auth)/login/layout.tsx:42`, `src/app/page.tsx:29`.
2. **DECIDE**: the profile-menu "Stop Impersonating" leaves `active_impersonation` and the badge position in session storage; the badge button removes them. `src/components/DropdownList.tsx:81`–`src/components/DropdownList.tsx:84`, `src/components/DraggableImpersonateBadge.tsx:188`.
3. **DECIDE**: expiry is enforced at sign-in and by the 10-second status poll, not at each request; a user keeps working until the poll or a page navigation notices. `src/lib/auth.ts:233`, `src/app/api/auth/session-status/route.ts:36`, `src/app/(user)/layout.tsx:99`.
4. **DECIDE**: status check swallows errors as "active" (now logging them), including a failed session lookup, so a database outage never signs anyone out. `src/app/api/auth/session-status/route.ts:43`, `src/app/api/auth/session-status/route.ts:44`.
5. **DECIDE**: the no-sites page redirects to the GHG dashboard regardless of feature state, while `/` uses the feature-aware landing URL. `src/app/no-assign/page.tsx:58`, `src/app/page.tsx:33`.
6. **DECIDE**: name change writes twice (the route, then the auth client's update-user). `src/app/admin/user/setting/ChangeName.tsx:41`.
7. **DECIDE**: the client layout does not sign out on an inactive status; sign-out happens only when `/login` loads. `src/components/layouts/UserLayout.tsx:143`.
8. **DECIDE**: the user model's `userDetail` lookup (first user with a role) is in the module's inventory but no caller was found. `src/models/user-models/UserDetail.tsx:4`.

### Open questions ([accounts.md#open-questions](accounts.md#open-questions))

1. Do credential `account` rows of legacy users hold SHA-256 or bcrypt hashes? Data question; the code only rewrites `users.password`. `src/lib/auth.ts:129`–`src/lib/auth.ts:133`.
2. Does the auth service's reset-password write `account.password` only, leaving `users.password` stale? The settings route checks `users.password` first and falls back to the account row, which suggests it can drift. Library code not read. `src/app/api/(admin)/user/change-password/route.tsx:67`–`src/app/api/(admin)/user/change-password/route.tsx:74`.
3. Message texts for locales other than English (da, de, es, fi, fr) were not recorded; keys are the same files under `src/messages/<locale>/`. `src/messages/en/auth.json:1`.
4. `emailVerified` is mapped onto `active` but e-mail verification is not required, so the library does not refuse inactive users; the refusal happens only in layouts and the status poll. Is that intended? `src/lib/auth.ts:103`, `src/lib/auth.ts:462`.
5. Is any other path setting `banned`/`banExpires` on users? The columns exist but nothing here reads them. `src/models/user-models/AdminAccess.ts:76`.
6. The supplier role's sign-in lands at `/supplier`; its own account actions (password) live in the supplier portal, outside this module. `src/app/page.tsx:19`.

## approvals

### Decide ([approvals.md#edge-cases-and-quirks](approvals.md#edge-cases-and-quirks))

1. DECIDE: GHG decision has no snapshot rebuild while ESG does; confirm GHG reads are not cached.
2. DECIDE: GHG queue year capped at current year, ESG at current year + 1.
3. DECIDE: GHG toast text ("Selected GHG entries approved.") differs from the API text ("GHG entries approved."); ESG uses the API text.
4. DECIDE: month filter accepts month names for legacy rows (`src/app/api/approvals/ghg-emissions/route.ts:259`).
5. DECIDE: ESG list fetches one detail request per item (`src/app/(user)/approval/esg-data-management/EsgApprovalQueue.tsx:180-192`).
6. DECIDE: ESG list returns an empty list for an unknown site, GHG list returns 404.
7. DECIDE: makers and requesters get no notification when their item is decided.
8. DECIDE: turning approvals on deletes every snapshot of the organization when any one ESG answer is newly approved, including snapshots of sites with no changed answers (`src/lib/maker-checker/setting.ts:33-35`); the unlock path deletes only that site's snapshots (`:59-61`).

### Open questions ([approvals.md#open-questions](approvals.md#open-questions))

1. Non-English copy in `src/messages/*/ghg.json` and `esg.json` is not transcribed; only English is.
2. Is KPI monitoring governed? Answered: KPI actuals are not in the registry; a non-org-admin KPI save returns outcome `pending_approval` with the note "Source data is pending approval. This actual reflects approved data." when maker-checker is on, so only the source GHG/ESG data is governed. The KPI module moved on main-dev from `src/app/(kpi)/` to `src/app/(user)/kpi-monitoring/`; the check is now at `src/app/(user)/kpi-monitoring/insert-data/actions.ts:1169-1210`. The save returns `pending_approval` for the same non-org-admin, non-corporate case, and its refreshed-actual note is "Source data is pending approval. This actual reflects approved data." only when an approved actual exists (`:1197-1205`); otherwise "Source data is pending approval. The KPI actual continues to reflect approved data and will update after approval." (`:1174-1175`).
3. Read-only impersonation enforcement for Server Actions and the proxy guard on `/api/` (referenced at `src/models/admin-models/OrgAccessRequests.ts:46`) are not traced here.
4. Admin notification list and clear behavior (`src/models/admin-models/AdminNotifications.ts`) is not traced.

## assistant

### Decide ([assistant.md#edge-cases-and-quirks](assistant.md#edge-cases-and-quirks))

1. DECIDE: when a Claude key is configured the OpenAI fine-tuned model is never used for chat (Claude ignores non-Claude active models), so promotion has no effect on answers. Only retrieved corrections still help. `src/services/assistant/adapter.ts:101`, `src/services/assistant/providers/claudeProvider.ts:57`.
2. DECIDE: the two providers carry different prompts (the Claude one lacks the follow-up rule, the grounding policy and the navigation links). Behavior differs by environment. `src/services/assistant/providers/claudeProvider.ts:282`.
3. DECIDE: the summary blocks for ESG score and suppliers, and the SQL rules for suppliers, are still organization-wide for every role and check no module feature flag. KPI and decarbonisation are now narrowed: KPI to org-wide users, decarbonisation to role `org_admin`. Only the decarbonisation summary also checks the `decarbonization` feature; the KPI summary and the SQL rules for both modules check the role but not the feature state, so a hidden or locked module can still be read by a qualifying admin. `src/services/assistant/contextExtractors/decarbonisationContextExtractor.ts:10`, `src/services/assistant/contextExtractors/decarbonisationContextExtractor.ts:13`, `src/services/assistant/contextExtractors/kpiContextExtractor.ts:13`, `src/services/assistant/contextExtractors/supplierContextExtractor.ts:12`, `src/services/assistant/securityScoping.ts:144`, `src/services/assistant/securityScoping.ts:168`, `_platform/auth-and-permissions.md:87`.
4. DECIDE: the two role tests differ. KPI uses the org-wide flag (admin, org_admin, super admin), decarbonisation requires the literal role `org_admin`, so a Growlity `admin` or an `is_super_admin` user who is not `org_admin` gets KPI counts and tables but no decarbonisation summary or tables. `src/services/assistant/contextExtractors/kpiContextExtractor.ts:13`, `src/services/assistant/contextExtractors/decarbonisationContextExtractor.ts:10`, `src/services/assistant/securityScoping.ts:73`, `src/services/assistant/securityScoping.ts:168`.
5. DECIDE: the OpenAI path has no tool-round limit and no tool output cap. `src/services/assistant/providers/openaiProvider.ts:452`.
6. DECIDE: write actions (delete, promote, upload, sync, fine-tune) require only the "view" permission; the screens hide the buttons unless the raw role is `admin`. `src/lib/admin-access/routes.ts:40`, `src/app/admin/ai-settings/page.tsx:14`.
7. DECIDE: knowledge upload accepts any storage key and a caller-supplied size; it does not require the `ai-knowledge/` prefix or compare the size with the object. `src/app/api/admin/knowledge/route.ts:64`, `src/app/api/admin/knowledge/route.ts:85`.

### Open questions ([assistant.md#open-questions](assistant.md#open-questions))

1. Is `assistant.site_scoping_v2` meant to switch behavior? The call result is discarded and the key is not in the feature catalog. `src/app/api/assistant/chat/route.ts:123`.
2. Closed from source: yes. `/api/assistant/corrections`, `/fine-tune`, `/eval/*` and `/status-check` map to `ai_assistant`, and the proxy checks the session user's own organization unless the session role is `admin`. So a non-`admin` staff member whose organization has the feature locked or hidden gets 403 "Feature unavailable" before the admin permission check matters. `src/lib/feature-access/routes.ts:149`, `src/proxy.tsx:73`, `src/proxy.tsx:162`, `src/proxy.tsx:171`, `src/proxy.tsx:173`.
3. Who calls `status-check` in production? Nothing in the repo does. `src/app/api/assistant/status-check/route.ts:98`.
4. Is the database connection used by the SQL tool read-only? The `WITH` prefix is allowed and MySQL accepts data-changing statements after a CTE; the guard relies on the text checks and wrapped SELECT. `src/services/assistant/securityScoping.ts:244`, `src/services/assistant/dbMiddleware.ts:69`.
5. Are the maker-checker and site-lock raw-SQL helpers (`restrictToApproved`, `restrictToLiveSites`), which say they exist for the assistant's queries, applied anywhere to this tool? No call site was found outside tests. If not, locked sites are not hidden from the assistant's SQL or summaries. `src/lib/maker-checker/restrictRawQuery.ts:6`, `src/lib/site-lock/restrictRawQuery.ts:5`.
6. Which approval statuses exist when maker-checker is off (the summary accepts anything except rejected and review, the SQL tool accepts only approved)? `src/services/assistant/contextExtractors/ghgContextExtractor.ts:43`.
7. The corrections page builds a count by adding an aggregate to a column list. Does it run under the production SQL mode (full-group-by)? `src/app/admin/ai-corrections/page.tsx:45`.
8. Does the evaluation write a row with `org_id` 0 when an admin evaluates "all orgs"? There is no foreign key on that column in the data model. `src/services/assistant/evalRunner.ts:95`, `src/app/api/assistant/fine-tune/route.ts:69`.
9. Which time zone does the weekly cron use, and can one sequential pass over all organizations finish within the platform's request limit (the route sets no `maxDuration`)? `vercel.json:20`, `src/app/api/assistant/eval-weekly/route.ts:22`.
10. Are corrections intended to disappear when their session is deleted? `_platform/data-model.md:4036`.
11. What are the exact scraping rules of growlity.com content beyond the four WordPress endpoints (cleaning, language, pagination)? Only the entry points were read. `src/services/growlity/scraper.ts:52`.
12. Partly closed from source: the decarbonisation summary checks the `decarbonization` feature and the role, and both SQL decarbonisation tables need role `org_admin`; the KPI summary and tables need an org-wide user. Still open: should the assistant also honor a hidden or locked `kpi_monitoring`, supplier or decarbonisation feature in its SQL tool and in the supplier and KPI summaries? `src/services/assistant/contextExtractors/decarbonisationContextExtractor.ts:13`, `src/services/assistant/securityScoping.ts:168`.
13. Is stored chat or correction text (which can include file contents and organization numbers) subject to any retention or privacy rule? None found in the code read.
14. Is an inactive user (`active = 0`) with a still-valid session meant to be refused by the assistant at once? The chat route now does, via the `active = 1` filter on the reload; the other assistant routes were not checked for the same filter. `src/app/api/assistant/chat/route.ts:107`.

## audit

### Decide ([audit.md#edge-cases-and-quirks](audit.md#edge-cases-and-quirks))

1. Redaction is exact key match. `accessToken`, `new_password`, `api_secret` are stored in full. The `email` key is masked in snapshots, but `actor_email` and `summary` ("Failed sign-in for <email>") hold emails unmasked. | DECIDE which keys and whether substring or pattern matching | `src/utils/redaction.ts:18`, `src/lib/auth.ts:278`
2. Org detail nulls the IP but still returns `user_agent` and the `request_id`. | DECIDE | `src/app/api/user/audit-logs/[id]/route.ts:56`, `src/utils/audit-log.ts:94`
3. Rate limits (5 exports/min, 180 details/min) are per server process memory; list, options and summary have none. | FIX for multi-instance, DECIDE on list limits | `src/utils/rate-limit.ts:9`
4. Group expand loads at most 100 rows of a request; a bigger bulk import shows only 100. | DECIDE | `src/components/audit-logs/AuditLogExplorer.tsx:208`
5. Filter option lists count live MySQL rows only; archived years never appear in actors, sites, questions. | DECIDE | `src/models/log-models/queryAuditLogs.ts:551`
6. `login_logs` dashboard dates are UTC days; audit date filters are IST days. | DECIDE | `src/app/api/admin/dashboard/login-activity/route.ts:12`, `src/utils/audit/params.ts:3`
7. Archiving is manual, one FY at a time, oldest first per org. No schedule exists. | DECIDE (automation) | `src/scripts/archive-audit-logs.ts:72`, `inventory.md:796`

### Open questions ([audit.md#open-questions](audit.md#open-questions))

1. Retention: is the 3-FY hot window (D3) a contractual period? Nothing deletes archived R2 files or `login_logs`, and no maximum age exists. (`src/utils/audit/archive.ts:4`.)
2. Full action, module and object-type label catalog lives in `src/utils/audit/labels.ts` (ACTION_LABELS, MODULE_LABELS, OBJECT_TYPE_LABELS, ROLE_LABELS, FIELD_LABELS, legacy summary text). Not traced here; needed for a complete list of action strings per module.
3. Does read-time redaction exist because earlier rows were stored unredacted? Nothing in the code states it. (`src/utils/audit-log.ts:29`.)
4. `ip_check` is filled from an external IP lookup (`src/utils/get-ip-details`). Provider and failure behavior not traced; see `_platform/integrations.md`.
5. Whether `admin_user` should ever hold `admin_logs.view`; defaults grant it to nobody. (`src/types/admin-access.ts:56`.)
6. (Closed) The materiality activity page is org_admin only and locks the explorer to module `materiality`. The organization API still applies its own org_admin/owner rule, so the page's narrower gate is the only difference. (`src/app/(user)/materiality-assessment/_ui/orgAdmin.ts:10`, `src/models/log-models/auditAccess.ts:5`.)
7. Do KPI actual (value) saves in the insert-data flow write an audit row under module KPI Monitoring, other than through the ESG and GHG writers they call? Only the setup, selection and custom-KPI writers were traced. (`src/services/kpi-monitoring/kpi-tracking-repository.ts:468`, `src/app/(user)/kpi-monitoring/insert-data/actions.ts:597`.)
8. Detail drawer's Advanced tab contents and `ghgFormLabels` mapping were not traced (`src/components/audit-logs/AuditLogDetailDrawer.tsx:273`, `src/models/log-models/ghgFormLabels.ts`).
9. `esgDmAudit.ts`, `ghgAudit.ts` and the per-module audit writers decide `before`/`after` payload shape per module; only the shared writer is documented here.
10. (Closed) `commonResponse` answers errors without `statusCode` with HTTP 500, `src/utils/response-format.tsx:26`, `src/utils/response-format.tsx:30`.
11. Are the dashboard recent organizations, sites and users lists part of this module? They come from the same model as login activity. (`src/models/admin-models/GetRecentCreatedDetail.tsx:92`.)

## brsr

### Decide ([brsr.md#edge-cases-and-quirks](brsr.md#edge-cases-and-quirks))

1. **Year semantics**: every UI call uses the current calendar year as `reportingYear` and the payload labels it `FY {y}-{y+1}`; the previous report is `year-1`. Early in a calendar year the active reporting period is ambiguous. DECIDE. (`overview/page.tsx:49`, `data-upload/page.tsx:23`, `field-resolver.ts:815`)
2. **Job uses last saved payload without refresh or freshness check**. DECIDE whether queueing should rebuild first. (`GetBrsrXbrlInput.ts:28-48`)
3. **Template has no Section C rows**, so "Start with empty" gives an empty principles tab. KEEP/DECIDE. (`empty/route.ts:40`, counted from `brsr-template.json`)
4. **Percentage rule** treats `1` as 100% and anything above 1 as a percent (C2). DECIDE.
5. **Days payable** is payable divided by cost of goods, without 365. Label implies days. DECIDE. (`generate-brsr-pdf-worker.ts:185-186`)
6. **Final review hides P4 and P7 and most questions**; only the allow-list is compared (O7 step 4). KEEP, DECIDE for P4/P7. (`GetBrsrComparison.ts:131-143`, `:2594`)
7. **Fuzzy matching** of previous-year values by substring in the payload resolver can attach the wrong value to a cell (`field-resolver.ts:248-265`, `:440-458`). FIX or DECIDE.
8. **Job attempts**: `max_retries = 2` means one automatic retry; a job whose worker crashes stays `processing` until someone calls reconcile. DECIDE the scheduler. (`jobRepository.ts:169`, `:330`)
9. **PDF job status lives in object storage keyed by job id**; there is no cleanup in BRSR code. DECIDE. (`generate/route.ts:28`)

### Open questions ([brsr.md#open-questions](brsr.md#open-questions))

1. The XLSM generator is a separate C# interactive Excel worker in a different repository (`C:\Users\Admin\source\repos\BRSRCompanion\BRSRCompanion`, stated in `docs/features/brsr-xbrl-report-jobs/README.md`); its cell-writing rules, "skipped" and "warnings" semantics, and the template workbook are not in this repo and are undocumented here.
2. Who calls `POST /api/internal/brsr-xbrl/reconcile`? `vercel.json:14-39` lists six crons and none is the reconcile route (the BRSR-related one is `report-jobs-cleanup`, `:27-30`). Confirm the deployed scheduler and cadence outside this repo.
3. Closed: the editor save sends the current calendar year (`StructuredBrsrView.tsx:192-195`, O5). Open remains: the editor cannot save any other year, so an uploaded report for a past `year` is not editable.
4. `brsr_reports.final_review_py_data` is not in `migrations/2026_06_create_brsr_reports.sql` and `requested_by_user_id` is added by `migrations/2026_08_create_notifications.sql:17`; confirm the DDL history for `final_review_py_data`, `period_type`, `is_stale`, `status` and whether `brsr_generation_payloads` and `brsr_reports` really carry a unique (org, year) key. The original create script declares a unique key on (org_id, reporting_year) that the type file does not show (`createbrsrpayload.ts:18`), while the job-input query orders by newest row as if duplicates exist (`GetBrsrXbrlInput.ts:34-35`).
5. For BRSR features the proxy skips the feature-state check when the session role is `admin` (`src/proxy.tsx:162`), but the org-admin check just before it needs the stored `users.role` to be `org_admin` (`:153-156`). Which session role values exist, and can a user pass both? Behaviour for impersonated sessions was not traced; on main-dev the proxy only skips the admin-access lookup for a session flagged `is_impersonate` (`src/proxy.tsx:50-52`), and the role test at `:162` is unchanged.
6. `getBrsrForm` tests `final_review_py_data` against the string `"[]"` (`GetBrsrComparison.ts:2572`). Does the database driver return that JSON column as a string or parsed? If parsed, an empty array blocks the `principle_disclosures` fallback (O7 step 2).
7. How are the 1,565 schema ids and the BRSR question ids kept in sync with the SEBI template each year (`template_version` is only a label, `jobRepository.ts:160`)? The schema comments say "1,556 cells" while the file has 1,565 (`brsr-payload-transformer.ts:8`).
8. The per-principle mapping files (`src/services/brsr/mappings/**`, about 10,000 lines) were sampled, not enumerated; the full ESG-key-to-cell list should be generated from code before rebuild.
9. Upload parsers (`src/utils/brsr-parser.ts`, 2,302 lines) have many sheet-specific branches (Q27, Q30, P1 EQ8, P5 EQ7, P6 energy units) only partly traced here; the test file lists the intended cases.
10. `parseBrsrXlsmComprehensive` and `findLatestBrsrXlsm` (`src/utils/brsr-xlsm-comprehensive-parser.ts`) are imported by the comparison but no call was seen in `getBrsrForm`; confirm whether they are dead code.
11. What reads `/api/brsr/xbrl/jobs/{id}` (status): the UI does not poll it. Confirm there is no other consumer.
12. Sub-table `status`/`period_type` handling for CY (calendar-year) orgs: only FY snapshots are used, so calendar-year BRSR orgs may not be supported. Confirm.

## calculation

### Decide ([calculation.md#edge-cases-and-quirks](calculation.md#edge-cases-and-quirks))

1. Zero consumption passes (Q1, Q2-Q13, Q16, Q17, Q19) and stores 0; Q14 rejects 0. KEEP / DECIDE.
2. Return flight doubles the row; no link between the two rows. DECIDE.
3. Protocol category labels in Q configs do not match GHG Protocol numbering: Q10 "Category 5", Q9 and Q14 and Q15 "Category 6", Q13 and Q17 "Category 8", Q18 "Category 9", Q16 "Category 7" (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q10.json:233`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q9.json:325`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q14.json:228`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q15.json:4`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:288`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q17.json:4`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:284`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json:298`). Official numbering: 4 upstream transport and distribution, 5 waste, 6 business travel, 7 commuting, 8 upstream leased, 9 downstream transport, 3 fuel and energy related (includes T&D loss). Do not use these labels for reporting. DECIDE.
4. Year fallback silently uses an older year's factors (`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:85-98`). DECIDE.
5. On update the stored `type`, `unit` and select values override the submitted ones in the calculation while the submitted values are saved (`src/app/api/assessment/v2/update/route.ts:171-191,469-513`). DECIDE (D15).
6. The auto-created Q17 row ignores the source chosen on Q4 and always uses the first source (`src/app/api/assessment/v2/insert/route.ts:254-259`). DECIDE.
7. Bulk import does not date-check rows that carry their own month or year (`src/app/api/assessment/v2/bulk-insert/route.ts:206-207,282-283`). DECIDE.
8. Dashboard totals include negative emission values; only the validity flag notices them (`src/models/summary-models/GetGHGDashboardData.ts:213-215`). DECIDE.
9. Locked-site rows are hidden from dashboards and reports but counted by the raw monthly sums (D14). DECIDE.
10. Q12 `km` rows with blank consumption recompute to 0 on re-save (golden-data finding). A Q12 taxi entry with unit `km`, blank consumption, travel 1000 and 2 passengers has a stored emission of passengers x distance x factor / 1000, for example 2 x 1000 x 0.2 / 1000 = 0.4 t. The current calculator reads only `consumption` for every unit except `passenger_km` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:487-495`), so `Number(consumption || 0)` is 0 and a re-save changes the stored emission to 0. No error is raised because only `< 0` is checked (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:497-499`). Q16 has the same `km` branch (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:605-615`); Q10 also prefers `consumption` over passengers x distance (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:156-163`). DECIDE: should a `km` row with blank consumption fall back to passengers x distance, or is the old stored value a legacy-data artefact? See open question 10.

### Open questions ([calculation.md#open-questions](calculation.md#open-questions))

1. `questions.scope` for Q6, Q7, Q8 and Q17 is only in the database; their names are known from the seed migration (`migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql:102-118,168-172`). Q17 config scope is 2 (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q17.json:3`), the insert comment says Scope 3 (`src/app/api/assessment/v2/insert/route.ts:235`) and the slug resolver says scope-3. The slug resolver also labels Q6 "Purchased Goods & Services", Q7 "Capital Goods" and Q17 "End-of-Life Treatment of Sold Products" (`src/utils/ghg-slug-resolver.ts:21,22,32`), contradicting the config and seed names. Confirm live values (affects D7 and Scope 3 DEFRA totals).
2. Column precision and rounding of `entries.emission` (typed as text in `src/db/db-types.ts:850`); `ghg_protocol_entries.emission` is decimal (`src/db/db-types.ts:1252`).
3. `src/lib/redis.ts` and `src/services/analytics/*` were not traced; confirm they reuse `calculateEmission` and which cache they use.
4. CEA seed in migration ends at FY2023-24; later rows come from the admin screen, values not in repo.
5. Default state of `ghg.scope3.defra` for a new organisation: `getEffectiveFeatureState` treats anything not explicitly enabled as hidden (`src/lib/feature-access/catalog.ts:225-233`); a test expects it enabled on the legacy basic plan (`src/lib/feature-access/featureAccess.test.ts:134,137`); how a new organisation's states are first assigned was not traced.
6. Does the edit form lock `type`, `unit` and other selects? That decides how serious D15 is.
7. Q13 config lists a field named `source` in `resetOnChange` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:215`) while the calculator reads `emissionSource` for Q13 and Q18 and `source` for Q16 and C1-C15 (D5). Which key does the form send?
8. Which screens consume `/api/ghg-dashboard`, the plain-sum variant (D1)? Not traced.
9. Do snapshot reads of `esg_data_management_question_values` go through `db` and so get the approval filter? Not traced.
10. Q12 `km` rows: the golden-data finding is taken from the orchestrating thread's golden data and was not reproduced against a database here. Not traced: whether the Q12 form (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q12.json:247-283,285-420`) shows passengers and distance for taxis with unit `km`, and whether a blank consumption reaches the calculator as `""`, null or missing (this decides whether the Q10 consumption-first rule at `calculate-emission.ts:156-163` is hit too).

## dashboard

### Decide ([dashboard.md#edge-cases-and-quirks](dashboard.md#edge-cases-and-quirks))

1. DECIDE/FIX: `GET /api/ghg-dashboard` is a second, older implementation that differs from the model the screen uses: it returns every site of the organization and checks `site_id` only against the organization, not the user's assigned sites (`src/app/api/ghg-dashboard/route.ts:33`-`:42` versus `src/models/summary-models/GetGHGDashboardData.ts:57`-`:65`); it sums protocol entries with a plain total, without the minimum-per-site-month rule (`route.ts:193`-`:197`, `route.ts:199`, versus model `:327`-`:342`); it returns no GHG Protocol category lists, source breakdowns or monthly breakdown; the baseline window for non-FY periods keeps the main period's months and shifts years (`route.ts:261`-`:273`) while the model uses the full baseline calendar year (`model:463`-`:468`); it does not use the shared site filter. No screen calls it, so for a rebuild keep only the model's behaviour and drop the route or make it a thin wrapper.
2. DECIDE: Two entry parameter vocabularies. Legacy `/dashboard` reads `fromYear`, `toYear`, month names only and default `CY` (`src/app/(user)/dashboard/page.tsx:147`-`:168`); the clean route reads both snake and camel names, month numbers or names, and the `year=2025-26` form (`src/app/(user)/ghg-emission/dashboard/[[...slug]]/page.tsx:88`-`:147`). The legacy page's inline GHG branch is reached only with `isCleanRoute` or `user.access === "ghg_emission"` (O2). Keep one. Totals
3. DECIDE: `totalEmission` adds every scope value except Q19, while the scope cards show only scope rows `1`, `2`, `3` (and the synthetic GHG Protocol row); a row whose scope is something else (the value `3-ghg` is used by the GHG Protocol assessment pages, e.g. `src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/layout.tsx:39`) would be in the total but in no card (`…GetGHGDashboardData.ts:223`-`:224`, `:345`-`:351`). Whether such rows exist in `entries` is unconfirmed.
4. DECIDE: A baseline in the URL is honoured on a CUSTOM period (the picker is hidden but the state reads the URL), computed as the full calendar baseline year (`Dashboard.tsx:133`, `:990`, `…GetGHGDashboardData.ts:463`-`:468`). No future-month check exists for CUSTOM through the URL (`…/page.tsx:101`).
5. DECIDE: The export target is any path beginning `/` whose feature key is a dashboard, so the renderer can be pointed at any dashboard page the caller can view; the feature gate is the only check (`export-dashboard-pdf/route.ts:170`-`:208`).

### Open questions ([dashboard.md#open-questions](dashboard.md#open-questions))

1. Do `entries` rows with scope `3-ghg` exist, and should they count in `totalEmission` (`…GetGHGDashboardData.ts:223`)?
2. Closed: review and rejected entries are already excluded for maker-checker organizations (`src/lib/maker-checker/predicate.ts:11`-`:17`).
3. Closed: `reports/jobs/` is removed after 24 hours by the daily `/api/cleanup-pdfs` job (`src/app/api/cleanup-pdfs/route.ts:21`, `vercel.json:16`); `_platform/jobs-and-schedules.md` has the schedule.
4. Is `/api/ghg-dashboard` used by any external client or dashboard embed outside this repository (only tests and the feature gate reference it)?
5. Why do two Scope 3 category names that normalize equal overwrite each other (`…GetGHGDashboardData.ts:338`-`:340`)? Unknown whether duplicates occur in real data. For the DEFRA and Scope 1/2 source lists the model now raises `nameClash` (`…GetGHGDashboardData.ts:440`-`:443`); the GHG Protocol category list has no such flag.
6. Should the FY charts span all 12 FY months by default (see FIX above)? Needs a product decision.
7. The organization setting `measurement_year` is read on `/dashboard` (`src/app/(user)/dashboard/page.tsx:112`) but not used to choose the default period of the clean route; whether it should be is not established.
8. Two copies of the Scope 3 GHG Protocol minimum rule exist (`src/utils/ghgProtocolServerCalculator.ts:1`, `src/models/decarbonisation-models/ghg-protocol-calculator.ts:1`), one used by this dashboard and one by the decarbonisation inventory. Are they meant to stay identical, so that both modules show the same Scope 3 total for one period?

## decarbonisation

### Decide ([decarbonisation.md#edge-cases-and-quirks](decarbonisation.md#edge-cases-and-quirks))

1. **DECIDE:** create refuses SBTi approaches and physical-intensity groups, yet edit, read and readiness still support them for existing targets.
2. **FIX (new):** an archived Target can no longer be restored: the route and the export were removed (`target.service.ts:1668`). **DECIDE:** whether restore should come back.
3. **DECIDE:** FY always starts in April; no other fiscal start month is possible.
4. **DECIDE:** SBTi submission year is the calendar year even for FY organizations (`reporting-periods.ts:270`). The old hard-coded Asia/Kolkata clock is resolved: the organization's timezone is used, with a UTC fallback.
5. **FIX:** `aiConsentDecision` always returns `NONE` with every category, so consent is effectively automatic and the block reasons never occur (`aiConsent.ts`). **DECIDE:** whether real consent is wanted before AI sharing.
6. **DECIDE (new):** selected Actions are summed without netting overlaps (`combineOverlaps` false, `generationAnnualPlanning.ts:460`), so Actions on the same source can add up to more than the source allows.

### Open questions ([decarbonisation.md#open-questions](decarbonisation.md#open-questions))

1. Should Target create, edit, activate, archive and baseline refresh be blocked while impersonating, as the Action and checklist writes are? Source does not block them (`targets/route.ts:21-31`).
2. Does the GHG dashboard reader exclude entries in `review` or `rejected` approval status? The baseline queries do not filter on approval status, so unapproved entries may count in the baseline (not re-read).
3. Closed: the old gap caller question no longer applies; the gap is computed from `calculateAnnualPortfolio`.
4. Where does the `/api/esg-dashboard/environmental/decarbonization` route belong? It is not among this module's 15 APIs; it reads like a decarbonisation dashboard (not re-read).
5. Closed: the catalog is transcribed in Data (38 families in `1.2.1`).
6. Not traced: `explainBaseYearEligibility`, `calculateAddressableEmissions`, `generation-source-projection`, `action-source-evidence.server`, the `dashboard-*` models and `target-method.service`, which also changed on main-dev; the AI planning prompt itself.
7. English copy for Actions, Roadmap, Targets and report strings, Pathway status text, PowerPoint labels and the other 13 locales were not compared on main-dev.
8. Should restore return? Archived Targets are now permanent.
9. Confirm the peer-median data snapshot (`target-peer-median.ts`) is supplied from `target-peer-median-data.ts` and who refreshes it.
10. Which method versions does the readiness ambition row accept after the "pathway-free" change for SME and long-term minimums?
11. Should the management report be refused for impersonated sessions (403 today, `management-report.service.ts:365`) while the Target routes are not?
12. Should user-entered lever amounts be validated beyond the base-year cap, given the changelog says "no cap"?

## entries

### Decide ([entries.md#edge-cases-and-quirks](entries.md#edge-cases-and-quirks))

1. Future-date check uses server local time; the page check uses Asia/Kolkata | DECIDE one clock | `src/utils/is-future-date.ts:42`, `src/utils/date-boundary-validator.ts:22`
2. Q17 child silently skipped on any failure; user sees only the Q4 saved | DECIDE (warn the user or block) | `src/app/api/assessment/v2/insert/route.ts:300`
3. Q4 edit syncs only the first Q17 child; delete removes all children. Editing a Q17 rewrites its parent Q4 | KEEP the pairing, DECIDE whether Q17 should be editable | `src/app/api/assessment/v2/update/route.ts:293`
4. Single delete checks only the entry's own feature; bulk delete additionally requires `ghg.scope3.defra` for Q4 and `ghg.scope2` for Q17 | DECIDE one rule | `src/app/api/assessment/v2/delete/route.ts:77`, `src/app/api/assessment/v2/bulk-delete/route.ts:104`
5. Update and delete never look at the site's state, so rows of a locked site (`is_deleted = 2`) can still be edited or deleted while insert, skip and bulk say `Site not found` | DECIDE (see [sites.md](sites.md)) | `src/app/api/assessment/v2/update/route.ts:72`, `src/lib/maker-checker/setting.ts:51`
6. Skip writes no audit row, returns success when any row exists, and a skipped question counts as attempted in the progress bar but not in the filled marker | DECIDE | `src/app/api/assessment/v2/skip/route.ts:84`, `src/models/entries-models/get.ts:436`
7. Revision list for a question only collects ids of non-deleted entries, so history of deleted entries disappears there (still reachable by id) | DECIDE | `src/app/api/assessment/v2/revisions/question/route.ts:56`
8. C14 franchise-specific multiplies by the typed allocation as is (no /100) while C14 average divides by 100; C15 average stores the unallocated total in `emission` and the allocated figure only in `info.total_emissions` | DECIDE | `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:960`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:994`
9. Q13 and Q18 are duplicate forms with different units (`tonne.km` vs `tonne_km`) and very different factors for the same vehicle | DECIDE which is correct | `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:732`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:722`
10. Bulk Q10: the importer writes the distance to both `travel` and `consumption`; Q10 treats a non-null `consumption` as the whole total, ignoring passengers. Whether `consumption` survives the row sanitizing is not verified | DECIDE after verifying | `src/app/(user)/sites/[siteId]/assessment/_form/components/BulkImportGrid.tsx:1804`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:158`
11. Legacy v1 delete and skip, the stub download route and the unused revision of `GET /api/download-template` without route-level sign-in | DECIDE removal | `src/app/api/(user)/assessment/skip/route.tsx:23`
12. Bulk import is atomic per batch of 50, not per upload | DECIDE | `src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFormDetailV2.tsx:394`

### Open questions ([entries.md#open-questions](entries.md#open-questions))

1. Dynamic data not in source: `questions` rows (localized name, title, description, label, `scope`, `sort_order`, `faq_link`), `formdefinitions`/`formversions` schemas (win over the JSON files when present), `emission_factor_values` (live factors override the JSON snapshot), `exceptional_emission_factors` (CEA values and validity), `site_fuel_cv_overrides`, `organizations.maker_checker_enabled`, organization feature states, `sites` and `users` rows, `ui_translations*`, the airport dataset inside the distance package, R2 contents. Every numeric factor above is the 2026 JSON snapshot only.
2. Question naming contradiction: [_platform/glossary.md](_platform/glossary.md) (from `src/utils/ghg-slug-resolver.ts:15`) names Q6 Purchased Goods & Services, Q7 Capital Goods, Q9 Upstream Transportation, Q10 Waste, Q11 Business Travel, Q12 Employee Commuting, Q13/Q18 Upstream/Downstream transport, Q14 Downstream transport, Q15 Processing of Sold Products, Q16 Use of Sold Products, Q17 End-of-Life. The 2026 forms are: Q6 and Q7 water-type forms, Q8 purchased goods by material, Q9 Waste Disposal, Q10-Q12 Business Travel Air/Sea/Land, Q13/Q18 Freighting, Q14 Hotel Stay, Q15 Food, Q16 Employee Commute, Q17 Transmission & Distribution Loss (calculated from Q4). The repo's own CLAUDE.md summary (Q6-Q7 business travel, Q8-Q13 purchases and freight, Q14-Q15 waste and water) disagrees with both. The form JSON and the calculation code are the evidence for behavior; the glossary row for Q17 and the slug labels should be corrected, and which titles the live `questions` table holds is unknown. Q17 and Q19 carry scope `2` in their JSON, Q17 sits in the Scope 3 feature bucket by number.
3. Should write routes refuse roles such as `viewer` or `supplier`? No role test exists here.
4. Does the platform gate require a session for `/api/download-template` and for `/form/[id]`? Neither route nor page checks.
5. Does the maker-checker queue include skip rows (a non-admin skip is stored as `review`)? Approvals module to answer; this module sets the status only.
6. Validate that `consumption` set by the Q10 importer is not removed before submit (quirk 21).
7. Verify per-category field lists, units and examples of C1-C15 against [question-catalog.md](question-catalog.md); three examples each for C1-C15 were not requested here and are not written.
8. Should the methodology page check the feature like the Q page does (quirk 16)?
9. Which historical form versions (2015-2025) must remain editable; each has its own JSON folder and factors.
10. `commonResponse` HTTP status when `statusCode` is not given is defined in the platform docs; this module sets 400, 403 or 409 only where cited.

## esg

### Decide ([esg.md#edge-cases-and-quirks](esg.md#edge-cases-and-quirks))

1. Corporate save role | Live route lets any org user with feature access save corporate data; the unused service restricts to admin/org_admin. `services/ESG_Data_Management/submission-scope.ts:1` | DECIDE
2. Schema validation skip | A missing or unreadable field-schema file silently skips validation on save. `v1/submissions/save/route.ts:1` | DECIDE
3. Delete route key | Delete without `question_code` returns 403 "Feature unavailable"; the model's "Submission not found" cannot be reached through the route. `v1/submissions/delete/route.ts:43-49` | DECIDE
4. Governance menu vs handler | The governance menu is org_admin-only but the root handler also allows admin; the five sub-routes allow org_admin only. `lib/feature-access/catalog.ts:313-319`, `app/api/esg-dashboard/governance/route.ts:1` | DECIDE
5. Revisions by submission | Requires `question_code` in practice (403 otherwise). `v1/submissions/[submissionId]/revisions/route.ts:167` | DECIDE
6. Detail route | Site submissions only; corporate packets cannot be read here. `submissions/detail/route.ts:1` | DECIDE
7. Days payable | Named "number of days" but no ×365 (or 360). `esg_data_management_Governance.ts:64` | DECIDE
8. Dashboard filters | Environmental routes read monthly rows only and have no `reporting_year_type` filter; social and governance routes include yearly rows and default to FY. `esg-dashboard/environmental/energy/route.ts:67`, `social/diversity/route.ts:59` | DECIDE
9. Validator fails open | Corporate pre-check returns `[]` on error. `actions/submit-validation-corporate.ts:1` | DECIDE

### Open questions ([esg.md#open-questions](esg.md#open-questions))

1. Should corporate saves be restricted to admin and org_admin, as `submission-scope.ts` implies?
2. Which completion formula is authoritative? (save, delete, list differ.)
3. Is the days-payable result meant to be a day count (× 365)?
4. Dashboard handlers: the unread tail of the energy corporate merge (after `:257`) and the Social root's corporate-only-for-"All Sites" behaviour need a decision (is the corporate contribution to per-site scores intended to be dead?). Per-route feature keys: `lib/feature-access/routes.ts:40-66`, `:81-87`, `:155-159`.
5. Closed: `runRealtimeAggregation` is called only by `src/scripts/backfill-aggregations.ts:42`; runtime paths are named under Reports and exports.
6. Is the missing DB lock deliberate?
7. Which pages render which field types, and what do the section forms look like? Not read.
8. `getmethod` and `getpreviousunit` were read only up to the shared fetching code and unit canonicalisation. Other-site inheritance order is unconfirmed.
9. How are evidence files attached to ESG answers, if at all? None found in the owned surface.
10. The list route ignores `month` and `reporting_year_type` and has no site filter without `site_id`; is that intended (see Quirks)?
11. About 70 ESG field-definition JSON files under `app/(user)/ESG_Data_Management/config/fields/universal/` changed on main-dev (new and reworded fields, for example EUDR, biodiversity, climate risk, targets, assurance and political contributions). This update documents the calculations and validations tied to them, not each field; the full field list was not re-read.

## factors

### Decide ([factors.md#edge-cases-and-quirks](factors.md#edge-cases-and-quirks))

1. One key (`emission_factors.view`) gates both viewing and every write, including clone and import (`routes.ts:23-24`). | DECIDE: add a separate write permission or keep.
2. A factor edit never changes existing entries, because the update flow re-uses the stored factor (`update/route.ts:469-513`). The import modal says it will "instantly update all GHG emissions calculations across site assessments" (`BulkEfImportModal.tsx:412`). | DECIDE: keep freeze and correct the copy, or add recalculation.
3. The page year list is current server year down to 2015, so next year's factors cannot be chosen until the year rolls, except as clone targets from the same list (`GetEmissionFactorValues.ts:103-110`). | DECIDE.
4. Prior-year fallback for display applies only when a (question, year) has zero rows. With some rows, missing contexts do not inherit (`GetEmissionFactorValues.ts:52`). The form loader never inherits DB rows from a prior year, only schema-derived buckets (`get.ts:85-98`). The admin view and the form can show different factors for the same year. | DECIDE a single inheritance rule.
5. Shallow merge `{...schema, ...db}`: a DB context replaces the schema's context entry wholesale, dropping that context's other years from the loaded config (`get.ts:80-83`). | KEEP for current-year use, DECIDE for history.
6. CEA injected for Q19 uses Q4 rows (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:51-59`, `src/models/exceptional-emission-factors/get.ts:77-88`). It is also limited to `country_india` and the `kwh` unit, and it uses the form year with the entry month, April by default. | KEEP, DECIDE whether Q19 should have its own rows.
7. Injected CEA overwrites any stored `cea` source for that unit. When no CEA row matches the month, the stored source stays (`emission-factor-loader.ts:108-116`). | DECIDE.
8. The import accepts new context, unit and source keys without checking they exist in the question config. A typo creates an orphan factor. A new unit's label defaults to its key (`bulk-import/route.ts:182-198`). | DECIDE whether to restrict to existing keys.
9. Template: DB rows are used only for the exact year. If none, the embedded schema is used, so a new inherited year exports the schema's closest earlier factors, not the admin page's prior-year DB rows (`template/route.ts:87-164`). | DECIDE with #8.
10. Source default is the first key of the source map, which is insertion order in code but the JSON column's key order after storage (`calculate-emission.ts:709`). Whether storage reorders keys was not verified. | DECIDE: make default explicit.
11. `migrate:emission-factors` truncates `emission_factor_values` (dev only by flag) and reads only `questions/` JSON, not the GHG category folders (`backfill-emission-factor-values.ts:34-35`, `:42-52`). | KEEP as a dev reset, DECIDE.

### Open questions ([factors.md#open-questions](factors.md#open-questions))

1. Resolved: `commonResponse` uses `statusCode` as the HTTP status and defaults errors to 500 (`src/utils/response-format.tsx:30-43`). See Operation 9.
2. Are the 50 manual factor tools run in any current process? Current use is unconfirmed (`_platform/jobs-and-schedules.md:95-144`). Their individual rules are not specified here.
3. Does MySQL reorder JSON object keys on storage? If so the "first source" default depends on key length and byte order, not on the order admins wrote. Not verified in code or a database.
4. Which sources and factor values exist per question and year? That is data, not code. A golden data export of `emission_factor_values` and `exceptional_emission_factors` is needed for the rebuild (`progress.md`, "Golden data").
5. Is the `other` factor type planned? No code reads it (`get.ts` only requests `cea_fy`).
6. Should Q19 (renewable avoided emissions) use grid factors from the Q4 CEA rows? Code comments say yes by design for Q4 and Q19 (`emission-factor-loader.ts:50`).
7. What are the intended factor and year rules for GHG categories C1-C15? The loader accepts `emissionFactorSource` and merges without a closest-year step (`get-ghg.ts:106-125`).
8. Who uses `src/data/question/{year}/Q{n}.json`? `getQuestionJSON` still reads it for report summaries (`GetQuestionJSON.tsx:50-58`). The report module should state whether that path is live.
9. `questions/{year}/{Q}.json` and `formversions` both hold schemas and factors. The precedence is formversions first, then year file, then legacy file (`get.ts:35-66`). Which is the source of truth in production is not stated in the code.
10. Is the 10% variance warning threshold a business rule? It is a client-side constant (`BulkEfImportModal.tsx:132`).
11. Who approves factor changes? The code has none, yet the copy calls the import a "Regulatory Guard".

## files

### Decide ([files.md#edge-cases-and-quirks](files.md#edge-cases-and-quirks))

1. Document viewer page skips the feature check the API enforces | DECIDE | src/app/document/ghg/[...key]/page.tsx:111, src/app/api/document/download/route.ts:39
2. Different expiries: 300 s (API and GHG page), 3600 s (`/file`) | DECIDE | src/app/api/attachments/download/route.ts:103, src/app/file/[...slug]/page.tsx:48
3. Retrieval does not normalise keys in the document API | DECIDE | src/app/api/document/download/route.ts:21
4. The file picker `accept` list differs between GHG forms and the ESG evidence card (`.ppt`, `.pptx`, `.csv` only on ESG) | DECIDE | src/app/(user)/esg/assessment/ESGAssessmentCard.tsx:611-613

### Open questions ([files.md#open-questions](files.md#open-questions))

1. Is there a deployment-level control (CDN, network rules) in front of `/file/*` and `/attachments/*`? Source shows none.
2. Where do GHG entry attachments (assessment_id `assessment_{year}_{month}`) appear in the admin browser? Site level only matches numeric esg_assessment ids. (src/models/attachments-models/GetAttachments.tsx:94, src/app/api/assessment/v2/insert/route.ts:119) ESG evidence does appear; see Browse attachments.
3. Does the `/attachments/*` redirect really return 404 for an existing file because of the try/catch around `redirect()`? Needs a running check. (src/app/attachments/[...slug]/page.tsx:27-38)
4. Which screen calls `POST /api/pdf/extract-text`? No caller was checked here.
5. Does the hosting platform cap request body size for uploads (not in source)? Server code sets no limit.
6. Should esg_report lookups filter deleted rows? (src/app/api/attachments/download/route.ts:62)
7. Which UI links to `/api/attachments/download`, `/api/document/download` and `/document/ghg/…`? Not verified here; links to other modules' screens belong to their specs.
8. Does the document download API intentionally query `entries` where the GHG viewer queries `esg_entries`? (src/app/api/document/download/route.ts:19, src/app/document/ghg/[...key]/page.tsx:94)

## intensity

### Decide ([intensity.md#edge-cases-and-quirks](intensity.md#edge-cases-and-quirks))

1. **E1 Water numerator is an emission, not a volume. FIX or DECIDE.** Q6 is "Water Supply" with factors of 0.1913 per m³ (`catalog/Q6-2026.md:24`-`:29`), and the calculator sums the `emission` column (`index.ts:567`-`:573`) yet labels results m³ (`:752`-`:811`). The value is probably tCO₂e from water supply per denominator. Project guidance also says Q6 is travel, which contradicts the catalog.
2. **E3 Overrides from different sites collide. DECIDE.** Overrides are concatenated into one map keyed by fuel and unit (`index.ts:297`-`:302`, `calculateEntriesEnergy.ts:224`-`:227`), so the last site's override applies to every site's entries.
3. **E5 Waste of 0 is "no data". KEEP/DECIDE** (`:497`-`:499`).
4. **E7 Default year for FY organizations. DECIDE.** `year` defaults to the current calendar year (`page.tsx:24`), which for FY is the financial year ending in that year, not the one in progress after April.
5. **E8 Org denominators are independent of site data. KEEP/DECIDE.** Organization ratios use the org row, not the sum of site rows; site ratios aggregate months of site rows, so the two can disagree.
6. **E10 Defaults saved silently. DECIDE.** Currency "USD" and unit "Unit" are always sent on save (`page.tsx:54`, `:57`).
7. **E11 Revenue unit is not defined. DECIDE.** Currency label says "(in Mn.)" (`OrgIntensityMetricsDashboard.tsx:457`), the snapshot comment says revenue is stored in millions (`snapshot-service.ts:545`), as do the report-data and decarbonisation-evidence code (`GetESGReportData.ts:63`, `action-supplemental-evidence.server.ts:473-474`), but metric unit text is `tCO₂e/INR` with no "million", and the placeholder is 1,000,000.
8. **E13 Create and update have no role check. DECIDE** (only the page and tab are OA-only).
9. **E15 Site operational query has no org filter. DECIDE.** The site branch filters only by `site_id` (`index.ts:332`-`:337`); entries are filtered by org, but denominators rely on the caller having verified the site.
10. **E16 Display hides small ratios. DECIDE.** Always 2 decimals (C5 example 4).
11. **E17 Case-sensitive translation matching. KEEP/DECIDE.** Titles are matched on English text and fall back to it (`IntensityDashboardView.tsx:133`-`:220`).
12. **E22 Server timezone shifts API periods. DECIDE.** See O1 quirks.

### Open questions ([intensity.md#open-questions](intensity.md#open-questions))

1. Is Q6 intended to be water volume or water emission? Which question holds water consumption in m³ (E1)?
2. Should energy include Q2 and Q5, and should Q19 renewable generation count as consumed energy (E2)?
3. Closed from source: site area is entered on the site itself (`src/app/api/site/update-facility-area/route.ts:52`, `src/app/api/(admin)/site/update/route.tsx:50`), the migration dropped the metrics column and the generated type lacks it (`src/db/db-types.ts:2113`-`:2234`), so site area metrics never have data (E20). Remaining question: should the site metric read `sites.facility_area_sqm`, which is the likely intent?
4. Closed from source comments: four places treat revenue and turnover as millions of the chosen currency (E11). Remaining: the metric unit text still says `tCO₂e/INR`, not per million.
5. Does the site dashboard need role or feature gating beyond the site form, and which feature key governs `intensity-metrics-dashboard` (only `ghg.intensity` is mapped, for the org routes)?
6. Which row should the BRSR payload use when both CY and FY rows exist (E14)?
7. Should the API route accept `scope3Methodology` and `site_id`?
8. Is `org_operational_metrics` (`_platform/data-model.md:132`) a leftover? It has no code references (`_platform/data-model.md:4580`).

## kpi

### Decide ([kpi.md#edge-cases-and-quirks](kpi.md#edge-cases-and-quirks))

1. DECIDE: the whole module and its report are visible only in development/local environments. `src/components/layouts/UserLayout.tsx:361`.
2. DECIDE: pages admit any role with the feature, but every KPI action admits only `org_admin`/`admin`, so other roles see empty or failed screens while the site list and library still load. `src/app/(user)/kpi-monitoring/actions.ts:33`, `src/app/(user)/kpi-monitoring/site-list-load.ts:11`.
3. DECIDE: status thresholds differ by direction (80 Increase, 70 Decrease). `src/services/kpi-monitoring/kpi-progress.ts:207`.
4. DECIDE: setup years capped at 2050 while view years go to 2100 and custom values to 2200. `src/services/kpi-monitoring/kpi-configuration-service.ts:272`, `src/services/kpi-monitoring/kpi-custom-values-repository.ts:75`.
5. DECIDE: rounding differs (2 dp resolved values, none for ENV-167/168/169 and progress, percent cells max 2 dp in the report). `src/kpi-monitoring/kpi-value-resolver.ts:336`, `:1150`.
6. DECIDE: the report's "projected to meet" uses a straight line while the Lookout uses a model tournament, so the two can disagree. `src/server/docx/kpi-roadmap-report/model.ts:144`.

### Open questions ([kpi.md#open-questions](kpi.md#open-questions))

1. Is KPI Monitoring meant to stay dev/local only, and should non-admin roles see it at all (pages open, actions refuse)?
2. Where should per-KPI baselines (`kpi_tracking.baseline_*`) be set now that no UI writes them?
3. Formula of `calculateSocialData`/`calculateEnvironmentData` outputs used by Calculated KPIs belongs to `calculation.md`.
4. How `esg_site_snapshots` are built for site 0 (Organization) and for monthly data; snapshot service internals not traced here.
5. Per-catalogue-KPI table (310 rows) should be copied as golden data from the catalogue file.
6. Restricted users without a location get their first location in My KPIs, historical actuals and the report loader; intended?
7. Cipher details of `kpi1.` tokens (key source, expiry). `src/services/kpi-monitoring/kpi-url-cipher.ts`.
8. Exact component layout, chart content and per-locale copy not read line by line.

## materiality

### Decide ([materiality.md#edge-cases-and-quirks](materiality.md#edge-cases-and-quirks))

1. Threshold is a stored column (1-9 allowed by the schema) but is forced to 5 on creation, not editable by PATCH, and scoring and the report use the constant 5. The matrix uses the column. | DECIDE: drop the column or make the threshold configurable everywhere.
2. Financial fallback counts impact questions' Yes ratios and only leadership, senior, middle groups; a double topic with no financial question can be material through this fallback. | DECIDE (ported "as the original").
3. Reopen does not recalculate; close, submit and manual recalc do. Results stay as of the last recalculation. | DECIDE
4. Reminder counters are written before the mail is sent; a failed send still shows a reminder. | DECIDE
5. A survey key `deadlinePassed` ("The deadline has passed, but you can still respond.") exists, yet a passed deadline makes the survey closed. | DECIDE (dead string or intended grace).
6. New-question types are restricted to Yes/No in the UI and docs (`NEW_QUESTION_TYPES`), but `questionSchema` and the survey accept all five types. | DECIDE: the rebuild must keep reading old rating/choice/text questions and their answers.
7. Auto-close and deadline arithmetic use UTC; an org in another time zone sees the survey open "until midnight UTC". | DECIDE
8. A topic's code cannot change after creation (UI hint) but the update schema allows a code; model only blocks duplicates. | DECIDE

### Open questions ([materiality.md#open-questions](materiality.md#open-questions))

1. Which question types should the rebuild let admins create? The code restricts new questions to Yes/No (`src/lib/materiality-assessment/codes.ts:5-6`) but scoring, survey and storage support rating, choice and text.
2. Should the material threshold be configurable per assessment? Today the column holds 5, the matrix reads the column and the report prints the constant (quirk 4).
3. Are per-launch group weight overrides wanted? The launch form posts `groupWeights: []` and the route replaces the field (`src/app/api/materiality-assessment/assessments/[id]/launch/route.ts:16-17`).
4. Is a survey allowed after the deadline? The string `survey.deadlinePassed` says "you can still respond" but code closes it (`src/messages/en/materialityAssessment.json:1007`, `src/models/materiality-assessment/survey.ts:84`).
5. (Answered by review.) `group_weights` is written at launch and when a new group is invited later, returned by the overview stats (`src/models/materiality-assessment/results.ts:224`) and used by the report only as a fallback when a group is not one of the five tiers (`src/models/materiality-assessment/reports.ts:141`). Scoring never reads it (`results.ts:75-78`). The rebuild can drop it or keep it as an audit snapshot.
6. Not read in detail (independent review, 2026-12-12): the markup and field lists of the client question builder, library form and import component, stakeholder import and responses table, the admin bank question form (`src/app/admin/materiality-assessment/_ui/questions/BankQuestionForm.tsx`), topic and framework forms, and the survey page's section grouping. Their behaviour is taken from the models, routes and message keys they call. Compare against `src/app/(user)/materiality-assessment/_ui/**` and `src/app/admin/materiality-assessment/_ui/**`.
7. (Closed by review.) Admin routes for topics, frameworks, classifications, copy and translations were read line by line; see Operations.
8. (Partly closed by review.) The report sections, evidence builder, narrative contract and cover prompt are now documented. Still unread: the report layout engine, palette extraction, fonts, matrix image drawing, and the narrative text templates in the message files.
9. The legacy `materiality_*` tables (`_platform/data-model.md:118-131`): is any data still migrated or read? The only related script found is `src/scripts/migrations/run-materiality-surveys-sql.ts`, not examined.
10. Whether the cron schedule `5 0 * * *` in `vercel.json` is the live one was taken from `inventory.md:741`.

## notifications

### Decide ([notifications.md#edge-cases-and-quirks](notifications.md#edge-cases-and-quirks))

1. DECIDE: the notifications page header receives `type` and `pillar` from the bell link, but the page does not read them and the list has no type filter, so the only filter state in the product is the unused hidden-id set. No caller of `hiddenNotificationIds` exists in the code searched (src/components/notifications/NotificationList.tsx:46-63, src/app/(user)/notifications/NotificationsPageClient.tsx:23, src/components/notifications/NotificationBell.tsx:19-51).
2. DECIDE: no "mark all read" action exists; clear-all deletes instead of marking read.
3. DECIDE: change request and access request inserts are plain inserts inside the request's transaction, so any insert failure (including a repeated dedupe key) aborts the whole request (ChangeRequests.ts:206-220, OrgAccessRequests.ts:100-114). The organization change insert is duplicate-safe (`onDuplicateKeyUpdate`, so a repeat is a no-op) but also runs in the caller's transaction (OrganizationAudit.ts:143-171).
4. DECIDE: stored titles and messages are English and localized by exact-text or pattern match at display. A wording change in a producer breaks localization (NotificationList.tsx:65-124).
5. DECIDE: the user inbox returns every row of the user and organization, including admin-type rows if the same person is both (src/lib/notifications/notificationRepository.ts:157-159).
6. DECIDE: no retention, pagination cap or expiry; rows stay until cleared.
7. DECIDE: mail bodies embed login passwords (src/utils/send-mail.tsx:259-266); see the open question in `_platform/notifications.md:41`.
8. DECIDE: delivery failures are thrown to callers; some callers tolerate them (admin role grant) and some do not. Per-caller handling is in `_platform/notifications.md`.

### Open questions ([notifications.md#open-questions](notifications.md#open-questions))

1. No email is sent for in-app events and no in-app row for mails (except those listed). Is there intended to be a per-user preference? No preference store was found.
2. What happens when `SendMail` is called with a subject not listed and no `html`? `templateKey` stays empty yet the template endpoint is used (src/utils/send-mail.tsx:233, :445-451); behavior of the provider is unobserved.
3. Time zones: user rows are stamped with UTC and parsed as UTC (notificationRepository.ts:120, :48-52); admin rows are stamped with the app server's current time through the database driver (ChangeRequests.ts:218). Whether both are UTC depends on connection settings not documented here.
4. The admin inbox joins organizations by `org_id`, which is text, while change-request rows with no organization store an empty string (ChangeRequests.ts:212); such rows show no organization name.

## operations

### Decide ([operations.md#edge-cases-and-quirks](operations.md#edge-cases-and-quirks))

1. DECIDE: Verified flag is kept after an edit. Editing a verified row's figures leaves `verified = 1` (`update.ts:4-16`).
2. DECIDE: A month-only query without year returns `Missing required parameters` with 500 (`get/route.ts:98-102`).
3. DECIDE: Empty-result period read returns success with null data (`get.ts:51-57`).

### Open questions ([operations.md#open-questions](operations.md#open-questions))

1. No caller of `/api/operational-metrics/*` found in `src` besides the import in `EsgFormEngine.tsx:13`. A repo-wide search for the path string found only that import. Is it called by an external client or built dynamically?
2. The site-level form body `IntensityDashboardFormBody.tsx` has an `initialExistingId` prop (`:24`, `:134`) but no fetch; where does it save? Unverified.
3. The later migration `migrations/2025_03_refine_operational_metrics_simple.sql:40` alters the table (the created DDL still lists `facility_area_sqm`, `board_members` and others that the current type file lacks). The type file confirms the current column set (`src/db/db-types.ts:2113-2234`), and `turnover` and `ppp_adjusted_revenue` appear there with no migration in the repo. Remaining: exact decimal precision of those two and confirmation of the production schema.
4. `unique_site_period` includes `is_deleted`, see quirk on repeated deletes. Is the index the same in production?

## organizations

### Decide ([organizations.md#edge-cases-and-quirks](organizations.md#edge-cases-and-quirks))

1. Create calls the full schema, where `expiry_date` is required (`Validation.tsx:70`), so the 90/365-day default at `insert/route.tsx:200-206` appears unreachable. DECIDE: keep a default or keep the field required.
2. Create sends credentials with `role: "org_admin"`, update's new-admin mail does not (`insert/route.tsx:354-360`, `update/route.tsx:472-476`). DECIDE.
3. Update sets `access = "all"` unconditionally, ignoring the posted `access` value (`update/route.tsx:325`, `UpdateOrganization.tsx:264`). KEEP (legacy column) or DECIDE.
4. Pro and premium produce identical feature matrices; only default limits differ (`catalog.ts:277-311`, `insert/route.tsx:229-246`). DECIDE.
5. `/api/countries`, `/api/states` and `/api/organization/image` do no session check in the handler. DECIDE.
6. KPI Monitoring is hidden for every non-enterprise plan, including organizations whose saved matrix had it enabled before (`src/lib/feature-access/server.ts:53-55,78`, `catalog.ts:267-275`). DECIDE: confirm existing basic/pro/premium customers are meant to lose access.
7. Turning maker-checker on deletes all of the organization's ESG snapshots when any ESG answer was newly approved, then clears the cache and rebuilds totals in the background after commit. Both run outside the transaction: a failing cache clear would surface as the generic 500 although the change is saved, while rebuild failures are only logged per year (`src/lib/site-lock/refreshOrgRollups.ts:44-46`) (`src/lib/maker-checker/setting.ts:32-35`, `update/route.tsx:449-453`). DECIDE.

### Open questions ([organizations.md#open-questions](organizations.md#open-questions))

1. `OrganizationForm.tsx` (create) and `UpdateOrganizationForm.tsx` were not traced: exact plan options, feature matrix UI, default scope-3 and limit field behavior need confirming.
2. Closed: `expiry_date` blocks email sign-in when now is later than it ("subscription_end" message) (`src/lib/auth.ts:232-259`), the session status check reports "expired" (`src/app/api/auth/session-status/route.ts:36-38`) and every client page load redirects to `/login` (`src/app/(user)/layout.tsx:99-101`); an impersonated session is exempt in the last two. No read-only mode is involved.
3. Closed: `user_limit` is enforced when a user is added (400 "Please upgrade to add more.", see permissions.md). `site_limit` is enforced as a page-load gate: when live sites (`is_deleted = 0`) exceed the effective limit, every non-Super-Admin user is redirected, the org admin to `/lock-sites` and others to `/site-locked` (`src/app/(user)/layout.tsx:103-107`); the site-insert path was not traced here.
4. Can the measurement year change after entries exist, and what happens to already-recorded periods? No guard in the routes.
5. After a "waiting" change request, what does the caller see when another request is already pending (`ChangeRequests.ts:168` returns null inside the transaction; code after line 179 was not traced)? And how are approved changes applied to the org (`fullForm`, `ChangeRequests.ts:101-111`)?
6. Closed: a staff user without an `org_id` gets 401 at `src/app/api/(admin)/organization/framework/route.ts:23-25`, so staff reach this route only as an impersonated client (client role, no staff context) or when their own user row carries an organization and `organizations.update`.
7. Is there a restore path for a deleted organization? None found.
8. Is `org_code` unique in the database? The create route checks only the admin email (`src/app/api/(admin)/organization/insert/route.tsx:165-178`).

## permissions

### Decide ([permissions.md#edge-cases-and-quirks](permissions.md#edge-cases-and-quirks))

1. DECIDE: Super Admin-only routes rely on the operation re-checking, because the gate marker admits any staff (`src/lib/admin-access/routes.ts:43`, `src/proxy.tsx:62`). The decision endpoint and notifications do re-check (`src/app/api/admin/org-access-requests/[id]/decision/route.ts:29`).
2. DECIDE: staff search requires manage while the gate only requires view for GET; a view-only person can load the page but not search (`src/app/api/admin/role-management/staff/route.ts:7`, `src/lib/admin-access/routes.ts:10`).
3. DECIDE: the "Growlity staff" criterion is an email containing "growlity" anywhere (`src/app/api/admin/role-management/staff/route.ts:16`, `src/app/api/admin/role-management/users/route.ts:157`).
4. DECIDE: org-user insert for an existing email answers success without creating anything, while the shared insert answers 409 (`src/app/api/(user)/org-users/insert/route.tsx:52`, `src/app/api/(admin)/user/insert/route.tsx:39`).
5. DECIDE: for a plan-less org with restricted access, rules 3 and 5 of the plan defaults conflict: translation and supplier_assessment end up locked, not hidden, because the non-enterprise rule runs after the hiding rule (`src/lib/feature-access/catalog.ts:284`, `src/lib/feature-access/catalog.ts:298`).
6. DECIDE: the feature-state read treats an ancestor locked as final even if a child is hidden or enabled, so locked wins over a deeper hidden (`src/lib/feature-access/catalog.ts:228`).
7. DECIDE: the org-user screen can label roles site_contributor and auditor that no creation path produces (`src/components/org-users/OrgUserList.tsx:92`).
8. DECIDE: no notification is sent to the requester when a request is approved, rejected or revoked; the requester must reopen the page (`src/models/admin-models/OrgAccessRequests.ts:204`).
9. DECIDE: KPI Monitoring and KPI Reports can be switched on per organization like any feature, but only org_admin and raw admin can use them, because the client state list hides them for other roles and the KPI actions and report routes refuse other roles; the gate does not test the role (`src/lib/feature-access/catalog.ts:325`, `src/app/(user)/kpi-monitoring/actions.ts:27`, `src/server/reports/kpi-roadmap/response.ts:70`).

### Open questions ([permissions.md#open-questions](permissions.md#open-questions))

1. Column types, nullability and defaults for the tables above were not read from a schema (admin_org_access_requests.status default, growlity_admin_user_permission unique key). Does inserting a permission row for a user who already has a stale row fail? (`src/app/api/admin/role-management/users/route.ts:176`).
2. Is the role set for client users meant to be closed (org_admin, owner, manager) with a server-side allow-list, and is `user` ever stored? (`src/app/api/(admin)/user/insert/route.tsx:28`, `src/lib/auth.ts:414`).
3. Is `/users` reachable by any navigation or link, and is its cross-organization listing intended for any role? (`src/app/(user)/users/page.tsx:8`).
4. The unchanged per-framework dashboard item table was not read (`src/lib/feature-access/dashboardItemFrameworks.ts`).
5. Where does the platform-user-created Admin User first sign in, and does the emailed password force a change? Only the email send was read (`src/app/api/admin/role-management/users/route.ts:126`).
6. The Super Admin approvals page that hosts the access-request decision UI (`/admin/approvals?tab=access`) was not covered by this module's inventory (`src/app/admin/access-requests/page.tsx:9`).
7. `UpdateUserForm`, `UserForm`, `DeleteUser` and the org user forms were not read beyond which endpoint they call, so their field-level client validation is undocumented (`src/app/admin/user/UserForm.tsx:51`, `src/components/org-users/OrgUserForm.tsx:54`).
8. The KPI report page redirects to /reports unless the app environment is local or development, but its APIs and feature keys work everywhere. Is the report meant to stay hidden in production? (`src/app/(user)/reports/kpi/[[...location]]/page.tsx:25`.)
9. `/kpi-monitoring?section=reports` maps to reports.kpi.preview at the gate but the page redirects that value to the dashboard (`src/lib/feature-access/routes.ts:108`, `src/app/(user)/kpi-monitoring/page.tsx:34`).

## question-builder

### Decide ([question-builder.md#edge-cases-and-quirks](question-builder.md#edge-cases-and-quirks))

1. Writing a form requires only the view key | `route.ts:74` | DECIDE
2. A question with no version cannot be started from the UI: the code tab holds a comment that fails JSON parsing. It also needs an existing `formdefinitions` row | `page.tsx:146`, `:171-174`, `route.ts:94` | DECIDE
3. Update keeps the old `changelog` and rewrites `createdAt`, so creation time is lost | `route.ts:110` | DECIDE
4. Create audit `objectId` is the question id, update uses the version id | `route.ts:201` | DECIDE
5. Renaming an option id or deleting an option does not look at saved entries that store the old value | `VisualBuilder.tsx:155-183` | DECIDE
6. Visual editor changes only the first source and first year key. Other sources (for example CEA, or extra sources) cannot be edited visually | `VisualBuilder.tsx:199`, `:213`, `:236-241` | DECIDE
7. Clone overwrites the whole target-year schema (layout edits included) with no warning and no deletion of stale factor rows, while Save deletes stale rows | `bulk-clone/route.ts:131-150`, `:152-195`, `route.ts:132-144` | DECIDE
8. Clone includes inactive definitions. Clone accepts any multiplier, including NaN | `bulk-clone/route.ts:39-51` | DECIDE
9. `isActive` is not used when selecting a version | `getFormSchemaForYear.ts:10-17` | DECIDE

### Open questions ([question-builder.md#open-questions](question-builder.md#open-questions))

1. Who creates new `formdefinitions` rows now that `setup:form-engine`'s script is missing (`package.json:33`)? Only the seed script was seen inserting them (`seed-form-engine.ts:43-51`).
2. Which cache key is intended? The v3 key may have been introduced without updating the prefix (`download-template/route.ts:29`).
3. Seed only covers 2015 and 2021-2026 (`seed-form-engine.ts:7`). For 2016-2020 the DB serves the 2015 schema, so year-specific files for those years are ignored once seeded. Intended?
4. `getFormConfig` merges DB factors over schema factors while `GetQuestionJSON` replaces them. Which is the source of truth for reports (`get.ts:80-83`, `GetQuestionJSON.tsx:65-82`)?
5. Whether `isActive` should hide a question. Not read in the four loaders read here.
6. Do admins edit labels that are also translated (`translateFormSchema`, `get.ts:121`)? How are translations kept in step?
7. Is `/api/admin/question-structure` dead? Only `codemaps/backend.md` in the repo mentions it.
8. How do existing entries behave after an option id is renamed or removed (entry shape is owned by assessment docs)?
9. Whether multiple year keys can exist inside one context for a form version, since the builder, save and clone each pick a year key differently (`VisualBuilder.tsx:199`, `route.ts:154`, `bulk-clone/route.ts:86`).
10. Real contents of `emission_factor_values.units_json` and `formSchema.fields` for each question are opaque here (`_platform/json-shapes.md:268`).

## remove

### Open questions ([remove.md#open-questions](remove.md#open-questions))

1. Does monitoring use the test response? External monitoring outside the repository cannot be checked from source; no in-repo caller exists. (src/app/api/test/route.ts:5)
2. Closed: the Action AI demo and the fictional report preview page no longer exist on main-dev, so their acceptance-testing use is moot.
3. Does anything outside the repository still link to `/experimental/kpi-monitoring`? Not knowable from source.

## reports

### Decide ([reports.md#edge-cases-and-quirks](reports.md#edge-cases-and-quirks))

1. DECIDE: the deck's cover, closing slide, footers, the client-ready PDF's cover, footer and closing slide, and the GHG PDF footer carry fixed Growlity branding, addresses and a hard-coded copyright year (2026), whatever the organization. `src/server/pptx/generate-ghg-client-ready-pptx.ts:2556`, `src/server/pdf/generate-ghg-client-ready-pdf.ts:312`, `src/server/pdf/generate-ghg-client-ready-pdf.ts:1276`, `src/server/pdf/generate-pdfkit-report.ts:547`
2. DECIDE: deck and client-ready PDF text such as the introduction, pillars, methodology and "Third-Party Assurance & Audit Ready" is fixed English, not translated and not tied to the data, while the Word report is translated; the PDF methodology slide (four cards) differs from the PPTX one (five cards). `src/server/pptx/generate-ghg-client-ready-pptx.ts:386`, `src/server/pptx/generate-ghg-client-ready-pptx.ts:2686`, `src/server/pdf/generate-ghg-client-ready-pdf.ts:390`, `src/server/pdf/generate-ghg-client-ready-pdf.ts:1208`
3. DECIDE: start/end parsing differs between `/api/report/export` (any date string) and generate/Excel (yyyy-MM-dd only). `src/app/api/(user)/report/export/route.tsx:29`, `src/app/api/(user)/report/generate/route.tsx:42`
4. DECIDE: dashboard capture forwards the user's session cookies to a headless browser. `src/app/api/export-dashboard-pdf/route.ts:23`
5. DECIDE: the client-ready PDF runs without the 295 s deadline and abort signal that the Word flow has; it relies on the 300 s route maximum, the 120 s print limit per chunk and one retry. `src/app/api/(user)/report/client-ready/generate/route.ts:216`, `src/server/pdf/generate-ghg-client-ready-pdf.ts:2312`, `src/server/pdf/generate-ghg-client-ready-pdf.ts:2319`
6. DECIDE: the hub hides KPI and decarbonisation cards outside dev/local. `src/app/(user)/reports/ReportsDashboardClient.tsx:140`, `src/app/(user)/reports/ReportsDashboardClient.tsx:141`

### Open questions ([reports.md#open-questions](reports.md#open-questions))

1. Does any screen call `/api/report/export`? Only the route and its permission tests were found. `src/app/api/(user)/report/export/route.tsx:57`
2. Per-locale label text of the client-ready Word and the ESG Word (translated at run time by AI) is not enumerated; only the English source labels are. `src/server/ai/ghg-word-report/labels.ts:2`
3. The text of the Word narratives and the cover image content (title wording, layout) depend on AI providers and the cover generator, which were not read in full. `src/server/docx/ghgClientReadyCover.ts:1`
4. Are ESG Word objects intended to survive indefinitely? No schedule removes `<env>/reports/…`. `src/utils/r2-storage.ts:99`
5. Several routes return error responses without HTTP status via `commonResponse`; confirm the default status. `src/app/api/ESG_Data_Management/v1/report/route.ts:10`
6. The GHG report is the only Excel export of emissions data in this hub. Other workbook writers exist and belong to other modules, not read here: the assessment download, the emission-factor import template, the supplier import template and the audit log export. `src/app/api/(user)/assessment/download/route.tsx:1`, `src/app/api/admin/emission-factors/template/route.ts:1`, `src/app/(user)/supplier-assessment/suppliers/import/supplierTemplate.ts:1`, `src/models/log-models/exportAuditLogs.ts:1`
7. Wording of the empty and error states of the report pages themselves (tables with no data) is not captured; only the hub and the locked-report label are.
8. Is the English-only, Growlity-branded PDF deck intended to stay different from the translated Word report, given both are offered as "client-ready" summaries? `src/server/pdf/generate-ghg-client-ready-pdf.ts:2268`

## resources

### Decide ([resources.md#edge-cases-and-quirks](resources.md#edge-cases-and-quirks))

1. Size limit text conflict | Rule is 50 MiB; the server message says 10 MB | `src/config.tsx:701`, `src/translate/index.ts:143` | DECIDE which limit is intended
2. Same-day duplicate names overwrite | Key uses user id, base name and date only | `src/utils/r2-storage.ts:215` | DECIDE: keep or make unique
3. Email sent after the row is saved | A failing lookup or mail step returns an error although the request was stored | `src/app/api/(user)/help/insert/route.tsx:55`-`src/app/api/(user)/help/insert/route.tsx:82` | DECIDE: report partial success
4. sort_order ignored | String sort_order columns exist; reads apply no ordering, so display order is database default | `src/db/db-types.ts:2422`, `src/db/db-types.ts:2432`, `src/models/resource-models/GetResourcesCategory.tsx:18`-`src/models/resource-models/GetResourcesCategory.tsx:33` | DECIDE: order by sort_order (numeric)
5. Raw HTML rendering | FAQ description injected as HTML | `src/app/(user)/resources/[...slug]/ResourceContent.tsx:48` | DECIDE: trusted-content rule or sanitise
6. No link to `/resources` for clients | Reachable by URL only from outside the resources screens | `src/components/layouts/UserLayout.tsx:642` | DECIDE
7. Traversal check before decoding | `..` is tested on the raw key, the decoded key is used for lookup | `src/app/file/[...slug]/page.tsx:34`, `src/app/file/[...slug]/page.tsx:40` | DECIDE: re-check after decode

### Open questions ([resources.md#open-questions](resources.md#open-questions))

1. Who writes resource rows (type, category, FAQ)? No code or script in the repository inserts into the three resource tables; only the read model references them (`src/models/resource-models/GetResourcesCategory.tsx:8`-`src/models/resource-models/GetResourcesCategory.tsx:33`).
2. Where do staff read submitted help requests? `contact_us` is written only at `src/app/api/(user)/help/insert/route.tsx:56` and nothing reads it; the email and database are the only trail.
3. Is `/api/help/insert` meant to be public? Same question as `_platform/multi-tenancy.md:79`.
4. Platform auth summary cites `src/lib/admin-access/routes.ts:35` and `src/lib/feature-access/routes.ts:132` for the resources guard; the file shows no resources entry at those lines (`src/lib/admin-access/routes.ts:34`-`src/lib/admin-access/routes.ts:41`). The guard actually lives in `src/app/admin/resources/layout.tsx:4`. Correct that doc.
5. Which staff roles should hold `resources.view`? Defaults grant it to Super Admin only (`src/types/admin-access.ts:52`-`src/types/admin-access.ts:75`); per-user grants exist (`src/models/user-models/AdminAccess.ts:85`-`src/models/user-models/AdminAccess.ts:89`) but which users hold it needs the database.
6. Resource section names beyond guidance, education and faq: the menu is hard-coded to three (`src/app/(user)/resources/ResourceSideNav.tsx:17`, `src/app/(user)/resources/ResourceSideNav.tsx:44`, `src/app/(user)/resources/ResourceSideNav.tsx:62`); the table allows any name.
7. (Closed) A failed Contact Us send surfaces to the caller: a non-OK ZeptoMail response throws (`src/utils/send-mail.tsx:474`-`src/utils/send-mail.tsx:485`), as does a missing API token (`src/utils/send-mail.tsx:228`-`src/utils/send-mail.tsx:230`). The route's catch then returns an error although the row is already saved (`src/app/api/(user)/help/insert/route.tsx:77`-`src/app/api/(user)/help/insert/route.tsx:82`).
8. (Closed) Content type is wrong for attachments: see Operations step 2 and Edge cases.
9. The hint under the Attachment field and the MIME list differ in detail (hint lists extensions; list includes `image/jpg`, `application/vnd.ms-powerpoint`) (`src/messages/en/common.json:203`, `src/config.tsx:690`-`src/config.tsx:700`).

## score

### Decide ([score.md#edge-cases-and-quirks](score.md#edge-cases-and-quirks))

1. Preview needs status `ready_for_publish` but publish accepts `in_review` too, so preview is not mandatory. KEEP flexibility, DECIDE whether preview must be required.
2. Two publish paths exist: the status route publishes the assessment without a report or PDF; the report route does both. FIX or DECIDE which is canonical.
3. Update period/types leaves entries of removed pillars and old scores. DECIDE.
4. Preview and generation are fire-and-forget; a failure is only logged and the UI cannot tell (`preview/route.tsx:148-164`). DECIDE.
5. Entry insert never validates that `answer` is an option of that question. DECIDE.
6. PDF maximums 600/600/300/1500 are hard-coded (`EsgScorePdfRenderer.tsx:193`, `:676`) and the worked example 780 of 1500 is fixed text; a catalogue change silently invalidates them. DECIDE (derive from catalogue or keep).
7. The Growlity column of the option table prints the option's own score for every row (`:416`), so the page does not show a distinct Growlity score. KEEP as design, DECIDE if intended.
8. `organization_observation` and `organization_recommendation` are collected on review but never appear in the PDF. DECIDE.

### Open questions ([score.md#open-questions](score.md#open-questions))

1. Where `is_admin_submit` is set; it is read at `ESGAssessmentList.tsx:363` but not in any route read here, so the `ready_for_publish` transition is unclear. No route in the files read sets `ready_for_publish`.
2. Is `esg_assessment.user_progress` / `system_progress` still used? Not written in the routes read.
3. Allowed values and ordering of `esg_type` and `sub_type` are data, not code; catalogue content is in `catalog/` (not covered here).
4. Closed: no score-to-label mapping exists; labels are assigned by option position in the PDF (`EsgScorePdfRenderer.tsx:384-390`) and colours by `src/config.tsx:281-288`.
5. Closed: the renderer applies only the pillar rounding and clamping described under Calculations. Remaining: the numeric ranges in the scoring-mechanism text (`mechanism.envRange` and others) live in locale messages from `getEsgReportMessages`, which were not read.
6. Whether `esg_assessment.report_url` is used (column exists, `_platform/data-model.md:1581`).
7. How `/api/pdf/generate` handles the preview request (belongs to reports module).

## sites

### Decide ([sites.md#edge-cases-and-quirks](sites.md#edge-cases-and-quirks))

1. DECIDE: org-side permission on create, edit and delete only denies the names `super_admin`, `admin`, `admin_user` when no staff context exists, so owner, manager and user pass the route and rely on the proxy and UI. `src/app/api/(admin)/site/insert/route.tsx:19`, `_platform/auth-and-permissions.md:123`.
2. DECIDE: facility-area writes need only site access, so any assigned user can change a value that feeds area-based intensity, without audit. `src/app/api/site/update-facility-area/route.ts:41`.
3. DECIDE: lowering a limit below the live count blocks the whole org at the lock gate until the Org Admin locks the extra sites; only the lock route resolves it. `src/app/(user)/layout.tsx:103`, `lock/route.tsx:74`.
4. DECIDE: rollup rebuild after delete runs inline and can slow the response for many years; after lock and unlock it is deferred. `delete/route.tsx:196`, `lock/route.tsx:116`.
5. DECIDE: completion percent divides by all `questions` rows of the scope regardless of org or framework settings, and counts distinct codes across two entry tables. `GetSites.tsx:44`.
6. DECIDE: `/api/site/get` and `/api/site/update-facility-area` have no caller in the application; the dashboard writes area through the intensity routes. Keep, remove or wire them. `src/app/api/site/get/route.ts:8`, `src/app/api/org-intensity-metrics/update/route.ts:43`.
7. DECIDE: a Growlity lock can bring an org below its limit; only Org Admin locks are limited. `lock/route.tsx:75`.
8. DECIDE: unlocking a site with approvals off deletes that site's snapshots only when an ESG answer became approved (`src/lib/maker-checker/setting.ts:59-61`), while the unlock route separately deletes the org rollup rows (site 0) every time (`unlock/route.tsx:89-93`). Switching approvals on deletes every snapshot of the organization, not only unlocked or changed sites (`setting.ts:33-35`).

### Open questions ([sites.md#open-questions](sites.md#open-questions))

1. Closed: the route messages are English only ("Site created successfully.", "Site updated successfully.", "Site deleted successfully.") from `src/translate/index.ts:171` to `:176`; there is no per-language text for them. Dialog toasts use separate keys (`settings.notifications.siteCreatedSuccess`, `siteDeletedSuccess`, `sites.alerts.siteUpdated`), with other-language files only checked for `siteDeletedSuccess` (`src/messages/de/settings.json:115`).
2. How and where is `users.site_ids` rewritten when a site is deleted or locked? Not found in the site routes. Candidate owner: `permissions.md`.
3. Closed: a held delete of a locked site (`is_deleted` 2) is accepted at hold time; a held delete of a deleted site (1) is refused with 404 "Record not found". When the held delete is applied, the route has no live-only filter, so applying it to an already deleted site reruns the cascade. `src/lib/admin-approvals/changeTypes.ts:89`, `src/models/admin-models/ChangeRequests.ts:132`, `delete/route.tsx:79`.
4. Are `esg_reporting_aggregations` and the other site-keyed tables cleaned for deleted sites elsewhere? Only the not-locked predicate protects locked sites, and nothing in these routes hides deleted-site rows in those tables.
5. The migration list includes `facility_area_sqm` as a column comment mixed with `board_members` text. Is `board_members` removed? `_platform/data-model.md:953`, `_platform/data-model.md:962`.
6. Closed from source: a Growlity admin who is also Org Admin hits the org path on `/lock-sites` (no `org_id` in the body, role must be `org_admin`, site-limit rule, no approval) and the staff path from the Growlity site list (body `org_id`, one site, approval for non-Super). `lock/route.tsx:32` to `:35`. Not decided: what happens when a staff request that also has the role `org_admin` posts `org_id` itself; the staff path wins.
7. The edit dialog's wiping of `facility_area_sqm`: intended, because the area is now edited through the intensity dashboard, or a defect? `src/app/(user)/sites/UpdateSite.tsx:82`.
8. Does the settings list pass `canLock` and `isSettings` anywhere other than the Growlity admin page? Owned by `organizations.md`; the `/sites` page passes neither. `src/app/(user)/sites/page.tsx:47`.

## suppliers

### Decide ([suppliers.md#edge-cases-and-quirks](suppliers.md#edge-cases-and-quirks))

1. Q4 Route `accept-evidenced` fills all unreviewed shown answers from the self percent, not only evidenced ones. DECIDE (name vs behaviour).
2. Q5 `closeAction` closes the assessment without setting `reviewed_at`; `sendActions` can be called again in `action_plan_sent` for more questions. DECIDE.
3. Q7 `sa_org_suppliers.tier` is never set from the form or import. DECIDE.
4. Q8 The question column `refs` is no longer editable in the app. DECIDE.
5. Q11 Duplicate campaign name check follows database collation (case and trailing-space insensitive). DECIDE.
6. Q12 `getSupplierUser` takes the first login ordered by `users.id` when several exist. DECIDE.
7. Q16 On the environment dashboard `vc_pct_assessed` zero values are ignored for site submissions but counted for corporate disclosures, so the average mixes two rules (`supplier-env/route.ts:198,308-310`). DECIDE.
8. Q17 In validated mode a question the reviewer has not levelled scores 0 and is absent from gaps and `meetsRequired`, but still raises a red flag from the supplier's picked options (`src/lib/supplier-assessment/scoring.ts:225,232,241,270`). DECIDE.
9. Q19 A supplier who ticks only some pending clients on the welcome page keeps being redirected there until every pending client is consented (`src/models/supplier-models/SupplierPortal.ts:10-29`, `(portal)/layout.tsx:14-15`). DECIDE.

### Open questions ([suppliers.md#open-questions](suppliers.md#open-questions))

1. Shared components under `src/components/supplier-assessment/` (`QuestionForm`, `QuestionnaireBuilder`, `QuestionCard`, `QuestionFilters`, `QuestionImport`, `AnswerView`, `ScoreRing`, `ThemeBars`) are described from the schemas and routes they call, not read line by line. Exact field layout of the question form, builder and answer screen should be confirmed.
2. Who writes `sa_campaigns.translations` and `sa_actions.translations`? json-shapes.md says untraced; the code queues them through `queueTypedText`.
3. Can one supplier have several logins (`sa_supplier_users`)? Code takes the first.
4. Exact first fields of the send form beyond those listed.
5. Whether the Excel dropdown lists in both templates match the live category list.

## sync

### Decide ([sync.md#edge-cases-and-quirks](sync.md#edge-cases-and-quirks))

1. Existing articles are never refreshed; only new URLs are added. Edited posts stay stale until a full re-sync | `syncService.ts:40-45` | DECIDE
2. Documents are stored with file type "csv" and a `.txt` file name although they are plain text | `syncService.ts:74-75` | DECIDE
3. Scheduled route returns the error body without an HTTP error status on bad auth; manual route returns the check's status | `growlity-sync/route.ts:10`, `admin/growlity-sync/route.ts:14` | DECIDE
4. Scheduled runs write no audit record; manual runs do | `admin/growlity-sync/route.ts:25-33` | DECIDE
5. Writing mappings back to files never clears a value; empty DB values are ignored | `sync/route.ts:156-157`, `:163-164` | DECIDE
6. Save to DB does not validate the payload; the DB can hold rows with no file | `developer/mappings/route.ts:36-48` | DECIDE
7. Table is created and altered at request time instead of by migration; ALTER errors are swallowed | `sync/route.ts:47-59`, `route.ts:10-24` | DECIDE
8. Developer mapping edits change the ESG form and report screens only after the files are written and the app is rebuilt or redeployed (those read the JSON files). The KPI report reads `gri_mapping` straight from the table, so DB edits affect KPI output at once | `sync/route.ts:170`, `kpi-report-data-adapter.ts:461-478`, `:513-520` | DECIDE

### Open questions ([sync.md#open-questions](sync.md#open-questions))

1. Who is allowed to use the developer tools in production, and are they used at all today? Nothing in the repo shows the current user list.
2. (Closed) `/api/developer/*` is not gated: the cookie check is a `/developer` prefix test (`src/proxy.tsx:180`) and the admin and feature maps have no entry. See Actors.
3. (Partly closed) With `CRON_SECRET` unset the route accepts `Bearer undefined` (`growlity-sync/route.ts:9`). Whether production sets the variable is unknown.
4. Is loading all knowledge documents to filter by file name in the list route (`route.ts:56-58`) intentional for cross-organization admins only? Access is limited to `ai_settings.view`, but the permission's scope across organizations is defined in [_platform/auth-and-permissions.md](_platform/auth-and-permissions.md).
5. Can the "Sync to JSON Files" action work in the production deployment (file system writable)? Unknown.
6. (Closed) No code calls `logoutDeveloper`; the layout has no logout control (`layout.tsx:12-17`).
7. (Closed) Status flow is `processing` on insert, `active` after chunks are saved, `error` with a message on failure (`knowledgeStore.ts:254`, `:309-323`). Chunk size and embedding detail stay in [_platform/ai-features.md](_platform/ai-features.md).
8. Is the cron timezone UTC? `vercel.json` does not state it.
9. (Mostly closed) The store accepts only pdf, xlsx, xls, csv as file type (`knowledgeStore.ts:227`), which explains "csv" for text; the author's intent is not stated.

## translations

### Decide ([translations.md#edge-cases-and-quirks](translations.md#edge-cases-and-quirks))

1. DECIDE: `translateBatch` fallbacks are only English. `translateTexts` throws. The rebuild must choose one rule per content type.
2. DECIDE: `translate()` messages are English only, although the UI has 14 locales (`src/translate/index.ts:415`).
3. DECIDE: `unchanged` is a failure for materiality (`materiality-assessment/translation.ts:102`) and tolerated for supplier (`translation.ts:100,229,344`).
4. DECIDE: `zh` maps to `zh-CN` only inside two places (`translation-service.ts:186-188,325`). The action service has its own mapping, not read here.
5. DECIDE: lever translation reads return nothing when the lever tables or columns are missing, so Actions show English instead of failing. That hides an unapplied migration (`src/services/decarbonisation/localized-lever.service.ts:27-30`).
6. DECIDE: the KPI message loader catches every import error and returns English, so a broken locale file is silent, unlike `decarbonisation` in `request.ts` which throws (`src/i18n/kpiMonitoring.ts:8-12`, `src/i18n/request.ts:17-22`).

### Open questions ([translations.md#open-questions](translations.md#open-questions))

1. Who reads `ENABLE_I18N_V2`, and when did the cutover happen? (`translation-model.ts:38`)
2. Is the locale preference meant to be saved on the user (comment at `route.ts:27`)?
3. Which source order do the `translateLabels.ts` GHG labels use?
4. Do the offline catalog's keys collide across `ghg.json`, `sites.json` and `esg.json` in the real message files? Precedence is fixed, lowest first: `ghg.json` `excelHeaders`, `ghg.json` top-level, `sites.json` `form`, `esg.json` top-level (`schema-translator.ts:31-63`). Whether any key actually collides needs the message files compared.
5. Where is `ui_translations` seeded for `Q1-Q19` labels? Only the offline catalog was found.
6. Does every locale ship `src/messages/<locale>/kpiMonitoring.json`? Files were not compared; a missing one shows English.
7. Is `GOOGLE_TRANSLATE_GLOSSARY_ID` set in production? `translateBatch` sends it under location `global`, which `translateTexts` documents as rejected (`translation-service.ts:182,212-216,340-341`). If set, UI strings never translate.

## _platform/ai-features

### Decide ([_platform/ai-features.md#edge-cases-and-quirks](_platform/ai-features.md#edge-cases-and-quirks))

1. DECIDE: the sensitive-word screen is a plain substring match and blocks harmless queries. (src/services/assistant/dbMiddleware.ts:39)
2. DECIDE: the SHOW and DESCRIBE statements are allowed by the check but then wrapped in a subselect, which does not run. (src/services/assistant/securityScoping.ts:244, src/services/assistant/dbMiddleware.ts:66)
3. DECIDE: the Action generation models (`claude-haiku-5-5`, then `gpt-6-luna`) are constants, so changing a model needs a code change, while the assistant and the report text selector read environment settings. (src/services/decarbonisation/action-ai-provider.ts:6, src/services/decarbonisation/action-ai-provider.ts:7)
4. DECIDE: the preferred Action model is Claude but a failed Claude call silently moves to OpenAI, so the vendor that receives the consented data depends on availability. Both receive the same consent-filtered request. (src/services/decarbonisation/generation-orchestration.server.ts:104, src/services/decarbonisation/generation-orchestration.server.ts:111)

### Open questions ([_platform/ai-features.md#open-questions](_platform/ai-features.md#open-questions))

1. DECIDE whether global promotion should skip the organization evaluation gate. (src/app/api/assistant/status-check/route.ts:115)
2. DECIDE whether the post-training evaluation should call the candidate model. Today the judge scores stored original answers against corrected answers, the candidate is never called, and the gate cannot measure the new model. (src/services/assistant/evalRunner.ts:26, src/app/api/assistant/status-check/route.ts:119)
3. DECIDE whether any person other than an administrator may start an evaluation run for their own organization. (src/app/api/assistant/eval/run/route.ts:6)

## _platform/auth-and-permissions

### Decide ([_platform/auth-and-permissions.md#edge-cases-and-quirks](_platform/auth-and-permissions.md#edge-cases-and-quirks))

1. DECIDE: Super Admin-only routes are admitted by any staff context at the gate and rely on the operation. `src/proxy.tsx:60`.
2. DECIDE: subscription expiry is checked at sign-in using the request time against the stored date, and the session status check; an already signed-in user is only cut off by that status check. `src/lib/auth.ts:254`, `src/app/api/auth/session-status/route.ts:36`.
3. DECIDE: the custom-KPI site save checks for role super_admin, which is not a client role in the auth service; the old viewer role check is gone. `src/app/(user)/kpi-monitoring/insert-data/actions.ts:645`, `src/lib/auth.ts:393`.
4. DECIDE: every KPI action and page now admits only org_admin and raw admin, so the read-only branches for other roles in the KPI screens (`canManage` false) are unreachable for them. `src/app/(user)/kpi-monitoring/actions.ts:27`, `src/app/(user)/kpi-monitoring/my-kpis/[[...location]]/page.tsx:30`.
5. DECIDE: the KPI report page is listed only when the app environment is local or development, while its APIs and feature keys are live on every environment. `src/app/(user)/reports/kpi/[[...location]]/page.tsx:25`, `src/server/reports/kpi-roadmap/response.ts:64`.
6. DECIDE: the route map still lists the restore and sbti-readiness-summary sections under decarbonization.targets although their route handlers were deleted on main-dev. `src/lib/feature-access/routes.ts:124`.
7. DECIDE: emission factor and question builder writes need only the .view key, so Admin staff with view can change factors. `src/app/api/admin/emission-factor-values/[id]/route.ts:40`.

### Open questions ([_platform/auth-and-permissions.md#open-questions](_platform/auth-and-permissions.md#open-questions))

1. Is there any way for the user role to be created (the org form offers manager and owner only)? `src/app/api/(user)/org-users/insert/route.tsx:27`.
2. Do the shared user and site insert/update/delete routes reject owner, manager and user callers anywhere beyond the staff-name deny list? Not found in the routes read. `src/app/api/(admin)/user/insert/route.tsx:23`.
3. Who is the intended decider for change requests, and is Super Admin enforced inside the decision operation, since the gate only checks for a staff context? `src/lib/admin-access/routes.ts:43`.
4. Are the supplier portal operations guarded by role supplier everywhere? Only the password write was confirmed. `src/models/supplier-models/SupplierPortal.ts:54`.
5. (Closed) The role viewer is no longer referenced in the KPI code. `src/app/(user)/kpi-monitoring/insert-data/actions.ts:604`.
6. Why are some report and PDF routes limited to raw admin while the feature catalog lists client report keys? `src/app/api/(user)/report-pdf/route.tsx:9`, `src/lib/feature-access/catalog.ts:129`.
7. The matrix names the guard of each module from its entry routes and shared helpers; per-route variations inside large modules (materiality, suppliers, esg) were not enumerated route by route.
8. Should the KPI Monitoring screens stay limited to org_admin and raw admin, given the per-key states let a custom plan expose KPI to other roles that the client state filter then hides? `src/lib/feature-access/catalog.ts:325`, `src/app/(user)/kpi-monitoring/actions.ts:32`.
9. The decarbonisation route map lists restore, sbti-readiness-summary and baseline sections; the restore and sbti-readiness-summary handlers no longer exist on main-dev. Are those names dead? `src/lib/feature-access/routes.ts:124`.

## _platform/data-model

### Open questions ([_platform/data-model.md#open-questions](_platform/data-model.md#open-questions))

1. The committed `src/db/db-types.ts` on main-dev is behind the migrations. It has no interface for `kpi_scope_settings`, `kpi_tracking`, `kpi_custom`, `kpi_custom_values`, `kpi_monitoring_reports`, `decarbonisation_action_item_edits`, `decarbonisation_custom_actions`, the nine `ma_*` tables or `sa_translation_jobs`; it omits columns the migrations add (the `*_i18n` columns on `esg_questions` and `esg_options`, the supplier `translations` columns, `esg_site_snapshots.kpi_values`) and types the i18n columns of `questions` as plain strings; and it still declares tables that migrations dropped or renamed (the seven old KPI tables, `decarbonisation_target_baselines`, `decarbonisation_target_groups`). Which migrations ran in production is not decidable from the repository.
2. `questions.name`, `title`, `label` and `description` are JSON after `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql`, but the reader tolerates plain strings (`src/lib/db/i18n-sql.ts:30-35`) and the committed types say `string`; whether production still holds plain-text rows is not decidable from the repository.
3. JSON column shapes are documented only where a schema comment exists. For every other JSON column the shape must be taken from the module spec that owns the table.
4. Tables listed under apparent unused may still be read through raw SQL assembled from variables, by the assistant service, or by external tools; confirm with the owning team before treating any as removable.
5. Foreign keys exist only where a migration declares them. Many relationships are inferred from column names, so referential integrity in the live database is unverified.
6. The decarbonisation upgrade renames 13 legacy tables to `_retired_<name>_20261130` instead of dropping them (`migrations/2026_11_decarbonisation_upgrade_existing.sql:1282-1294`), and its header says to drop those copies in a later release. No migration in the folders drops them, so whether the renamed copies still exist in production is not decidable from the repository.
7. `migrations/2026_11_28_kpi_new_tables.sql` copies only active KPI rows (`is_deleted = 0`, and for actuals `is_superseded = 0`) into the four new tables and then drops the seven old ones (`:99-140`, `:181`). Superseded and deleted history, the per-KPI baseline and target rows (folded into `kpi_tracking.targets` JSON) and the `kpi_monitoring_horizons` rows (folded into `kpi_scope_settings.horizons` JSON) have no other home afterwards; whether production ran the migration is not decidable from the repository.
8. `kpi_custom_values.reporting_year_type` is an ENUM (`FY`, `CY`) and `kpi_custom.pillar` is lower-case (`environment`, `social`, `governance`); the copy lowercases the old value with `LOWER(pillar)` (`migrations/2026_11_28_kpi_new_tables.sql:134`).
9. `brsr_report_snapshots` is typed in `src/db/db-types.ts:363` but no migration creates it and no application code reads or writes it; whether it exists in production is unknown.
10. The two `ui_translations` tables (`ui_translations`, `ui_translations_v2`) and the two materiality families (`materiality_*`, `ma_*`) look like old and new generations; which family is live per feature is stated in the module specs, not in the schema.
11. Quoted names such as `logs` also occur as ordinary words; the code-access evidence for such short names should be read from the cited line.

## _platform/files-and-storage

### Open questions ([_platform/files-and-storage.md#open-questions](_platform/files-and-storage.md#open-questions))

1. DECIDE whether entry upload limits exist outside the handler and whether the GHG and ESG, help and cover uploads should get type and size checks, and whether uploads should wait until validation passes. (src/app/api/assessment/v2/insert/route.ts:45, src/app/api/(user)/help/insert/route.tsx:32)
2. DECIDE whether clearing or replacing an ESG reference should remove the object. (src/app/api/(user)/esg/entries/insert/route.tsx:193)
3. DECIDE whether knowledge registration should rely on declared file size and an unchecked key, and whether deleting a document should delete its object. (src/app/api/admin/knowledge/route.ts:74, src/services/assistant/knowledgeStore.ts:382)
4. DECIDE whether the file viewer, attachment redirect and organization image routes should require sign-in and organization match. The proxy matcher covers them but no rule was found that gates them. (src/proxy.tsx:210, src/lib/feature-access/routes.ts:172)
5. DECIDE whether the help request should take identity from the session.
6. DECIDE whether the temp cleanup should follow continuation tokens. (src/app/api/cleanup-pdfs/route.ts:25)

## _platform/glossary

### Open questions ([_platform/glossary.md#open-questions](_platform/glossary.md#open-questions))

1. Which historical context key encodings must remain readable (dot-joined, underscore-joined)?
2. The route resolver maps slugs such as `waste-generated-operations` to Q10, whose form is Business Travel (Air), and `business-travel` to Q11, whose form is Business Travel (Sea). The route layout uses this lookup to choose the form (`src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/layout.tsx:28`). Confirm whether navigation ever links Q6 to Q18 through these slugs, or only C1 to C15 and Q1 to Q5 (`src/utils/ghg-slug-resolver.ts:24`, `src/utils/ghg-slug-resolver.ts:25`, `src/utils/ghg-slug-resolver.ts:26`).
3. Titles and scope for Q6, Q7 and Q8 exist only in the `questions` table, not in the form configs. Confirm the stored values.
4. Q17 is Scope 2 in config but grouped under Scope 3 (DEFRA) in totals. Which one do reports use? See D7 in [calculation.md](calculation.md).
5. The factor clone dialog labels Q11 to Q18 differently from the forms (Land, Accommodation, WTT). Is it a display-only list (`src/components/admin/CloneEfModal.tsx:16`)?
6. Which C11 and C12 methodology set is canonical: the form values or the totals labels?

## _platform/json-shapes

### Open questions ([_platform/json-shapes.md#open-questions](_platform/json-shapes.md#open-questions))

1. `insert` spreads the whole calculator result into `entries.info` (`app/api/assessment/v2/insert/route.ts:190`) while `update` and `bulk-insert` store only named keys (`update/route.ts:182-191`, `bulk-insert/route.ts:315-323`). So an entry's `info` keys depend on which route last wrote it. **DECIDE** which set is canonical.
2. `login-logger.ts` writes `ip_check: data.ipCheck || ""` (`utils/login-logger.ts:21`), an empty string for a `JSON` column, while `lib/auth.ts:382` writes valid JSON. MySQL rejects `""` as JSON, so the logger path may fail or may be unused. **Unverified**.
3. `ma_assessments.group_weights` is stored (`assessments.ts:486`) and patched (`invitations.ts:189`), but scoring takes weights from a fixed tier table instead (`results.ts:75-77`). Whether the stored value is ever read is **unverified**.
4. `models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:287-295` stores structured values as JSON text inside `value_text`, then re-parses any string that merely starts with `{` or `[`. A plain text answer that begins with a bracket is re-interpreted as JSON, and a failed parse falls back to the raw string. **FIX candidate**, behaviour to confirm.
5. `entries.form_payload` is read by `app/api/assessment/v2/update/route.ts:145-148` as old data for the audit trail, but no such column is declared in `db-types.ts`. Probably a stale name. **Unverified**.
6. Supplier `grid_answers` keys are row ids as object keys (strings) while the typed shape says `Record<number, number>` (`Assessments.ts:106`). JSON object keys are always strings. Readers must convert.
7. The committed `src/db/db-types.ts` has no `kpi_tracking`, `kpi_custom`, `kpi_scope_settings` or `kpi_monitoring_reports` interface, yet the KPI code imports `KpiTracking` and `KpiCustom` from it (`services/kpi-monitoring/kpi-tracking-repository.ts:2`, `services/kpi-monitoring/kpi-custom-repository.ts:2`). The typings only exist after regeneration from a migrated database, so the JSON columns of those tables are cited from the DDL here.
8. `jsonLocale` returns a value that is not valid JSON unchanged (`lib/db/i18n-sql.ts:30-35`), and the committed types declare `questions.name`, `title`, `label` and `description` as plain `string`. Whether production still holds plain-text rows in those columns, or only locale-keyed objects after `migrations/2026_10_29_upgrade_and_seed_ghg_questions_i18n.sql`, is a data question (**open**).

## _platform/multi-tenancy

### Decide ([_platform/multi-tenancy.md#edge-cases-and-quirks](_platform/multi-tenancy.md#edge-cases-and-quirks))

1. Site assignment is a comma-separated string with sentinel values (`-1`, `NaN`, blank). DECIDE whether the rebuild keeps this representation. `src/utils/site-filter.ts:8`.
2. Impersonated sessions skip the inactive-user check, the deleted-organization check, the expiry check, the site-assignment rule and the live-site limit gate. KEEP for support access, DECIDE read-only enforcement beyond API paths. `src/app/(user)/layout.tsx:40`, `src/app/(user)/layout.tsx:45`, `src/app/(user)/layout.tsx:95`, `src/app/(user)/layout.tsx:99`, `src/app/(user)/layout.tsx:105`, `src/proxy.tsx:29`.
3. Raw role `admin` is sent away from user pages (`src/app/(user)/layout.tsx:25`) yet is treated as all-sites, feature-exempt and report-rebuild capable in API routes, and on main-dev also passes the KPI report routes and KPI Monitoring actions (`src/server/reports/kpi-roadmap/response.ts:70`, `src/app/(user)/kpi-monitoring/actions.ts:32`). DECIDE one staff authority model (T6, T7, E11).

### Open questions ([_platform/multi-tenancy.md#open-questions](_platform/multi-tenancy.md#open-questions))

1. Is `/api/(user)/help/insert` meant to be public? If so the organization and user fields should not be trusted either way (T1).
2. Is `/api/test-schema` still needed (T2)?
3. Do raw role `admin` routes outside `/api/admin` intentionally cross organizations? T7 and the site read in E11 suggest yes for reports, not confirmed for the rest.
4. Which routes outside the sampled set rely on `applySiteFilter` alone? The concordance cannot show multiline or indirect conditions, so a complete per-query audit is still open. The 22 ESG dashboard routes and the supplier-env dashboard add an org condition beside the filter; the model callers (`GetReport`, `GetReportSummary`, the GHG dashboard models, the decarbonisation GHG adapter) were not read.
5. Should site assignment be checked on the entry summary pages and the ESG report preview (T8, T9)?
6. The scan found 112 route files with database or model access and no recognized auth call. tenant-enforcement resolves this into the guarded classes and a short open list (Open surface section). Server action reachability, production `sql_mode` and per-environment secrets still need deployment knowledge and cannot be settled from source. Closed by source: whether `esg_options` carries per-organization text. It does not (T3).

## _platform/notifications

### Decide ([_platform/notifications.md#edge-cases-and-quirks](_platform/notifications.md#edge-cases-and-quirks))

1. DECIDE: Super-admin “read” overwrites the read time on repeat, while user “read” keeps the first. (src/models/admin-models/AdminNotifications.ts:111, src/lib/notifications/notificationRepository.ts:199)
2. DECIDE: Response and extension notifications never deduplicate by design of the timestamp key. (src/app/api/supplier-portal/actions/[ref]/respond/route.ts:71)

## _platform/tenant-enforcement

### Decide ([_platform/tenant-enforcement.md#edge-cases-and-quirks](_platform/tenant-enforcement.md#edge-cases-and-quirks))

1. Staff identity split between raw role and permission model (E11). DECIDE one. FIX: reject on create any role outside the client role list (E4).

### Open questions ([_platform/tenant-enforcement.md#open-questions](_platform/tenant-enforcement.md#open-questions))

1. Is `/api/developer/*` still used? Is anything in front of the deployment blocking it (E1)?
2. Are server action endpoints reachable without a UI session in the deployment (E2)?
3. Not read: `requireReportSession`, `getOrgAdmin`, `getSupplierUser`, the materiality survey token model. Confirm they enforce reference ownership.
4. Which `sql_mode` does production MySQL use (E3)?
5. Is the Users screen reachable by `manager` and `owner` roles (E4)?
6. Are `CRON_SECRET` and the BRSR secrets set in every environment (E5)?
7. The ORG-UNREVIEWED handlers need an individual query read. List is in the appendix.
8. Can a client-organization user with the stored role `admin` log in and act, and does anything outside the proxy and the E11 routes treat that role as staff (E4)?
