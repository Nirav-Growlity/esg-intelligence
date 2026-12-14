# Resources and help

Source paths are relative to the application repository root. Entity detail lives in [data model](_platform/data-model.md); roles in [auth and permissions](_platform/auth-and-permissions.md); storage in [files and storage](_platform/files-and-storage.md); mail in [notifications](_platform/notifications.md).

## Purpose

Two support features for signed-in clients, plus a read-only mirror for Growlity staff.

1. **Help request**: a client sends a subject, a description and an optional attachment. The request is stored and emailed to the platform administrator mailbox (`src/app/(user)/help/HelpForm.tsx:35`, `src/app/api/(user)/help/insert/route.tsx:55`, `src/app/api/(user)/help/insert/route.tsx:61`).
2. **Resource library**: three fixed sections (guidance, education, FAQ) showing categorised articles stored in the database (`src/app/(user)/resources/ResourceSideNav.tsx:16`, `src/app/(user)/resources/ResourceSideNav.tsx:43`, `src/app/(user)/resources/ResourceSideNav.tsx:61`, `src/models/resource-models/GetResourcesCategory.tsx:7`).
3. **Admin resources**: the same library for staff holding `resources.view` (`src/app/admin/resources/layout.tsx:4`).
4. **Help file link**: `/help-docs/...` converts a stored help-file path into a file-viewer URL (`src/app/help-docs/[...slug]/page.tsx:13`, `src/app/help-docs/[...slug]/page.tsx:25`).

There is no screen or API to create, edit or delete resource content or to read submitted help requests (see Open questions).

## Actors and permissions

|Actor|Help form (`/help`)|Resource library (`/resources`)|Admin resources (`/admin/resources`)|Help submit API|Evidence|
|---|---|---|---|---|---|
|Not signed in|Redirected to login|Redirected to login|Redirected to login|**Accepted (no identity check)**|`src/app/(user)/layout.tsx:17`, `src/app/(user)/layout.tsx:20`, `src/app/api/(user)/help/insert/route.tsx:12`|
|Client user or organisation admin|View and submit|View|Not applicable|Accepted|`src/app/(user)/help/page.tsx:6`, `src/app/(user)/resources/[...slug]/page.tsx:9`|
|Staff with role `admin` (platform)|Redirected to `/`|Redirected to `/`|Requires `resources.view`|Accepted|`src/app/(user)/layout.tsx:25`, `src/app/(user)/layout.tsx:26`, `src/app/admin/resources/layout.tsx:4`|
|Supplier|Redirected to `/supplier`|Redirected to `/supplier`|No|Accepted|`src/app/(user)/layout.tsx:29`, `src/app/(user)/layout.tsx:30`|
|Super Admin|—|—|View (holds all keys)|Accepted|`src/types/admin-access.ts:49`, `src/types/admin-access.ts:50`, `src/models/user-models/AdminAccess.ts:120`|

Rules:

