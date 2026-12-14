# Sites

## Purpose

A site is one facility of an organization. Emission entries, ESG submissions, snapshots and rollups hang off a site. This module covers the site record lifecycle (create, edit, soft delete), assignment of sites to users, the plan-driven site limit, the lock and unlock state that hides sites over the limit, the facility-area side field, and the site list with per-scope completion and emissions. All paths below are relative to `D:/esgtech-maindev` (origin/main-dev d4a35ffd2).

## Actors and permissions

Platform rules live in `_platform/auth-and-permissions.md` (sites row at line 99) and `_platform/multi-tenancy.md`. Observed behavior for this module:

|Operation|Org-side caller|Platform staff caller|Source|
|---|---|---|---|
|List sites (`/sites`)|org_admin sees all org sites. Other roles see only assigned sites. A non-admin with exactly one site is redirected to the entry page.|—|`src/app/(user)/sites/page.tsx:34`, `src/app/(user)/sites/page.tsx:42`|
|Create|Any role except raw `super_admin`, `admin`, `admin_user` names when no staff context exists. The route denies only those names.|Needs `organizations.create`|`src/app/api/(admin)/site/insert/route.tsx:18`|
|Edit|Same name-deny rule|Needs `organizations.update`|`src/app/api/(admin)/site/update/route.tsx:20`|
|Delete|Same name-deny rule|Needs `organizations.delete`|`src/app/api/(admin)/site/delete/route.tsx:22`|
|Lock|role `org_admin` only, own org, no org_id from the body|Needs `organizations.update`, one site per request|`src/app/api/(admin)/site/lock/route.tsx:34`, `src/app/api/(admin)/site/lock/route.tsx:44`|
|Unlock|Never|Needs `organizations.update`|`src/app/api/(admin)/site/unlock/route.tsx:28`|
|Read facility area|Any user with the site in their access set|—|`src/app/api/site/get/route.ts:29`|
|Set facility area|Any user with the site in their access set. No role check.|—|`src/app/api/site/update-facility-area/route.ts:41`|

- Staff with a role other than Super Admin do not apply create, update, delete, lock or unlock directly. The request is stored as a change request, the caller gets HTTP 202 "Sent to Super Admin for approval", and every active Super Admin gets a notification. Super Admin and org-side callers apply directly. `src/models/admin-models/ChangeRequests.ts:123`, `src/models/admin-models/ChangeRequests.ts:235`, `src/models/admin-models/ChangeRequests.ts:206`.
- Hold details: the response data is `{ pending: true, changeRequestId }`. The stored summary is the change label plus the record name: "Add site <name>", "Update site <name>", "Delete site <name>", "Lock site <name>", "Unlock site <name>" (cut at 500 characters). Each active Super Admin gets a notification of type `admin.change.requested`, title "Approval needed", message `<staff name or email> (Admin|Admin User): <summary>`. An internal audit row `change_request` (module `admin`, summary `Asked for approval: <summary>`, no org) is written in the same transaction. A target that does not exist (or, for sites, has `is_deleted` 1) returns 404 "Record not found". `src/models/admin-models/ChangeRequests.ts:129`, `ChangeRequests.ts:132`, `ChangeRequests.ts:188`, `ChangeRequests.ts:209`, `src/lib/admin-approvals/changeTypes.ts:14`, `changeTypes.ts:89`.
- Update, delete, lock and unlock target sites with `is_deleted` 0 or 2 at hold time. A held delete of a locked site is therefore accepted, and a held lock of an already locked site is queued and only fails when applied. `src/lib/admin-approvals/changeTypes.ts:89`.
- On approval the stored request is run through the same route handler (`site.insert` to insert, and so on). `src/lib/admin-approvals/changeTypes.ts:10` to `:18`. The approval flow itself belongs to the admin approvals spec.
- A second request on the same site while one is pending or applying returns 409 "This record already has a change waiting for Super Admin approval." `src/models/admin-models/ChangeRequests.ts:160`, `src/models/admin-models/ChangeRequests.ts:227`. `site.insert` has no target, so it is never blocked this way. `src/lib/admin-approvals/changeTypes.ts:14`.
- An impersonated ("login as") session has no staff context and acts as the client. The proxy now reads this from the session user's `is_impersonate` flag, not from `impersonatedBy` on the session. `src/proxy.tsx:49-52`.
- Proxy gate: org self-service is open for `/api/site/insert|update|delete` only when no staff context exists, and `/api/site/lock` for every caller. Unlock is not open to self-service, so org callers get 401. `src/proxy.tsx:57`, `src/proxy.tsx:59`, `src/proxy.tsx:65`.

### Assignment

- Non-admin users carry a comma-separated list of site ids in `users.site_ids`. `-1`, `NaN` and empty mean no sites. Positive numbers are kept, everything else is dropped. `src/utils/site-filter.ts:8`.
- `admin`, `org_admin` and numeric `is_super_admin = 1` reach every site of the org. `src/utils/site-filter.ts:5`.
- An org user created through the org user form needs at least one site: an empty or non-array `site_ids` returns "At least one site must be assigned to the user." The role must be `manager` or `owner` ("Invalid role specified."), and the caller must be `org_admin`. `_platform/auth-and-permissions.md:69`, `src/app/api/(user)/org-users/insert/route.tsx:16`, `route.tsx:27`, `route.tsx:35`. The write path itself belongs to `permissions.md`.
- Site token: URLs carry an encoded site id. Resolution requires the site to exist in the caller's org with `is_deleted = 0`, then 403 if a non-admin user lacks the id. Invalid or foreign tokens return 404. A locked site therefore resolves as 404. `src/utils/site-token-resolver.ts:34`, `src/utils/site-token-resolver.ts:47`, `src/utils/site-token-resolver.ts:72`.
- Landing rules for non-admin, non-org_admin users in the user layout: no valid assigned id -> `/no-assign`. Assigned sites exist but none live (`is_deleted = 0`) -> `/site-locked` if any is locked, else `/no-assign`. `src/app/(user)/layout.tsx:48`, `src/app/(user)/layout.tsx:71`. The same checks run on `/` and `/no-assign`. `src/app/page.tsx:64`, `src/app/no-assign/page.tsx:53`.

## Data

Table `sites`, see `_platform/data-model.md:948`. Org link: `org_id` (stored as a string, queries cast `String(orgId)`) plus `org_code`.

