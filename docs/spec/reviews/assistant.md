# Review: assistant.md

Reviewer: independent, fresh. Selection method: every distinct factual claim was listed per operation; claims about writes and data reads were all checked (the focus requested), then a spread across chat, feedback, corrections, knowledge, eval, fine-tune and status-check. 22 claims were read at source in D:/esgtech-main-dev (read only). Claims 1-15 are the logged sample, 16-22 are extra. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Chat re-loads the user row; missing, deleted or other-org row gives "Unauthorized or account deactivated"|src/app/api/assistant/chat/route.ts:103-119|CONFIRMED|
|2|`assistant.site_scoping_v2` result is discarded|src/app/api/assistant/chat/route.ts:122|CONFIRMED|
|3|Chat writes: session upsert and user message before generation, assistant message after stream; save failures ignored|src/app/api/assistant/chat/route.ts:206-227,322-334|CONFIRMED|
|4|Stream is always used (`\|\| true`), errors sent as content then `[DONE]`, error text not saved|src/app/api/assistant/chat/route.ts:296,337-347|CONFIRMED|
|5|Scoping: admin, org_admin, is_super_admin = org-wide; others get positive site ids; corporate access only for org admin|src/utils/site-filter.ts:3-13; src/services/assistant/securityScoping.ts:62-95|CONFIRMED|
|6|SQL tool writes nothing itself: sensitive keyword screen (11 words), comment and `;` rejection, SELECT/WITH/SHOW/DESCRIBE prefix, forbidden patterns, allowlist rewrite, wrap with `MAX_EXECUTION_TIME(5000)` and `LIMIT 500`|src/services/assistant/dbMiddleware.ts:9-83; src/services/assistant/securityScoping.ts:210-374|CONFIRMED|
|7|Per-table predicates (entries approved only, sites, ESG, KPI, suppliers, decarbonisation, admin-only tables)|src/services/assistant/securityScoping.ts:117-177|CONFIRMED|
|8|Only `query_database` is in the tool list; `get_pending_review_queue` defined but unused|src/services/assistant/providers/openaiProvider.ts:353-386|CONFIRMED|
|9|Module summary: five extractors, 800 ms race, empty result on timeout|src/services/assistant/contextExtractors/index.ts:15-37|CONFIRMED|
|10|Corrections retrieval: global plus own org, top 3, score above 0.7, `usage_count` +1, no embedding means skipped|src/services/assistant/correctionStore.ts:61-126|CONFIRMED|
|11|Knowledge retrieval: top 8, above 0.55, title boost max 0.15, materiality excluded|src/services/assistant/knowledgeStore.ts:141-217|CONFIRMED|
|12|Chunking rules and the "text after last terminator is lost" quirk|src/services/assistant/knowledgeStore.ts:81-112|CONFIRMED, two gaps added (fixed)|
|13|Feedback: writes rating, correction only for thumbs-down with text, pair for thumbs-up, auto-trigger at 5|src/app/api/assistant/feedback/route.ts:46-91; src/services/assistant/fineTuneTrigger.ts:133-161|CONFIRMED|
|14|Fine-tune job: needs 10 examples, placeholder id, pre-eval for org jobs, rejected text unused, model `gpt-4o-mini-2024-07-18`|src/services/assistant/fineTuneTrigger.ts:38-131|CONFIRMED|
|15|Status check marks job succeeded before post-eval; promotion test; `updated` list|src/app/api/assistant/status-check/route.ts:8-162|CONFIRMED, `updated` meaning missing (fixed)|
|16|Eval: 20 newest corrections, judge scores clamped, averages rounded to 4, three rows stored; org 0 means all orgs|src/services/assistant/evalRunner.ts:47-106|CONFIRMED|
|17|Promotion fails when a metric is below baseline minus 0.01; no baseline needs 0.5 each|src/app/api/assistant/status-check/route.ts:49-96|CONFIRMED|
|18|Corrections API: page and size clamps, own-org scope, promote and delete with audit, no existence check|src/app/api/assistant/corrections/route.ts:23-109|CONFIRMED|
|19|Knowledge upload: 50 MB on caller size, audit after ingestion, delete with audit in a transaction|src/app/api/admin/knowledge/route.ts:62-182|CONFIRMED, two quirks added (fixed)|
|20|Sessions: GET limited to 100, org and user filtered; DELETE success whether or not a row matched|src/app/api/assistant/chat/sessions/route.ts:13-94|CONFIRMED|
|21|Proxy applies the `ai_assistant` gate to the staff routes (open question 2)|src/lib/feature-access/routes.ts:139-140; src/proxy.tsx:73,161-175|ANSWERED: yes, unless session role is `admin` (fixed)|
|22|Admin permission mapping for knowledge, growlity-sync, corrections, fine-tune, eval, status-check|src/lib/admin-access/routes.ts:34-40|CONFIRMED|

