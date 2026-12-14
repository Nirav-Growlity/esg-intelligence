# Entries (GHG assessment)

Field and option reference (every field id, label, allowed option, factor context key and unit per question): [question-catalog.md](question-catalog.md). This file holds behavior, rules, formulas and examples. Question titles in this file come from the 2026 form JSON; the live title, scope and order come from the `questions` table (not in source, see Open questions).

Path shorthand used in citations is avoided on purpose: every citation is a full `src/...:line` path.

## Purpose

Monthly, per-site capture of greenhouse-gas activity data and the tCO2e it produces. A user opens one question (Q1-Q19, or a GHG Protocol category C1-C15 with a methodology), picks a site and a calendar month, enters activity rows, and the server turns each row into an emission using a configured emission factor. Rows are saved, edited, deleted, skipped, bulk-imported, versioned in an audit trail, and optionally routed through an approval (maker-checker) step. Everything downstream (dashboards, reports, targets) reads these rows.

Two families exist:

|Family|Codes|Table|Form source|Calculation|
|---|---|---|---|---|
|DEFRA-style questions|Q1-Q19|`entries`|DB form schema, else JSON file|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:792`|
|GHG Protocol categories|C1-C15|`ghg_protocol_entries`|JSON per category and methodology|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:1038`|

A code is treated as GHG Protocol when it starts with `C` and is at most 3 characters (`src/app/api/assessment/v2/insert/route.ts:223`, `src/app/api/assessment/v2/update/route.ts:69`, `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:27`). Table columns: [_platform/data-model.md](_platform/data-model.md) (`entries`, `ghg_protocol_entries`).

## Actors and permissions

Source of truth for roles: [_platform/auth-and-permissions.md](_platform/auth-and-permissions.md) (row "entries (GHG)").

|Action|Who|Rule|Citation|
|---|---|---|---|
|View page / lists|Any signed-in user with the question's feature enabled and access to the site|Unsigned users redirect to `/login`; feature off or unknown question gives not found|`src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/page.tsx:36`, `src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/page.tsx:123`|
|Create, edit, delete, skip, bulk import|Same as view. Site access: admin, org_admin and super admin see all sites; others only the sites in their comma list; empty, `-1` or `NaN` means none|`userHasSiteAccess`|`src/utils/site-filter.ts:3`, `src/utils/site-filter.ts:15`|
|Approve / reject|Org admin only, in the approvals module|Not performed in this module. Entries module only sets the status to `review` or `approved` on save|`src/app/api/assessment/v2/insert/route.ts:202`|
|Bulk import|Additionally needs feature `ghg.bulk_import`|Server gate on bulk-insert; button state `hidden`, `locked` (click shows "Contact your administrator to enable Bulk Import"), `enabled`|`src/app/api/assessment/v2/bulk-insert/route.ts:77`, `src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFormDetailV2.tsx:174`, `src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFormDetailV2.tsx:537`|

Feature key per question: C1-C15 `ghg.scope3.protocol`; Q1-Q3 `ghg.scope1`; Q4-Q5 `ghg.scope2`; Q6-Q19 `ghg.scope3.defra`; anything else (including Q0 and Q20) returns no feature and every route answers "Feature unavailable" 403. The code is upper-cased first, so `q1` and `c1` do map to a feature (`src/lib/feature-access/catalog.ts:236`, `src/lib/feature-access/catalog.ts:237`, `src/lib/feature-access/catalog.ts:241`). Note Q17 and Q19 are in the `ghg.scope3.defra` bucket by number even though their form JSON says scope 2 (see Open questions).

Role is not otherwise checked on write routes. The only role test is `user.role !== "org_admin"` that decides the saved approval status (`src/app/api/assessment/v2/insert/route.ts:202`). A role such as `viewer` is not refused here (open question).

Staff impersonation: revision-history endpoints hide every change made while impersonating (`src/app/api/assessment/v2/revisions/[entryId]/route.ts:90`, `src/app/api/assessment/v2/revisions/question/route.ts:93`).

## Data

Entities: `entries` (Q-codes, parent link column `entries_parent_id`), `ghg_protocol_entries` (C-codes, no parent column: `src/app/api/assessment/v2/update/route.ts:83`), `questions` (code, scope, order, localized name/title/description/label), `formdefinitions` + `formversions` (DB form schema per code and valid-from year), `emission_factor_values` (factor per question code, year, context key), `exceptional_emission_factors` (CEA), `audit_logs` (history), `sites`, `users`. Full columns: [_platform/data-model.md](_platform/data-model.md).

Entry row fields written by this module:

|Column|Value written|Citation|
|---|---|---|
|org_id, org_code, site_id, site_code|From the site row loaded with the caller's org (never from the request)|`src/app/api/assessment/v2/insert/route.ts:205`|
|scope|`questions.scope` of the code (DB value)|`src/app/api/assessment/v2/insert/route.ts:209`|
|entry_month, entry_year|`String(month)`, `String(year)` exactly as sent (see quirk on month names)|`src/app/api/assessment/v2/insert/route.ts:210`|
|ques_id, ques_code|From the `questions` row|`src/app/api/assessment/v2/insert/route.ts:212`|
|info (JSON)|Form payload + `emissionFactor`, `emissionSource`, `emissionSourceLabel`, `emissions`, `unitLabel`, optional `energy`, optional `supporting_doc`|`src/app/api/assessment/v2/insert/route.ts:188`|
|emission|`emissions.toString()` (string, no rounding)|`src/app/api/assessment/v2/insert/route.ts:215`|
|remark|Always `null` on a normal insert (remark lives inside `info`); Q17 child gets its remark text|`src/app/api/assessment/v2/insert/route.ts:216`, `src/app/api/assessment/v2/insert/route.ts:292`|
|file_url|R2 key of the uploaded file or null|`src/app/api/assessment/v2/insert/route.ts:217`|
|approval_status|`review` or `approved` (third value `rejected` is set only by the approvals module)|`src/app/api/assessment/v2/insert/route.ts:202`|
|created_by, updated_by|Caller id|`src/app/api/assessment/v2/insert/route.ts:219`|
|is_deleted, deleted_by, deleted_at|Soft delete: `1`, caller id, now|`src/app/api/assessment/v2/delete/route.ts:84`|
|entries_parent_id|Set only on the auto-created Q17 child (parent Q4 id)|`src/app/api/assessment/v2/insert/route.ts:382`|

Skipped rows are ordinary rows with `info = {status:"skipped", skipRemark, questionCode, formVersion}`, `emission = null` (`src/app/api/assessment/v2/skip/route.ts:103`). They are hidden from the entry grid (`src/app/(user)/sites/[siteId]/assessment/_form/server/get-entries.ts:68`).

Uniqueness: none. Several rows may exist for the same site, code, month and year. Period is a calendar month of a calendar year; the page uses calendar year only (`src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/page.tsx:53` calls the boundary check without a reporting-year type, so the financial-year branch of `src/utils/date-boundary-validator.ts:18` is unused here).

Statuses seen by this module: `approval_status` in `review | approved | rejected`. When maker-checker is off for the organization the grid receives `null` instead (`src/app/(user)/sites/[siteId]/assessment/_form/server/get-entries.ts:64`). Maker-checker flag: `organizations.maker_checker_enabled` (`src/lib/maker-checker/setting.ts:9`). Turning it on approves every non-approved row outside locked sites in `entries`, `ghg_protocol_entries` and ESG Data Management answers; if any ESG answer changed, the organization's `esg_site_snapshots` rows are deleted so reads rebuild them from approved data only (`src/lib/maker-checker/setting.ts:32-35,64-85`). Unlocking a site while the flag is off does the same for that site (`src/lib/maker-checker/setting.ts:51-62`).

Form schema resolution for a code and year (`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:13`):

1. C-code: modular loader `get-ghg.ts`.
2. DB: latest `formversions.formSchema` with `validFromYear <= year` for the code (`src/services/database-form-engine/getFormSchemaForYear.ts:11`).
3. Else `config/questions/<year>/<Qn>.json`, else `config/questions/<Qn>.json`, else null ("Form config not found").
4. Emission factors: DB rows for the code and exact year are merged over the JSON `emissionFactors`; a context missing the requested year falls back to the closest earlier year in the file (`src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:73`, `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:85`, `src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:33`).
5. Labels translated to the user locale.

## Operations

All routes: POST JSON unless stated; response envelope `commonResponse({data, message, status})` ([_platform/glossary.md](_platform/glossary.md)); revision endpoints return plain JSON. Every route first calls `getAuthUser()` and answers `Unauthorized` (status `error`) when missing (`src/app/api/assessment/v2/insert/route.ts:24`). Month accepts a number `1-12`, a numeric string, or a full English month name such as `march` (case-insensitive; `Mar` is not accepted here); year must be an integer from 2015 (`src/utils/is-future-date.ts:10`, `src/utils/is-future-date.ts:76`).

Message vocabulary for statuses: `status:"success"` or `"error"`. `statusCode` is set only where noted; other errors carry no explicit code.

### E1. Open the entry page (GET page)