- View, create, edit, delete and approve for resource content: view only. No write path exists in the application.
- The user area rejects deleted or inactive users, an expired or deleted organisation, and unassigned-site users before rendering help or resources (`src/app/(user)/layout.tsx:40`, `src/app/(user)/layout.tsx:49`, `src/app/(user)/layout.tsx:95`, `src/app/(user)/layout.tsx:99`).
- Permission `resources.view` exists in the staff permission list (`src/types/admin-access.ts:19`). It is not in the default `admin` list shown (`src/types/admin-access.ts:56`-`src/types/admin-access.ts:68`) nor the first lines of `admin_user` (`src/types/admin-access.ts:69`-`src/types/admin-access.ts:75`); only Super Admin has it by default.
- The Resources menu item shows when the staff member holds `resources.view` (`src/components/layouts/AdminLayout.tsx:112`).
- Staff guard is page-level only. `adminPermissionForPath` has no entry for resources or help (`src/lib/admin-access/routes.ts:3`-`src/lib/admin-access/routes.ts:63`). The platform permission summary cites it for resources; that citation does not match (see Open questions).
- No organisation feature flag gates `/help`, `/resources` or `/file`. A search of `src/lib/feature-access/routes.ts` and `catalog.ts` found no entry for them.
- The help submit API is therefore reachable without any session: `adminPermissionForPath` returns nothing for `/api/help/insert` (`src/lib/admin-access/routes.ts:3-63`), the feature map has no entry, and the route has no check of its own (`src/app/api/(user)/help/insert/route.tsx:12-20`). `/help-docs/*` and `/file/*` sit outside the `(user)` layout and are equally public (`src/app/help-docs/[...slug]/page.tsx:4-30`, `src/app/file/[...slug]/page.tsx:8-62`).
- The user-area checks (deleted or inactive user, deleted or expired organisation) are skipped while a staff member impersonates a client (`src/app/(user)/layout.tsx:40`, `:95`, `:99`). During read-only impersonation `POST /api/help/insert` is refused with HTTP 403, because it is a non-GET API call that is not in the allowed-writes list (`src/lib/impersonation/readOnlyRoutes.ts:3-22`, `src/proxy.tsx:29-37`).
- `resources.view` can also be granted outside the defaults: the access context reads a per-user permissions list (`src/models/user-models/AdminAccess.ts:85-89`).
- `/help` is reached from a question-mark icon in the user top bar (`src/components/layouts/UserLayout.tsx:642`). No link to `/resources` exists in `UserLayout.tsx`; the only in-app links to resource URLs are inside the resources screens (`src/app/(user)/resources/ResourceSideNav.tsx:17`).

## Data

Full column lists: [data model](_platform/data-model.md) (`contact_us`, `resource_type`, `resource_category`, `resource_faq`).

### contact_us (help request)

|Field|Type|Required|Notes|Evidence|
|---|---|---|---|---|
|id|integer, generated|yes|key|`src/db/db-types.ts:427`|
|user_id|integer|yes|taken from the submitted form, not the session|`src/db/db-types.ts:430`, `src/app/api/(user)/help/insert/route.tsx:18`|
|subject|string|yes|3 to 50 characters|`src/db/db-types.ts:428`, `src/app/(user)/help/Validation.tsx:17`|
|description|string|yes|stores form field `brief_description`; 10 to 500 characters|`src/db/db-types.ts:425`, `src/app/api/(user)/help/insert/route.tsx:52`, `src/app/(user)/help/Validation.tsx:21`|
|file|string|yes (empty string when no attachment)|storage key `help/<userId>_<name>_<YYYY-MM-DD>.<ext>`|`src/db/db-types.ts:426`, `src/app/api/(user)/help/insert/route.tsx:22`, `src/utils/r2-storage.ts:215`|
|created_at, updated_at|datetime, generated|—|—|`src/db/db-types.ts:424`, `src/db/db-types.ts:429`|

No organisation column. Organisation is reachable only through the user. Index on (user_id, created_at) (`README.md:259`).

### resource_type

|Field|Type|Notes|Evidence|
|---|---|---|---|
|id|integer|—|`src/db/db-types.ts:1841`|
|name|string|matched by substring against the URL segment; known values in use: guidance, education, faq (from the side-menu links)|`src/db/db-types.ts:1842`, `src/models/resource-models/GetResourcesCategory.tsx:10`|
|sort_order|string|not used when reading|`src/db/db-types.ts:1843`|

### resource_category

|Field|Type|Notes|Evidence|
|---|---|---|---|
|id|integer|used as the page anchor id|`src/db/db-types.ts:1822`, `src/app/(user)/resources/ResourceMenuNav.tsx:37`|
|resource_id|integer|link to resource_type|`src/db/db-types.ts:1823`|
|category|string|menu label|`src/db/db-types.ts:1820`, `src/app/(user)/resources/ResourceMenuNav.tsx:39`|
|sort_order|string|not used when reading|`src/db/db-types.ts:1824`|

