# Review: factors.md

Reviewer: independent, fresh. Selection method: every distinct factual claim in the four requested focus areas (CEA boundary, source priority, admin operations, cache) was enumerated and the first 22 were read at source in D:/esgtech-main-dev (read only). Claims 1-15 are the logged sample, 16-22 are extra. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|CEA match: start not after entry month, end open or not before it, both inclusive|src/models/exceptional-emission-factors/get.ts:35-58|CONFIRMED|
|2|Lookup returns first row, no ordering|src/models/exceptional-emission-factors/get.ts:58|CONFIRMED|
|3|`getCEAFactorFromDb` hard-codes cea_fy, country_india, Q4|src/models/exceptional-emission-factors/get.ts:77-88|CONFIRMED|
|4|Injection needs country_india bucket, kwh unit with source map, month defaults to April|src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:89-109|CONFIRMED|
|5|Injected `cea` overwrites stored one; no row keeps stored|emission-factor-loader.ts:108-116|CONFIRMED|
|6|Bulk grouping by name, `cea` for active month group, `cea_N` others, worked example|emission-factor-loader.ts:118-157|CONFIRMED (example re-derived)|
|7|Injection only for Q4 and Q19|emission-factor-loader.ts:51|CONFIRMED|
|8|Source pick: requested, name/label match, first key, error|src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:681-745|CONFIRMED|
|9|Stored `emissionFactor` shortcut; key join; error messages|calculate-emission.ts:227-279|CONFIRMED|
|10|`getAvailableSources` month filter and EXIOBASE fallback|src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:210-285|CONFIRMED, details missing (fixed)|
|11|Shallow merge and closest earlier year copy|src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:80-98|CONFIRMED|
|12|Inline edit auto-fork|src/app/api/admin/emission-factor-values/[id]/route.ts:99-169|CONFIRMED, lost-edit case missing (fixed)|
|13|Bulk import validations and 422|src/app/api/admin/emission-factors/bulk-import/route.ts:36-95|CONFIRMED|
|14|Import concurrency check, schema upsert, full re-sync, cache clear, audit|bulk-import/route.ts:116-308|CONFIRMED, nuance added|
|15|Clone rules, rounding, upsert, cache|src/app/api/admin/emission-factors/bulk-clone/route.ts:48-222|CONFIRMED, two gaps (fixed)|
|16|LRU 60 MB, 30-day TTL, Redis 30-day, prefix scan 100|src/lib/cache/excel-template-cache.ts:6-13, :94-142|CONFIRMED|
|17|Redis falls back after "three failed retries"|excel-template-cache.ts:28-34|CONTRADICTED: stops on the third call, after two retries (fixed)|
|18|Template cache key `excel_v3_` never matches cleared prefix `excel_{q}_`|src/app/api/(user)/download-template/route.ts:33; bulk-import/route.ts:290|CONFIRMED|
|19|Create validations and unique error passthrough|src/app/api/(admin)/exceptional-factors/route.ts:89-150; src/models/exceptional-emission-factors/create.ts:31-57|CONFIRMED, gaps added|
|20|Update validations, no date-order check|src/models/exceptional-emission-factors/update.ts:61-78|CONFIRMED|
|21|Restore has no route|src/models/exceptional-emission-factors/delete.ts:32-42|CONTRADICTED: PUT accepts `isActive` (fixed)|
|22|Permission key mapping and 401/403 behaviour|src/lib/admin-access/routes.ts:23-24; src/models/user-models/AdminAccess.ts:92-114|CONFIRMED|

## Corrections applied to factors.md

1. Operation 3: if the target year exists but lacks the edited context, the UPDATE hits 0 rows; the edit is lost yet success is returned (route.ts:132-143). The prior-year read is outside the transaction (:105-110). Edge 5 updated.
2. Operation 9 and CEA: an end month without an end year is stored but treated as open-ended (route.ts:120-121, get.ts:48-55). Added HTTP status rule: `commonResponse` defaults errors to 500 (src/utils/response-format.tsx:30), so validation and duplicate errors return 500.
3. Operation 10 and Edge 13: `PUT isActive: true` re-activates a soft-deleted row (`[id]/route.ts:94`, update.ts:58).
4. Operation 15: Redis retry count corrected; L1 cache is per process; clear happens inside the transaction before commit and survives rollback; `clearAllCache` uses `flushdb` on the whole Redis DB.
5. Operation 6: server accepts any multiplier including NaN; clone reads only `formversions`, so unsynced inline edits are dropped and overwritten.
6. Operation 16: unit field detection and key exclusion; `hasMultipleSources` ignores `applicableMonths`; unknown month means no filter.
7. Operation 5: audit summary count is formatted `en-IN`.
8. Open question 1 closed from src/utils/response-format.tsx:30-43.

## Residual gaps

- Open question 3 (JSON key order in MySQL) needs a database, not answerable from source.
- src/app/admin/emission-factors/layout.tsx and the sidebar claim were not re-read.
- Golden data (open question 4) still required.

## main-dev update (d4a35ffd2)

Drift list: 8 of 62 cited files differ. No files were added or removed under `src/app/admin/emission-factors`, `src/components/admin`, `src/models/exceptional-emission-factors` or the factor models.

Re-verified against D:/esgtech-maindev:
- `CEAFactorsSection.tsx`, `EmissionFactorsTable.tsx`, `BulkEfImportModal.tsx`, `CloneEfModal.tsx`, `AdminLayout.tsx`: diffs read; every changed line is a dark-mode class swap with equal line counts, so all citations (including `AdminLayout.tsx:82`, which still gates on `emission_factors.view`) stay valid.
- `src/db/db-types.ts`: `EmissionFactorValues.question_code` now line 829 (was 1135), the `units_json` comment 831 (was 1137), `Formdefinitions` 1223-1232 (was 1536-1545), `Formversions` 1234-1241 (was 1547-1554). Field lists unchanged.
- `src/models/decarbonisation-models/action-source-evidence.server.ts`: factor read rewritten as a batch. Optional attributes are now at 145-154. CEA appending at 158-178, `includeCea` set at 328-330.
- `src/models/decarbonisation-models/action-operational-evidence.ts`: the month-window and `cea_N` matching is unchanged at 335-348; the diff only removed `reconcileActionCandidateActivity` and a supplemental-paths table (not cited here).

Changed in the spec: section 19 rewritten to describe the batch read (one query for all requested question-year pairs, prior-year fallback per pair, thrown versus logged failure, skipped invalid CEA rows, Scope 2 basis lookup). Three `db-types` citations, one source-evidence citation re-anchored.
Removed: nothing. Added: batch-read behaviour and the invalid-CEA-row skip.
Edge cases and open questions: unchanged.

Gaps: `readFactorRows` makes up to two extra queries per year with no exact rows; whether that matters for the rebuild was not assessed.
