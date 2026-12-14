# Review: _platform/integrations.md

Method: python random.seed(20261207) sampled 15 table rows (integration and configuration rows pooled). Each cited line read in D:/esgtech-main-dev.

|#|Claim (spec line)|Citation|Verdict|
|---|---|---|---|
|1|IP-API lookup and reset mail (8)|src/lib/auth.ts:373, src/utils/get-ip-details.tsx:4, src/lib/auth.ts:156|Confirmed; lookup runs in a non-blocking post-sign-in task|
|2|Redis snapshot read/invalidate, DuckDB (15)|src/services/snapshot-service.ts:817, :835, src/services/duckdb-service.ts:14, src/app/api/admin/duckdb-visual/route.ts:120|Confirmed; DuckDB is in-memory|
|3|ESG data snapshot defaults and invalidation (18)|src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:672|Confirmed|
|4|Supplier translation, mail, R2 (23)|src/app/api/supplier-portal/files/[ref]/route.ts:16|Confirmed; signed URL lasts 300 seconds|
|5|Decarbonisation translation (24)|src/services/decarbonisation/action-translation.service.ts:498|Wrong: line is a comment. Call is the default dependency at :517. Fixed|
|6|AI_TEXT_MODEL (50)|src/server/ai/config.ts:4|Incomplete: default claude-haiku-5-5 missing. Fixed|
|7|AI_TEXT_PROVIDER (51)|src/server/ai/config.ts:4|Incomplete: default anthropic missing. Fixed|
|8|ANTHROPIC_API_KEY (52)|src/services/assistant/adapter.ts:101|Incomplete: alias of CLAUDE_API_KEY, report text path reads only CLAUDE_API_KEY (src/server/ai/providers/index.ts:10). Fixed|
|9|APP_ENV (54)|src/app/api/(admin)/organization/insert/route.tsx:185|Vague: it prefixes R2 logo keys, fallback NODE_ENV. Fixed|
|10|MAILTRAP_PORT (87)|src/utils/send-mail.tsx:95|Incomplete: default 587. Fixed|
|11|MAIL_DEV_OVERRIDE_TO (89)|src/config.tsx:717, src/utils/send-mail.tsx:86|Confirmed; overrides recipient outside production|
|12|NEXTAUTH_URL (94)|src/app/api/export-kpi-report-deck/route.ts:130|Confirmed; fallback after NEXT_PUBLIC_BASE_URL|
|13|PASSWORD (101)|src/config.tsx:705|Confirmed|
|14|SITE_HASH_SECRET (112)|src/utils/site-hash-encoder.ts:3|Incomplete: source contains a built-in fallback. Noted without value. Fixed|
|15|USER_NAME (115)|src/config.tsx:704|Incomplete: fallback for DB_USER_NAME. Fixed|

Also verified: mail transport split (src/utils/send-mail.tsx:91, :207, :450), Sentry init lines, GTM (src/app/layout.tsx:65), database pool (src/db/database.tsx:18), CHROMIUM_PACK_URL default (src/server/pdf/generator.ts:43), CLAUDE_MODEL fallback chain (src/services/assistant/providers/claudeProvider.ts:45).

## Corrections applied
- Row 24 citation changed to action-translation.service.ts:517.
- Defaults and aliases added for AI_TEXT_PROVIDER, AI_TEXT_MODEL, ANTHROPIC_API_KEY, CLAUDE_API_KEY, CLAUDE_MAX_CONTEXT_TOKENS, CLAUDE_MODEL, APP_ENV, MAILTRAP_PORT, USER_NAME, CHROMIUM_PACK_URL, SITE_HASH_SECRET.
- Missing names added: AUDIT_ARCHIVE_DATABASE_URL, DATABASE_URL, IS_PRODUCTION (script-only). RUN_DB_TESTS omitted as test-only.

## Residual
- Active providers and switches per deployment remain unknowable from source.
- SITE_HASH_SECRET built-in fallback is a security concern for the rebuild: DECIDE.

## main-dev update (d4a35ffd2)

Source now `D:/esgtech-maindev`. Drift list: 20 of 104 cited files (7 deleted).

Re-verified: every `path:line` in the table and every consumer in the configuration names table was checked against main-dev by file and line text. Line shifts fixed for `layout.tsx` (`:72`), `snapshot-service.ts` (`:832`, `:850`), `site-snapshot-cache.ts` (`:109`), `export-dashboard-pdf` (`:113`, `:114`, `:169`), the three ESG data models, both assistant providers, `action-translation.service.ts`, `organization/update/route.tsx`.

Changed: Decarbonisation row. Action generation runs on OpenAI or Claude by model name (`action-ai-provider.ts:6`, `:69`, `generation-orchestration.server.ts:96`, `:142`); the old recommendations and demo files are gone. KPI monitoring row. KPI values are stored on the snapshot row at save (`snapshot-service.ts:748-752`) and a missing row is compiled on read; the resolver no longer reads snapshots itself.

Removed: configuration names `ACTION_GENERATION_GROUP_CONCURRENCY`, `ACTION_GENERATION_MODEL`, `DECARBONISATION_ACTION_AI_DEMO_ENABLED`, `NEXTAUTH_URL`. Consumers moved for `NEXT_PUBLIC_BASE_URL` (`src/config.tsx:708`), `NODE_ENV`, `R2_BUCKET`, two decarbonisation names.

Added: `ACTION_AI_CHECK_MODEL`, `ACTION_GENERATION_CALL_CONCURRENCY`, `KPI_REPORT_REVISION`, `KPI_VALUES_REVISION`; a KPI reports R2 row. Names only; no values read.

Gaps: names that appear only in root `scripts/` (`GCP_PROJECT_ID`, `ACTION_FIXTURE_ENV`, `ESG_CATALOG_FIXTURE`, `ESG_VERIFY_LOCALE`) are left out, as before. Client-ready PDF on main-dev comes from `generateGhgClientReadyPdf`, not the Word conversion; other docs own that.