|Field|Type|Rule|Source|
|---|---|---|---|
|id|integer|generated|`_platform/data-model.md:963`|
|org_id, org_code|string|set from caller. Org-side: from the session. Staff: from the request body.|`src/app/api/(admin)/site/insert/route.tsx:37`|
|site_code|string|required, 5 to 25 chars. Written on create only, never on update.|`src/app/admin/organization/[sites]/Validation.tsx:8`, `src/app/api/(admin)/site/update/route.tsx:40`|
|name (form: site_name)|string|required, 3 to 50|`Validation.tsx:12`|
|address|string|required, 10 to 100|`Validation.tsx:16`|
|landmark|string|required, 2 to 100|`Validation.tsx:20`|
|country|string|required|`Validation.tsx:24`|
|state|string|optional|`Validation.tsx:25`|
|city|string|required, 3 to 50|`Validation.tsx:26`|
|zip_code|string|required, no format check|`Validation.tsx:30`|
|type|string|required, no membership check on the server. The create and edit dialogs offer seven facility types and store the display name, not the key: "Head Quarter", "Factory", "Warehouse", "Corporate Office", "Sales Office", "R&D / Analytical Lab", "Branch Office". The list maps a stored value to a translated label by lower-casing and turning spaces to underscores (so "Head Quarter" becomes `head_quarter`, "Corporate Office" becomes `corporate_office`). A value with no mapping, including "R&D / Analytical Lab", is shown as stored. Translated labels: Head Quarter, Factory, Warehouse, Corporate Office, Sales Office, R&D / Analytical Lab, Branch Office.|`Validation.tsx:31`, `src/config.tsx:4`, `src/app/admin/organization/[sites]/CreateSite.tsx:271`, `src/app/admin/organization/[sites]/SitesList.tsx:112`, `src/messages/en/sites.json:324`|
|about|string|optional|`Validation.tsx:32`|
|facility_area_sqm|decimal or null|no validation. `null` or missing is stored as null. Not set on create. Square meters. The edit dialog does not send it, so every edit through the dialog stores null (see quirks).|`src/app/api/(admin)/site/update/route.tsx:50`, `src/app/(user)/sites/UpdateSite.tsx:82`, `_platform/data-model.md:962`|
|is_deleted|integer|**0 live, 1 deleted, 2 locked**|`src/lib/site-lock/plugin.ts:20`, `src/app/api/(admin)/site/delete/route.tsx:81`|
|deleted_at, deleted_by|datetime, user id|set on delete. `deleted_by` is the acting user id, also for staff.|`src/app/api/(admin)/site/delete/route.tsx:78`|
|created_at, updated_at|datetime|`updated_at` set on update, delete, lock, unlock|`src/app/api/(admin)/site/update/route.tsx:51`|

Validation messages (create and edit, shared schema; the dialog passes its translator, the server uses the default translator with these fallbacks). Each field lists its tests in order. `src/app/admin/organization/[sites]/Validation.tsx:4` to `:34`.

|Field|Tests in order and message (fallback text)|
|---|---|
|site_code|min 5 "Site code must be at least 5 characters"; max 25 "Site code must not exceed 25 characters"; required "Site code is required"|
|site_name|min 3 "Site name must be at least 3 characters"; max 50 "Site name must not exceed 50 characters"; required "Site name is required"|
|address|required "Address is required"; min 10 "Address must be at least 10 characters"; max 100 "Address must not exceed 100 characters"|
|landmark|required "Landmark is required"; min 2 "Landmark must be at least 2 characters"; max 100 "Landmark must not exceed 100 characters"|
|country|required "Country is required"|
|city|min 3 "City must be at least 3 characters"; max 50 "City must not exceed 50 characters"; required "City is required"|
|zip_code|required "Zip Code is required"|
|type|required "Type is required"|

- The first failure of the request is returned as one message; with Yup 1.7.1 (`package.json:148`) a missing field (undefined) reports the required message, while an empty string on site_code, site_name or city reports the min-length message because min is listed before required. On address and landmark an empty string reports required. This ordering is read from the schema, not run.
- Each message key is `validation.<field>TooShort`, `TooLong` or `Required` (for example `validation.siteCodeTooShort`); the translated texts were not compared with the fallbacks. Month and year have their own schema (`validation.monthRequired` "Month is required", `validation.yearRequired` "Year is required"). `Validation.tsx:36` to `:43`.
- Dialog hints under the inputs: site code "Enter a valid code (5 to 25 characters)", site name "Enter a valid Site Name (3 to 50 characters)", address "Enter a valid Address (10 to 100 characters)", landmark "Enter a valid Landmark (2 to 100 characters)", city "Enter a valid City (3 to 50 characters)", zip "Enter a Zip Code", type "Select a Type", description "Enter a brief description". `src/app/admin/organization/[sites]/CreateSite.tsx:137` to `:292`. The edit dialog uses the `sites.form.*` texts with the same limits (`src/messages/en/sites.json:59` to `:82`).

Site limit (organization fields `site_limit`, `subscription`):

- An explicit `site_limit` wins. Otherwise premium 20, pro 10, basic 5. Any other plan: no limit. A limit of 0 means unlimited. `src/lib/site-lock/siteLimit.ts:1`, `src/lib/site-lock/siteLimit.ts:5`.
- Create applies the same rule inline. `src/app/api/(admin)/site/insert/route.tsx:45`, `src/app/api/(admin)/site/insert/route.tsx:56`.
- Only live sites (`is_deleted = 0`) count. Locked and deleted sites do not. `src/app/api/(admin)/site/insert/route.tsx:61`, `src/app/(user)/layout.tsx:87`.

## Operations

### Create site
`POST /api/site/insert`. `src/app/api/(admin)/site/insert/route.tsx:12`.

1. No session -> 401 "Unauthorized". Permission refused -> 403 "Unauthorized". `route.tsx:15`, `route.tsx:19`.
2. Validate the body with the site form schema (rules in Data). A failure returns status error with the validation message, no status code set. `route.tsx:35`, `route.tsx:116`.
3. Load the org limit and count live sites. If the count is at or over the limit -> 400 "Please upgrade to add more." The check runs before the approval hold, so a held request is also refused at the limit. `route.tsx:56`, `route.tsx:66`, `route.tsx:76`.
4. Hold for approval if the caller is non-Super staff (`site.insert`). `route.tsx:76`.
5. In one transaction insert the row and write audit `create`, module organization, object sites, summary `Added site <name>`, with the inserted values as `after`. `route.tsx:95`.
6. Success: `data: true`, message "Site created successfully." (key `site_inserted_successfully`, `src/translate/index.ts:173`). `route.tsx:110`.
7. Any thrown error (validation, database) returns status error with the error message, or "error" when empty, and no status code. `route.tsx:116`.

