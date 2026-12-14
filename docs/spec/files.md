# Files

## Purpose

Lets staff and users open stored evidence, reports and attachments, and lets platform admins browse attachments by organization, site and assessment. Seven surfaces: admin attachment browser, two viewer pages, one redirect page, one retrieval API for attachment or report files, one document download API, and a PDF text extraction API. The upload limits that apply to the files these surfaces serve are documented under Operations, "Upload attachments". Upload contracts and retention are in [files and storage](_platform/files-and-storage.md); this module does not repeat them. (inventory.md:618-629)

## Actors and permissions

Policy source: [auth and permissions](_platform/auth-and-permissions.md); feature gates in [permissions](_platform/auth-and-permissions.md).

|Surface|Who|Check|Evidence|
|---|---|---|---|
|`/admin/attachments`|Platform admin holding `attachments.view`; super admin has all. Impersonated sessions are redirected away. No session goes to login. No admin context goes to `/`.|`requireAdminPermission` redirects 401 to `/login`, other denial to `/admin/access-denied`|src/app/admin/layout.tsx:13, src/app/admin/layout.tsx:17, src/app/admin/layout.tsx:33, src/app/admin/attachments/layout.tsx:4, src/models/user-models/AdminAccess.ts:106, src/models/user-models/AdminAccess.ts:116, src/types/admin-access.ts:18|
|`GET /api/attachments/download`|Signed-in user. Row must belong to the user's organization. Organization needs the resource's feature.|401, 400, 404, 403|src/app/api/attachments/download/route.ts:29, src/app/api/attachments/download/route.ts:52, src/app/api/attachments/download/route.ts:93|
|`GET /api/document/download`|Signed-in user with matching undeleted GHG entry in own organization and the question's GHG scope feature.|400, 401, 404, 403|src/app/api/document/download/route.ts:13, src/app/api/document/download/route.ts:16, src/app/api/document/download/route.ts:36, src/app/api/document/download/route.ts:39|
|`/document/ghg/[...key]`|Signed-in user, own organization row. No feature check.|“Unauthorized” or “File not found” text|src/app/document/ghg/[...key]/page.tsx:81, src/app/document/ghg/[...key]/page.tsx:98, src/app/document/ghg/[...key]/page.tsx:111|
|`/file/[...slug]`|No sign-in or organization check in the page. Only key prefix and traversal checks.|404|src/app/file/[...slug]/page.tsx:12, src/app/file/[...slug]/page.tsx:27, src/app/file/[...slug]/page.tsx:34|
|`/attachments/[...slug]`|No check beyond object existence.|404|src/app/attachments/[...slug]/page.tsx:14, src/app/attachments/[...slug]/page.tsx:29|
|`POST /api/pdf/extract-text`|Any signed-in user. No organization or feature check.|“Unauthorized”, “File is required”, “Only PDF files are supported”; every error is HTTP 500 through `commonResponse`|src/app/api/pdf/extract-text/route.ts:10, src/app/api/pdf/extract-text/route.ts:18, src/app/api/pdf/extract-text/route.ts:22|

Who can download what, in summary: only signed-in users of the organization that owns the row, through the two download APIs and the GHG viewer page, with the feature check on the APIs only. Growlity staff are not exempt from the organization filter: the APIs compare the row's `org_id` with the caller's own `org_id` (`src/app/api/attachments/download/route.ts:52`, `src/app/api/document/download/route.ts:23`), so staff reach client files through impersonation, or through the unauthenticated `/file/*` viewer that the admin browser links to (`src/app/admin/attachments/Document.tsx:8-19`, `src/utils/file-urls.ts:31-39`). Upload is covered below.

The global gate lets `/file`, `/attachments` and `/document/ghg` pages pass without a session: the unauthenticated redirect list is only dashboard, sites, report and esg, and feature mapping names only `/api/document/download` among these routes. (src/proxy.tsx:194, src/lib/feature-access/routes.ts:187)

Impersonation read-only blocking applies to write methods only per `isBlockedInReadOnly`; all routes here are reads. (src/proxy.tsx:29)

