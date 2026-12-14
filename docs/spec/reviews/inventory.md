# Review: inventory.md

Selection: `random.seed(20261212)`, `random.sample` of 15 rows from `tools/owners.json` (493 rows). Each cited line and, for APIs, the exported HTTP verbs were read in D:/esgtech-main-dev. No source scripts were run. `python tools/inventory.py --check` was run before and after the fix and printed `Verified 493`.

## Claims

| # | Claim | Citation | Verdict |
|---|---|---|---|
| 1 | materiality page `/admin/materiality-assessment/questions/new` | src/app/admin/materiality-assessment/questions/new/page.tsx:7 | Correct, default export |
| 2 | suppliers page `.../client-question-creation/[orgId]/import` | src/app/admin/supplier-assessment/client-question-creation/[orgId]/import/page.tsx:7 | Correct |
| 3 | score page `/admin/organization/esg/[sites]/assessment` | src/app/admin/organization/esg/[sites]/assessment/page.tsx:17 | Correct, owner score is reasonable |
| 4 | esg action file | src/app/(user)/ESG_Data_Management/actions/submit-validation-autofetch.ts:1 | Correct, `"use server"` |
| 5 | decarbonisation GET revisions | src/app/api/user/decarbonisation/targets/[id]/revisions/route.ts:7 | Correct |
| 6 | decarbonisation POST action-plan translations | src/app/api/user/decarbonisation/targets/[id]/action-plan/translations/route.ts:19 | Verb correct. Line 19 is `export const maxDuration`, not the handler (see gaps) |
| 7 | materiality page `/materiality-assessment/dashboard` | src/app/(user)/materiality-assessment/dashboard/page.tsx:3 | Correct |
| 8 | esg GET `/api/ESG_Data_Management/v1/schema` | src/app/api/ESG_Data_Management/v1/schema/route.ts:8 | Correct |
| 9 | suppliers GET `/api/esg-dashboard/environmental/supplier-env` | src/app/api/esg-dashboard/environmental/supplier-env/route.ts:8 | Correct |
| 10 | remove page `/sentry-example-page` | src/app/sentry-example-page/page.tsx:14 | Correct |
| 11 | materiality DELETE,GET,PATCH questions/[id] | src/app/api/admin/materiality-assessment/questions/[id]/route.ts:10 | Correct, all three exported |
| 12 | esg GET `/api/esg-dashboard/environmental/decarbonization` | src/app/api/esg-dashboard/environmental/decarbonization/route.ts:8 | Correct |
| 13 | suppliers PATCH admin questions/[ref] | src/app/api/admin/supplier-assessment/questions/[ref]/route.ts:7 | Correct |
| 14 | brsr POST `/api/brsr/upload` | src/app/api/brsr/upload/route.ts:10 | Correct |
| 15 | operations PATCH,PUT `/api/operational-metrics/update` | src/app/api/operational-metrics/update/route.ts:29 | Correct, both exported |

## Whole-inventory checks

- Method check: exported verbs (function, const and `export {}` forms) compared with the Method column for all 303 APIs. One difference: src/app/api/auth/[...all]/route.ts:4 exports `{ GET, POST }` by destructuring (`toNextJsHandler`). The manifest is right.
- Coverage: every `page.*`, `route.*` and `"use server"` file in src/ is in the manifest. The only omissions are `route.test.ts(x)` files, excluded on purpose.
- Multi-rule files: 90 files match more than one owner rule. Each was checked against its first-match owner. All are acceptable except the one below.

## Corrections applied

1. src/app/api/pdf/extract-text/route.ts:8 is a generic PDF upload-to-text endpoint (also used by src/app/api/assistant/chat/route.ts:12). The `files` rule already names `extract-text`, but the earlier `reports` rule matched `/pdf/` first. Fixed in tools/inventory.py by changing `/pdf/` to `/pdf/(?!extract-text)` in the reports rule. Regenerated tools/owners.json and inventory.md. The reports count is now 13 APIs and files is 3 APIs. Check passes (493).

## Residual gaps

- The Source line for a few APIs is the first `export` (for example `maxDuration` or `runtime`) and not the handler line.
- Table references are direct `selectFrom`/`insertInto`/`updateTable`/`deleteFrom`/join calls by literal name only. The file says so. The first-seen reference is kept per table, and src/scripts files appear (for example audit).
- Jobs and services registers (tools/jobs.md, tools/services.md) were not independently re-verified here.