### resource_faq

|Field|Type|Notes|Evidence|
|---|---|---|---|
|id|integer|—|`src/db/db-types.ts:1831`|
|resource_id|integer|link to resource_type|`src/db/db-types.ts:1833`|
|resource_category_id|integer|link to resource_category|`src/db/db-types.ts:1832`|
|title|string|card title; the first row per category supplies it|`src/db/db-types.ts:1835`, `src/app/(user)/resources/[...slug]/ResourceContent.tsx:36`|
|description|string (HTML)|rendered as raw HTML|`src/db/db-types.ts:1830`, `src/app/(user)/resources/[...slug]/ResourceContent.tsx:48`|
|sort_order|string|not used when reading|`src/db/db-types.ts:1834`|

Index on (resource_id, resource_category_id, sort_order) (`README.md:423`).

### Static config used here

|Name|Value or purpose|Evidence|
|---|---|---|
|upload_file_supported_format|image/jpg, image/jpeg, image/png, XLSX, PDF, DOCX, PPTX, application/vnd.ms-powerpoint, text/csv|`src/config.tsx:690`-`src/config.tsx:700`|
|upload_max_file_size|50 MiB (50 × 1024 × 1024 bytes)|`src/config.tsx:701`|
|admin_email|configured administrator mailbox (environment setting)|`src/config.tsx:689`|
|zeptomail_contact_us_key|mail template key for Contact Us (environment setting)|`src/config.tsx:722`|

## Operations

### Submit a help request

- **Trigger**: Submit on the help form, which posts multipart form data to `POST /api/help/insert` (`src/app/(user)/help/HelpForm.tsx:56`).
- **Inputs**: `subject`, `brief_description`, `user_id`, `user_name`, `org_id`, optional `file`. The form fills the last three from the signed-in user (`src/app/(user)/help/HelpForm.tsx:51`-`src/app/(user)/help/HelpForm.tsx:53`). The server reads all six from the body (`src/app/api/(user)/help/insert/route.tsx:14`-`src/app/api/(user)/help/insert/route.tsx:20`).
- **Validations** (client runs them on submit, server re-runs them):
  - subject: required, minimum 3, maximum 50 characters (`src/app/(user)/help/Validation.tsx:17`-`src/app/(user)/help/Validation.tsx:20`).
  - brief_description: required, minimum 10, maximum 500 characters (`src/app/(user)/help/Validation.tsx:21`-`src/app/(user)/help/Validation.tsx:24`).
  - file: optional; size at most 50 MiB; type must be one of the supported MIME types (`src/app/(user)/help/Validation.tsx:25`-`src/app/(user)/help/Validation.tsx:36`).
  - Client messages: "Subject is required.", "Subject must be at least 3 characters.", "Subject cannot exceed the maximum allowed length.", "Description is required.", "Description must be at least 10 characters.", "Description cannot exceed the maximum allowed length.", "File size exceeds the allowed limit.", "Unsupported file format." (`src/messages/en/common.json:210`-`src/messages/en/common.json:219`).
  - Server fallback texts for the same rules are in `src/translate/index.ts:48`-`src/translate/index.ts:52`, `src/translate/index.ts:137`-`src/translate/index.ts:145`. The file-size text there says "File size must not exceed 10 MB." while the limit is 50 MiB (`src/translate/index.ts:143`, `src/config.tsx:701`).
  - Validation messages on screen show only after the field is touched (`src/app/(user)/help/HelpForm.tsx:98`, `src/app/(user)/help/HelpForm.tsx:117`, `src/app/(user)/help/HelpForm.tsx:131`).