## Data

Shared tables, see [data model](_platform/data-model.md). No table is owned by this module; it reads these columns:

|Table|Column read|Filter|Evidence|
|---|---|---|---|
|esg_entries|file_url|is_deleted 0, org_id equal|src/app/api/attachments/download/route.ts:49, src/app/document/ghg/[...key]/page.tsx:94|
|esg_report|report_url, cover_image|org_id equal, no is_deleted filter|src/app/api/attachments/download/route.ts:62|
|entries|id, org_id, file_url, ques_code|file_url equal, is_deleted 0, org_id equal|src/app/api/document/download/route.ts:18|
|ghg_protocol_entries|same|same|src/app/api/document/download/route.ts:27|
|organizations|org_code, company_name|is_deleted 0, org_code in list. No organization-scope filter (platform admin view).|src/models/attachments-models/GetAttachments.tsx:45|
|sites|site_code, name|is_deleted 0, org_code, org_id, site_code in list|src/models/attachments-models/GetAttachments.tsx:113|
|esg_assessment|id, quarter|is_deleted 0, org_code, site_code, org_id, site_id|src/models/attachments-models/GetAttachments.tsx:70|

### Storage paths

|Area|Key shape|Evidence|
|---|---|---|
|GHG entry attachment|`attachments/{org_code}/{site_code}/{assessment_id}/{filename}`. Entry creation uses assessment_id `assessment_{year}_{month}` and filename `{timestamp}_{original name}`.|src/utils/r2-storage.ts:188, src/app/api/assessment/v2/insert/route.ts:114|
|Reports|`reports/{org_code}/{period}/{site_id}_{period}.pdf`, `reports/{org_code}/organization_report/{org_id}_{site_ids}_{date}.pdf`|src/utils/r2-storage.ts:134, src/utils/r2-storage.ts:161|
|Help|`help/{user_id}_{filename}_{date}.{ext}`|src/utils/r2-storage.ts:215|
|Company image|`{env}/organizations/{org_code}/images/{timestamp}_{filename}`. env is APP_ENV, else production or local by NODE_ENV. Org code and filename have non-alphanumeric characters (besides `_ - .` for names) replaced with `_`.|src/utils/r2-storage.ts:241, src/utils/r2-storage.ts:246, src/utils/r2-storage.ts:249|
|ESG assessment evidence|`attachments/{org_code}/{site_code}/{esg_assessment id}/{slug}.{ext}`. The slug is `{first letter of esg_type}_{sub_type}_{ques_code}_{original base name}` slugified, with the client's extension and no timestamp, so the same name for the same question overwrites.|src/app/api/(user)/esg/entries/insert/route.tsx:81-104|
|ESG report cover image|`attachments/{org_code}/reports/cover_images/{slug}.{ext}` with slug `cover_image_{original base name}`|src/app/api/(user)/esg/report/update/route.tsx:50-71|
|Job status|`reports/jobs/{job_id}.json`|src/utils/r2-storage.ts:269|

Content type on upload is the supplied type, else inferred from extension (table at src/utils/r2-storage.ts:462), else `application/octet-stream`. (src/utils/r2-storage.ts:194, src/utils/r2-storage.ts:490)

Protected prefixes never removed by report cleanup: attachments, assessments, help, ai-knowledge, knowledge, emissions, factors, templates, organizations, company-images, audit-archive and their environment-prefixed forms. Temporary report prefixes: reports, environment-prefixed reports, experimental, test/reports, `materlityassesmennt_`. (src/utils/r2-storage.ts:42, src/utils/r2-storage.ts:67, src/utils/r2-storage.ts:81)

Stored `file_url` is the storage key. Legacy rows may hold a full URL; retrieval strips scheme and host and leading slashes before signing. (src/app/api/attachments/download/route.ts:9, src/app/api/attachments/download/route.ts:101)

## Operations

### Download ESG evidence or report file

Trigger: `GET /api/attachments/download?key=…`. (src/app/api/attachments/download/route.ts:26)

