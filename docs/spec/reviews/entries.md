# Review log: entries.md

Reviewer: fresh independent pass. Selection method: the first claim in each section of the spec in reading order (permissions, data, validation, calculation, linked entries, skip, bulk insert, bulk delete, dates, client), plus every worked example factor of Q1-Q19, until 15 distinct claims were checked. No seed. Source root: D:/esgtech-main-dev (read only). Prefix `S` = `src/app/api/assessment/v2`, `E` = `src/app/(user)/sites/[siteId]/assessment/_form`.

## Claims checked

|#|Claim|Citation read|Verdict|
|---|---|---|---|
|1|Site access: admin/org_admin/super admin see all; others only listed sites; empty, `-1`, `NaN` none|src/utils/site-filter.ts:3, src/utils/site-filter.ts:15|Confirmed|
|2|Skipped rows hidden from the entry grid|E/server/get-entries.ts:68|Confirmed|
|3|Review lock messages and maker-checker-off bypass|src/models/entries-models/entryReviewLock.ts:12, :21, :36|Confirmed|
|4|Insert approval status `review` unless org_admin or maker-checker off|S/insert/route.ts:202|Confirmed|
|5|Validator `min` is commented out, `max` and `pattern` enforced|E/lib/form-engine/validators.ts:61, :68, :78|Confirmed|
|6|Bulk-insert validation order and messages|S/bulk-insert/route.ts:55-165|Confirmed; missing per-row `Form config not found for <year>-<month>` (:224)|
|7|Bulk DB failure gives `Entry insert failed` (cite :417)|S/bulk-insert/route.ts:495-510|Message right, citation wrong (417 is a comment). Now :495|
|8|Skip validation order, no date check, existing-row no-op|S/skip/route.ts:29-99|Confirmed; missing C-code table, methodology-blind check, raw error return|
|9|Energy GJ = kWh x 0.0036 only when unit is `kwh`|E/server/calculate-emission.ts:766-777|Confirmed|
|10|Common formula consumption x factor / 1000 (cite :313)|E/server/calculate-emission.ts:319|Citation wrong, now :319|
|11|Dispatch is case-sensitive; others throw|E/server/calculate-emission.ts:805-845|Wrong for C codes: default branch upper-cases and accepts any `C...` or 1-15. Fixed|
|12|Lowercase code returns no feature|src/lib/feature-access/catalog.ts:228|Wrong: code is upper-cased, `q1` and `c1` map. Fixed (also removes internal contradiction with quirk 25)|
|13|Bulk delete feature rules for Q4/Q17 and ordering|S/bulk-delete/route.ts:37-112|Confirmed|
|14|Month accepts names; year from 2015|src/utils/is-future-date.ts:10, :76|Confirmed; only full names, not `Mar`. Fixed|
|15|Client batch size 50, UUID importId, skip remark null|E/components/AssessmentFormDetailV2.tsx:354, :394, :401|Confirmed|
|16|Q10 total = consumption if present else passengers x distance|E/server/calculate-emission.ts:157-163|Confirmed|
|17|Q1-Q7, Q8, Q9, Q10-Q12, Q13, Q14, Q15, Q16, Q17, Q19 example factors (all 2026 JSON)|E/config/questions/2026/Q*.json emissionFactors|All numbers and arithmetic confirmed|

## Corrections applied to entries.md

1. Q18 had placeholder examples (0.03, 0.4, 0.2) not from the factor file and used shorthand citations. Rewrote with three real-factor examples (1.60568, 0.02779, 1.01203).
2. Q16 example 3 message was invented. Real message is `Please select a fuel type` (Q16.json:70).
3. Q19 example 3 had no numbers. Now Chad, 80,000 kWh, 0.62403, 49.9224.
4. Replaced every `.../` shorthand citation (Q1-Q19 JSON, calculate-ghg-emission.ts, the E1 page) with the full path. Removed the shorthand note.
5. Feature-key, dispatch and month-name text corrected (claims 11, 12, 14). Common formula cite 313 to 319.
6. Skip (E7): added C-code table, methodology-blind existence check, string comparison of month/year, `remark` column, raw error message.
7. Bulk insert (E8): added approval status rule, remark/file_url null, summary object on every outcome, per-row config error, Q17 silent failure, audit-failure path, no server row cap, corrected citation.

## Residual gaps