- **Ordered rules on the server**:
  1. Read the six form values (`src/app/api/(user)/help/insert/route.tsx:14`-`src/app/api/(user)/help/insert/route.tsx:20`).
  2. If a file part exists, split its name into base name and last extension, take today's date as YYYY-MM-DD, and upload to storage; the returned key becomes the stored file value (`src/app/api/(user)/help/insert/route.tsx:23`-`src/app/api/(user)/help/insert/route.tsx:39`). Key format `help/<user_id>_<base name>_<date>.<ext>` (`src/utils/r2-storage.ts:215`). Content type is looked up from the base file name without its extension, taking the text after the last dot (or the whole name if it has no dot); that almost never matches a known extension, so objects are stored as `application/octet-stream` (`src/utils/r2-storage.ts:221`, `:459-490`).
  3. Validate subject, description and file (`src/app/api/(user)/help/insert/route.tsx:42`-`src/app/api/(user)/help/insert/route.tsx:47`). **The upload happens before this step**, so a file that fails validation is already stored. The whole file is read into memory first and no size check runs before the upload. The key is built from the submitted `user_id` and the client file name with no cleaning (`src/utils/r2-storage.ts:215`), so with no sign-in required any caller can write an object of any size under `help/`. The checked MIME type is the one the client declared.
  4. Insert into `contact_us` with user_id, subject, description and the key (empty string when none) (`src/app/api/(user)/help/insert/route.tsx:49`-`src/app/api/(user)/help/insert/route.tsx:58`).
  5. Look up the organisation by the submitted `org_id` (`src/app/api/(user)/help/insert/route.tsx:60`, `src/models/organization-models/GetOrganization.tsx:5`-`src/models/organization-models/GetOrganization.tsx:11`).
  6. Send the "Contact Us" email to the configured administrator mailbox with company name, user name, subject, description and the file key (`src/app/api/(user)/help/insert/route.tsx:61`-`src/app/api/(user)/help/insert/route.tsx:69`).
  7. Return success.
- **Email contents**: template merge fields organization, user_name, contact_subject, contact_description, file_url (`<upload base URL>/<file key>`, empty if no file) and app_url (`src/utils/send-mail.tsx:279`-`src/utils/send-mail.tsx:288`). Fallback HTML when no template key: "Contact from <user> at <organization>", subject, description (`src/utils/send-mail.tsx:142`-`src/utils/send-mail.tsx:143`). Template list: `docs/zeptomail-templates.md:139`, `docs/zeptomail-templates.md:302`.
- **Side effects**: one stored object (optional), one `contact_us` row, one email.
- **Results**:
  - Success: `data: true`, message "Your request has been submitted successfully." (`src/app/api/(user)/help/insert/route.tsx:71`-`src/app/api/(user)/help/insert/route.tsx:75`, `src/translate/index.ts:161`). The form shows "Contact request submitted successfully", clears fields and the chosen file (`src/app/(user)/help/HelpForm.tsx:60`-`src/app/(user)/help/HelpForm.tsx:63`, `src/messages/en/common.json:209`).
  - Any thrown error (validation, storage, database, mail lookup): `data: {}`, status error, the error's message or "error" (`src/app/api/(user)/help/insert/route.tsx:77`-`src/app/api/(user)/help/insert/route.tsx:82`). The form then shows that message as a toast (`src/app/(user)/help/HelpForm.tsx:68`-`src/app/(user)/help/HelpForm.tsx:70`) or the generic "something went wrong" when the response is not `data: true` (`src/app/(user)/help/HelpForm.tsx:64`-`src/app/(user)/help/HelpForm.tsx:66`).
  - If the insert returns nothing, the handler ends with no response (`src/app/api/(user)/help/insert/route.tsx:59`-`src/app/api/(user)/help/insert/route.tsx:76`).
- **Not enforced**: no sign-in check, no match of `user_id`/`org_id` to the session, no rate limit, no audit log entry.

### View a resource section