- Routes: `/ghg-emission/[site_token]/[scope_slug]/[category_slug]` (Q codes and C-category default form), `/ghg-emission/[site_token]/scope-3/[category_slug]/[methodology_slug]` (C-category with a methodology), legacy `/sites/[siteId]/assessment/[question]/[year]/[month]` which only redirects to the clean URL (`src/app/(user)/sites/[siteId]/assessment/[question]/[year]/[month]/page.tsx:51`).
- Inputs: site token (hashed id), slugs, query `year`, `month`, `methodology`. Defaults: current calendar year and month (`src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/page.tsx:49`).
- Rules in order: sign-in (redirect `/login`); site token decode failure gives not found; slug to code via `ghgSlugToQuesCode` (unknown slug falls back: scope-2 to Q4, scope-3 to Q6, anything else to Q1; GHG Protocol route falls back to C1) (`src/utils/ghg-slug-resolver.ts:95`); future month/year redirects back to the Referer's month/year if that one is valid, else to the current month (`src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/page.tsx:52`); site detail load failure throws "Site details could not be loaded. Please retry."; loads form config, question row and entries together, any failure throws "GHG Assessment load failed for question <code>" (C route: "GHG Protocol Assessment load failed for question <code>"); missing config or question gives not found; feature off gives not found (Q route only: the methodology route has no feature check, open question).
- Legacy slugs `fuel-energy-related-activities`, `upstream-leased-assets`, `downstream-leased-assets` under scope-3 still map to Q8, Q13, Q18 (`src/utils/ghg-slug-resolver.ts:100`).
- Result: progress percentage, scope question list (for Previous/Next), entries of that site, code, month and year (org-filtered, not deleted, `info` not null, newest first) (`src/app/(user)/sites/[siteId]/assessment/_form/server/get-entries.ts:23`).
- Note: the page does not call `userHasSiteAccess` (open question).

### E2. Insert one entry: POST `/api/assessment/v2/insert`

- Trigger: Save / Save and continue on the form. JSON body, or `multipart/form-data` with field `data` (JSON string) and optional `file` (`src/app/api/assessment/v2/insert/route.ts:39`). Client builds multipart when any value is a File and removes the File from the payload (`src/app/(user)/sites/[siteId]/assessment/_form/components/formClient.tsx:131`).
- Inputs: `siteId` (number or hashed token), `month`, `year`, `questionCode`, `formPayload` (object).
- Validations, in order, with exact messages:
  1. Missing any of the five: `Missing required fields` (`src/app/api/assessment/v2/insert/route.ts:54`).
  2. Question feature disabled or code unknown: `Feature unavailable`, 403.
  3. Month/year structurally invalid: `Invalid month or year provided`, 400 (`src/utils/is-future-date.ts:76`).
  4. Future month in the current or a later year, compared with the server clock: `Cannot add future data`, 400 (`src/utils/is-future-date.ts:42`).
  5. Site not in caller's org or soft-deleted (a locked site has `is_deleted = 2` and is also not found): `Site not found` (`src/app/api/assessment/v2/insert/route.ts:91`).
  6. No access to the site: `You do not have access to this site.`, 403.
  7. File upload happens here (before the checks below). Failure: `Failed to upload file: <reason>` through the generic catch.
  8. Question row missing: `Question not found`. Config missing: `Form config not found`.
  9. Form validation (see Validation engine below), all errors joined: `Validation failed: <e1>, <e2>` and `data` = the array of messages (`src/app/api/assessment/v2/insert/route.ts:173`).
  10. Calculation errors (see Calculations) fall to the catch: `Error: <message>` with `data.error` (`src/app/api/assessment/v2/insert/route.ts:424`).
- Ordered rules after validation:
  1. Calculate emission (`calculateEmission`).
  2. Payload stored = form payload + calculation result; `supporting_doc` = upload key when a file came with it.
  3. Approval status: `review` when the caller is not org_admin and maker-checker is on for the site's org; otherwise `approved` (`src/app/api/assessment/v2/insert/route.ts:202`).
  4. Q4 only, and only when the org has `ghg.scope3.defra`: pre-calculate a Q17 child (see Linked entries). A failure only skips Q17 (logged).
  5. `return_flight === "yes"` with both airports: pre-calculate the reverse leg (see Linked entries). A failure only skips the return leg.
  6. One transaction inserts the main row, the Q17 child (with `entries_parent_id`), the return row, and the audit rows (`src/app/api/assessment/v2/insert/route.ts:363`).
- Side effects: file in R2 at org code / site code / `assessment_<year>_<month>` / `<epoch ms>_<original name>` (`src/app/api/assessment/v2/insert/route.ts:116`); audit rows (insert; Q17 marked `source:"system"`).
- Result: `{data:true, message:"Assessment inserted successfully", status:"success"}`. The new id is not returned.
- Client: success toast `Saved successfully`, clears edit mode, refreshes; error toast shows server message else `Something went wrong`; message `Entry not found` also clears edit mode (`src/app/(user)/sites/[siteId]/assessment/_form/components/formClient.tsx:167`). "Save and continue" saves then goes to next month; blocked at the current month with toast `Future entries are not available to enter` (`src/app/(user)/sites/[siteId]/assessment/_form/components/formClient.tsx:70`). With an empty form it only moves to the next month.

### E3. Update one entry: POST `/api/assessment/v2/update`

