# Review: sync.md

Reviewer: independent, fresh. Selection method: every distinct factual claim in the Actors, Data, Operations, Edge cases and Removal sections was enumerated; the first 25 were read at source in D:/esgtech-main-dev (read only), with extra weight on authentication claims. No live requests. No secret values were read or copied (the fallback signing key and default credential exist at the cited lines; values are not recorded here).

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Manual route requires `ai_settings.view`, returns check status|src/app/api/admin/growlity-sync/route.ts:12-15, :51-54|CONFIRMED|
|2|Path map gives `ai_settings.view`|src/lib/admin-access/routes.ts:34-41|CONFIRMED|
|3|Cron route compares `Bearer <CRON_SECRET>`, no status on failure|src/app/api/growlity-sync/route.ts:8-11|CONFIRMED, gap: unset env accepts the text `Bearer undefined` (fixed), HTTP 500 via formatter default (src/utils/response-format.tsx:25-30)|
|4|Both routes have 300 s max duration|growlity-sync/route.ts:5, admin/growlity-sync/route.ts:9|CONFIRMED|
|5|`full-resync` body selects full run, bad body means incremental|admin/growlity-sync/route.ts:17-18|CONFIRMED|
|6|Audit record fields and summary text|admin/growlity-sync/route.ts:25-33|CONFIRMED|
|7|List route loads all docs, filters by `growlity-` prefix|admin/growlity-sync/route.ts:56-58; src/services/assistant/knowledgeStore.ts:345-380|CONFIRMED|
|8|Materiality skip by title, URL, content title|src/services/growlity/syncService.ts:30-60|CONFIRMED|
|9|Existing URL skipped unless status `error`|syncService.ts:40-45; knowledgeStore.ts:413-421|CONFIRMED|
|10|Text under 50 chars is an error|syncService.ts:48-52|CONFIRMED|
|11|Stored title, file name, type csv, size, created_by 0|syncService.ts:71-80|CONFIRMED|
|12|Retry resets counts, skips existence check|syncService.ts:98-114, :122-180|CONFIRMED|
|13|`deleteGrowlityDocs` returns result-array length|knowledgeStore.ts:386-392|CONFIRMED|
|14|Four WordPress collections|src/services/growlity/scraper.ts:84-98|CONFIRMED|
|15|A failing source yields an empty list|scraper.ts:60-79, :130-133|CONTRADICTED in part: pages already read are kept; empty only if page 1 fails (fixed)|
|16|Cookie value, attributes, HMAC, fallback key exists|src/app/developer/login/actions.ts:9-15, :43-53|CONFIRMED|
|17|Proxy trusts cookie presence only|src/proxy.tsx:179-186|CONFIRMED; no code verifies the signature (grep)|
|18|Developer APIs have no auth|src/app/api/developer/mappings/route.ts, sync/route.ts|CONFIRMED; open question 2 closed: `/api/developer` fails the `/developer` prefix test and has no admin or feature map entry (fixed)|
|19|Default credential in script|scripts/create-developer.ts:5-7, :29|CONFIRMED; extras: printed to console, resets existing password, login placeholder hints the username (fixed)|
|20|`developer_users` not in generated types|src/db/db-types.ts (no match)|CONFIRMED|
|21|No application read of `developer_esg_mappings` outside the tools|src/services/kpi-monitoring/kpi-report-data-adapter.ts:400-424|CONTRADICTED: KPI report reads `gri_mapping` (fixed, removal candidate and quirk 17 corrected)|
|22|files-to-db and db-to-files rules|src/app/api/developer/mappings/sync/route.ts:61-177|CONFIRMED|
|23|Start-up ALTERs swallow errors|sync/route.ts:47-59|CONFIRMED, nuance: first failure skips the rest of its block (fixed)|
|24|Cron schedule `0 3 * * *`|vercel.json:23-26|CONFIRMED|
|25|`logoutDeveloper` has no caller|src/app/developer/login/actions.ts:62-65 and grep of src/|CONFIRMED (open question 6 closed)|

## Corrections applied to sync.md

1. Actors: developer APIs are unauthenticated, with the reason (prefix test, no map entry) and cites.
2. Actors and Operation 1: unset `CRON_SECRET` lets `Bearer undefined` through; other cron routes refuse when unset.
3. Data: `developer_esg_mappings` is in the generated types and is read by the KPI report and a one-off repoint script; ALTER nuance; migration column differences.
4. Operation 3: partial paging results kept; article fetch errors and status flow (processing, active, error) documented.
5. Edge cases 17 updated; 18 to 20 added (error rows accumulate, default credential extras, cron secret).
6. Removal candidates and consumers corrected for the KPI read.
7. Open questions 2, 6, 7 closed, 3 and 9 narrowed.

## Residual gaps

- Open question 1 (who uses the developer tools in production, and whether `developer_users` rows exist) needs the database.
- Cron timezone and whether production sets `CRON_SECRET` are deployment facts.
- Whether the WordPress API ends paging with an error rather than an empty page was not verified (no live requests).

## main-dev update (d4a35ffd2)

Source: D:/esgtech-maindev. Old tip for diffs: 344299c81. Drift list: 8 of 23 cited files changed.

### Claims re-verified against main-dev

- Content sync: `syncService.ts`, `scraper.ts`, both growlity-sync routes, `knowledgeStore.ts` and `vercel.json` are not in the drift list and show no diff, so Operations 1 to 5 and the cron `0 3 * * *` entry stand.
- `GrowlitySyncClient.tsx`, `developer/layout.tsx`, `developer/login/page.tsx`, `developer/mappings/page.tsx` and `AssessmentHeader.tsx` changed only in dark-mode classes and two `align="right"` props on header controls. No text, message, action or rule differs; citations stay valid.
- `proxy.tsx`: the developer cookie gate is at 180-187 and the matcher at 210-212 (both +1 from the earlier numbering); behaviour is the same (cookie presence only, `/api/developer/*` not covered).
- `developer_esg_mappings` consumers re-checked on main-dev: the API routes, the mappings page, the KPI report adapter and the section-split script.

### What changed

1. KPI report adapter was rewritten. The GRI mapping read moved to `kpi-report-data-adapter.ts:461-478` with the join at `:513-520`; it now runs only when the selection holds a catalogue (non-custom) KPI and matches on the definition's config file and schema field id. Data section, edge 17, removal candidates, consumers and sources updated.
2. The generated types now include `developer_users` (db-types.ts:815-820, 2395) and `developer_esg_mappings` (804-813, 2394, without the pillar, category and section columns the API adds). The earlier statement that `developer_users` is not in the types was wrong for main-dev and was corrected; open question 1 no longer says so.
3. Header now cites D:/esgtech-maindev.

### Removed or added

- Removed: the old KPI adapter line range 400-424; the "no match in db-types" claim.
- Added: nothing in the module's own directories (diff A rows under src/app/developer, src/app/api/developer, src/services/growlity: none). New scripts `scripts/i18n/apply-esg-translations.py` and `scripts/typecheck-decarbonisation.mjs` do not touch the mappings table (grep for `developer` in scripts shows only `create-developer.ts` and the migration runner).

### Gaps

- Open questions 1, 3, 5 and 8 need deployment facts or the database.
- The KPI adapter file was rewritten (about 40 percent of its imports changed); only the mapping read was re-verified here. The KPI spec owns the rest.
- `GrowlitySyncClient.tsx` line numbers were not re-read one by one since the diff shows only style changes with unchanged line counts.