- **Trigger**: open `/resources/<name>`; `/resources` redirects to `/resources/guidance` (`src/app/(user)/resources/page.tsx:4`).
- **Inputs**: first path segment (`src/app/(user)/resources/[...slug]/page.tsx:8`).
- **Ordered rules** (`src/models/resource-models/GetResourcesCategory.tsx:5`-`src/models/resource-models/GetResourcesCategory.tsx:47`):
  1. Find the first `resource_type` whose name contains the segment (substring match, no ordering). The segment goes into a LIKE pattern unescaped, so `%` or `_` in the URL act as wildcards.
  2. None found: error "Resource not found."
  3. Load all categories of that type, then all FAQ rows of that type. No ordering is applied to either.
  4. Return categories, resource name and FAQ rows.
- **Results**: see Screens. No organisation filter exists; resource tables hold global content (`_platform/data-model.md` marks them global).
- **Side effects**: none.

### View an admin resource section

Same data call and layout as above, under `/admin/resources/<name>`, behind `resources.view` (`src/app/admin/resources/[...slug]/page.tsx:9`, `src/app/admin/resources/layout.tsx:4`). `/admin/resources` redirects to `/admin/resources/guidance` (`src/app/admin/resources/page.tsx:4`). Denied staff go to `/admin/access-denied`, unauthenticated go to `/login` (`src/models/user-models/AdminAccess.ts:108`-`src/models/user-models/AdminAccess.ts:111`).

### Open a help file by link

- **Trigger**: GET `/help-docs/<path>`.
- **Rules**: build storage key `help/<path>`; if the object exists, redirect to `/file/help/<path>`; if it does not exist, or any error occurs, show not found (`src/app/help-docs/[...slug]/page.tsx:13`-`src/app/help-docs/[...slug]/page.tsx:29`).
- **Auth**: none. Anyone can probe which help keys exist (found redirects, missing shows not found) (`src/app/help-docs/[...slug]/page.tsx:7`-`src/app/help-docs/[...slug]/page.tsx:25`).
- **Quirk**: the redirect call sits inside the same try block whose catch shows not found (`src/app/help-docs/[...slug]/page.tsx:17`-`src/app/help-docs/[...slug]/page.tsx:29`). See Edge cases.

### Preview a stored file

- **Trigger**: GET `/file/<key>` (this page also serves report, attachment and organisation files).
- **Rules** (`src/app/file/[...slug]/page.tsx:9`-`src/app/file/[...slug]/page.tsx:61`):
  1. Key must start with one of: `reports/`, `attachments/`, `help/`, `esg-score-reports/`, `organizations/`, and the `local/`, `development/`, `staging/`, `production/` variants of `organizations/` and `reports/` (lines 12-26). Otherwise not found.
  2. A key containing `..` or a backslash gives not found (line 34).
  3. URL-decode, check existence, create a one-hour signed link and show it in a full-page frame titled "GHG File Preview" (lines 40-56).
- **Auth**: no session or organisation check in the page or its layout (`src/app/file/[...slug]/page.tsx:8`, `src/app/file/layout.tsx:1`-`src/app/file/layout.tsx:13`). The layout now only sets the page title "File Viewer - ESG Platform" and wraps the content in a plain container; it no longer renders its own document shell (`src/app/file/layout.tsx:3`, `src/app/file/layout.tsx:12`).

## Calculations

None.

## Screens

### Help (`/help`)

- **Access**: signed-in client users (see Actors). Page loads the signed-in user and passes it to the form (`src/app/(user)/help/page.tsx:6`-`src/app/(user)/help/page.tsx:10`).
- **Content**: breadcrumb Dashboard > Help; card "How can we help?" with Subject (text, required), Brief Description (multi-line, required), Attachment (file picker hinting ".docx, .pdf, .xlsx, .jpg, .jpeg, .png, .ppt, .pptx, .csv") and a Submit button with a loading indicator; right-hand card "Contact Us" (`src/app/(user)/help/HelpForm.tsx:25`-`src/app/(user)/help/HelpForm.tsx:152`, `src/messages/en/common.json:196`-`src/messages/en/common.json:208`).
- **Contact card**: static company email, phone and hours "Mon to Sat - 10:00 AM to 07:00 PM (IST)" (`src/components/ContactUs.tsx:23`-`src/components/ContactUs.tsx:39`, `src/messages/en/common.json:208`).
- **Actions**: submit only. No list of earlier requests.
- **Empty and error states**: field errors and toasts as in Operations. The word list "csv" appears in the hint but the hint omits JPG-specific MIME `image/jpg`.