- C1-C15 have no three-example tables; the request covered Q only. Open question 7 stays.
- Q4 example 3 (CEA month not covered) depends on DB rows not in source.
- Whether the server treats the Q4/Q19 `source` field as required with a single source is unverified (hasMultipleSources runs client side).
- Line numbers cited elsewhere in the spec for routes other than those listed above were not each re-read.

## main-dev update (d4a35ffd2)

Drift list: 10 of 64 cited files differ. No module files were added or removed under the assessment pages, `src/app/api/(user)`, `src/app/api/assessment` or `src/models/entries-models`.

Re-verified against D:/esgtech-maindev:
- `MenuNav.tsx`, `AssessmentEntriesGridV2.tsx`, `AssessmentFooterV2.tsx`, `AssessmentFormDetailV2.tsx`, `FormEngine.tsx`, `AirportSelector.tsx`: diffs read in full; dark-mode class names only, no line shifts and no behaviour change. All citations kept.
- `src/lib/feature-access/catalog.ts`: question-to-feature rule moved down 9 lines, same mapping (Q1-Q19, C1-C15). Citations 227, 228, 232 became 236, 237, 241.
- `src/lib/feature-access/routes.ts`: `/api/download-template` gate to `ghg.bulk_import` is now line 152 (was 143); `/api/assessment/v2/bulk-insert` still maps to `ghg.bulk_import` (179). KPI and Decarbonisation route changes do not touch this module.
- `src/lib/feature-access/routeEnforcement.test.ts`: legacy delete and skip tests moved to 193 and 198.
- `src/lib/maker-checker/setting.ts`: `applyMakerCheckerToUnlockedSite` now at 51 (was 50). New behaviour: turning maker-checker on, or unlocking a site with it off, deletes the affected `esg_site_snapshots` when any ESG Data Management answer became approved (32-35, 59-61, 64-85).

Changed in the spec: four citations re-anchored (above), plus one new sentence on the snapshot deletion in Data (maker-checker flag).
Removed: nothing. Added: the snapshot-deletion side effect.
Edge cases and open questions re-checked: none closed or opened by the new code.

Gaps: other modified files in the assessment tree that this doc does not cite (`GhgProtocolSelector.tsx`, revision drawers, scope-summary and summary pages) were not read.

## Corrections found while building M4 (2026-12-15)

1. Quirk 12 is wrong. Update and delete read the entry through `workflowDb`, which carries the site-lock plugin (`src/db/database.tsx:45`, `src/lib/site-lock/plugin.ts:33-36`): a locked site's entries are hidden from those lookups too, so both answer `Entry not found`, like every other read. The rebuild keeps that (`Entry.objects.live()`).
2. E9 and quirk 15: the per-entry revision lookup also requires `is_deleted = 0` (`src/app/api/assessment/v2/revisions/[entryId]/route.ts:44-50`), so a deleted entry's history is reachable from neither endpoint, not "still reachable by id".
3. E3: update builds `new FormResolvers(formConfig, year)` with no context (`src/app/api/assessment/v2/update/route.ts:163`), so `isNewEntry` is always true there: Q10's airports are required on every edit, and `travel` (required when `isEditingHistoricalEntry`) never is. Old Q4 payloads without `source` and Q8 payloads without `loop` fail today's edit validation for the same reason (seen on golden rows).
4. E11 and the site list: `getGhgAssessmentEntryUrl` (the one-site landing) picks Q16, not Q6, for Scope 3 DEFRA (`src/lib/feature-access/routes.ts:20-27`); C1 carries `average_data_method`.
5. Site delete also soft-deletes the site's `entries` and `ghg_protocol_entries` and records their count as `before._meta.ghg_entries_deleted` (`src/app/api/(admin)/site/delete/route.tsx:142-181`). Unlock's catch-up audits each deleted rejected entry as `maker_checker_disabled_delete` with the detail appended to the summary, its Q17 children as `system` with "Its Q4 entry was rejected" (`src/lib/maker-checker/setting.ts:160-170`, `src/models/log-models/ghgAudit.ts:84-90`).
6. Bulk Q10 rows that get their distance from airports carry it in both `travel` and `consumption` (`<form>/components/BulkImportGrid.tsx:1804-1805`). Q10 uses `consumption` first (`<form>/server/calculate-emission.ts:156-169`), so such a row stores emission = distance x factor and ignores `no_of_passenger`. From code reading; today's behaviour, kept.
