# Review: files.md

Reviewer: independent, fresh. Selection method: every distinct claim in Actors, Operations and Screens was numbered in document order; the first 22 were read at source in D:/esgtech-main-dev (read only), plus a sweep of the inventory for missing operations and a dedicated check of upload limits and download permissions as requested. No live requests, no secrets opened.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Attachment download: 401, 400, candidate keys, esg_entries own org undeleted, esg_report fallback, 404, feature, 300 s redirect, 500 raw message|src/app/api/attachments/download/route.ts:26-111|CONFIRMED, 403 body shape difference added|
|2|esg_report rows have no deleted filter; report URL preferred over cover image|download/route.ts:62-87|CONFIRMED|
|3|Legacy full URL stripped to path before signing|download/route.ts:9-24, :101|CONFIRMED|
|4|Document download: 400 before auth, 401, entries then ghg_protocol_entries, own org|src/app/api/document/download/route.ts:13-34|CONFIRMED|
|5|Feature by question code, null denies|document/download/route.ts:39-42; src/lib/feature-access/catalog.ts:227-233|CONFIRMED|
|6|Streams object, name strips leading `digits_`, attachment disposition, 500 text|document/download/route.ts:47-71|CONFIRMED|
|7|Document API uses key exactly, no normalization|document/download/route.ts:21|CONFIRMED|
|8|GHG viewer page: unauthorized text, esg_entries then ghg_protocol_entries, no feature check, 300 s|src/app/document/ghg/[...key]/page.tsx:78-135|CONFIRMED|
|9|`/file` prefix allow-list (13 prefixes)|src/app/file/[...slug]/page.tsx:12-27|CONFIRMED|
|10|`/file` traversal check on undecoded key then decode, 3600 s, errors 404|file/[...slug]/page.tsx:34-61|CONFIRMED|
|11|`/file` has no session or org check|file/[...slug]/page.tsx:8-62|CONFIRMED|
|12|Global gate redirects unauthenticated only for dashboard, sites, report, esg|src/proxy.tsx:188-199|CONFIRMED|
|13|Feature mapping names only `/api/document/download` among these routes|src/lib/feature-access/routes.ts:174|CONFIRMED|
|14|`/attachments` redirect: fewer than 3 segments, empty filename 404, redirect to `/file/...`|src/app/attachments/[...slug]/page.tsx:14-38|CONFIRMED; `redirect()` inside try/catch added as quirk|
|15|Admin browser levels and queries|src/models/attachments-models/GetAttachments.tsx:35-122|CONFIRMED|
|16|Listing capped at 1000 keys, no continuation|src/utils/r2-storage.ts:334-343|CONFIRMED|
|17|Folder click adds next query value; file click opens viewer URL in new tab|src/app/admin/attachments/Document.tsx:8-19; src/utils/file-urls.ts:23-39|CONFIRMED|
|18|GHG entry key shape `attachments/{org}/{site}/assessment_{year}_{month}/{timestamp}_{name}`|src/app/api/assessment/v2/insert/route.ts:113-119; src/utils/r2-storage.ts:188|CONFIRMED|
|19|Content type from supplied type, else filename|src/utils/r2-storage.ts:194, :459|CONFIRMED|
|20|Admin page guard for `attachments.view`|src/app/admin/attachments/layout.tsx:4; src/types/admin-access.ts:18|CONFIRMED (guard seen in search, layout file not re-read)|
|21|Inventory lists `POST /api/pdf/extract-text` under files|inventory.md:624|CONTRADICTED by omission: spec had no section for it (added)|
|22|Spec points to platform doc for upload limits and states none|files.md Purpose|CONTRADICTED by omission: limits had to be verified at source (added)|

## Upload limits verified (requested)

- Browser size limit 5,242,880 bytes for every GHG question form (557 config files all carry the same size and accept list) and the ESG evidence card default (src/components/FileUpload.tsx:14, :39-44; FileField.tsx:57).
- Browser type filter is the picker `accept` only: GHG `.pdf,.xlsx,.xls,.doc,.docx,.png,.jpg,.jpeg`, ESG card `.docx, .pdf, .xlsx, .jpg, .jpeg, .png, .ppt, .pptx, .csv`. No JavaScript type check.
- The four upload routes check neither size nor type (assessment insert and update, ESG entries insert, ESG report update). Next config sets no body limit.