Ordered rules:
1. No user: 401 `{error: "Unauthorized"}`. (:29-30)
2. Missing `key`: 400 `{error: "Missing required parameter"}`. (:36-40)
3. Candidate keys are the raw key and the normalized key (URL path or leading slashes removed). (:43-46)
4. Look up `esg_entries.file_url` equal to any candidate, undeleted, own organization. Feature is `esg_score`. (:48-59)
5. If none, look up `esg_report` of own organization where `report_url` or `cover_image` equals a candidate. Feature becomes `reports.esg_score.preview`. Report URL is preferred over cover image. (:61-87)
6. Nothing found: 404 `{error: "File not found"}`. (:90-92)
7. Feature not enabled for the organization: 403 “Feature unavailable”. (:93-95)
8. Sign a read link valid 300 seconds and redirect to it. (:97-104)
9. Any thrown error: 500 with the error message, logged. (:105-110)

Side effects: none. Result: HTTP redirect. Quirk: the 500 body exposes the raw error message, against the platform rule of hiding raw errors. Response shape differs by step: 401, 400, 404 and 500 are `{error}`, but the feature denial in step 7 is the `commonResponse` shape `{data, message, status}` with HTTP 403 (:93-95). Open: whether esg_report rows lack a deleted filter intentionally.

### Upload attachments (source of the files above)

Four routes write into `attachments/…` and store the key: `POST /api/assessment/v2/insert` and `…/update` (GHG entries), `POST /api/esg/entries/insert` (ESG assessment evidence), and `…/esg/report/update` (report cover image). (src/app/api/assessment/v2/insert/route.ts:116, src/app/api/assessment/v2/update/route.ts:125, src/app/api/(user)/esg/entries/insert/route.tsx:94, src/app/api/(user)/esg/report/update/route.tsx:61)

Limits, all enforced only in the browser:

|Where|Allowed types (file picker `accept`)|Size limit|Evidence|
|---|---|---|---|
|GHG question forms (Q1-Q19, every year, and the GHG-protocol C1-C15 forms)|`.pdf,.xlsx,.xls,.doc,.docx,.png,.jpg,.jpeg`|5,242,880 bytes (5 MB); the file field default is also 5 MB when a form omits it. Counted in 557 form configs: 550 with this pair on the top level and 7 nested, none different.|src/app/(user)/sites/[siteId]/assessment/_form/components/form-engine/FileField.tsx:56-57, config files under src/app/(user)/sites/[siteId]/assessment/_form/config|
|ESG assessment evidence card|`.docx, .pdf, .xlsx, .jpg, .jpeg, .png, .ppt, .pptx, .csv`|5 MB (the upload component default)|src/app/(user)/esg/assessment/ESGAssessmentCard.tsx:610-613, src/components/FileUpload.tsx:14|

Browser rules: the component rejects a file larger than the limit with an alert “File size exceeds {n}MB limit” and does not set it (src/components/FileUpload.tsx:39-60). It does not check the file type; `accept` only filters the picker, so a dragged file of another type passes (src/components/FileUpload.tsx:39-44).

Server rules: none of the four routes checks size, extension or MIME type. They accept any file the client sends, and the stored content type comes from the file name extension (src/utils/r2-storage.ts:194, :459). No request body limit is configured in next.config.js; any limit comes from the hosting platform (not in source). GHG insert and update name the object `{Date.now()}_{original name}` unsanitized, under assessment folder `assessment_{year}_{month}` (src/app/api/assessment/v2/insert/route.ts:113-119, src/app/api/assessment/v2/update/route.ts:122-129).

Who can upload: the signed-in user of the owning organization with site access and the question's feature enabled (GHG insert: `ghgFeatureForQuestion`, src/app/api/assessment/v2/insert/route.ts:62-65, `userHasSiteAccess` :106). The ESG evidence route also lets any admin holding `organizations.update` upload for any organization's assessment (src/app/api/(user)/esg/entries/insert/route.tsx:64-73). In the GHG insert route the file is uploaded before the question lookup (:110-146), so an unknown question leaves an orphan object.

### Extract PDF text

