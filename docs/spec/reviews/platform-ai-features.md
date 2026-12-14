# Review: _platform/ai-features.md

Reviewer: fresh independent reviewer. Sources are in D:/esgtech-main-dev (read only). No live requests.

Selection method: the spec's checkable claims were numbered A1 to A28 in document order, plus OQ1 and OQ2 for the two open questions. Python `random.Random(20261207).sample` drew 15 of the 30 ids: A1, A3, A4, A5, A10, A11, A19, A21, A22, A23, A24, A25, A26, A28 and OQ2.

## Claims checked (15)

| # | Claim in spec | Source read | Verdict |
|---|---|---|---|
| A1 | The service rechecks the current user and organization against the account before building security context | src/app/api/assistant/chat/route.ts:103-119 selects the user by id and rejects a missing, deleted or org-mismatched row | Confirmed. Also: the `assistant.site_scoping_v2` flag is read at src/app/api/assistant/chat/route.ts:122 and its result is discarded. Maker-checker defaults to true on lookup failure (src/app/api/assistant/chat/route.ts:125-127). Neither was documented. |
| A3 | Context combines history, file content, corrections, knowledge chunks and module context | src/app/api/assistant/chat/route.ts:170-178, 258-294, 305-314 | Confirmed. Missing limits: 50 MB per file skip, 20,000 characters per file, 60,000 in total (src/app/api/assistant/chat/route.ts:30-32). Module context is dropped after 800 ms (src/services/assistant/contextExtractors/index.ts:15). History comes from the client body and is not reloaded from the database (src/app/api/assistant/chat/route.ts:161-168, 188-193). |
| A4 | Explicit OpenAI selection wins, otherwise a Claude or Anthropic credential selects Claude, else OpenAI | src/services/assistant/adapter.ts:97-105 | Confirmed. The explicit value is `AI_ASSISTANT_PROVIDER` equal to `openai`. |
| A5 | OpenAI defaults to gpt-5.4-mini and prefers an active organization model | src/services/assistant/providers/openaiProvider.ts:341-351, src/services/assistant/modelRegistry.ts:14-41 | Partly wrong. The default can be overridden by `OPENAI_MODEL`. The registry returns the organization's active model, then falls back to the global active model (src/services/assistant/modelRegistry.ts:26-35). A lookup error silently falls back to the default (src/services/assistant/providers/openaiProvider.ts:347). Corrected. |
| A10 | The query tool screens sensitive keywords | src/services/assistant/dbMiddleware.ts:9-21, 36-48 | Confirmed. The match is a substring test on the upper-cased query, so any text containing EMAIL, HASH, SALT, PHONE and so on is refused, including the column `contact_email` and string literals. Added. |
| A11 | The tool checks and rewrites table references against permitted sources | src/services/assistant/securityScoping.ts:98-180, 221-374 | Confirmed but incomplete. The rewrite wraps each table in a subquery with an organization, soft-delete, site and approval predicate. Entries and ESG submissions only show approved rows (src/services/assistant/securityScoping.ts:113-120, 127-135). Some tables are admin only (src/services/assistant/securityScoping.ts:170-177). Statements must start with SELECT, WITH, SHOW or DESCRIBE, with no `;`, comments or locking and file functions (src/services/assistant/securityScoping.ts:233-265). Added. |
| A19 | Fine-tuning targets gpt-4o-mini-2024-07-18 with question and corrected-answer pairs | src/services/assistant/fineTuneTrigger.ts:78-114 | Confirmed. Preference pairs also become training rows, using only the chosen text (src/services/assistant/fineTuneTrigger.ts:91-99). Limits are 200 corrections and 100 pairs, with at least 10 examples (src/services/assistant/fineTuneTrigger.ts:38-46). Added. |
| A21 | The shared text selector supports OpenAI and Anthropic, defaulting to claude-haiku-5-5 on Anthropic | src/server/ai/config.ts:4, src/server/ai/providers/index.ts:9-12, 19-22 | Confirmed. The Anthropic branch reads only `CLAUDE_API_KEY`, unlike the assistant, which also accepts `ANTHROPIC_API_KEY`. Unknown provider names throw. The test environment returns no model. Added. |
| A22 | Shared artwork defaults to OpenAI gpt-image-2.5-flare | src/server/ai/config.ts:5, src/server/ai/providers/index.ts:14-16 | Confirmed. Only the ESG cover uses the shared image model (src/server/ai/esg-word-report/coverArtwork.ts:35). The GHG and materiality covers hard-code the model and ignore `AI_IMAGE_MODEL` (src/server/docx/ghgClientReadyCover.ts:13, src/server/ai/materiality-word-report/coverArtwork.ts:4). Added. |
| A23 | The GHG narrative prompt prohibits deriving new totals or shares and treats names as evidence | src/server/ai/ghg-word-report/narratives.ts:832-845 | Confirmed. |
| A24 | Label translation requires the same keys, placeholders, digits and units and distinct directional wording | src/server/ai/ghg-word-report/translateLabels.ts:36-47 | Confirmed. Two attempts, per-key fallback to English, in-memory cache per language only when every key passed (src/server/ai/ghg-word-report/translateLabels.ts:78-111). Added. |
| A25 | ESG and materiality narratives use their own evidence and report language, names must not override instructions | src/server/ai/esg-word-report/narratives.ts:55-77, src/server/ai/materiality-word-report/narratives.ts:114-139 | Confirmed. Missing rule: any number not present in the evidence rejects the whole output and the report uses template text (src/server/ai/esg-word-report/narratives.ts:49-53, 83-87, src/server/ai/materiality-word-report/narratives.ts:101-110). Added. |
| A26 | The GHG cover uses gpt-6-luna to plan a prompt from organization classification and report text, then gpt-image-2.5-flare with the logo | src/server/docx/ghgClientReadyCover.ts:12-13, 140-178, 187-231 | Mostly confirmed. The brief carries the company name, report title, years, classification and logo, not report text. Failure throws a 503 `GhgWordCoverError` instead of falling back (src/server/docx/ghgClientReadyCover.ts:26-33, 245-246). Corrected. |
| A28 | Generation model takes precedence over the shared OpenAI model, then gpt-6-luna. Storage off. 12,000 tokens for planning and action level, otherwise 8,000 | src/services/decarbonisation/generation-orchestration.server.ts:82 | Confirmed. The model is `ACTION_GENERATION_MODEL`, then `OPENAI_MODEL`. |
| OQ2 | Does post-training evaluation measure the candidate's responses? | src/services/assistant/evalRunner.ts:20-45, 57-63, src/app/api/assistant/status-check/route.ts:118-124 | Answered: no. The judge scores each stored original answer against its corrected answer. The candidate model is never called. The judge model is `OPENAI_MODEL`. Pre and post runs score the same stored text, so the gate can only differ when corrections were added in between. |

