# Review: _platform/files-and-storage.md

Reviewer: fresh independent reviewer. Source: D:/esgtech-main-dev, read only, no live requests.
Selection method: the spec's 31 atomic claims were numbered C1-C31 in document order (logo 1-4, GHG 5-6, ESG 7-8, help 9, knowledge 10-12, chat 13-16, BRSR 17-20, supplier 21-26, download 27-30, cleanup 31). `python random.seed(20261212); random.sample(range(1,32),15)` gave C1, C3, C4, C5, C6, C9, C10, C12, C16, C18, C20, C21, C23, C25, C30.
Status: 15 of 15 checked. Spec updated.

## Claims checked

|#|Claim|Source read|Verdict|
|---|---|---|---|
|C1|Logo upload needs a non-impersonating org admin, exactly one company_image and no other fields|src/app/api/organization/logo/route.ts:20, src/app/api/organization/logo/route.ts:23, src/app/api/organization/logo/route.ts:35|Partly right. Role and impersonation check is at line 23 (403), sign-in at line 20 (401). The spec did not cite line 23 or give the statuses.|
|C3|Policy limits 25 million pixels, 1,600 edge, 220 and 48 minimums|src/utils/companyLogoPolicy.ts:3, src/server/organization/companyLogoValidation.ts:98, src/server/organization/companyLogoValidation.ts:222|Values right, meaning wrong. 220 and 48 apply to the visible logo after background trimming, not file dimensions. The 1,600 resize applies to the validation copy, and stored PNG or JPEG bytes are the original.|
|C4|Replacement stores with random prefix, compare-and-set, discards on conflict, audits, cleans old object|src/app/api/organization/logo/route.ts:63, src/app/api/organization/logo/route.ts:75, src/app/api/organization/logo/route.ts:90, src/app/api/organization/logo/route.ts:96|Right. Missing: key shape, SVG and WebP stored as converted PNG, previous key deleted only inside the org image prefix, 404, 409 and 500 messages.|
|C5|GHG entry file goes under organization, site and assessment_year_month with timestamp plus filename|src/app/api/assessment/v2/insert/route.ts:45, src/app/api/assessment/v2/insert/route.ts:116, src/app/api/assessment/v2/insert/route.ts:217|Right. Missing: upload runs before question lookup and form validation, so a rejected entry leaves an orphan object. File name is not sanitized.|
|C6|No per-extension or maximum byte check in the GHG branch|src/app/api/assessment/v2/insert/route.ts:44, src/app/api/assessment/v2/update/route.ts:111|Right, and the update handler has none either. A comment at src/models/supplier-models/Files.ts:30 says the host rejects bodies over 4.5 MB.|
|C9|Help attachment is read into bytes and uploaded with its extension|src/app/api/(user)/help/insert/route.tsx:14, src/app/api/(user)/help/insert/route.tsx:32, src/app/api/(user)/help/insert/route.tsx:47|Right but incomplete. No sign-in check, user_id and org_id come from the form, upload precedes validation, key format and mail reference missing.|
|C10|Knowledge attachment requests a signed upload by filename|src/app/api/admin/knowledge/presigned-url/route.ts:7, src/app/api/admin/knowledge/presigned-url/route.ts:14, src/app/api/admin/knowledge/presigned-url/route.ts:26|Incomplete. Needs ai_settings.view, link lasts 3600 seconds, key is ai-knowledge/timestamp_safe name, and the contentType query value is read but never applied.|
|C12|Declared size above 50 MiB returns "File too large (max 50MB)"|src/app/api/admin/knowledge/route.ts:16, src/app/api/admin/knowledge/route.ts:76, src/app/api/admin/knowledge/route.ts:79|Right. The size is the client's declaration and r2_key is unchecked (line 64, 85). Deleting a document leaves the object (src/services/assistant/knowledgeStore.ts:382).|
|C16|Assistant: budgets 20,000 per file and 60,000 combined, blank text skipped|src/app/api/assistant/chat/route.ts:31, src/app/api/assistant/chat/route.ts:49, src/app/api/assistant/chat/route.ts:69, src/app/api/assistant/chat/route.ts:74|Wrong for non-PDF text: only PDFs get the 20,000 cap and truncation note. Other text is capped only by the remaining combined budget. Images are uncapped. An exhausted budget breaks the loop, so later files, images included, are ignored.|
|C18|BRSR upload year defaults to current year when absent|src/app/api/brsr/upload/route.ts:19, src/app/api/brsr/upload/route.ts:25|Right. A non-numeric year gives NaN. Missing: the raw workbook is also written to public/uploads/brsr (lines 31-43).|
|C20|Worker workbook byte limit is floor of configured positive finite MiB times 1,048,576, else 100 MiB, equality passes|src/lib/brsr-xbrl/validation.ts:64, src/lib/brsr-xbrl/validation.ts:66, src/lib/brsr-xbrl/validation.ts:75|Right. Size comparison is line 75 (less than or equal). The spec cited 73.|
|C21|Supplier evidence needs owned assessment in invited or in_progress, or action open or reopened, question in questionnaire, slot in question|src/models/supplier-models/Files.ts:55, src/models/supplier-models/Files.ts:62, src/models/supplier-models/Files.ts:73|Right. Slot is a grid row for grid questions and a listed document otherwise; a null slot is allowed. The question and slot are checked at registration, not at link issue.|
|C23|Reject unsupported type, over 25 MiB, zero length in that order with fileType, fileTooBig, fileEmpty|src/models/supplier-models/Files.ts:16, src/app/api/supplier-portal/assessments/[ref]/files/upload-url/route.ts:15|Right, but the check runs twice: on the declared name and size when the link is requested, and on the stored size at completion.|
|C25|Completion requires folder, no double dot, existence, acceptable size and matching content type; invalid location or type gives uploadIncomplete|src/models/supplier-models/Files.ts:39, src/models/supplier-models/Files.ts:41, src/models/supplier-models/Files.ts:46|Partly wrong. A size or type problem gives fileType, fileTooBig or fileEmpty, only location, missing object or content-type mismatch gives uploadIncomplete. Any failure after the existence check deletes the stored object.|
|C30|Report download matches report_url and organization, checks storage, supports inline=1|src/app/api/reports/download/route.ts:34, src/app/api/reports/download/route.ts:65, src/app/api/reports/download/route.ts:75|Incomplete. It also needs status published (or preview with preview=1 and the caller's own preview), site scope, prefers the locale variant, inline streams through the server as application/pdf with no-store.|

## Corrections applied to the spec

1. Logo: added 401 and 403 split, validation order, visible-area meaning of 220 and 48, stored bytes versus validation copy, unsafe SVG patterns, SVG and WebP stored as PNG, key shape, error statuses. (src/app/api/organization/logo/route.ts:23, src/server/organization/companyLogoValidation.ts:21, src/server/organization/companyLogoValidation.ts:275)
2. Added the admin organization insert and update logo path and the pending held file with its cleanup. (src/app/api/(admin)/organization/update/route.tsx:277, src/models/admin-models/ChangeRequests.ts:149, src/models/admin-models/ChangeRequests.ts:329)
3. GHG create and update: orphan upload when validation fails, update deletes the old or removed object before the database write. ESG evidence: no extension or size check, reviewer path discards the upload, clearing leaves the object, cover image upload added. (src/app/api/assessment/v2/update/route.ts:252, src/app/api/(user)/esg/entries/insert/route.tsx:136, src/app/api/(user)/esg/report/update/route.tsx:50)
4. Help: no sign-in check, identity from the form, key format. Knowledge: permission, 3600 seconds, ignored contentType, unchecked key, object not removed on delete.
5. Assistant: caps apply by file type. BRSR upload: local copy and no type or size check.
6. Supplier: error mapping, double check, object deletion on failure, delete and discard rules.
7. Added storage layout, signed link lifetimes, viewer access boundary table (including the routes that have no sign-in check) and cleanup coverage.

## Residual gaps

* No evidence for the deployed request body limit beyond the comment at src/models/supplier-models/Files.ts:30.
* Whether src/app/file/[...slug]/page.tsx and src/app/api/(admin)/organization/image/route.ts are meant to be public is a product decision. The proxy has no rule for them (src/proxy.tsx:73, src/proxy.tsx:190).
* Bucket lifecycle rules are set by an operator script, so the live bucket state is unknown.

## main-dev update (d4a35ffd2)

Source now `D:/esgtech-maindev`. Drift list: 5 of 39 cited files.

Re-verified: `organization/update/route.tsx` logo store and remove (now `:279`, `:290`, `:448`, `:488`); `assistant/chat/route.ts` (the only change is an added `active = 1` filter on the user lookup at `:107`, so `:170` is now `:171`); `export-dashboard-pdf/route.ts` upload and 3,600 s signed URL (now `:113`, `:114`); `routes.ts` (`:172`) and `proxy.tsx` (`:210`) citations.

Changed: the cites above.

Removed or added: the dashboard PDF route now also takes a `downloadName` query value that only changes the file name (`export-dashboard-pdf/route.ts:141`, `:153-159`); KPI reports are stored in R2 under `<env>/organizations/<org>/kpi-reports/` (`src/server/reports/kpi-roadmap/storedReport.ts:72-74`), replaced when the fingerprint changes (`:90-91`). Neither is added to the doc itself; the KPI doc owner should confirm.

Gaps: KPI report storage is not described in the retention section.