### Resources (`/resources/<name>`)

- **Access**: signed-in client users.
- **Layout**: fixed left icon rail with three links (Guidance, Education, FAQ; active when the segment contains the name), then a category menu (hidden below the large breakpoint), then the content column (`src/app/(user)/resources/[...slug]/page.tsx:14`-`src/app/(user)/resources/[...slug]/page.tsx:26`, `src/app/(user)/resources/ResourceSideNav.tsx:20`).
- **Category menu**: lists each category label; click scrolls smoothly to the matching card. First category is highlighted until a click, then the clicked one (`src/app/(user)/resources/ResourceMenuNav.tsx:12`-`src/app/(user)/resources/ResourceMenuNav.tsx:37`).
- **Content**: breadcrumb Resources > <resource name>; one card per category that has at least one FAQ row. Card title is the title of the first row of that category; card body is every row's description of that category, rendered as HTML (`src/app/(user)/resources/[...slug]/ResourceContent.tsx:21`-`src/app/(user)/resources/[...slug]/ResourceContent.tsx:57`). Categories without FAQ rows appear in the menu but have no card, so the menu click fails (`src/app/(user)/resources/ResourceMenuNav.tsx:14`-`src/app/(user)/resources/ResourceMenuNav.tsx:15`).
- **Empty and error states**: no message for zero FAQ rows. Unknown section name: see Edge cases.
- **Languages**: user labels (Guidance, Education, FAQ, Resources) use translation keys with English defaults (`src/app/(user)/resources/ResourceSideNav.tsx:18`, `src/app/(user)/resources/[...slug]/ResourceContent.tsx:12`). Stored content is single language.

### Admin resources (`/admin/resources/<name>`)

- **Access**: staff with `resources.view`.
- **Content**: same as the user screen, with fixed English labels and dark-mode colours; links point to `/admin/resources/...` (`src/app/admin/resources/ResourceSideNav.tsx:13`, `src/app/admin/resources/ResourceSideNav.tsx:38`, `src/app/admin/resources/ResourceSideNav.tsx:54`). No edit controls.

## Reports and exports

None. The only file output is the optional help attachment kept in storage and linked from the email.

## Edge cases and quirks