No uniqueness check on `site_code` and no cache or snapshot work on create. The body also carries `org_id` and `org_code`, used only on the staff path.

Create dialog ("Create A Site", opened from the settings list, `src/app/admin/organization/[sites]/CreateSite.tsx:78`):
- Fields in order: Site Code, Site Name, Address, Landmark, Country (dropdown, required), State (dropdown filled by `/api/states` after a country is chosen, optional), City, Zip Code (numeric input), Facility Type (dropdown, required), Brief Description (optional textarea). Buttons: "Close" and "Create A Site" ("Creating..." while saving). `CreateSite.tsx:126` to `:318`.
- The dialog posts `org_id`, `org_code` and the ten fields. `CreateSite.tsx:83`.
- Result toast: when `data === true` "Site created successfully" (dialog text, not the server text); when the request was held (`data.pending`) the server text "Sent to Super Admin for approval"; both close the dialog and refresh. Any other result shows the server message, or "Something went wrong". A thrown fetch error shows its message. `CreateSite.tsx:98` to `:112`.
- A failed states lookup shows "Something went wrong". `CreateSite.tsx:60`.

### Edit site
`POST /api/site/update`. `src/app/api/(admin)/site/update/route.tsx:14`.

1. Auth and permission as create (401, 403).
2. Validate the form schema. `site_code` is required by the schema even though it is not written. `update/route.tsx:26`, `Validation.tsx:8`.
3. Load the live site (`is_deleted = 0`) by id. Org-side callers are limited to their org. Not found, including a locked site -> 404 "Site not found". `update/route.tsx:54`.
4. Hold for approval (`site.update`). A held update with no changed field returns 400 "Nothing was changed." `update/route.tsx:65`, `src/models/admin-models/ChangeRequests.ts:140`.
5. Transaction: update name, address, landmark, country, state, city, zip_code, type, about, facility_area_sqm, updated_at where id and the loaded org_id match, then audit `update` with before and after of those ten fields. `update/route.tsx:12`, `update/route.tsx:70`.
6. Success message "Site updated successfully." (key `site_updated_successfully`, `src/translate/index.ts:171`), `data: true`. Audit summary `Updated site <name>`. `update/route.tsx:79`, `update/route.tsx:84`.
7. Errors are returned as in create (message or "error", no status code). `update/route.tsx:89`.

Edit dialog (`src/app/(user)/sites/UpdateSite.tsx`, title "Edit Site"):
- Same fields as create. Site Code is shown disabled and is still sent. Buttons "Cancel" and "Save Changes" ("Loading..." while saving). On open the dialog loads the states of the site's country. `UpdateSite.tsx:55`, `UpdateSite.tsx:122`, `UpdateSite.tsx:300`.
- Posts `id` and the ten form fields. It never sends `facility_area_sqm`, so a save through the dialog always stores null for the area (see quirks). `UpdateSite.tsx:82`, `update/route.tsx:50`.
- Toast: `data === true` gives "Site updated successfully"; every other result, including a held request (202), "Nothing was changed." and 404, gives "Something went wrong". The dialog closes and the page refreshes in all cases. `UpdateSite.tsx:96` to `:103`.

### Delete site (soft, cascading)
`POST /api/site/delete`, body `site_id`, optional `site_code`, plus `org_id`, `org_code` for staff. `src/app/api/(admin)/site/delete/route.tsx:16`.

1. Auth and permission as above. Non-numeric or zero org or site id -> 400 "Invalid organization or site ID". `delete/route.tsx:34`.
2. Hold for approval (`site.delete`). `delete/route.tsx:43`.
3. Collect affected years: distinct `year` from the site's submissions and from its snapshots, numeric and above 0. `delete/route.tsx:47`.
4. One transaction:
   1. Set `is_deleted = 1`, `deleted_at`, `deleted_by`, `updated_at` on the site matching org and id (and `org_code` / `site_code` when supplied). No live-only filter. Zero rows -> 404 "Site not found". `delete/route.tsx:79`, `delete/route.tsx:94`.
   2. Soft-delete the site's non-deleted ESG submissions, their submission values and their question-value rows (the question-value table is the packet mirror). `delete/route.tsx:97`.
   3. Soft-delete live `entries` and `ghg_protocol_entries` of the site. Reason in the code: entries of a deleted site vanish from the approval queue and would block turning maker-checker off. `delete/route.tsx:142`.
   4. Hard-delete the site's rows in `esg_site_snapshots`. `delete/route.tsx:161`.
   5. Audit `delete` with the site's name, code, type, city, country and counts: submissions deleted, GHG entries deleted, snapshots deleted. `delete/route.tsx:167`.
5. After commit: delete every Redis snapshot key of the site, then for each affected year rebuild the org-level snapshot (site_id 0) for FY, and for CY unless the org is BRSR-only, then rebuild the BRSR payload. Each year's failures are logged and swallowed. `delete/route.tsx:193`, `delete/route.tsx:196`, `delete/route.tsx:203`.
6. Success message "Site deleted successfully." (key `site_deleted_successfully`, `src/translate/index.ts:175`), `data: true`. Audit summary `Deleted site <name> and its data` (or `#<id>` when the site row was not found before the transaction). `delete/route.tsx:174`, `delete/route.tsx:211`.
7. Errors other than "Site not found" return the error message or "error" with no status code. `delete/route.tsx:216`.

Delete dialog (`src/app/admin/organization/[sites]/DeleteSite.tsx`, title "Delete Site"):
- Step 1 of 2: a card with the site name (or code, or "Selected Site"), the code and a "To be deleted" chip; a warning "Permanent Data Loss Warning: If you delete this site, you will lose all associated data permanently."; the question "Are you sure you want to delete this site?" Buttons "Cancel" and "Delete" (goes to step 2). `DeleteSite.tsx:102` to `:225`.
- Step 2 of 2, "Confirm Permanent Deletion": "This action is final. You are about to permanently delete <name>." and an input labelled "To confirm, please type DELETE below:" with placeholder "Type DELETE". The text is trimmed and must equal `DELETE` exactly (case-sensitive); the hint changes to "Verification phrase matched" when it does and reads "Phrase is case-sensitive (all capital letters)" otherwise. Buttons "Cancel" (back to step 1, clears the input) and "Confirm" (disabled until valid or while loading). `DeleteSite.tsx:149` to `:251`.
- Posts `site_id`, `site_code`, `org_code`, `org_id`. Result: when `data` is truthy, close and refresh with the toast "Site deleted successfully" for an applied delete or the server message for a held one (`data.pending`). Otherwise the server message or "Something went wrong". A thrown error shows its message. `DeleteSite.tsx:38` to `:66`.
- The wording is described as permanent, but the row is soft-deleted (`is_deleted = 1`) and the data is soft-deleted except snapshots, which are removed.