## Additional findings (not in the 15)

* src/services/assistant/correctionStore.ts:55-148: the spec said correction storage can update an existing correction. `insertCorrection` only inserts. The update at src/services/assistant/correctionStore.ts:116-122 increments `usage_count` on retrieved corrections. Corrected.
* src/services/assistant/providers/openaiProvider.ts:373-386: a pending-review tool is defined but not registered, so the tool list is the query tool only.
* src/services/assistant/providers/claudeProvider.ts:135-318: the Claude prompt has no materiality quarantine paragraph and no deep-link fallback protocol. Those exist only in the OpenAI prompt (src/services/assistant/providers/openaiProvider.ts:274-307). Enforcement for both is the table allowlist.
* src/app/api/assistant/chat/route.ts:296: streaming is always on, the non-stream path is unreachable.
* src/app/api/assistant/chat/route.ts:337-344: a generation error message is streamed to the user as content.
* src/app/api/assistant/status-check/route.ts:98: the handler has no authentication or cron secret and `vercel.json` schedules only the weekly eval.
* src/app/api/assistant/eval/run/route.ts:6-18: only a signed-in check, no admin permission, unlike fine-tune and corrections.
* src/services/assistant/knowledgeStore.ts, src/services/assistant/correctionStore.ts and the knowledge, corrections and feedback routes had no coverage of retrieval thresholds, ingest limits, scopes, admin permission and audit.
* src/services/decarbonisation/action-recommendations.ts:217-264, 345-351: per-call timeout, retry, batching and response states were missing.

## Corrections applied to the spec

All of the above were written into _platform/ai-features.md: provider and model resolution, the full query boundary, the data sent to each provider, retrieval parameters, knowledge ingest, feedback loop, fine-tune thresholds, promotion rules, report call parameters and fallbacks, cover data boundaries, and decarbonisation call limits. OQ2 is closed. New quirks are listed under Edge cases and quirks.