|Item|Observed|Evidence|Decision|
|---|---|---|---|
|Help endpoint has no identity check|Anyone who can reach the app can post; user, name and organisation come from the body|`src/app/api/(user)/help/insert/route.tsx:12`, `src/app/api/(user)/help/insert/route.tsx:18`, `src/app/api/(user)/help/insert/route.tsx:20`, `_platform/tenant-enforcement.md:77`|FIX: derive user and organisation from the session|
|Upload before validation|Rejected files remain in storage with no database row|`src/app/api/(user)/help/insert/route.tsx:23`, `src/app/api/(user)/help/insert/route.tsx:47`|FIX: validate first|
|Size limit text conflict|Rule is 50 MiB; the server message says 10 MB|`src/config.tsx:701`, `src/translate/index.ts:143`|DECIDE which limit is intended|
|Same-day duplicate names overwrite|Key uses user id, base name and date only|`src/utils/r2-storage.ts:215`|DECIDE: keep or make unique|
|Email sent after the row is saved|A failing lookup or mail step returns an error although the request was stored|`src/app/api/(user)/help/insert/route.tsx:55`-`src/app/api/(user)/help/insert/route.tsx:82`|DECIDE: report partial success|
|Unknown section crash|The model returns `data: {}` on error and the page reads `.resourceCategories`, then `.length` on undefined|`src/models/resource-models/GetResourcesCategory.tsx:46`, `src/app/(user)/resources/[...slug]/page.tsx:18`, `src/app/(user)/resources/ResourceMenuNav.tsx:26`, `src/app/(user)/resources/[...slug]/ResourceContent.tsx:21`|FIX: show a not-found state (runtime behaviour not exercised)|
|Substring match on section name|`like %name%` takes the first hit with no order|`src/models/resource-models/GetResourcesCategory.tsx:10`|FIX: exact match|
|sort_order ignored|String sort_order columns exist; reads apply no ordering, so display order is database default|`src/db/db-types.ts:2422`, `src/db/db-types.ts:2432`, `src/models/resource-models/GetResourcesCategory.tsx:18`-`src/models/resource-models/GetResourcesCategory.tsx:33`|DECIDE: order by sort_order (numeric) |
|Raw HTML rendering|FAQ description injected as HTML|`src/app/(user)/resources/[...slug]/ResourceContent.tsx:48`|DECIDE: trusted-content rule or sanitise|
|Cards only for categories with FAQ rows|Empty categories listed in menu; click on one throws|`src/app/(user)/resources/ResourceMenuNav.tsx:14`-`src/app/(user)/resources/ResourceMenuNav.tsx:15`|FIX|
|Admin breadcrumb link|Points to `/resources`, the client route|`src/app/admin/resources/[...slug]/ResourceContent.tsx:9`|FIX: `/admin/resources`|
|Admin screen untranslated|English literals only|`src/app/admin/resources/[...slug]/ResourceContent.tsx:9`|KEEP (staff only)|
|No link to `/resources` for clients|Reachable by URL only from outside the resources screens|`src/components/layouts/UserLayout.tsx:642`|DECIDE|
|Redirect inside try/catch|The existence check passes, the redirect throws its control signal, the catch logs and shows not found. Likely every help-docs link ends in not found|`src/app/help-docs/[...slug]/page.tsx:17`-`src/app/help-docs/[...slug]/page.tsx:29`|FIX (runtime behaviour not exercised)|
|File preview needs no sign-in|Any key under the allowed prefixes opens for anyone with the URL, including `reports/`, `attachments/`, `esg-score-reports/` and organisation files of any tenant; help keys (`help/<userId>_<name>_<date>.<ext>`) are guessable|`src/app/file/[...slug]/page.tsx:8`-`src/app/file/[...slug]/page.tsx:56`, `src/utils/r2-storage.ts:215`|FIX|
|Traversal check before decoding|`..` is tested on the raw key, the decoded key is used for lookup|`src/app/file/[...slug]/page.tsx:34`, `src/app/file/[...slug]/page.tsx:40`|DECIDE: re-check after decode|
|Staff `admin` role cannot open client help|User area sends role `admin` to `/`|`src/app/(user)/layout.tsx:25`-`src/app/(user)/layout.tsx:27`|KEEP|
|Impersonation|Read-only impersonation refuses POST `/api/help/insert` (403), since it is not in the allowed-writes list|`src/proxy.tsx:29`-`src/proxy.tsx:37`, `src/lib/impersonation/readOnlyRoutes.ts:3`-`src/lib/impersonation/readOnlyRoutes.ts:22`|KEEP|
|Stored content type|Help attachments are saved as `application/octet-stream` because the type lookup uses the name without its extension|`src/utils/r2-storage.ts:221`, `src/utils/r2-storage.ts:459`-`src/utils/r2-storage.ts:490`|FIX|
|Unsanitised storage key|`user_id` and file name from an unauthenticated request go straight into the storage key|`src/utils/r2-storage.ts:215`, `src/app/api/(user)/help/insert/route.tsx:18`, `src/app/api/(user)/help/insert/route.tsx:26`-`src/app/api/(user)/help/insert/route.tsx:38`|FIX|

## Open questions