Not touched: `esg_reporting_aggregations`, `esg_entries`, `esg_assessment`, `esg_report`, `site_operational_metrics`, `site_fuel_cv_overrides`, and the `site_ids` list of users. See open questions.

### Lock sites
`POST /api/site/lock`, body `site_ids` (array, min 1, positive integers), optional `org_id`. `src/app/api/(admin)/site/lock/route.tsx:14`.

1. No session -> 401. Schema failure -> 400 "Select at least one site to lock". `lock/route.tsx:25`, `lock/route.tsx:29`.
2. Staff context is read only when `org_id` is in the body. With it, `organizations.update` is needed. Without it, role must be `org_admin`. Otherwise 403 "Unauthorized". `lock/route.tsx:34`.
3. `orgId` = body org for staff, session org for org_admin. Missing -> 400 "Invalid organization". Staff with other than one site -> 400 "Lock one site at a time". `lock/route.tsx:39`, `lock/route.tsx:44`.
4. Hold for approval (`site.lock`). `lock/route.tsx:48`.
5. Transaction:
   1. Read the org row `FOR UPDATE`, live only. Missing -> 400 "Organization not found". `lock/route.tsx:55`.
   2. Load the org's live sites. Every requested id must be among them, else 400 "Site not found". `lock/route.tsx:64`.
   3. Org-admin callers must leave live sites exactly equal to the limit: `live - requested` must equal the limit, else 400 `Select exactly N site(s) to lock` (N = live - limit, 0 when no limit). Staff are not limited. `lock/route.tsx:74`.
   4. Set `is_deleted = 2` on the requested live sites. `lock/route.tsx:80`.
   5. Delete the org rollup snapshot rows (`site_id = 0`). `lock/route.tsx:88`.
   6. One audit `lock` row per site, summary `Locked site <name>`. `lock/route.tsx:94`.
6. After commit: delete all Redis snapshot keys of the org, then rebuild org rollups in the background. `lock/route.tsx:115`.
7. Success message "Site locked" (one id) or "Sites locked". Unexpected error: logged, message "Could not lock the sites. Please try again." with no status code. `lock/route.tsx:118`, `lock/route.tsx:125`.
8. Duplicate ids in the body are collapsed before the checks. The approval hold, when it applies, targets the first id. `lock/route.tsx:38`, `lock/route.tsx:48`.
9. The update statement only touches rows still `is_deleted = 0`, and a second site-limit check does not run for staff, so a Growlity lock can take an org below its limit. `lock/route.tsx:80`, `lock/route.tsx:75`.

Lock and unlock dialog on the Growlity side (`src/app/admin/organization/[sites]/LockSite.tsx`): title "Lock Site" or "Unlock Site" with the site name. Lock text: "The site and all its data will be hidden from the organization, and users assigned only to this site lose access. Nothing is deleted, and you can unlock it later." Unlock text: "The site and all its data will be visible again to the organization and its assigned users. The organization must be under its site limit." Buttons "Cancel" and "Lock" or "Unlock" (spinner while loading). It posts `{ site_ids: [id], org_id }` or `{ site_id, org_id }` and always shows the server message as a toast. It closes and refreshes when `data === true` or the request was held. `LockSite.tsx:23` to `:85`, `src/messages/en/sites.json:334` to `:341`.

### Unlock site
`POST /api/site/unlock`, body `site_id`, `org_id`. `src/app/api/(admin)/site/unlock/route.tsx:15`.

1. 401 without session. 403 "Unauthorized" unless staff with `organizations.update`. Schema failure -> 400 "Invalid organization or site". `unlock/route.tsx:25`, `unlock/route.tsx:30`, `unlock/route.tsx:36`.
2. Hold for approval (`site.unlock`). `unlock/route.tsx:41`.
3. Transaction: org row `FOR UPDATE` (else "Organization not found"). Site must have `is_deleted = 2` in that org (else "Locked site not found"). If a limit exists and live sites >= limit -> "Site limit reached. Raise the site limit before unlocking." All three are 400. `unlock/route.tsx:48`, `unlock/route.tsx:57`, `unlock/route.tsx:66`.
4. Set `is_deleted = 0`. `unlock/route.tsx:79`.
5. If the org has maker-checker off, for that site delete rejected entries and approve everything not yet approved (GHG entries, protocol entries, ESG question values). With maker-checker on, nothing changes. If any of the site's ESG answers became approved, that site's `esg_site_snapshots` rows are also deleted, because snapshots hold approved data only. `unlock/route.tsx:87`, `src/lib/maker-checker/setting.ts:51`, `src/lib/maker-checker/setting.ts:55`, `src/lib/maker-checker/setting.ts:59-61`.
6. Delete org rollup snapshot rows, audit `unlock` (summary `Unlocked site <name>`). `unlock/route.tsx:89`, `unlock/route.tsx:95`.
7. After commit: clear org Redis keys, rebuild rollups in the background. Success "Site unlocked". Unexpected error: "Could not unlock the site. Please try again." `unlock/route.tsx:112`, `unlock/route.tsx:115`, `unlock/route.tsx:118`.

### Read facility area
No screen in the application calls this route or the facility-area write below; the intensity dashboard saves its area through `/api/org-intensity-metrics/create|update` (`src/app/(user)/setting/OrgIntensityMetricsDashboard.tsx:232`, `src/models/org-intensity-metrics-models/create.ts:28`). Readers of the stored column include the ESG form engine (`src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:440`) and the intensity services (`src/services/intensity-calculator/index.ts:589`). Keep both routes as observed behavior.

`GET /api/site/get?site_id=`. Missing session org -> "Unauthorized". Missing id -> "site_id is required". No access or no live site -> "Site not found". Returns `{ facility_area_sqm }` (null when unset), message "Site data retrieved successfully". Non-`admin` roles are limited to their org; the `admin` role is not. Responses carry no status code. `src/app/api/site/get/route.ts:10`, `route.ts:19`, `route.ts:43`, `route.ts:57`.