## Download permissions verified (requested)

- Both APIs and the GHG viewer filter by the caller's own `org_id`; staff are not exempt. Only the APIs enforce a feature flag. `/file/*` and `/attachments/*` need no session.

## Corrections applied to files.md

1. Added `POST /api/pdf/extract-text` (actors row, operation, quirks, sources).
2. Added "Upload attachments" with the verified browser limits, absent server limits, key shapes, who can upload, and orphan upload on unknown question.
3. Added ESG evidence and cover image key shapes and corrected the browse quirk (ESG evidence appears, GHG does not, cover images do not).
4. Attachment API: feature denial uses a different response body than other errors.
5. `/attachments` redirect inside try/catch recorded as FIX with an open question.
6. Added a download permission summary and five edge-case rows; open questions extended.

## Residual gaps

- Whether `/attachments/*` really returns 404 for existing files needs a run; recorded as open.
- Caller of the extract-text API and any hosting body-size limit are not in source.
- The Purpose paragraph's references to platform docs, retention and the cleanup job were not re-read.

## main-dev update (d4a35ffd2)

Source now `D:/esgtech-maindev`. Drift list: 8 of 31 cited files.

Re-verified: `ESGAssessmentCard.tsx` (accept list `:610-613`), `FileUpload.tsx` (5 MB default `:14`, size check `:39-60`), `admin/attachments/{page,Document,Folder}.tsx`: dark-mode class changes only, same line counts, behaviour unchanged. `proxy.tsx` unauthenticated redirect list and read-only block (`:29`, list now `:194`). `catalog.ts` question-code feature mapping (now `:236-242`, same rules). `routes.ts` `/api/document/download` mapping (now `:187`).

Changed: three line cites (`proxy.tsx:192` to `:194`, `routes.ts:174` to `:187`, `catalog.ts:227-233` to `:236-242`).

Removed or added: nothing. No new upload, attachment or file routes on main-dev.

Gaps: files not in the drift list were not re-read. Server-side upload validation is still absent on main-dev as far as the cited routes show.

## Corrections found while building M9 attachments (2026-12-17)

1. Update stores a new file's key under the form's file field (`supporting_document` in 79 of 83 form versions, `supporting_doc` in 4), not as `supporting_doc`; it drops `supporting_doc`, `supporting_document`, `supporting_document_url` and `file_url` from `info` first. With no file field it writes `supporting_doc` (`src/app/api/assessment/v2/update/route.ts:204-215`). Insert writes `supporting_doc` (`insert/route.ts:196`). A new file on an edit sets `file_url` whether or not the entry had one, and counts as a change for the approval rule (`update/route.ts:231`, `:252-253`).
2. Only update deletes stored objects (the replaced or removed one, at once, `update/route.ts:255-271`); entry and site deletes keep them. A return flight's two rows share one key (`insert/route.ts:351`), so editing one leg's file deleted the object the other leg still pointed at, and that leg's download then failed. FIX (a wrong message): the rebuild deletes after commit and only when no undeleted entry still uses the key.
3. The edit form's file value is `info[<file field>]`, while "Current: …" shows `info[<file field>] || supporting_doc || file_url` (`form-engine/FormEngine.tsx:646-658`). An entry inserted with a file has only `supporting_doc`, so saving an edit without touching the file sent an empty field and deleted the file the form showed as current. The removal also counts as a change, so an untouched edit of an Accepted entry goes back to review under maker-checker and leaves the reports until approved again (`update/route.ts:231`). Overridden by ADR 0024 (5): the rebuild's edit form starts the field with the stored key, so leaving it as shown keeps the file and the approval.
4. The browser's 5 MB and accept-list checks had no server counterpart (see Upload limits). The rebuild checks the field's own `file` config (`accept`, `maxSize`, `maxSizeMessage`) and the first bytes on the server as well (security-findings), and stores the upload before the save only as an unclaimed object, removed after a day if no save claims it.
5. The grid's Supporting Document column (`AssessmentEntriesGridV2.tsx:424-490`) sits between the emission and remarks columns, shows a download icon for a stored file, else a link icon for a typed URL-looking value in `supporting_document_url || supporting_document || supporting_doc`, else a dash. Kept.