- Inputs: `entryId`, `formPayload`, `questionCode`, `year` (+ optional file, same multipart rule).
- Validations: missing any of the four: `Missing required fields`; feature gate `Feature unavailable` 403; entry must exist, not be deleted, belong to the caller's org and have the same code as `questionCode`, else `Entry not found` (`src/app/api/assessment/v2/update/route.ts:89`); site access 403; review lock (below) 409; `Form config not found`.
- Form validation failure is not translated: it throws and the catch returns `Error updating assessment` with `data:{}` (`src/app/api/assessment/v2/update/route.ts:169`, `src/app/api/assessment/v2/update/route.ts:454`). The same generic message hides calculation errors.
- No future-date or valid-date check; the entry keeps its original month and year. Config year is the body `year`, while the file path uses the entry's own year (`src/app/api/assessment/v2/update/route.ts:150`, `src/app/api/assessment/v2/update/route.ts:128`).
- Ordered rules:
  1. Old payload kept for the audit "before".
  2. Immutable factor fields are copied from the stored payload over the new payload before calculating: every `select` and `file` field id, `unit` when a field resets it, fields with resolver `getAvailableUnits` or `getAvailableSources`, plus `emissionFactor`, `emissionSource`, `emissionSourceLabel`, `unit`, `unitLabel`. Because `emissionFactor` is present, the stored factor is reused, so an edit never re-prices an old entry (`src/app/api/assessment/v2/update/route.ts:469`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:229`). The form disables select fields while editing, but the server does not enforce it (`src/app/(user)/sites/[siteId]/assessment/_form/components/form-engine/FormEngine.tsx:580`).
  3. File: new upload replaces the file field value; the old R2 object is deleted (errors only logged). A cleared file field deletes the stored file and key (`src/app/api/assessment/v2/update/route.ts:193`, `src/app/api/assessment/v2/update/route.ts:252`).
  4. No-op rule: if the entry is `approved` and no answer, file, emission or factor changed, it returns success without writing and keeps approval (`src/app/api/assessment/v2/update/route.ts:227`). Comparison: objects deep-equal, others by string with null as empty.
  5. Otherwise approval is recomputed exactly as on insert and `approved_by`, `approved_at`, `approval_comment` are cleared. A `rejected` entry saved again therefore goes back to `review` (or `approved` for org_admin or maker-checker off) (`src/app/api/assessment/v2/update/route.ts:239`).
  6. Q4 and Q17 are kept in sync (see Linked entries).
  7. One transaction updates, then writes audit rows (update; paired row marked `system` and `autoSynced`).
- Result: `Assessment updated successfully`.
- Client: editing an `approved` row first shows a confirm popup "Edit Accepted Data?" - "This data is Accepted. If you change it, it will go back to Review and will not show in reports until an admin approves it again." (`src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFormDetailV2.tsx:305`, `src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFormDetailV2.tsx:648`).

### E4. Delete one entry: POST `/api/assessment/v2/delete`

- Inputs: `entryId`, optional `questionCode` (only chooses the table; without it both tables are tried, `entries` first) (`src/app/api/assessment/v2/delete/route.ts:37`).
- Validations: `Missing entryId`; entry found with `is_deleted = 0` and same org, else `Entry not found`; site access 403; review lock 409; question feature `Feature unavailable` 403 (checked after the lock).
- Rule: soft delete (`is_deleted=1`, `deleted_by`, `deleted_at`). For `entries`, every linked row (children of this id and the parent of this id) is deleted in the same transaction and logged as `system` (`src/app/api/assessment/v2/delete/route.ts:91`). Return flights and C-category rows have no links.
- Result: `Assessment deleted successfully`; any exception returns `error.message` or `error` (raw message exposed, open question).
- Client: confirm popup "Delete Entry?" / "Are you sure you want to delete this entry?" / "This action cannot be undone."; success toast `Assessment deleted successfully`.

### E5. Bulk delete: POST `/api/assessment/v2/bulk-delete`

- Inputs: `entryIds` (array), optional `questionCode` (table choice; default `entries`; no fallback to the other table).
- Rules in order: not an array, empty, or no positive integers after `Number()` and de-duplication: `Missing entryIds`; none found: `Entries not found`; any id missing, deleted or from another org: `Some selected entries could not be deleted`; site access 403; review lock 409; features: every distinct code's feature must be on, and for `entries` a Q4 row also needs `ghg.scope3.defra` and a Q17 row needs `ghg.scope2`, else `Feature unavailable` 403 (`src/app/api/assessment/v2/bulk-delete/route.ts:97`); then one transaction with the same linked-row deletion as E4.
- Result: `Assessments deleted successfully`. Client toast `Assessments deleted successfully`; empty selection toast `Please select at least one entry to delete.`; rows in `review` cannot be selected (`src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentEntriesGridV2.tsx:598`).

### E6. Review lock (shared by E3, E4, E5)

When maker-checker is on, an entry in `review` cannot be edited or deleted: `Entries waiting for approval cannot be edited or deleted until an org admin approves or rejects them.` (409). For `entries`, a linked Q4/Q17 row in `review` blocks too: `The linked Q4/Q17 entry is waiting for approval. This entry can be edited or deleted after an org admin decides on it.` With maker-checker off the lock is skipped so nothing is stranded (`src/models/entries-models/entryReviewLock.ts:6`). The row buttons Edit and Delete are disabled with title `Waiting for approval` (`src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentEntriesGridV2.tsx:657`).

### E7. Skip a question: POST `/api/assessment/v2/skip`

- Inputs: `siteId`, `month`, `year`, `questionCode`, optional `remark` (client always sends null).
- Validations: `Missing required fields`; feature 403; `Site not found`; site access 403; `Question not found`. No valid-date or future-date check.
- Rule: if any non-deleted row already exists for that site, code, month and year (a real entry or an earlier skip) it returns success and writes nothing; else inserts a skip row (E-data above) with the same approval status rule as insert (`src/app/api/assessment/v2/skip/route.ts:84`, `src/app/api/assessment/v2/skip/route.ts:123`). Config lookup passes only code and year, to record `formVersion` (`src/app/api/assessment/v2/skip/route.ts:101`). The row also stores the `remark` column (null from the client, `src/app/api/assessment/v2/skip/route.ts:122`).
- C-codes: the same route writes the skip row into `ghg_protocol_entries` (`src/app/api/assessment/v2/skip/route.ts:81`). The existence check ignores `methodology`, so a skip is a silent no-op when any methodology of that category already has a row for the month (`src/app/api/assessment/v2/skip/route.ts:84`).
- Month and year are compared as the raw strings sent (`src/app/api/assessment/v2/skip/route.ts:87`), so `3` and `03` or `march` do not match each other.
- Unexpected errors return `error.message`, else `error` (`src/app/api/assessment/v2/skip/route.ts:135`).
- No audit row is written for a skip.
- Result `Assessment skip recorded`. Client: toast `Assessment skipped successfully`, then goes to the next step in the scope (wraps to the first question after the last); button "Skip & Next" tooltip "Skip this question and move to the next one in the assessment." (`src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFormDetailV2.tsx:341`).
- A skipped question still counts as attempted in the progress bar (distinct code with any non-deleted row) but not in the "filled" marker (needs `emission` not null) (`src/models/entries-models/get.ts:436`, `src/app/api/questions/by-scope/route.ts:119`).

### E8. Bulk insert: POST `/api/assessment/v2/bulk-insert`

- Limits: `maxDuration` 60 s, dynamic (`src/app/api/assessment/v2/bulk-insert/route.ts:3`). Client sends batches of 50 rows, one `importId` (UUID) for the whole upload, `rowIndices` = the grid row numbers (`src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFormDetailV2.tsx:394`).
- Inputs: `siteId`, `month`, `year`, `questionCode`, `entries[]`, optional `startIndex` (default 0), `rowIndices`, `importId`. A row may carry its own `month`/`_month`, `year`/`_year` (default: the body values).
- Validations in order: `Invalid importId` 400 when present and not a UUID (a JSON `null` also fails; absent is fine) (`src/app/api/assessment/v2/bulk-insert/route.ts:55`); `Missing required fields or invalid entries array`; features (`ghg.bulk_import` and the question's) `Feature unavailable` 403; `Invalid month or year provided` 400; `Cannot add future data` 400 (body month/year only); `rowIndices` present but not an array of the same length: `Invalid rowIndices array`; `Site not found`; access 403; `Question not found`; `Form config not found`.
- Step 1 validates every row with the same engine in bulk mode (fields marked `hideInExcel` skipped). A row whose month/year has no form config gets `Form config not found for <year>-<month>` (`src/app/api/assessment/v2/bulk-insert/route.ts:224`). Any failure: nothing is written; `status:"error"`, message `<n> entry failed validation` or `<n> entries failed validation`, `data.results[]` = `{success:false, index, error:<first message>, data:<row>}`, `data.summary` = `{total, success:0, failed:n}` (`src/app/api/assessment/v2/bulk-insert/route.ts:250`).
- Step 2 calculates all rows. First calculation error stops: message `Emission calculation failed`, one result row with the error text, `data.summary` = `{total, success:0, failed:1}` (`src/app/api/assessment/v2/bulk-insert/route.ts:298`). Approval status is worked out once for the whole request, same rule as insert: `review` for a non-org_admin with maker-checker on, else `approved` (`src/app/api/assessment/v2/bulk-insert/route.ts:277`). Rows store `remark` null and `file_url` null (`src/app/api/assessment/v2/bulk-insert/route.ts:340`). A failure while calculating a Q4's Q17 child is only logged and that Q4 is saved without a child (`src/app/api/assessment/v2/bulk-insert/route.ts:406`).
- Step 3 inserts all rows of the request, Q17 children for Q4 rows, and one audit batch in a single transaction (`source:"bulk_import"`; audit grouped by `importId`). A DB failure on a row: message `Entry insert failed` with that row's index (`data.summary` = `{total, success:0, failed:1}`) and nothing from this request is kept (`src/app/api/assessment/v2/bulk-insert/route.ts:495`). A failure writing the audit rows has no row index and falls to the outer catch, which returns the raw `error.message` or `Error processing bulk insert` (`src/app/api/assessment/v2/bulk-insert/route.ts:532`).
- Result: `<n> entry inserted successfully` / `<n> entries inserted successfully`, `data.results[]` `{success:true,index,entryId,data}`, `data.summary` = `{total, success:n, failed:0}` (`src/app/api/assessment/v2/bulk-insert/route.ts:515`). The server puts no cap on `entries.length` (the batch of 50 is client-only); only `maxDuration` limits it.
- Across batches the import is not atomic: batch 1 stays saved when batch 2 fails. Client then marks failing rows with the error, stops, and toasts `Batch <n> failed — import stopped. Fix the highlighted rows and retry.` On full success: `<count> entries imported successfully` and the dialog closes.
- No file upload in bulk (`file_url` null).
- Rows may name a different month or year than the page (see quirk).

### E9. Revision history: GET `/api/assessment/v2/revisions/[entryId]?questionCode=`

- Returns raw JSON `{revisions, total}`. Non-numeric id: `Invalid entry ID`; entry not found (with org filter): `Entry not found for ID: <id>, Table: <table>`; feature 403; `Form configuration not found` (`src/app/api/assessment/v2/revisions/[entryId]/route.ts:26`).
- Rows are audit logs for that object, actions `insert`, `update`, `delete`, `ghg_approval_approved`, `ghg_approval_rejected`, `ghg_approval_self_override`, newest first, impersonation hidden (`src/types/revision-history.ts:16`). `update` rows carry a field diff, `insert` rows a labeled snapshot, plus approval status and comment (`override_reason` as a fallback comment).
- No site-access check, only org (open question). Table chosen by `questionCode` (C-prefixed and the part before `-` at most 3 characters).

### E10. Question revision history: GET `/api/assessment/v2/revisions/question`

- Query: `questionCode`, `month`, `year`, `siteId`, optional `methodology` (C-codes only, matches `info.methodology`), `page` (default 1). Page size fixed at 20.
- Missing any of the four required: `Missing required parameters`. Feature 403. No entries for that period: `{revisions:[], total:0, page, limit}`. Counts and lists all audit rows for all entry ids of that site, code, month and year (including deleted ones? no: only non-deleted ids are collected, so deleted entries' history disappears) (`src/app/api/assessment/v2/revisions/question/route.ts:56`, `src/app/api/assessment/v2/revisions/question/route.ts:76`).

### E11. Questions of a scope: GET `/api/questions/by-scope`

- Query: `scope` (default `1`; `1`, `2`, `3`, `3-ghg`), `siteId`, `year`, `month`, optional `locale`. Missing siteId/year/month: `Missing required parameters: siteId, year, month`. Feature for the scope (`1` scope1, `2` scope2, `3` scope3.defra, `3-ghg` scope3.protocol, other scope values: `Feature unavailable` 403). `Site not found` when not in the caller's org or deleted. No site-access check (open question).
- Returns each question of the scope ordered by `sort_order` with localized name, title, description, label and `match_assessment_id` (true when the site has a non-deleted row for that code and month with a non-null emission) (`src/app/api/questions/by-scope/route.ts:50`). Used to draw the left menu and filled markers.

### E12. GHG Protocol metadata: GET `/api/ghg-protocol/metadata?year=`

- Default year `2026`. Reads `config/ghg-protocol-questions/<year>/<cat>/<CAT>.json` from disk and returns `[{id:"C1", title, methodologies: options of the "methodology" field}]` sorted by category number; no folder: empty list with message `No categories found for this year`. Requires sign-in only (`src/app/api/ghg-protocol/metadata/route.ts:7`).

### E13. Template download: GET `/api/download-template`

- Query: `questionCode`, `year` (required, integer), optional `methodology`, `filterCategory`, `templateFileName`, `selectedMonth`. Missing: 400 `Missing required parameters: questionCode, year`; non-numeric year: 400 `Invalid year format`; no form schema: 404 `Form schema not found for <code> (<year>)`; any error: 500 `Internal Server Error` + details.
- Generator chosen by code: C-codes GHG Protocol generator, Q1-Q5 and Q19 the Scope 1/2 generator, other Q codes the DEFRA generator. For non-C codes two leading columns are added: Year (fixed to the requested year) and Month (Jan-Dec; when the year is the current or later, only months up to the current month) (`src/app/api/(user)/download-template/route.ts:55`).
- Cache: key `excel_v3_<code>_<year>_<methodology>_<category>_<fileName>_<month>_<currentYear>_<currentMonth>` lowercased, so each key expires when the calendar month changes (`src/app/api/(user)/download-template/route.ts:33`).
- Returns an xlsx attachment named `templateFileName` or `Template.xlsx`. The route itself has no sign-in check; the feature layer maps this path to `ghg.bulk_import` (`src/lib/feature-access/routes.ts:152`). Whether a session is required by the platform gate is an open question.

### E14. Legacy and unused endpoints (kept in the inventory)

|Endpoint|Behavior|Differences from current|
|---|---|---|
|POST `/api/assessment/delete`|Soft-deletes one `entries` row by `id` (body `deleted_by` ignored), also its children by `entries_parent_id`. Message `Assessment deleted successfully` (translation key `assessment_deleted_successfully`), `Entry not found`, `Feature unavailable` 403|No site-access check, no review lock, `entries` only, does not delete a Q4 when a Q17 is deleted (`src/app/api/(user)/assessment/delete/route.tsx:14`)|
|POST `/api/assessment/skip`|Inserts a skip row from client-sent `site_id`, `org_code`, `site_code`, `scope`, `entry_month`, `entry_year`, `ques_id`, `ques_code`, `info`, `remark`. Returns `assessment_skip_successfully` text also when a row already exists|Trusts client codes and `info`, no site lookup, no date check, `entries` only; site-access failure says `Site not found` (`src/app/api/(user)/assessment/skip/route.tsx:23`)|
|GET `/api/assessment/download`|Returns a hard-coded sample workbook `tutorials.xlsx` (nine countries); commented-out real export code|Stub. No sign-in. Not called by any screen (`src/app/api/(user)/assessment/download/route.tsx:22`)|

No screen calls the two legacy POST routes; only tests reference them (`src/lib/feature-access/routeEnforcement.test.ts:193`). Replacement plan is a DECIDE (below).

### Validation engine (shared by E2, E3, E8)

Per field of the resolved config, in order (`src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:8`):

1. Hidden fields (visibility `hidden:true`, or conditions/resolver not met by the posted values) get a permissive schema: any value, null allowed. In bulk mode fields with `hideInExcel` are also permissive.
2. Base type: `number` (error `<label> must be a number`), `text` and `select` strings, others any.
3. If the field has a `validation` block: required (`<label> is required`, or the field's own `requiredMessage`) when `required` is true, or when its `when.conditions` (all conditions ANDed) or `when.resolver` is true; else null and empty allowed. `number` `max` enforced with `<label> must be at most <max>` (or its message). `min` is commented out in the engine, so no minimum is enforced. `text` `pattern` enforced with `<label> format is invalid`.
4. No validation block: optional, null allowed.
5. `select`: when options resolve to a non-empty list, the value must equal an option `value` or `label`; else `<label> is invalid: "<value>"`. An empty option list passes. For fields named month, a month name or number is accepted against option values or short names (`Jan`...).
6. Unknown keys in the payload are not rejected or stripped.

Operators for conditions: `equals`/`===` (case-insensitive when the field is `methodology`), `in`, `notIn`, `isNotEmpty`, `notEquals`; any other operator is false. Visibility resolvers (`isNewEntry`, `isEditingHistoricalEntry`, `hasAirportCodes`, `showAirportFields`, `hasMultipleSources`) read client context; on the server there is no context, so `isNewEntry` is true: airport fields are always required for Q10 server-side unless the payload...see Q10.

Option resolvers: `getAvailableUnits` returns the unit keys present in `emissionFactors[key][year]` where `key` = values of the `dependsOn` fields joined by `.` (case-insensitive key fallback); `getAvailableSources` returns the sources of that unit, filtered by the row's month against each source's `applicableMonths` (bulk CEA windows) and falls back to `EXIOBASE 3` when a country field is `india` and nothing matched; other resolvers walk `config.resolver[name]` by the `dependsOn` values (`src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:34`, `src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:127`, `src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts:210`).

### Linked entries

**Q4 -> Q17 (transmission and distribution loss).**

- Creation: on every Q4 insert (single or bulk) for an org with `ghg.scope3.defra`. Q17 payload: `type` (country), `unit`, `consumption` copied from Q4, `remark` = Q4 remark or `Auto-generated from Q4 Purchased Electricity`. No `emissionSource` is passed, so the first source in the Q17 factor is used. Stored with `entries_parent_id = Q4 id`, same month, year, site and approval status as Q4 (`src/app/api/assessment/v2/insert/route.ts:237`, `src/app/api/assessment/v2/insert/route.ts:254`).
- Silent skip: any error while building Q17 (for example a Q4 country with no Q17 factor, such as `country_costa_rica` in the 2026 files) leaves only a log line; the Q4 is saved without a child and the user is not told (`src/app/api/assessment/v2/insert/route.ts:300`).
- Edit: both directions. Editing Q4 re-copies `type`, `unit`, `consumption` (and remark if Q4 has one) into its first child and recalculates it; editing a Q17 that has a parent copies its values up into Q4 and recalculates Q4. The paired row is written only if its stored values change, and takes the same new approval status; its approval fields are cleared (`src/app/api/assessment/v2/update/route.ts:274`).
- Delete: deleting either deletes both (and all children of a Q4) (E4, E5).
- Review lock: a linked row in review blocks edits and deletes of the other (E6).
- Q17 entered directly (no parent) is a normal independent entry.
- Bulk: children created per Q4 row, per row month/year config (`src/app/api/assessment/v2/bulk-insert/route.ts:348`).

**Return flight (Q10).** When the payload has `return_flight = "yes"` and both airports, a second independent row is inserted with origin and destination swapped, `return_flight = "no"`, remark `<remark> (Return Flight)` or `Return Flight`, same file key, same approval status. It is not linked and is not created or updated on edit or bulk (`src/app/api/assessment/v2/insert/route.ts:305`).

**GHG Protocol rows** live in their own table with no parent link; `methodology` inside `info` partitions the rows by method.

## Calculations

### Common formula and pipeline

```
Emission (tCO2e) = consumption x factor / 1000        factor unit: kg CO2e per activity unit
```

(`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:319`). No rounding is applied on the server; `emission` stores `emissions.toString()` of the full double. Footer total shows two decimals and uses only approved rows when any row has an approval status (`src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFooterV2.tsx:35`, `src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFooterV2.tsx:153`).

Dispatch on the code exactly as sent (case-sensitive for Q codes): Q1 energy-aware; Q2, Q3, Q6, Q7, Q8 and Q9 basic (Q9 has its own wrapper that calls the basic one); Q4, Q5, Q19 basic plus electricity energy; Q10, Q11, Q12, Q14, Q15, Q16, Q17 own functions; Q13 and Q18 share one function (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:805`). Any other code that starts with `C` in any case and any length, or is a number 1-15, goes to the GHG Protocol handlers; everything else throws `Emission calculation not implemented for question code: <code>` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:837`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:845`). A lowercase `q1` passes the feature check and is therefore rejected only here; a lowercase `c1` also passes and is calculated.