Data-write inventory (focus): every insert, update and delete under src/services/assistant and src/models/assistant was listed. Writes are: chat sessions and messages, feedback columns, corrections (insert, usage count, promote, delete), preference pairs, knowledge docs and chunks, fine-tuning jobs, eval results, active models. No assistant path writes entries, sites, ESG, KPI, supplier or decarbonisation data. The model's only tool reads through the wrapped SELECT. The spec statement "reads data only; no tool writes business data" is CONFIRMED.

Data-read inventory (focus): the table list in the spec matches buildWrapperMap (src/services/assistant/securityScoping.ts:117-177). The pre-computed summary reads the same families without the approved-only rule when maker-checker is off, as the spec says.

## Corrections applied to assistant.md

1. Actors table, feature gate row: the proxy checks the session user's own organization unless the session role is `admin` (src/proxy.tsx:161-175).
2. Open question 2 closed from source with citations (src/proxy.tsx:73,161,170,172).
3. Calculation C3: a long paragraph with no sentence terminator stays one chunk of any length; the joining space is not counted, so chunks can exceed 800 (src/services/assistant/knowledgeStore.ts:94,98-103).
4. Operation 10 status check: meaning of `updated` (failed, cancelled and every succeeded job), with src/app/api/assistant/status-check/route.ts:155,157.
5. Added two FIX quirks: document id found by file name and creator after insert (src/services/assistant/knowledgeStore.ts:260-267); audit written after ingestion so an audit failure returns an error for a stored document (src/app/api/admin/knowledge/route.ts:87,103).

## Residual gaps

- Open questions 4, 5, 6, 7, 8, 9, 11, 12 and 13 were not re-derived. They need the database mode, production configuration, or files not read (scraper, restrictRawQuery, ai-corrections page).
- Screens section (UI texts and layout) was not re-read at source; only the corrections and settings API behavior was.
- src/services/assistant/getDashboardContext.ts, the two provider prompt texts and the context extractors other than the GHG block were not re-read in full.

## main-dev update (d4a35ffd2)

Source: D:/esgtech-maindev. Old tip for diffs: 344299c81. Drift list: 20 of 76 cited files changed.

### Claims re-verified against main-dev

- All citations to the changed files were re-read or renumbered: `chat/route.ts` (+1 after line 107), `contextExtractors/index.ts`, `kpiContextExtractor.ts`, `decarbonisationContextExtractor.ts`, `claudeProvider.ts` and `openaiProvider.ts` (-1 or -2 after the KPI and decarbonisation schema edits), `securityScoping.ts` (-6 after the wrapper map, with the KPI and decarbonisation entries moved), `feature-access/routes.ts` (148, 149, 199), `feature-access/catalog.ts` (293), `proxy.tsx` (+1 after line 144), `UserLayout.tsx` (-32 after line 431), `db-types.ts` (five ai_* interface lines).
- Spot-checked 17 renumbered citations against source after the shift (route, providers, securityScoping, routes, layout): all land on the described line.
- Behaviour still true on main-dev: provider choice and default models, tool list (`query_database` only, `get_pending_review_queue` defined at openaiProvider.ts:371 but not registered at :384), Claude limits (6 rounds at :445, 4,096 output, 50,000 tool output), OpenAI has no round cap (:452), SQL guard rules, 500-row clamp, the table columns of all nine ai_* tables (db-types.ts:78-291), feature-gate and proxy behaviour for `/api/assistant/*`, `/detached-chat` popup behaviour (UserLayout.tsx:171-240, detached-chat/page.tsx:20-64).
- Admin screens (`AiSettingsClient`, `KnowledgeBaseClient`, `GrowlitySyncClient`, `CorrectionsClient`), `AIAssistantShell`, `ChatHistoryPanel`, `SubscriptionTab` and `detached-chat/page.tsx` only changed in dark-mode styling; no text, action or rule changed, line counts are unchanged, citations stay valid.