## Residual gaps

* Prompt text itself is summarised by intent, not reproduced.
* The outcome of the unauthenticated status-check route depends on any platform-level protection not visible in the files read.
* Action translation uses a separate translation service, covered in _platform/integrations.md, not re-audited here.

## main-dev update (d4a35ffd2)

Source: D:/esgtech-maindev. Old tip for diffs: 344299c81. Drift list: 8 of 36 cited files changed (one deleted).

### Claims re-verified against main-dev

- Chat route, extractor index, both providers and securityScoping: every citation in the assistant sections was renumbered (route +1 after line 107; providers -1 or -2 after the schema edits; securityScoping -6 and moved entries) and spot-checked on source. Provider and model claims, Claude limits, OpenAI no round cap, the unregistered pending-review tool, and the query handling steps 1 to 5 are unchanged.
- Report authoring section: `src/server/ai/**`, `ghgClientReadyCover.ts` and the covers are not in the drift list and were not changed (diff shows no change in those paths).
- Retrieval, quality and model change table: knowledge, correction, evaluation, fine-tune and status-check files are not in the drift list; kept.

### What changed

1. Assistant conversation: the user lookup now requires `active = 1` (route.ts:107).
2. Module context: the 800 ms limit applies to each module, not the whole extraction (index.ts:15-28). KPI counts need an org-wide user and the decarbonisation block needs role `org_admin` plus the feature enabled.
3. Allowlist table: KPI row now `kpi_custom`, `kpi_tracking`, `kpi_custom_values`, org-wide only; the decarbonisation row is role `org_admin` only, plan items exclude soft-deleted rows, scenarios removed.
4. New prompt-boundary bullet for the changed KPI and decarbonisation schemas and the "prefer the summary" rule.
5. Decarbonisation section rewritten. `action-recommendations.ts` and `action-ai-demo.ts` are deleted; the five-minute cache, the 6,000-token cap, the 45 s deadline, the single retry at 5 s, the `OPENAI_MODEL` model choice and the "batches of four per call, one batch per call" rules no longer exist. Replaced by: a background run from the Action plan route (4 requests per 60 s per org and user, per-Target lock, 720 s run, continuation chain), consent and session checks inside the reader, freshness fingerprint and probe, Claude-first model (`claude-haiku-5-5`, fallback `gpt-6-luna`, both constants), per-call 150 s and 30 s idle limits, concurrency 6 (env, 1 to 8), retry rules (3, 2 or 1 attempts, 20 s cap), 12,000-token planning cap, batches of four (refrigerants one), halving and two attempts, compact wire form, and the new planning prompt intent. Source files: `action-ai-provider.ts` (new), `generation-orchestration.server.ts`, `generation-orchestration.ts`, `generation-wire-format.ts` (new), `generationPlanningPrompt.ts`, action-plan `route.ts`.
6. Writes: stated that generation is the one AI path that writes business data (server-side from validated output), while the model itself never writes; the assistant tools remain read only.
7. Edge cases: four items added (freshness re-check KEEP; constants for models DECIDE; Claude-to-OpenAI fallback DECIDE; local diagnostics KEEP).

### Removed or added

- Removed: all claims tied to `action-recommendations.ts` (consent-filtered context to OpenAI at 6,000 tokens, 45 s, NEEDS_DATA wording, response states available/partial/unavailable, cache key, 64 entries) and the `generation-orchestration.server.ts` claims about `generation model takes precedence` and the old retry counts.
- Added: Anthropic as a vendor for Action generation, consent categories, the fingerprint and probe, localized text from the model, the planning prompt rules.
- Data each feature reads and which tool writes: assistant chat reads scoped tables through `query_database` (read only) and the module summary; Action generation reads GHG entries, sites, organization sector fields, operational metrics, ESG and disclosure answers (the probe and reader) under consent categories and writes the Action plan through the route.

### Gaps

- The Action plan save paths (`recordDynamicActionGeneration` and the replace, continue functions) and the response states per candidate were not re-read; the decarbonisation spec owns them.
- Aggregate rules inside `generation-orchestration.ts` (about 800 lines) were read only for constants, batching and halving; validation rules for scenarios are not summarised here.
- The consent categories are named as the reader uses them; the consent screen and storage were not re-read.
- `src/server/ai/**` was not re-read since it is not in the drift list.