### Set facility area
`POST /api/site/update-facility-area`, body `id`, `facility_area_sqm`. Missing id -> "Site ID is required". Site must be live, in the caller's org (not for `admin`), and in the user's site set, else "Site not found". Stores the value or null, sets `updated_at`, message "Facility area updated successfully". No audit, no approval hold, no cache invalidation, no number check. `src/app/api/site/update-facility-area/route.ts:21`, `route.ts:35`, `route.ts:49`.

### Enforcement of locks on reads
- Every Kysely select on both database handles gets a predicate hiding rows of locked sites for these tables: entries, ghg_protocol_entries, esg_entries, esg_assessment, esg_data_management_submissions, esg_reporting_aggregations, esg_site_snapshots, site_assessment_metadata, site_fuel_cv_overrides, site_operational_metrics, esg_report (site_id may be one id or a JSON array), and the question-value and submission-value tables via their parent submission. Rows with null site id, or site id 0 (org rollups), stay visible. LEFT JOINs filter in the join condition. `src/lib/site-lock/plugin.ts:23`, `plugin.ts:33`, `plugin.ts:79`, `src/db/database.tsx:42`, `src/db/database.tsx:45`.
- Not covered: raw SQL and the `sites` table itself. `src/lib/site-lock/plugin.ts:91`.
- AI assistant SQL is rewritten so each of those tables, and `sites` (`is_deleted <> 2`), reads through the same filter. `src/lib/site-lock/restrictRawQuery.ts:6`.
- Maker-checker has its own raw-SQL not-locked predicate (`site_id NOT IN (SELECT id FROM sites WHERE is_deleted = 2)`), used by the check that refuses turning approvals off while entries wait for review and by the approve-everything step when approvals are switched on. Locked sites keep their rows untouched and are caught up on unlock. `src/lib/maker-checker/setting.ts:33`, `setting.ts:45`, `setting.ts:47`, `setting.ts:92`. Switching approvals on also deletes all of the organization's snapshots when an ESG answer was newly approved (`setting.ts:32-35`).

## Calculations

Applies to the `/sites` list for the chosen month and year. `src/models/organization-models/GetSites.tsx:29`.

- Scope key: `3-ghg` stays `3-ghg`; any scope starting with `3` becomes `3`; `1` and `2` unchanged. `GetSites.tsx:34`.
- **Scope emission** = sum of `emission` of approved, non-deleted `entries` plus `ghg_protocol_entries` of the org for that month and year, grouped by site and scope key. Unit tCO2e. Total per scope shown via `formatAmount`. `GetSites.tsx:31`, `GetSites.tsx:106`.
- **Scope completion %** = `COUNT(DISTINCT ques_code)` answered for that site and scope key, divided by the number of rows in `questions` with that scope key, times 100. A scope with no answered code for the site shows 0. If answers exist but `questions` has no row for that scope key, the total is taken as 0 and the division gives Infinity (not guarded). Answered codes are counted for approved, non-deleted rows of the chosen month and year only, so the percentage is per month. The % bar shows `toFixed(2)`. `GetSites.tsx:44`, `GetSites.tsx:45`, `GetSites.tsx:73`, `GetSites.tsx:78`, `GetSites.tsx:80`, `src/app/admin/organization/[sites]/SitesList.tsx:324`.
- Only the scope keys `1`, `2`, `3` and `3-ghg` are read; a value in `entries.scope` that maps to any other key adds nothing to a site's figures. Sites with no entries show 0 for every scope. `GetSites.tsx:90` to `:117`.
- Which scope columns render depends on the organization's `scope_3_selection` (default `both` when empty): `both` shows four columns (Scope 1, Scope 2, "Scope 3 (DEFRA)", "Scope 3 (GHG Protocol)"), `defra` shows three with the Defra scope 3 labelled "Scope 3", `ghg_protocol` shows three with the GHG scope 3 labelled "Scope 3". Each column shows the percentage bar and `<amount> tCO2e`. `SitesList.tsx:320` to `:365`, `src/app/(user)/sites/page.tsx:65`.
- **Row total** by org `scope_3_selection`: `both` shows two totals, Defra = s1 + s2 + s3, GHG Protocol = s1 + s2 + s3-ghg. `defra` shows s1 + s2 + s3. `ghg_protocol` shows s1 + s2 + s3-ghg. In `both` the two lines are labelled "Scope 1+2+3 (DEFRA)" and "Scope 1+2+3 (GHG Protocol)" and the column header is "Total GHG Emissions (tCO₂e)". `SitesList.tsx:368`, `src/messages/en/sites.json:54` to `:57`.
- Worked example (made up): month 3, site A has Scope 1 entries 10.5 and 4.5 tCO2e, Scope 2 entry 20, Scope 3 (Defra) 5, Scope 3 (GHG Protocol) 8. Scope 3 questions: 12 in `questions`, 3 distinct answered. Scope 3 completion = 3 / 12 x 100 = 25.00. Totals: Defra 15 + 20 + 5 = 40, GHG Protocol 15 + 20 + 8 = 43.

Site-limit arithmetic: see Data and Lock (live - requested = limit).

Other date rules on `/sites`: see Screens.

## Screens

### `/sites` (`src/app/(user)/sites/page.tsx:17`)
- Access: signed-in org user. Locked or deleted sites never appear because `getSites` asks for `is_deleted = 0` unless `includeLocked`. `GetSites.tsx:14`.
- Query: `year`, `month`. If both missing, or the pair fails the future-period check, redirect to `/sites?month=<m>&year=<y>` with the allowed values (current month and year in Asia/Kolkata). Future years and future months of the current year are invalid; month must be 1 to 12; an FY style year ("2025-26", April to March) is supported by the helper. A year without a month keeps the current month number (`allowedMonth` is always the current month when the year is valid). `page.tsx:19`, `page.tsx:26`, `src/utils/date-boundary-validator.ts:18`, `date-boundary-validator.ts:55`, `date-boundary-validator.ts:215`.
- Content: breadcrumb, month and year picker, list card titled with the sites title. Columns: site name (code, name, type label, "Locked" and "Waiting for approval" chips when relevant, address line), completion per scope with progress bar and total, total GHG emissions, expiry date of the organization, actions. A search box appears when five or more sites exist and filters name, code, type, address and city. `SitesList.tsx:228`, `SitesList.tsx:98`, `SitesList.tsx:274`.
- Actions per row on this screen: calculate (entry page by feature state, or `/feature-unavailable`), report link `/report?year=<current year>&site=<id>`, and for org_admin with maker-checker on, a verify link to `/approval/ghg-emission/<token>?year&month`. Edit, delete and lock buttons do not render here because this page passes neither `isSettings` nor `canLock`. `SitesList.tsx:412`, `SitesList.tsx:446`, `SitesList.tsx:395`, `SitesList.tsx:464`, `src/app/(user)/sites/page.tsx:47`.
- org_admin with maker-checker on also sees a "Pending Review (n)" link to `/approval/pending-review?tab=ghg`; n is all pending GHG entries over all months. `page.tsx:37`, `page.tsx:61`.
- A non-admin, non-org_admin user with exactly one site is redirected straight to that site's entry URL, or `/feature-unavailable`. `page.tsx:42`.
- Empty state: text from `table.noSites`. `SitesList.tsx:518`.
- `site_ids` filter for non-admin: empty, `-1`, `NaN` or no valid id -> no sites. `GetSites.tsx:16`.