Factor selection for the basic family (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:214`):

1. If the payload already has a non-empty `emissionFactor`, use it as is (source from `emissionSource` or `source`, label from `emissionSourceLabel`). This is how edits keep the original factor, and it is also what a client could post on insert (see quirks).
2. Else `unit` is required: `Unit must be selected for emission calculation`. The unit field's `dependsOn` is required: `Unit field dependencies not found in configuration`. Context key = the `dependsOn` values (after resolving conditional `dependsOn`) joined by `.`; empty key: `Required fields for emission factor key are missing`.
3. `emissionFactors[key][year][unit]` must exist: `Emission factor not found for provided inputs`.
4. Source pick: requested source key; else a case-insensitive match of the requested text to a source `name` or `label` (bulk files carry names); else the first source key. A named source that still does not exist: `Emission source not found for provided inputs`. A unit with no `source` map uses its inline `factor`, source `-` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:681`).
5. Negative consumption: `Consumption cannot be negative`. A number below zero passes validation because no `min` is enforced, so this surfaces as the insert error `Error: Consumption cannot be negative` (E2) or bulk `Emission calculation failed`.

Energy side value (stored under `info.energy`):

- Q1: physical units `tonnes, litres, cubic_metres, kg` give net and gross energy from the fuel's calorific values (or the site's custom CV override); energy units `kwh_net_cv, kwh_gross_cv, kwh, gj` give a single net value. Skipped when type, unit or consumption is empty/zero (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:42`). The calorific table and overrides belong to [calculation.md](calculation.md).
- Q4, Q5, Q19: only when unit is exactly `kwh`: `energy_gj = consumption x 0.0036` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:751`).