### What changed

1. Chat route now reads the user with `active = 1`, so an inactive account fails the reload with "Unauthorized or account deactivated" (route.ts:107). Operation 1 step 2 updated; open question 14 added.
2. Context summary: the single all-or-nothing 800 ms race became one 800 ms limit per extractor (index.ts:15-28). Operation 2 text and the edge case "all-or-nothing timer" rewritten (the timers are still never cleared).
3. KPI summary and SQL tables moved from `kpi_selections`, `kpi_targets`, `kpi_baselines`, `custom_kpi_definitions` to `kpi_tracking`, `kpi_custom`, `kpi_custom_values`. The summary now returns zeros for anyone who is not org-wide; the counts are all `kpi_tracking` rows and the summed length of the JSON `targets` column (kpiContextExtractor.ts:13-35). SQL: the three tables return rows only for org-wide users, otherwise `1=0` (securityScoping.ts:144-146).
4. Decarbonisation summary: only for role `org_admin` and with the `decarbonization` feature enabled; current target chosen by status ACTIVE first, then newest; count of selected items and annual reduction come from the Action plan reader instead of a sum of `reduction_tco2e` (decarbonisationContextExtractor.ts:10-37). Prompt line now reads "Action(s) selected in the current Target's active plan (annual reduction: ... tCO2e/year)".
5. Decarbonisation SQL tables are registered only for role `org_admin`; plan items also filter `deleted_at IS NULL` (securityScoping.ts:167-171). `decarbonisation_action_scenarios` is no longer allowed.
6. Both prompts: new KPI and decarbonisation table schemas, an "organization administrators only" mark, and a rule to prefer the summary's annual reduction (claudeProvider.ts:265-289, openaiProvider.ts:237-261).
7. Edge cases: the "summary blocks are organization-wide" DECIDE was narrowed and a new DECIDE records the two different role tests (KPI org-wide flag vs decarbonisation literal `org_admin`); the 800 ms FIX became a KEEP plus a smaller FIX; a FIX for the KPI count semantics was added.
8. Open question 12 partly closed; question 14 added.

### Removed or added

- Removed: `decarbonisation_action_scenarios`, `kpi_selections`, `kpi_targets`, `kpi_baselines`, `custom_kpi_definitions` as allowed tables; the `project_site_id` site rule; the per-site KPI predicate.
- Added: `kpi_custom`, `kpi_tracking`, `kpi_custom_values`, the org-admin-only decarbonisation registration, the `active` filter, per-extractor timers.
- No new non-route file in the assistant directories (diff A rows: none). `src/services/assistant/contextExtractors/types.ts` changed only to rename `totalReductionPotentialTco2e` to `annualReductionTco2e`.
- Tool writes: re-checked. The only tool is `query_database` (read only wrapped SELECT); no tool writes data. Writes are the chat, feedback, correction, knowledge, fine-tune and eval tables, as before.

### Gaps

- The database mode and whether the connection is read-only (open question 4) cannot be checked from files.
- `decarbonisation-models` plan reader and `buildReportActionPlan` were read only for what the summary takes from them (selected items, annual total); their own rules belong to the decarbonisation spec.
- `isFeatureEnabled` internals were not re-read; the summary uses it as "state is enabled".