### Settings-mode list (create, edit, delete, lock)
The same list component renders in settings mode for the organization pages (owned by `organizations.md`, `src/app/admin/organization/[sites]/SitesList.tsx`). Observed:
- Header badge `<live> / <limit> sites created`, red at the limit, or `<live> sites created · Unlimited`. Locked sites are not counted. `SitesList.tsx:169`, `SitesList.tsx:204`, `SitesList.tsx:211`.
- Create button shows a lock icon at the limit and clicking shows the upgrade prompt toast instead of the form. Shown only when editable: roles admin or org_admin, or the org has no admin, or no role. `SitesList.tsx:136`, `SitesList.tsx:244`, `SitesList.tsx:257`.
- The delete and lock/unlock buttons are disabled while a change request is pending for the site (`pendingIds`); the edit button has no disabled state. A "Waiting for approval" chip shows for those sites. A locked site shows the text "Contact Growlity to unlock" instead of any action unless the viewer can lock; the text is passed as a literal translation key (`t("Contact Growlity to unlock")`), so a locale without that key shows the key text. The lock icon tooltips read "Lock" and "Unlock" (not translated). `SitesList.tsx:309`, `SitesList.tsx:389`, `SitesList.tsx:391`, `SitesList.tsx:467`, `SitesList.tsx:478`, `SitesList.tsx:487`.
- Upgrade prompt toast at the limit: "Please upgrade to add more." (`sites.actions.upgradePrompt`, `src/messages/en/sites.json:49`). Dialog titles: "Create A Site", "Edit Site", "Delete Site". `SitesList.tsx:259`, `SitesList.tsx:533`, `SitesList.tsx:547`, `SitesList.tsx:566`.
- The settings list limit uses the same rule as the server but only plan names `premium`, `pro`, `basic`; it treats a limit of 0 as unlimited and does not read `effectiveSiteLimit`. `SitesList.tsx:159` to `:171`.
- Delete: two-step dialog warning of permanent data loss; the user types `DELETE` to enable the confirm button. `src/app/admin/organization/[sites]/DeleteSite.tsx:33`, `DeleteSite.tsx:76`.
- Lock or unlock button toggles by state and posts to `/api/site/unlock` or `/api/site/lock`; the toast shows the server message. `src/app/admin/organization/[sites]/LockSite.tsx:23`, `LockSite.tsx:30`.

### `/lock-sites` (`src/app/lock-sites/page.tsx:11`)
- Access: signed-in `org_admin`, not impersonated, with an org. Everyone else is sent to `/` (no session: `/login`). `page.tsx:14`, `page.tsx:18`.
- If the effective limit is none or live sites <= limit, redirect to `/ghg-emission/dashboard/allsites?year=<current year>`. `page.tsx:40`.
- Content: heading "Select sites to lock"; the sentence "<company> has <live> active sites, but your plan allows <limit>. Lock <N> site(s) to continue. A locked site and all its data will be hidden. Only Growlity can unlock it."; a counter "<selected> of <N> selected"; a checklist of live sites ordered by name (name, then code and "city, country"). The user must tick exactly `live - limit`; unchecked boxes disable once the count is reached and a ticked row shows a lock icon. The button reads "Lock site" (N = 1) or "Lock N sites" and stays disabled until the count matches. It opens the dialog "Lock these sites?" with the chosen names and "Locked sites and their data will be hidden, and users assigned only to them lose access. Only Growlity can unlock them." with "Cancel" and "Lock" ("Locking..." while saving). Confirming posts `site_ids` (no `org_id`) to `/api/site/lock`. A non-success reply toasts the server message and closes the dialog. A thrown error toasts "Could not lock the sites. Please try again." (key `common.couldNotLockSites` when present). Success toasts the server message and does a full navigation to `/ghg-emission/dashboard/allsites?year=<current year>`. The header has the logo and a "Sign Out" button ("Signing out..."), which clears the stored locale, signs out and goes to `/login`. The heading, sentence and dialog texts are fixed English. Citations: `src/app/lock-sites/LockSitesClient.tsx:33` to `:190`, `src/app/lock-sites/page.tsx:32` to `:38`. `src/app/lock-sites/LockSitesClient.tsx:33`, `LockSitesClient.tsx:37`, `LockSitesClient.tsx:46`, `LockSitesClient.tsx:156`.
- Trigger: the user layout sends an org over its limit to `/lock-sites` (org_admin) or `/site-locked` (others) on every page load. Platform staff (`admin`, super admin, impersonated) are exempt. `src/app/(user)/layout.tsx:103`, `layout.tsx:45`.