Emission factor source for 2026 files below is `defra_v_1_0` ("Defra v 1.0") unless said. Factor numbers quoted are the 2026 JSON snapshot; the live value comes from `emission_factor_values` and can differ (not in source).

CEA (India electricity, Q4 and Q19): for context `country_india`, unit `kwh`, only when that unit already has a source map, a `cea` source named `CEA <period key>` is injected from the factor valid for the entry's month (default April when no month is passed). In bulk mode all months of the year are loaded, grouped by identical factor, with the group matching the page month keyed `cea` and others `cea_0`, `cea_1`... each with `applicableMonths` (`src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts:75`). Values are rows of `exceptional_emission_factors` (not in source).

Each question below lists: scope (form JSON; live DB scope may differ), fields in entry order, units in the 2026 factors, factor context key, formula, then three invented examples. Examples use the 2026 factor snapshot and assume a month in the past, a permitted site, maker-checker off, no file.

### Q1 Stationary Combustion

- Scope 1 (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q1.json:4`). Feature `ghg.scope1`.
- Fields: `type` select (fuel), `unit` select (depends on `type`), `consumption` number, `remark` text, `supporting_document` file. Required: type, unit, consumption. Changing type resets unit and consumption (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q1.json:8`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q1.json:275`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q1.json:293`).
- Factor key: `type` (for example `gaseous_fuels_natural_gas`). Units used: `tonnes`, `litres`, `cubic_metres`, `kg`, `kwh`, `kwh_net_cv`, `kwh_gross_cv`, `gj`.
- Formula: common. Energy stored as above.

|#|Input|Computation|Emission|
|---|---|---|---|
|1|natural gas, `cubic_metres`, 1,200|1,200 x 2.02633 = 2,431.596 kg|2.431596 tCO2e|
|2|biogas, `kwh`, 5,000|5,000 x 0.00022 = 1.1 kg|0.0011 tCO2e|
|3 (edge)|natural gas, `kwh_net_cv`, consumption -5|Validation passes (no minimum), calculation throws|Insert answers `Error: Consumption cannot be negative`; nothing saved. With 0 instead: emission `0`, no energy block (zero is falsy)|

### Q2 Mobile Combustion

- Scope 1. Fields as Q1 (`type` is a vehicle-and-fuel class such as `diesel_medium_car`). Units seen: `km`, `miles`, `passenger_km`. Only `consumption` is read, whatever the unit.
- Factor key: `type`. Formula: common.

|#|Input|Computation|Emission|
|---|---|---|---|
|1|`diesel_medium_car`, `km`, 800|800 x 0.17209 = 137.672|0.137672|
|2|`diesel_medium_car`, `miles`, 500|500 x 0.27696 = 138.48|0.13848|
|3 (edge)|Entry saved earlier at 0.17209 kg/km; factor table later changes; user edits km 800 to 900|Edit reuses the stored factor: 900 x 0.17209 = 154.881|0.154881 (not re-priced)|

### Q3 Fugitive Emissions (refrigerants)

- Scope 1. Fields as Q1; `type` is a refrigerant (for example `refrigerant_hfc_134a`); unit `kg` only; `consumption` is the mass released.
- Factor key: `type`. Factors are global-warming potentials (kg CO2e per kg), e.g. `refrigerant_carbon_dioxide` 1, `refrigerant_methane` 28, `refrigerant_hfc_134a` 1300. Formula: common.

|#|Input|Computation|Emission|
|---|---|---|---|
|1|HFC-134a, `kg`, 2.5|2.5 x 1,300 = 3,250|3.25|
|2|methane, `kg`, 40|40 x 28 = 1,120|1.12|
|3 (edge)|HFC-134a, `kg`, 0.0001|0.0001 x 1,300 = 0.13|0.00013 stored; footer shows 0.00 (two decimals)|

### Q4 Imported Electricity

- Scope 2. Feature `ghg.scope2`. Creates a Q17 child (see Linked entries).
- Fields: `type` (country or US sub-region, key `country_<name>`), `unit`, `source` (required, shown once a unit is chosen, label "Emission Factor Source"), `consumption`, `remark`, `supporting_doc`. Changing type resets unit, source, consumption; changing unit resets source and consumption (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q4.json:8`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q4.json:1146`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q4.json:1165`).
- Factor key: `type`. Unit `kwh`. 2026 sources: `cadi` ("CaDI 2026"), `ecoinvent` ("ecoinvent version 3.12"), India also a month-specific injected `cea`. Formula: common, plus `info.energy.energy_gj = kWh x 0.0036`.
- Data anomaly: eight US sub-region contexts (for example `country_united_states_of_america_central_plains_north_ks` at `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q4.json:4941`) carry a unit key that is a state code (`ne`, `ar`, `ky`, ...) instead of `kwh`; they appear the same in Q19 (open question).

|#|Input|Computation|Emission|
|---|---|---|---|
|1|India, `kwh`, source `cadi`, 50,000|50,000 x 0.70903 = 35,451.5. Energy 50,000 x 0.0036 = 180 GJ. Auto Q17: 50,000 x 0.0188 = 940|Q4 35.4515; Q17 0.94|
|2|USA, `kwh`, source `ecoinvent`, 12,000|12,000 x 0.484 = 5,808|5.808 (Q17 child 12,000 x 0.0188 = 225.6 kg, 0.2256)|
|3 (edge)|India, April entry, source `cea` where no CEA row covers the month|`cea` is not an offered source, so validation says `Emission Factor Source is invalid: "cea"` and the insert answers `Validation failed: Emission Factor Source is invalid: "cea"`|none saved|

(Example 1 assumes a Q17 factor of 0.0188 as in the 2026 snapshot. A CEA example with value v: consumption x v / 1000, v coming from the table of exceptional factors.)

### Q5 Imported Energy (heat, steam, cooling)

- Scope 2. Fields: `type` (`heat_and_steam_onsite`, `heat_and_steam_district`, `district_cooling_<country>`), `unit`, `consumption`, `remark`, `supporting_doc`. No source field; the first source is used. Units: `kwh`, `ton_of_refrigeration`.
- Factor key: `type`. Formula: common; energy GJ only when unit is `kwh`.

|#|Input|Computation|Emission|
|---|---|---|---|
|1|`heat_and_steam_district`, `kwh`, 20,000|20,000 x 0.17529 = 3,505.8|3.5058; energy 72 GJ|
|2|`district_cooling_india`, `ton_of_refrigeration`, 1,500|1,500 x 0.6543 = 981.45|0.98145|
|3 (edge)|same as 2|Unit is not `kwh`, so no `info.energy` is stored|0.98145, no energy|

### Q6 water supply (form JSON has no title or scope)

- The 2026 `Q6.json` has only fields and factors (no id, title, scope). Title and scope are from the `questions` table. Slug map calls Q6 "Purchased Goods & Services" and the glossary repeats it; the 2026 file is a water-supply form (contradiction, open question).
- Fields: `type` (one option `cubic_meters_water_supply`), `unit`, `consumption`, `remark`, `supporting_document`. Units: `cubic_meters`, `million_litres`. Factor key: `type`. Formula: common (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q6.json:4`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q6.json:23`).

|#|Input|Computation|Emission|
|---|---|---|---|
|1|`cubic_meters`, 450|450 x 0.1913 = 86.085|0.086085|
|2|`million_litres`, 0.8|0.8 x 191.30156 = 153.041248|0.153041248|
|3 (edge)|1 million litres entered as `cubic_meters` 1,000 vs `million_litres` 1|1,000 x 0.1913 = 191.3 vs 191.30156: no cross-unit conversion exists, each unit uses its own factor|0.1913 vs 0.19130156|

### Q7 water treatment (form JSON has no title or scope)

- Same shape as Q6. Option `million_litres_cubic_meters`; units `cubic_metres`, `million_litres`; factor key `type` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q7.json:4`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q7.json:24`). Formula: common.

|#|Input|Computation|Emission|
|---|---|---|---|
|1|`cubic_metres`, 2,000|2,000 x 0.17088 = 341.76|0.34176|
|2|`million_litres`, 0.05|0.05 x 170.87549 = 8.5437745|0.0085437745|
|3 (edge)|`cubic_metres`, 0|0 x 0.17088|`0` saved (zero is valid)|

### Q8 Purchased goods (form JSON has no title or scope)

- Fields: `type` (material), `loop` (resolver `getLoopOptions`, depends on `type`), `unit` (depends on `type` and `loop`), `consumption`, `remark`, `supporting_document`. Changing type resets loop and unit. Units `kg`, `tonnes`. Sources seen: `defra_v_1_0`, `ecoinvent_3_12`, `ecoeinvent_v_3` (spelling as in file). Factor key `type.loop`, for example `construction_concrete.primary_material_production`. Formula: common (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q8.json:2095`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q8.json:2112`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q8.json:4783`).

|#|Input|Computation|Emission|
|---|---|---|---|
|1|concrete, `primary_material_production`, `tonnes`, 12|12 x 118.80307 = 1,425.63684|1.42563684|
|2|concrete, `closed_loop_source`, `tonnes`, 12|12 x 3.22398 = 38.68776|0.03868776|
|3 (edge)|concrete with loop `construction_metals_landfill` (a loop of another material)|`Loop is invalid: "construction_metals_landfill"`|none saved|

### Q9 Waste Disposal