Trigger: `POST /api/pdf/extract-text`, multipart field `file`. (src/app/api/pdf/extract-text/route.ts:8)

1. No user: “Unauthorized”. (:10-13)
2. No `file`: “File is required”. (:18-20)
3. Name must end `.pdf` and, if a MIME type is given, equal `application/pdf`; else “Only PDF files are supported”. (:22-24, src/services/pdf/extractText.ts:36-39)
4. Empty buffer throws “PDF buffer is empty”; a parse failure throws “PDF parsing failed: {reason}”. (src/services/pdf/extractText.ts:9-24)
5. Success: `{text}` with message “PDF text extracted”. (:29-33)

All errors are HTTP 500 (the shared `commonResponse` default), the raw error message is returned, and nothing is stored. No size limit is applied. The caller module is not identified here (see open questions).

### Download GHG entry document

Trigger: `GET /api/document/download?fileUrl=…`. (src/app/api/document/download/route.ts:10)

1. Missing `fileUrl`: 400 “Missing fileUrl”, checked before authentication. (:13)
2. No user: 401 “Unauthorized”. (:16)
3. Find undeleted `entries` row with that `file_url` in own organization; else same in `ghg_protocol_entries`. (:18-34)
4. No row or empty file_url: 404 “File not found”. (:36-38)
5. Feature from question code: C1-C15 gives `ghg.scope3.protocol`; Q1-Q3 `ghg.scope1`; Q4-Q5 `ghg.scope2`; Q6-Q19 `ghg.scope3.defra`; anything else null, which denies. Not enabled or null: 403 “Feature unavailable”. (:39-42, src/lib/feature-access/catalog.ts:236-242)
6. Stream the object (not a redirect). Name is the last key segment with every leading `digits_` group removed (example: `1785233300549_1785232144138_BRSR.pdf` becomes `BRSR.pdf`). Headers: stored content type or `application/octet-stream`, `attachment` disposition with UTF-8 percent-encoded name. (:47-67)
7. Storage failure: 500 “Error fetching file from storage”, logged. (:68-71)

Note: the lookup uses the key exactly as given; no normalization, unlike the attachment route.

### View GHG file page

Trigger: page `/document/ghg/{key segments}`. Joins segments with `/` and decodes. Same two-table lookup as above (esg_entries then ghg_protocol_entries; note first table differs from the download API, which uses entries). Shows signed link valid 300 seconds in a full-height embedded frame titled “GHG File Preview”. (src/app/document/ghg/[...key]/page.tsx:90-135)

States: no user shows “Unauthorized”; no match shows “File not found”. No feature check, so a disabled feature's file is still viewable here. The first 68 lines of the file are a commented-out earlier copy; ignore.

### View stored file

Trigger: page `/file/{key}`. (src/app/file/[...slug]/page.tsx:8)

1. Key is segments joined by `/`.
2. Key must start with one of: `reports/`, `attachments/`, `help/`, `esg-score-reports/`, `organizations/`, and `local|development|staging|production` forms of `organizations/` and `reports/`. Else log and 404. (:12-32)
3. Key containing `..` or `\` : 404. (:34-37)
4. Decode, check object exists; missing gives 404. (:39-46)
5. Sign read link valid 3600 seconds, show in full-height frame titled “GHG File Preview”. (:48-56)
6. Any error: 404. (:58-61)

Quirks: traversal check runs on the undecoded key, then the key is decoded, so an encoded `..` could pass the check. No ownership check: anyone who knows or guesses a key under an allowed prefix gets a one-hour link. The prefix check does not require a following organization match. See open questions.

### Redirect attachment path

Trigger: page `/attachments/{org_code}/{site_code}/{assessment_id}/{filename…}`. Fewer than 3 segments or empty filename: 404. Builds `attachments/{org}/{site}/{assessment}/{filename}`, checks existence, redirects to `/file/{that key}`; missing or error: 404. (src/app/attachments/[...slug]/page.tsx:14-38) The `redirect()` call is inside the `try` block with a catch that calls `notFound()` (:27-38). Next.js implements `redirect` by throwing, so the catch would intercept it and answer 404 even when the file exists. This is read from source and framework behavior, not run (see open questions).

The viewer-page URL builder produces `{app_url}/file/{key}`, default base `http://localhost:3002`. (src/utils/file-urls.ts:23-26, src/utils/file-urls.ts:31-39)

