# Review: question-builder.md

Reviewer: independent, fresh. Selection method: all distinct claims in the Actors, Operations, Calculations and Screens sections were numbered in document order and every second one was read at source in D:/esgtech-main-dev (read only), then the remainder were swept for the first 15 distinct picks plus 3 extras. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Page guard `question_builder.view`, 401 to `/login`, 403 to access-denied|src/app/admin/question-builder/layout.tsx:4; src/models/user-models/AdminAccess.ts:106-114|CONFIRMED|
|2|Default permissions: Admin has the key, Admin User does not, Super Admin has all|src/types/admin-access.ts:49-76; AdminAccess.ts:40-44|CONFIRMED|
|3|Impersonated session gives no staff context|AdminAccess.ts:59|CONFIRMED|
|4|Shared gate maps form-versions to the key, others to emission-factor and catch-all|src/lib/admin-access/routes.ts:23-25, :43|CONFIRMED, proxy behaviour missing (added)|
|5|GET: required params, 400/404, greatest validFromYear <= year, `isInherited`|src/app/api/admin/form-versions/route.ts:28-65|CONFIRMED|
|6|POST validations, no schema shape check|route.ts:82-96|CONFIRMED|
|7|Update keeps changelog, rewrites createdAt; insert changelog text|route.ts:107-123|CONFIRMED|
|8|Factor sync delete rule and year key pick|route.ts:128-161|CONFIRMED|
|9|Audit fields and summary|route.ts:197-210|CONFIRMED|
|10|Audit rules: no row on empty diff, 500 summary cut, 256 KB stub|src/models/log-models/recordAudit.ts:16-53; src/utils/audit-log.ts:5|CONFIRMED, redaction and stub shapes missing (added)|
|11|Cache prefix `excel_{code}_` then revalidate, results and 500 error|route.ts:214-223|CONFIRMED|
|12|Question-structure inputs, file path, commonResponse errors|src/app/api/admin/question-structure/route.tsx:13-59|CONFIRMED|
|13|Clone validation order and messages|src/app/api/admin/emission-factors/bulk-clone/route.ts:12-37|CONFIRMED|
|14|Clone multiplier default 1.0|bulk-clone/route.ts:51|CONTRADICTED in part: a `null` value gives Number(null) = 0 (fixed)|
|15|Each context key adds 1 to `totalClonedFactors`|bulk-clone/route.ts:87-101, :118|CONTRADICTED in part: current format counts only when the year entry is an object (fixed)|
|16|Clone rounding to 8 decimals, only numeric factors in current format, legacy converts strings|bulk-clone/route.ts:89-119|CONFIRMED|
|17|Clone upserts target schema and factor rows, deletes nothing, clears cache in loop|bulk-clone/route.ts:123-198|CONFIRMED|
|18|Clone audit and `simulate_error` rollback|bulk-clone/route.ts:201-221|CONFIRMED|
|19|Seed years, path, INSERT IGNORE, changelog|src/scripts/setup/seed-form-engine.ts:7-64|CONFIRMED, path was shorthand (fixed)|
|20|Option id generation, regeneration rule, auto-link of factor keys|src/app/admin/question-builder/VisualBuilder.tsx:70-183, :826-840|CONFIRMED, duplicate-add overwrite missing (added)|
|21|Factor edit filter, add unit defaults, silent blank name|VisualBuilder.tsx:222-272, :702|CONFIRMED, dialog filter and blank display of 0 missing (added)|
|22|Diff path rules and value display|src/app/admin/question-builder/page.tsx:17-83|CONFIRMED, primitive Added/Removed text missing (added)|
|23|Version consumption: DB schema first, GetQuestionJSON replaces factors|src/models/question-models/GetQuestionJSON.tsx:43-88|CONFIRMED|
|24|Clone modal multiplier fallback and toasts|src/components/admin/CloneEfModal.tsx:66-105|CONFIRMED|

## Corrections applied to question-builder.md

1. Actors: added the proxy layer (session cookie, staff context, `super_admin`-mapped paths pass for any staff, error shape differs) from src/proxy.tsx:40-71.
2. Save audit: added redaction, exact truncation stub shapes, `changed_fields` rule.
3. Clone: `null` multiplier becomes 0; `totalClonedFactors` counting differs per format.
4. Seed: full config path and sort rule.
5. Visual builder: duplicate option id overwrites an existing factor entry; options search box and editable id box; 0 factor displays blank; add-unit dialog input filter.
6. Screens: sub-line under "Dynamic Data & Emission Factors", HTTP-error load state, "Unable to generate" case, `Added`/`Removed` for primitives.

## Residual gaps

- Open questions 1, 3, 6, 8, 9, 10 need product or database knowledge, not answerable from source.
- `BulkEfImportModal` internals are owned by factors.md and were not re-read.
- AdminLayout.tsx:85-87 confirmed by search only (menu entry guarded by `can("question_builder.view")`).

## main-dev update (d4a35ffd2)

Drift list: 5 of 32 cited files differ. Diffs taken against the old branch tip 344299c81 (D:/esgtech-main-dev HEAD moved after a merge). No files were added or removed under `src/app/admin/question-builder` or `src/app/api/admin`.

Re-verified against D:/esgtech-maindev:
- `VisualBuilder.tsx` (78 lines), `page.tsx` (45 lines), `CloneEfModal.tsx` (21 lines), `AdminLayout.tsx` (1 line): every changed line contains only dark-mode or class-name changes, with equal line counts. All citations (`VisualBuilder.tsx:45-47,112-120,155-183,199,213,236-272,292-320,702,839,850-858`, `page.tsx:104,453-480`, `CloneEfModal.tsx:74-79`, `AdminLayout.tsx:85-87`) stay valid; behaviour unchanged.
- `src/proxy.tsx:40-71`: the admin-path gate is unchanged (401 without cookie, 401 without staff context, 403 without permission). Only the impersonation test changed, from `session.session.impersonatedBy` to the `is_impersonate` flag on the session user (`src/proxy.tsx:50-52`), which `src/lib/auth.ts:448` derives from the same value.

Changed in the spec: one sentence added to Actors and permissions on impersonated sessions.
Removed: nothing. Added: the impersonation rule.
Edge cases and open questions: unchanged.

Gaps: `src/lib/auth.ts` was read only at line 448.