- Scope 3 ("Category 6" in the file) (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q9.json:4`). Fields: `type`, `loop` (disposal route), `unit`, `consumption` (label "Generation"), `remark`, `supporting_document`. Units `kg`, `tonnes`. Factor key `type.loop`, for example `metals.construction_metals_landfill`. Formula: common.

|#|Input|Computation|Emission|
|---|---|---|---|
|1|metals, landfill, `tonnes`, 5|5 x 1.26435 = 6.32175|0.00632175|
|2|metals, closed loop, `tonnes`, 40|40 x 1.00835 = 40.334|0.040334|
|3 (edge)|metals with loop `construction_wood_landfill`|`Loop is invalid: "construction_wood_landfill"`|none saved|

### Q10 Business Travel (Air)

- Scope 3 ("Category 5") (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q10.json:233`). Fields: `type` (mode: domestic, short haul, long haul, international), `class`, `air_type` (with or without radiative forcing), `unit`, `no_of_passenger`, `origin_airport`, `destination_airport` (airport autocomplete), `return_flight` (yes/no), `travel` (kilometers), `remark`, widget `airport_selector`, `supporting_document` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q10.json:47`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q10.json:107`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q10.json:178`).
- Factor key `type.class.air_type`, e.g. `short_haul_to_from_uk.flights_short_haul_to_from_uk_economy_class.flights_short_haul_to_from_uk_economy_class_with_rf`. Units seen `passenger_km`, `to_from_uk`, `to_from_non_uk`.
- Distance: `travel` is filled by the client as the rounded great-circle distance between the two airport codes (airport-data package) and is editable only for historical entries (`src/components/AirportSelector.tsx:5`, `src/app/(user)/sites/[siteId]/assessment/_form/components/form-engine/FormEngine.tsx:169`). The server trusts `travel`.
- Required: airports when "new entry" (the server has no edit context, so they are always required on insert and on update of an entry that has airports); `travel` only when editing a historical entry.
- Formula: total = `consumption` if present in the payload, else `no_of_passenger x (travel or kilo_meters_travelled)`; emission = total x factor / 1000; negative total throws `Consumption cannot be negative` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:141`).

|#|Input|Computation|Emission|
|---|---|---|---|
|1|short haul economy with RF, `passenger_km`, 3 passengers, 700 km|3 x 700 = 2,100 x 0.12576 = 264.096|0.264096|
|2|same route without RF, 1 passenger, 1,200 km|1,200 x 0.07435 = 89.22|0.08922|
|3 (edge)|example 1 with return flight = yes|Row A as 1 (0.264096). Row B auto-created: swapped airports, remark `Return Flight`, 0.264096. Two independent rows|0.528192 in total|

### Q11 Business Travel (Sea)

- Scope 3. Fields: `type` (ferry foot, car, average passenger), `unit` (`passenger_km`), `no_of_passenger`, `travel` (distance), `remark`, `supporting_document`. Both numbers required when unit is `passenger_km`. Factor key `type`. Formula: (passengers x travel) x factor / 1000 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:180`).

|#|Input|Computation|Emission|
|---|---|---|---|
|1|`ferry_foot_passenger`, 4 passengers, 60 km|240 x 0.01871 = 4.4904|0.0044904|
|2|same, 1 passenger, 120 km|120 x 0.01871 = 2.2452|0.0022452|
|3 (edge)|passengers 0, 60 km|0 passes `required` for a number, 0 x 60|`0` saved|

### Q12 Business Travel (Land)

- Scope 3. Fields: `type` (car by fuel and size, motorbike, bus, coach, rail...), `unit` (`km`, `miles`, `passenger_km`), `consumption` (distance, hidden for bus, coach, rail and for `passenger_km`), `no_of_passenger` and `travel` (only for passenger-km types, required there), `remark`, `supporting_document` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q12.json:227`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q12.json:247`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q12.json:285`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q12.json:390`).
- Factor key `type`. Formula: when unit is `passenger_km` total = passengers x travel, else total = `consumption`; emission = total x factor / 1000 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:451`).

|#|Input|Computation|Emission|
|---|---|---|---|
|1|`diesel_medium_car`, `km`, 150|150 x 0.17209 = 25.8135|0.0258135|
|2|`bus_coach`, `passenger_km`, 20 passengers, 15 km|300 x 0.03948 = 11.844|0.011844|
|3 (edge)|`diesel_medium_car`, `miles`, 100|100 x 0.27696 = 27.696; passenger fields hidden and ignored|0.027696|

### Q13 Freighting goods

- Both: scope 3 ("Category 8" for Q13, "Category 9" for Q18). Identical field set: `type` (vans, hgv, refrigerated hgv, freight flights, rail, sea tanker, cargo ship), `fuel_type` (vans only, required there), `class`, `air_type` ("Type", freight flights only, required there with `Please select a type`), `unit`, `no_of_tonne` (shown unless unit is `km`; required for tonne.km), `travel` (distance, required), `remark`, `supporting_document` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:57`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:254`; `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:56`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:249`).
- Factor key: vans `type.fuel_type.class`; freight flights `type.class.air_type`; others `type.class` (conditional `dependsOn`).
- Units: Q13 `km`, `miles`, `tonne.km`; Q18 `km`, `miles`, `tonne_km`. The function treats both spellings as tonne-km.
- Formula: if unit is tonne-km, consumption = tonnes x distance, else distance; emission = consumption x factor / 1000. Distance is `distance` or `travel`, tonnes are `tonnes` or `no_of_tonne` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:330`). Q13 payloads also carry `source` in resets but the function reads `emissionSource`.

|#|Input|Computation|Emission|
|---|---|---|---|
|1 (Q13)|HGV all diesel, all HGVs, `tonne.km`, 18 t x 250 km|4,500 x 0.07431 = 334.395|0.334395|
|2 (Q13)|rail freight train, `tonne.km`, 100 t x 600 km|60,000 x 0.02779 = 1,667.4|1.6674|
|3 (edge, Q13)|HGV all diesel, `km`, 250 km (tonnes hidden)|250 x 1.01203 = 253.0075|0.2530075|

### Q18 Freighting goods

- Scope 3 ("Category 9") (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:4`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:284`). Same field set and factor-key rules as Q13 above: `type`, `fuel_type` (vans), `class`, `air_type` (freight flights), `unit`, `no_of_tonne`, `travel`, `remark`, `supporting_document`. Unit is `tonne_km` (not `tonne.km`); `km` and `miles` also exist. Calculated by the same function as Q13 (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:330`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:824`). Source: requested `emissionSource`, else the first source.
- Formula: tonne-km unit gives tonnes x distance, else distance; x factor / 1000.

|#|Input|Computation|Emission|
|---|---|---|---|
|1|HGV all diesel, all HGVs, `tonne_km`, 18 t x 250 km|4,500 x 1.60568 = 7,225.56|7.22556|
|2|rail freight train, `tonne_km`, 100 t x 600 km|60,000 x 0.02779 = 1,667.4|1.6674|
|3 (edge)|HGV all diesel, all HGVs, `km`, 250 km (tonnes hidden)|250 x 1.01203 = 253.0075|0.2530075|

Example 1 uses the same activity as Q13 example 1, whose Q13 factor is 0.07431: Q18 gives about 21.6 times more. The two files are copies with different numbers (open question).

### Q14 Hotel Stay

- Scope 3. Fields: `type` (country, `hotel_stay_<country>`), `no_of_rooms`, `no_of_nights`, `remark`, `supporting_document`. No unit field: unit is forced to `hotel_stay`. Factor key `type`. Formula: (rooms x nights) x factor / 1000. Rooms and nights must be greater than zero (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q14.json:182`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q14.json:194`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:628`).
- Errors: `Country must be selected for emission calculation`, `Number of rooms must be greater than 0`, `Number of nights must be greater than 0`, `Emission factor not found for country: <type>`.

|#|Input|Computation|Emission|
|---|---|---|---|
|1|`hotel_stay_uk`, 3 rooms, 2 nights|6 x 10.4 = 62.4|0.0624|
|2|`hotel_stay_uk`, 1 room, 14 nights|14 x 10.4 = 145.6|0.1456|
|3 (edge)|`hotel_stay_uk`, 0 rooms|Passes form validation (0 is a number), calculation throws|Insert answers `Error: Number of rooms must be greater than 0`|

### Q15 Food Consumption

- Scope 3 ("Category 6"). Fields: `type`, `unit`, `consumption`, `remark`, `supporting_document`. Units `meal`, `breakfast`, `hot_snack`, `sandwich`, `litre`. Source `UNFCCC`. Factor key `type`. Formula: common, but null or negative consumption throws before the factor lookup (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:512`).

|#|Input|Computation|Emission|
|---|---|---|---|
|1|`1_average_meal`, `meal`, 200|200 x 4.7 = 940|0.94|
|2|`non_alcoholic_beverage`, `litre`, 500|500 x 0.2 = 100|0.1|
|3 (edge)|`meal_vegan`, `meal`, 0|0 x 1.69|`0` saved. With -3: `Error: Consumption cannot be negative`|

### Q16 Employee Commute