1. Who writes resource rows (type, category, FAQ)? No code or script in the repository inserts into the three resource tables; only the read model references them (`src/models/resource-models/GetResourcesCategory.tsx:8`-`src/models/resource-models/GetResourcesCategory.tsx:33`).
2. Where do staff read submitted help requests? `contact_us` is written only at `src/app/api/(user)/help/insert/route.tsx:56` and nothing reads it; the email and database are the only trail.
3. Is `/api/help/insert` meant to be public? Same question as `_platform/multi-tenancy.md:79`.
4. Platform auth summary cites `src/lib/admin-access/routes.ts:35` and `src/lib/feature-access/routes.ts:132` for the resources guard; the file shows no resources entry at those lines (`src/lib/admin-access/routes.ts:34`-`src/lib/admin-access/routes.ts:41`). The guard actually lives in `src/app/admin/resources/layout.tsx:4`. Correct that doc.
5. Which staff roles should hold `resources.view`? Defaults grant it to Super Admin only (`src/types/admin-access.ts:52`-`src/types/admin-access.ts:75`); per-user grants exist (`src/models/user-models/AdminAccess.ts:85`-`src/models/user-models/AdminAccess.ts:89`) but which users hold it needs the database.
6. Resource section names beyond guidance, education and faq: the menu is hard-coded to three (`src/app/(user)/resources/ResourceSideNav.tsx:17`, `src/app/(user)/resources/ResourceSideNav.tsx:44`, `src/app/(user)/resources/ResourceSideNav.tsx:62`); the table allows any name.
7. (Closed) A failed Contact Us send surfaces to the caller: a non-OK ZeptoMail response throws (`src/utils/send-mail.tsx:474`-`src/utils/send-mail.tsx:485`), as does a missing API token (`src/utils/send-mail.tsx:228`-`src/utils/send-mail.tsx:230`). The route's catch then returns an error although the row is already saved (`src/app/api/(user)/help/insert/route.tsx:77`-`src/app/api/(user)/help/insert/route.tsx:82`).
8. (Closed) Content type is wrong for attachments: see Operations step 2 and Edge cases.
9. The hint under the Attachment field and the MIME list differ in detail (hint lists extensions; list includes `image/jpg`, `application/vnd.ms-powerpoint`) (`src/messages/en/common.json:203`, `src/config.tsx:690`-`src/config.tsx:700`).

## Sources

- `src/app/(user)/help/page.tsx`, `src/app/(user)/help/HelpForm.tsx`, `src/app/(user)/help/Validation.tsx`
- `src/app/api/(user)/help/insert/route.tsx`
- `src/app/(user)/resources/page.tsx`, `src/app/(user)/resources/[...slug]/page.tsx`, `src/app/(user)/resources/[...slug]/ResourceContent.tsx`, `src/app/(user)/resources/ResourceSideNav.tsx`, `src/app/(user)/resources/ResourceMenuNav.tsx`
- `src/app/admin/resources/layout.tsx`, `src/app/admin/resources/page.tsx`, `src/app/admin/resources/[...slug]/page.tsx`, `src/app/admin/resources/[...slug]/ResourceContent.tsx`, `src/app/admin/resources/ResourceSideNav.tsx`, `src/app/admin/resources/ResourceMenuNav.tsx`
- `src/app/help-docs/[...slug]/page.tsx`, `src/app/file/[...slug]/page.tsx`, `src/app/file/layout.tsx`
- `src/models/resource-models/GetResourcesCategory.tsx`, `src/models/organization-models/GetOrganization.tsx`
- `src/components/ContactUs.tsx`, `src/components/layouts/UserLayout.tsx`, `src/components/layouts/AdminLayout.tsx`
- `src/app/(user)/layout.tsx`, `src/proxy.tsx`, `src/lib/admin-access/routes.ts`, `src/models/user-models/AdminAccess.ts`, `src/types/admin-access.ts`
- `src/utils/r2-storage.ts`, `src/utils/send-mail.tsx`, `src/config.tsx`, `src/translate/index.ts`, `src/messages/en/common.json`, `src/db/db-types.ts`, `README.md`, `docs/zeptomail-templates.md`