### `/site-locked` (`src/app/site-locked/page.tsx:12`)
- No session -> `/login`. `admin` or super admin -> `/admin/dashboard`. org_admin -> the all-sites dashboard. Inactive, deleted or org-less user, or a missing organization row -> `/login`. `page.tsx:14`, `page.tsx:19`, `page.tsx:22`, `page.tsx:32`, `page.tsx:50`.
- `lockPending` = effective limit exists and live sites exceed it. If not pending: any assigned live site -> dashboard; no assigned locked or live site -> `/no-assign`. `page.tsx:55`, `page.tsx:57`.
- Otherwise shows "Portal Locked" (pending) or "Site Locked", an explanation, who is signed in and at which company, the first active, non-deleted org_admin's name and email (no ordering) with an "Email Admin" mailto link whose subject is "Site lock pending - Growlity ESG" (pending) or "Site locked - Growlity ESG", and "Check Again" (full navigation to `/`). The "Organization Admin" box is omitted when the org has no active org_admin. The header has the logo and a "Sign Out" button (same behavior as on `/lock-sites`). The signed-in line reads "Signed in as <name or email>" plus " at <company>" when a company name exists. `page.tsx:80`, `SiteLockedClient.tsx:25`, `SiteLockedClient.tsx:70`, `SiteLockedClient.tsx:85`. Texts: pending "Your organization has more sites than its plan allows. The portal stays locked until your Organization Admin picks the sites to lock."; otherwise "Your assigned site is locked, so you can't access it right now. Please contact your Organization Admin for help." `page.tsx:80`, `src/app/site-locked/SiteLockedClient.tsx:60`, `SiteLockedClient.tsx:63`.

## Reports and exports

None owned here. Locked sites drop out of reports through the read filter above. Generated-report listings and the report site detail exclude `is_deleted = 2`. `src/models/esg-report-models/GetGeneratedReportList.tsx:42`, `src/models/site-models/GetReportSiteDetail.tsx:12`.

## Caches, rollups and jobs

- **S7, Redis snapshot cache** key `esg_report:org_<org>:site_<site>:<year>:<FY|CY>`, 30 days TTL. Delete on site delete (all keys of the site), lock and unlock (all keys of the org). If Redis is unreachable, every call silently does nothing. `src/lib/cache/site-snapshot-cache.ts:47`, `site-snapshot-cache.ts:90`, `site-snapshot-cache.ts:118`, `site-snapshot-cache.ts:139`, `src/app/api/(admin)/site/delete/route.tsx:193`, `lock/route.tsx:115`, `unlock/route.tsx:112`.
- **J15, org rollup refresh** runs after the lock or unlock response (`after`). Years = union of snapshot, submission and aggregation years of the org, above 0. Frameworks in play: first non-GRI framework (default BRSR) plus GRI when present. For each year: rebuild the org snapshot FY, CY unless BRSR-only, rebuild the BRSR payload, then recalculate the org yearly total per framework. Errors are logged per year. The immediate snapshot delete means a missing snapshot is rebuilt on read; this step only warms it. `src/lib/site-lock/refreshOrgRollups.ts:6`, `refreshOrgRollups.ts:27`, `refreshOrgRollups.ts:33`, `refreshOrgRollups.ts:36`, `lock/route.tsx:116`, `unlock/route.tsx:113`.
- **J41 `migrate:deleted-site-entries`** and **J42 `migrate:deleted-site-entries:dry-run`**: one-time backfill that soft-deletes still-live `entries` and `ghg_protocol_entries` of sites with `is_deleted = 1`, copying the site's `deleted_by` and `deleted_at` (now if empty). Dry run only counts. Safe to rerun. Not part of runtime behavior. `src/scripts/migrate/delete-entries-of-deleted-sites.ts:1`, `delete-entries-of-deleted-sites.ts:20`, `package.json:36`, `package.json:37`.
- Audit rows: create, update, delete, lock, unlock, module `organization`, object type `sites`, scoped to org and site. `recordAudit` is owned by `audit.md`.

## Edge cases and quirks

- DECIDE: org-side permission on create, edit and delete only denies the names `super_admin`, `admin`, `admin_user` when no staff context exists, so owner, manager and user pass the route and rely on the proxy and UI. `src/app/api/(admin)/site/insert/route.tsx:19`, `_platform/auth-and-permissions.md:123`.
- DECIDE: facility-area writes need only site access, so any assigned user can change a value that feeds area-based intensity, without audit. `src/app/api/site/update-facility-area/route.ts:41`.
- FIX: delete does not require the site to be live. A locked site can be deleted, and a deleted site can be "deleted" again, which rewrites `deleted_at` and `deleted_by` and reruns the cascade. `src/app/api/(admin)/site/delete/route.tsx:79`.
- FIX: the delete path leaves aggregations, `esg_entries`, `esg_assessment`, reports, operational metrics and user assignments untouched. `delete/route.tsx:97`.
- FIX: org_admin lock with no limit produces "Select exactly 0 sites to lock". `lock/route.tsx:76`.
- FIX: update requires `site_code` in the body yet ignores it; the site code cannot be corrected. `Validation.tsx:8`, `update/route.tsx:40`.
- FIX: create does not check `site_code` uniqueness. `insert/route.tsx:79`.
- FIX: `/api/site/get` and facility update treat only role `admin` as cross-org and ignore `is_super_admin`; `getSite` and `getUserSiteDetails` return locked and deleted sites to role `admin`. `src/app/api/site/get/route.ts:43`, `src/models/site-models/GetSite.tsx:7`, `src/models/site-models/get.ts:17`.
- DECIDE: lowering a limit below the live count blocks the whole org at the lock gate until the Org Admin locks the extra sites; only the lock route resolves it. `src/app/(user)/layout.tsx:103`, `lock/route.tsx:74`.
- KEEP: one site per Growlity lock request, so each lock is a single approval item. `lock/route.tsx:43`.
- KEEP: Org Admins can lock only down to the limit and can never unlock. `lock/route.tsx:73`, `unlock/route.tsx:28`.
- KEEP: locked sites hide their data everywhere through one read filter, with org rollups (site 0) left visible. `plugin.ts:20`.
- KEEP: audit rows and cascade run in the same transaction as the state change. `delete/route.tsx:76`.
- KEEP: user-facing blocking while an org is over its limit, until the Org Admin locks the extra sites. `src/app/(user)/layout.tsx:103`.
- DECIDE: rollup rebuild after delete runs inline and can slow the response for many years; after lock and unlock it is deferred. `delete/route.tsx:196`, `lock/route.tsx:116`.
- DECIDE: completion percent divides by all `questions` rows of the scope regardless of org or framework settings, and counts distinct codes across two entry tables. `GetSites.tsx:44`.
- KEEP: edit is blocked for locked sites (404). `update/route.tsx:54`.
- FIX: the edit dialog does not send `facility_area_sqm` and the route writes null for a missing value, so saving any edit wipes the facility area. `src/app/(user)/sites/UpdateSite.tsx:82`, `src/app/api/(admin)/site/update/route.tsx:50`.
- FIX: the edit dialog shows "Something went wrong" for held, unchanged and not-found results, while create and delete show the server message. `UpdateSite.tsx:96`.
- FIX: the delete dialog says data is lost permanently, but the site and its entries are soft-deleted; only snapshots are removed. `DeleteSite.tsx:141`, `delete/route.tsx:79`, `delete/route.tsx:161`.
- FIX: stored `type` is the display name, but the list label map expects keys, so only values that normalise to a key get a translation; "R&D / Analytical Lab" never does. `src/app/admin/organization/[sites]/SitesList.tsx:112`, `src/config.tsx:10`.
- FIX: completion percentage divides by zero (Infinity) when answered codes exist for a scope with no `questions` rows. `GetSites.tsx:73`, `GetSites.tsx:80`.
- FIX: the locked-site message key "Contact Growlity to unlock" is a literal text used as a translation key. `SitesList.tsx:391`.
- FIX: the edit dialog throws on open when the stored country is not in the country list (`countryCode.iso2` is read without a guard). `UpdateSite.tsx:56`.
- DECIDE: `/api/site/get` and `/api/site/update-facility-area` have no caller in the application; the dashboard writes area through the intensity routes. Keep, remove or wire them. `src/app/api/site/get/route.ts:8`, `src/app/api/org-intensity-metrics/update/route.ts:43`.
- DECIDE: a Growlity lock can bring an org below its limit; only Org Admin locks are limited. `lock/route.tsx:75`.
- DECIDE: unlocking a site with approvals off deletes that site's snapshots only when an ESG answer became approved (`src/lib/maker-checker/setting.ts:59-61`), while the unlock route separately deletes the org rollup rows (site 0) every time (`unlock/route.tsx:89-93`). Switching approvals on deletes every snapshot of the organization, not only unlocked or changed sites (`setting.ts:33-35`).