- Scope 3 ("Category 7"). Fields: `type` (cars by size, motorbike, taxis, bus, rail), `class` ("Fuel Type", required for cars), `air_type` ("Vehicle Type"), `unit`, `consumption` (label "Distance Travelled", not for `passenger_km`), `no_of_passenger` and `travel` (passenger-km types), `remark`, `supporting_document` (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json:49`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json:95`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json:150`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json:192`).
- Factor key: cars `cars_by_size.<fuel>.<size>`; others `<type>.<vehicle type>`, for example `bus.coach`. Formula: `passenger_km` gives passengers x travel, else `consumption`; x factor / 1000. This function reads the source from `source`, not `emissionSource` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:564`).

|#|Input|Computation|Emission|
|---|---|---|---|
|1|`cars_by_size`, fuel `cng`, `large_car`, `km`, 30|30 x 0.23463 = 7.0389|0.0070389|
|2|`bus`, `coach`, `passenger_km`, 40 passengers x 25 km|1,000 x 0.03948 = 39.48|0.03948|
|3 (edge)|`cars_by_size`, vehicle size chosen, no fuel type|`Validation failed: Please select a fuel type` (the field's own `requiredMessage`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q16.json:70`)|none saved|

### Q17 Transmission & Distribution Loss

- Form JSON scope is 2 ("Category 8") although the number puts it in the scope-3 feature bucket (`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q17.json:3`). Created automatically from Q4 and also enterable directly.
- Fields: `type` (country, options from resolver `getTransmissionLossCountries`), `unit` (`kwh`), `consumption`, `remark`, `supporting_doc`. Factor key `type`; 2026 factor 0.0188 kg/kWh for India and the USA. Formula: consumption x factor / 1000; empty type: `Country must be selected for emission calculation`; missing factor: `Emission factor not found for country: <type>` (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:404`).

|#|Input|Computation|Emission|
|---|---|---|---|
|1|India, `kwh`, 50,000 (auto from Q4)|50,000 x 0.0188 = 940|0.94|
|2|USA, `kwh`, 10,000 entered directly|10,000 x 0.0188 = 188|0.188|
|3 (edge)|Q4 for `country_costa_rica`|Q17 has no such factor: child not created, no message, Q4 saved|Q4 only|

### Q19 Renewable Electricity Generation - Avoided Emission

- Scope 2. Fields as Q4 with `consumption` labelled "Generation"; `source` required only when more than one source exists. Same CEA injection and same unit-key anomaly as Q4. Unit `kwh`; sources `cadi`, `ecoinvent` (+ CEA). Energy `kWh x 0.0036` GJ when unit is `kwh`. The footer heading reads "Emission Avoided From" (`src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFooterV2.tsx:149`; `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q19.json:1145`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q19.json:1174`). Formula: common. The stored value is a positive number; how avoided emissions are subtracted or shown is in [calculation.md](calculation.md).

|#|Input|Computation|Emission|
|---|---|---|---|
|1|India, `kwh`, source `cadi`, 80,000|80,000 x 0.70903 = 56,722.4|56.7224 avoided|
|2|India, `kwh`, source `ecoinvent`, 10,000|10,000 x 1.35 = 13,500|13.5 avoided|
|3 (edge)|Chad, `kwh`, 80,000, no source chosen (only `cadi` exists)|First source used: 80,000 x 0.62403 = 49,922.4|49.9224 avoided|

### C1-C15 GHG Protocol categories (summary)