### Browse attachments (admin)

Trigger: page `/admin/attachments` with optional `org`, `site`, `assessment` query values. (src/app/admin/attachments/page.tsx:10)

Level is chosen by which values exist; the listing prefix is `attachments/`, `attachments/{org}`, `…/{site}`, `…/{assessment}`. (:32-41, src/models/attachments-models/GetAttachments.tsx:22-27)

|Level|Result|Evidence|
|---|---|---|
|None|Distinct org codes from the second key segment, mapped to undeleted organizations (name = company name).|src/models/attachments-models/GetAttachments.tsx:35-52|
|org|Distinct site codes (third segment) mapped to undeleted sites of that organization.|:98-122|
|org+site|Undeleted esg_assessment rows for that org and site whose id appears as the fourth segment of a stored key; name = quarter.|:69-97|
|org+site+assessment|File names (last segment) of keys containing the full prefix.|:53-68|

Listing is a single request of at most 1000 objects, no continuation. (src/utils/r2-storage.ts:334-343) Folders beyond the first 1000 keys silently do not appear.

Header path (breadcrumbs): Organization; Company / Site; Company / Site / quarter / Files. (src/app/admin/attachments/page.tsx:52-100) Clicking a folder adds the next query value (org_code, site_code, assessment id). (src/app/admin/attachments/Folder.tsx:12-23) Clicking a file opens its viewer URL in a new tab. (src/app/admin/attachments/Document.tsx:8-19)

Quirk: GHG entry uploads use assessment_id `assessment_{year}_{month}`, but the site level matches keys' fourth segment against numeric esg_assessment ids, so GHG entry attachments cannot appear as an assessment folder. ESG assessment evidence is stored under the numeric esg_assessment id and does appear (src/app/api/(user)/esg/entries/insert/route.tsx:94-98). Cover images go under the site code `reports`, which is not a site row, so they do not appear at the site level (src/app/api/(user)/esg/report/update/route.tsx:61-67). The site and assessment detail lookups on the page run for every request, with the organization looked up by `org` code only and no caller organization filter (src/app/admin/attachments/page.tsx:14-30).

### Detail-lookups on the browse page

The page calls organization, site and assessment detail lookups from the query values; lookup failures are not handled in the page (property access on `data`). (src/app/admin/attachments/page.tsx:14-30)

## Calculations

None.

## Screens

|Screen|Content|Actions|Empty/error|Access|
|---|---|---|---|---|
|`/admin/attachments`|Breadcrumbs; folder rows (folder icon, name) or file rows (document icon, file name).|Open folder; open file in new tab.|“No Record Found” when list empty. Error from storage propagates (rethrown).|`attachments.view`|
|`/file/{key}`|Full-height embedded frame of the signed link.|None.|Not-found page.|Open|
|`/document/ghg/{key}`|Same frame.|None.|“Unauthorized”, “File not found” text.|Signed in|
|`/attachments/...`|No content; redirect.|None.|Not-found page.|Open|

## Reports and exports

No report is generated here. Retrieval of generated reports uses [files and storage](_platform/files-and-storage.md) (retention, report download, 24-hour cleanup). Cover image and report URL are retrieved only by `/api/attachments/download`. (src/app/api/attachments/download/route.ts:62-87)

## Edge cases and quirks