## Open questions

1. Closed: the route messages are English only ("Site created successfully.", "Site updated successfully.", "Site deleted successfully.") from `src/translate/index.ts:171` to `:176`; there is no per-language text for them. Dialog toasts use separate keys (`settings.notifications.siteCreatedSuccess`, `siteDeletedSuccess`, `sites.alerts.siteUpdated`), with other-language files only checked for `siteDeletedSuccess` (`src/messages/de/settings.json:115`).
2. How and where is `users.site_ids` rewritten when a site is deleted or locked? Not found in the site routes. Candidate owner: `permissions.md`.
3. Closed: a held delete of a locked site (`is_deleted` 2) is accepted at hold time; a held delete of a deleted site (1) is refused with 404 "Record not found". When the held delete is applied, the route has no live-only filter, so applying it to an already deleted site reruns the cascade. `src/lib/admin-approvals/changeTypes.ts:89`, `src/models/admin-models/ChangeRequests.ts:132`, `delete/route.tsx:79`.
4. Are `esg_reporting_aggregations` and the other site-keyed tables cleaned for deleted sites elsewhere? Only the not-locked predicate protects locked sites, and nothing in these routes hides deleted-site rows in those tables.
5. The migration list includes `facility_area_sqm` as a column comment mixed with `board_members` text. Is `board_members` removed? `_platform/data-model.md:953`, `_platform/data-model.md:962`.
6. Closed from source: a Growlity admin who is also Org Admin hits the org path on `/lock-sites` (no `org_id` in the body, role must be `org_admin`, site-limit rule, no approval) and the staff path from the Growlity site list (body `org_id`, one site, approval for non-Super). `lock/route.tsx:32` to `:35`. Not decided: what happens when a staff request that also has the role `org_admin` posts `org_id` itself; the staff path wins.
7. The edit dialog's wiping of `facility_area_sqm`: intended, because the area is now edited through the intensity dashboard, or a defect? `src/app/(user)/sites/UpdateSite.tsx:82`.
8. Does the settings list pass `canLock` and `isSettings` anywhere other than the Growlity admin page? Owned by `organizations.md`; the `/sites` page passes neither. `src/app/(user)/sites/page.tsx:47`.

## Sources

Inventory coverage (`inventory.md:35`, `inventory.md:684`):

|Entry|Source|
|---|---|
|page `/sites`|`src/app/(user)/sites/page.tsx:71`|
|page `/lock-sites`|`src/app/lock-sites/page.tsx:7`|
|page `/site-locked`|`src/app/site-locked/page.tsx:7`|
|POST `/api/site/insert`|`src/app/api/(admin)/site/insert/route.tsx:12`|
|POST `/api/site/update`|`src/app/api/(admin)/site/update/route.tsx:14`|
|POST `/api/site/delete`|`src/app/api/(admin)/site/delete/route.tsx:16`|
|POST `/api/site/lock`|`src/app/api/(admin)/site/lock/route.tsx:21`|
|POST `/api/site/unlock`|`src/app/api/(admin)/site/unlock/route.tsx:22`|
|GET `/api/site/get`|`src/app/api/site/get/route.ts:8`|
|POST `/api/site/update-facility-area`|`src/app/api/site/update-facility-area/route.ts:7`|
|J15 rollup refresh|`src/lib/site-lock/refreshOrgRollups.ts:8`|
|J41, J42 migration|`src/scripts/migrate/delete-entries-of-deleted-sites.ts:7`|
|S7 snapshot cache|`src/lib/cache/site-snapshot-cache.ts:11`|

Tables named in the inventory and where covered here: `sites` (Data), `entries` and `ghg_protocol_entries` (delete, unlock, calculations), `esg_data_management_submissions`, `esg_data_management_submission_values`, `esg_data_management_question_values` (delete), `esg_site_snapshots` (delete, lock, unlock, rollups), `esg_reporting_aggregations` and `organization_frameworks` (rollups, `src/lib/site-lock/refreshOrgRollups.ts:21`, `refreshOrgRollups.ts:30`), `organizations` (limit, lock pages), `users` (site assignment, `/site-locked`).

Other files read: `src/lib/site-lock/plugin.ts`, `restrictRawQuery.ts`, `siteLimit.ts`, `src/models/site-models/GetSite.tsx`, `get.ts`, `src/models/organization-models/GetSites.tsx`, `src/utils/site-filter.ts`, `src/utils/site-token-resolver.ts`, `src/utils/date-boundary-validator.ts`, `src/models/admin-models/ChangeRequests.ts`, `src/lib/maker-checker/setting.ts`, `src/proxy.tsx`, `src/app/(user)/layout.tsx`, `src/app/admin/organization/[sites]/*`, `src/app/lock-sites/LockSitesClient.tsx`, `src/app/site-locked/SiteLockedClient.tsx`.