Form files per year folder: `config/ghg-protocol-questions/<year>/c<n>/C<n>.json` (category form with the `methodology` select) and one JSON per methodology. Methodology keys per category in the 2026 form and in navigation differ in a few places (quirks). Calculation: `methodology` selects the branch; unknown or empty methodology returns emission 0 with no error (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:147`). Result also stores `emissions_<methodology>`. Quantities are tCO2e unless noted; "/1000" converts kg CO2e to tCO2e.

|Cat|Methodology: formula|Citation|
|---|---|---|
|C1|average data: qty x EF /1000; hybrid: qty x (partial supplier + average missing-stage EF) /1000; spend based: value x FX (default 1) x EF /1000, manual EF allowed; supplier specific: qty x PCF /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:71`|
|C2|average product: qty x EF /1000; average spend: value x FX x EF /1000; hybrid: weighted supplier and secondary parts /1000; supplier specific: qty x EF with no /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:152`|
|C3|average data and supplier specific: qty x EF /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:231`|
|C4|distance: EF x distance x weight /1000; fuel: fuel x EF /1000; spend: value x EF /1000; site specific: (scope 1 + scope 2) x company share /1000; average data: volume x duration x EF /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:279`|
|C5|average: qty x share x EF /1000; supplier: (scope1 + scope2) /1000; waste type: qty x EF /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:374`|
|C6|distance: EF x distance x passengers (air, land, sea) or rooms x nights (hotel) /1000; fuel: /1000; spend: value x EF /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:419`|
|C7|average: passenger-distance x EF /1000; distance: EF x qty /1000; fuel: /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:518`|
|C8, C13|asset specific: (s1 + s2) /1000; average: floor area x EF /1000; lessor specific: totals x share % /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:589`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:889`|
|C9|as C4 with tonnes x distance|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:634`|
|C10|average: qty x EF /1000; site specific: (electricity, fuel, waste quantities x their EFs) /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:739`|
|C11|average and direct use: units x energy x lifetime x EF /1000; indirect: units x EF /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:772`|
|C12|average: qty x weight x blended EF (recycled, landfilled, incinerated shares /100) /1000; material composition: weighted sum of percent x EF; supplier: cradle-to-gate /1000; waste specific: qty x EF /1000|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:815`|
|C14|average: (floor area x EF, or EF alone for the franchise-number method) x allocation % /100; franchise specific: total emissions x allocation as typed|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:933`|
|C15|average: (revenue / 100,000,000 x EF) estimated total, allocated by share; investment specific: (investee scope1 + scope2) / share|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:978`|

Factor lookup for these uses the same key join and `payload.source` or the first source, and returns factor 0 (no error) when the source is missing (`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:56`). Grid columns "Emission Factor" and "Source" are hidden per category and method (`src/app/(user)/sites/[siteId]/assessment/_form/config/grid-hidden-columns.ts:1`). Per-category field lists and examples belong to [question-catalog.md](question-catalog.md); three examples per C-category are not provided here (open question).

## Screens

|Screen|Content|Filters and actions|Empty, error|Access|
|---|---|---|---|---|
|Entry page (E1)|Breadcrumb (site name to `/sites`, scope title, question name and methodology), year and month selector, progress bar, title with info tooltip, buttons Bulk Import, View History, Skip & Next, the form, the entry grid, a fixed footer|Date change reloads the same code for the new period (query `?year&month`, or the legacy path form). Footer shows "Emission From <name>" (Q19: "Emission Avoided From") and the sum in tCO2e, Previous/Next move through the scope steps (every methodology of a C-category is a step)|Redirect to `/login`, not found, load-failure errors listed in E1|Signed in + feature|
|Left menu|Questions of the scope with filled markers; modular scope lists C-categories with their methodologies from E12; scope tabs hide questions whose feature state is `hidden`|Calls E11 when the open month is not the page's month|None|Same|
|Entry form|Fields in config order, conditional visibility, dependent selects, file field (default max 5 MB, client check only), airport autocomplete with Q10 distance and optional route calculator|Save, Save and continue, Reset; selects disabled while editing; methodology field hidden when chosen in the menu|Field messages from the validation engine|Same|
|Entry grid|One row per entry: configured columns (fields with `showInEntryTable:false` omitted), emission, period, approval status column (only when some row has a status), actions: history, edit, delete; row selection for bulk delete (rows in review not selectable)|Select, bulk delete with confirm, row history drawer|Empty grid message, toasts in E4/E5|Same|
|Bulk import dialog|Spreadsheet-like grid, template download per question or category/methodology, `.xlsx` upload (type check), editable rows with per-row errors, batch progress "Processing batch X of Y..."|Add row, duplicate, clear all, clear rows with issues, submit|`Please fill in at least one row before submitting`, `Please fix validation errors before submitting`, `Cleared all rows with validation issues`, `Template download failed. Please ensure templates are generated using scripts/generate-excel.ts.`, `Please select a valid Excel file (.xlsx)`, `Import failed. Please check the file format.`, `Imported <n> row(s) successfully`|Feature `ghg.bulk_import` enabled|
|Question history drawer|Paged (20) audit entries for the whole question, month and site, with changed field names and counts|Page|none|Same|
|Row history drawer|Timeline of one entry with diffs, approval decisions and comments|-|none|Same|
|`/form/[id]`|Renders the form for any code id and `?year` with no entry, no site and no submit target|-|Not found when no config|No sign-in check in the page (open question)|

Import parsing rules worth keeping: the period cell accepts text like `Mar 2026`, `March-26` or numbers like `3/2026` (two-digit year gets `20` prefix) and fills the row's month and year; for fields with both `consumption` and `travel`, a passenger-km row keeps the value in `travel` and clears `consumption`, other units the opposite; Q10 and C6 distance-based rows with airports and no distance get the airport distance (rounded) written to both `travel` and `consumption` (`src/app/(user)/sites/[siteId]/assessment/_form/components/BulkImportGrid.tsx:1133`, `src/app/(user)/sites/[siteId]/assessment/_form/components/BulkImportGrid.tsx:1693`, `src/app/(user)/sites/[siteId]/assessment/_form/components/BulkImportGrid.tsx:1788`).

## Reports and exports

- Template workbook (E13): `.xlsx`; per-question layout from the form config; first columns Year and Month (non-C codes); values come from option lists of the config for that year and month.
- No export of entries lives in this module (the old `/api/assessment/download` is a stub). Entry data feeds the report, dashboard and decarbonisation modules; the number source is the `entries.emission` and `ghg_protocol_entries.emission` columns of approved, non-deleted rows.
- Footer sum on the entry page: approved rows only when maker-checker is on, all rows when off; two decimals; unit label `tCO2e`.

## Edge cases and quirks

|#|Behavior|Tag|Citation|
|---|---|---|---|
|1|Edit reuses the stored factor and stored select values; a price change never reaches old entries. Server does not enforce the UI's disabled selects|KEEP the factor freeze; FIX server-side enforcement of locked fields|`src/app/api/assessment/v2/update/route.ts:469`|
|2|Insert and bulk trust a client-sent `emissionFactor`, `emissionSource`, `unitLabel` in the payload (the factor is used as is)|FIX (a client can set any factor)|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:229`|
|3|No server minimum on numbers; negatives fail late in calculation with `Error: Consumption cannot be negative`, and update hides every validation or calculation error behind `Error updating assessment`|FIX (validate early, return the real message)|`src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts:61`, `src/app/api/assessment/v2/update/route.ts:454`|
|4|Update has no date checks and takes the config year from the body, not the entry|FIX|`src/app/api/assessment/v2/update/route.ts:150`|
|5|`isValidDate` accepts month names (`march`) but the month is stored as sent, so `entry_month` can be a name while all queries use numeric strings|FIX (normalize to 1-12)|`src/utils/is-future-date.ts:10`, `src/app/api/assessment/v2/insert/route.ts:210`|
|6|Future-date check uses server local time; the page check uses Asia/Kolkata|DECIDE one clock|`src/utils/is-future-date.ts:42`, `src/utils/date-boundary-validator.ts:22`|
|7|Bulk checks only the body month and year; rows with their own `month`/`year` are not checked, so future or pre-2015 periods can be imported|FIX|`src/app/api/assessment/v2/bulk-insert/route.ts:206`|
|8|File is uploaded before validation and calculation; a rejected insert leaves an orphan R2 object. No server file type or size check (5 MB is client only)|FIX|`src/app/api/assessment/v2/insert/route.ts:110`|
|9|Q17 child silently skipped on any failure; user sees only the Q4 saved|DECIDE (warn the user or block)|`src/app/api/assessment/v2/insert/route.ts:300`|
|10|Q4 edit syncs only the first Q17 child; delete removes all children. Editing a Q17 rewrites its parent Q4|KEEP the pairing, DECIDE whether Q17 should be editable|`src/app/api/assessment/v2/update/route.ts:293`|
|11|Single delete checks only the entry's own feature; bulk delete additionally requires `ghg.scope3.defra` for Q4 and `ghg.scope2` for Q17|DECIDE one rule|`src/app/api/assessment/v2/delete/route.ts:77`, `src/app/api/assessment/v2/bulk-delete/route.ts:104`|
|12|Update and delete never look at the site's state, so rows of a locked site (`is_deleted = 2`) can still be edited or deleted while insert, skip and bulk say `Site not found`|DECIDE (see [sites.md](sites.md))|`src/app/api/assessment/v2/update/route.ts:72`, `src/lib/maker-checker/setting.ts:51`|
|13|Skip writes no audit row, returns success when any row exists, and a skipped question counts as attempted in the progress bar but not in the filled marker|DECIDE|`src/app/api/assessment/v2/skip/route.ts:84`, `src/models/entries-models/get.ts:436`|
|14|Revision endpoints and by-scope check org only, not the site assignment; entry page also has no site-access check|FIX|`src/app/api/assessment/v2/revisions/[entryId]/route.ts:44`, `src/app/api/questions/by-scope/route.ts:42`|
|15|Revision list for a question only collects ids of non-deleted entries, so history of deleted entries disappears there (still reachable by id)|DECIDE|`src/app/api/assessment/v2/revisions/question/route.ts:56`|
|16|Methodology route has no feature check on the page; unknown C-methodology yields emission 0 and missing source yields factor 0, both silent|FIX|`src/app/(user)/ghg-emission/[site_token]/scope-3/[category_slug]/[methodology_slug]/page.tsx:121`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:147`|
|17|Method key spellings differ: forms and handlers use `frenchises_specific_method`, `investmentspecific_method`; navigation uses `franchise_specific_method`, `investment_specific_method` and omits some methods (C4 average and site specific, C9, C7 and others)|FIX|`src/utils/ghg-slug-resolver.ts:57`|
|18|C14 franchise-specific multiplies by the typed allocation as is (no /100) while C14 average divides by 100; C15 average stores the unallocated total in `emission` and the allocated figure only in `info.total_emissions`|DECIDE|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:960`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts:994`|
|19|Q13 and Q18 are duplicate forms with different units (`tonne.km` vs `tonne_km`) and very different factors for the same vehicle|DECIDE which is correct|`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q13.json:732`, `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q18.json:722`|
|20|Eight US sub-region contexts in Q4 and Q19 have a state code as the unit key|FIX the data|`src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q4.json:4941`|
|21|Bulk Q10: the importer writes the distance to both `travel` and `consumption`; Q10 treats a non-null `consumption` as the whole total, ignoring passengers. Whether `consumption` survives the row sanitizing is not verified|DECIDE after verifying|`src/app/(user)/sites/[siteId]/assessment/_form/components/BulkImportGrid.tsx:1804`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:158`|
|22|Unexpected errors return the raw `error.message` (delete, bulk-delete, skip, insert catch)|FIX (generic message, log detail)|`src/app/api/assessment/v2/delete/route.ts:126`|
|23|Legacy v1 delete and skip, the stub download route and the unused revision of `GET /api/download-template` without route-level sign-in|DECIDE removal|`src/app/api/(user)/assessment/skip/route.tsx:23`|
|24|Bulk import is atomic per batch of 50, not per upload|DECIDE|`src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFormDetailV2.tsx:394`|
|25|Lowercase `q1` passes the feature test and the question lookup but fails in the calculation dispatch|FIX|`src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts:805`|

## Open questions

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

## Sources

- Routes: `src/app/api/assessment/v2/insert/route.ts`, `src/app/api/assessment/v2/update/route.ts`, `src/app/api/assessment/v2/delete/route.ts`, `src/app/api/assessment/v2/bulk-insert/route.ts`, `src/app/api/assessment/v2/bulk-delete/route.ts`, `src/app/api/assessment/v2/skip/route.ts`, `src/app/api/assessment/v2/revisions/[entryId]/route.ts`, `src/app/api/assessment/v2/revisions/question/route.ts`, `src/app/api/questions/by-scope/route.ts`, `src/app/api/ghg-protocol/metadata/route.ts`, `src/app/api/(user)/download-template/route.ts`, `src/app/api/(user)/assessment/delete/route.tsx`, `src/app/api/(user)/assessment/skip/route.tsx`, `src/app/api/(user)/assessment/download/route.tsx`.
- Pages: `src/app/(user)/ghg-emission/[site_token]/[scope_slug]/[category_slug]/page.tsx`, `src/app/(user)/ghg-emission/[site_token]/scope-3/[category_slug]/[methodology_slug]/page.tsx`, `src/app/(user)/sites/[siteId]/assessment/[question]/[year]/[month]/page.tsx`, `src/app/form/[id]/page.tsx`.
- Form engine and server: `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-emission.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/server/calculate-ghg-emission.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/server/emission-factor-loader.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/server/get-entries.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/validators.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/resolvers.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/lib/form-engine/types.ts`, `src/app/(user)/sites/[siteId]/assessment/_form/config/grid-hidden-columns.ts`.
- Screens: `src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFormDetailV2.tsx`, `src/app/(user)/sites/[siteId]/assessment/_form/components/formClient.tsx`, `src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentEntriesGridV2.tsx`, `src/app/(user)/sites/[siteId]/assessment/_form/components/AssessmentFooterV2.tsx`, `src/app/(user)/sites/[siteId]/assessment/_form/components/BulkImportGrid.tsx`, `src/app/(user)/sites/[siteId]/assessment/_form/components/form-engine/FormEngine.tsx`, `src/app/(user)/sites/[siteId]/assessment/[question]/[year]/[month]/MenuNav.tsx`.
- Config: `src/app/(user)/sites/[siteId]/assessment/_form/config/questions/2026/Q1.json` through `Q19.json`, `src/app/(user)/sites/[siteId]/assessment/_form/config/ghg-protocol-questions/2026/` (C1-C15).
- Models and helpers: `src/models/entries-models/entryReviewLock.ts`, `src/models/entries-models/get.ts`, `src/models/question-models/get.ts`, `src/services/database-form-engine/getFormSchemaForYear.ts`, `src/utils/is-future-date.ts`, `src/utils/date-boundary-validator.ts`, `src/utils/ghg-slug-resolver.ts`, `src/utils/site-filter.ts`, `src/lib/feature-access/catalog.ts`, `src/lib/feature-access/routes.ts`, `src/lib/maker-checker/setting.ts`, `src/types/revision-history.ts`, `src/messages/en/sites.json`, `src/messages/en/ghg.json`.
- Platform docs: [_platform/data-model.md](_platform/data-model.md), [_platform/auth-and-permissions.md](_platform/auth-and-permissions.md), [_platform/multi-tenancy.md](_platform/multi-tenancy.md), [_platform/glossary.md](_platform/glossary.md).
- Appendix: [question-catalog.md](question-catalog.md) (fields and options, written separately).