|Item|Verdict|Evidence|
|---|---|---|
|`/file/*` and `/attachments/*` give signed links without sign-in or ownership|FIX: bind to organization or admin|src/app/file/[...slug]/page.tsx:8-56, src/proxy.tsx:194|
|Traversal check before decode|FIX|src/app/file/[...slug]/page.tsx:34-40|
|Document viewer page skips the feature check the API enforces|DECIDE|src/app/document/ghg/[...key]/page.tsx:111, src/app/api/document/download/route.ts:39|
|Attachment API 500 returns raw error text|FIX|src/app/api/attachments/download/route.ts:107|
|Download API requires `fileUrl` before authentication|KEEP|src/app/api/document/download/route.ts:13|
|Different expiries: 300 s (API and GHG page), 3600 s (`/file`)|DECIDE|src/app/api/attachments/download/route.ts:103, src/app/file/[...slug]/page.tsx:48|
|Browse list capped at 1000 objects|FIX|src/utils/r2-storage.ts:340|
|Filename prefix stripping removes all leading `digits_` groups, including digits that were part of the user's name|KEEP|src/app/api/document/download/route.ts:57|
|Retrieval does not normalise keys in the document API|DECIDE|src/app/api/document/download/route.ts:21|
|Commented-out duplicate code in the GHG viewer page|Ignore|src/app/document/ghg/[...key]/page.tsx:1-68|
|Upload limits (5 MB, file types) exist only in the browser; no server route checks size, type or content|FIX: enforce on the server|src/components/FileUpload.tsx:39-60, src/app/api/assessment/v2/insert/route.ts:110-131|
|The file picker `accept` list differs between GHG forms and the ESG evidence card (`.ppt`, `.pptx`, `.csv` only on ESG)|DECIDE|src/app/(user)/esg/assessment/ESGAssessmentCard.tsx:611-613|
|GHG insert uploads the file before checking the question exists|FIX|src/app/api/assessment/v2/insert/route.ts:110-146|
|`/attachments/*` redirect is inside a try/catch that turns it into a 404|FIX|src/app/attachments/[...slug]/page.tsx:27-38|
|PDF text extraction returns raw error text and has no size limit|FIX|src/app/api/pdf/extract-text/route.ts:34-41|

## Open questions

* Is there a deployment-level control (CDN, network rules) in front of `/file/*` and `/attachments/*`? Source shows none.
* Where do GHG entry attachments (assessment_id `assessment_{year}_{month}`) appear in the admin browser? Site level only matches numeric esg_assessment ids. (src/models/attachments-models/GetAttachments.tsx:94, src/app/api/assessment/v2/insert/route.ts:119) ESG evidence does appear; see Browse attachments.
* Does the `/attachments/*` redirect really return 404 for an existing file because of the try/catch around `redirect()`? Needs a running check. (src/app/attachments/[...slug]/page.tsx:27-38)
* Which screen calls `POST /api/pdf/extract-text`? No caller was checked here.
* Does the hosting platform cap request body size for uploads (not in source)? Server code sets no limit.
* Should esg_report lookups filter deleted rows? (src/app/api/attachments/download/route.ts:62)
* Which UI links to `/api/attachments/download`, `/api/document/download` and `/document/ghg/…`? Not verified here; links to other modules' screens belong to their specs.
* Does the document download API intentionally query `entries` where the GHG viewer queries `esg_entries`? (src/app/api/document/download/route.ts:19, src/app/document/ghg/[...key]/page.tsx:94)

## Sources

src/app/admin/attachments/{page,layout,Folder,Document}.tsx, src/app/api/attachments/download/route.ts, src/app/api/document/download/route.ts, src/app/api/pdf/extract-text/route.ts, src/services/pdf/extractText.ts, src/components/FileUpload.tsx, src/app/(user)/sites/[siteId]/assessment/_form/components/form-engine/FileField.tsx, src/app/(user)/esg/assessment/ESGAssessmentCard.tsx, src/app/api/assessment/v2/{insert,update}/route.ts, src/app/api/(user)/esg/{entries/insert,report/update}/route.tsx, src/app/attachments/[...slug]/page.tsx, src/app/document/ghg/[...key]/page.tsx, src/app/file/[...slug]/page.tsx, src/models/attachments-models/GetAttachments.tsx, src/utils/r2-storage.ts, src/utils/file-urls.ts, src/proxy.tsx, src/lib/feature-access/{routes,catalog}.ts, src/models/user-models/AdminAccess.ts, src/types/admin-access.ts.
