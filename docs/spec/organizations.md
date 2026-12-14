# Organizations

Paths are relative to the source repo root, `D:/esgtech-maindev/` (origin/main-dev d4a35ffd2). Permission names and roles are defined in `_platform/auth-and-permissions.md`; table columns in `_platform/data-model.md` (`organizations`, `organization_frameworks`, `organization_feature_access`).

## Purpose

An organization is the tenant. This module creates, edits, soft-deletes and lists organizations, holds the company profile (identity, location, sector, logo, measurement year), the subscription plan with its site/user limits and feature matrix, the maker-checker switch, the reporting frameworks, and the org-admin settings area.

## Actors and permissions

| Actor | View list | Create | Edit | Delete | Notes |
|---|---|---|---|---|---|
| Growlity staff with `organizations.view` | yes (list and `/admin/organization/[sites]`) | – | – | – | layout guard for every `/admin/organization/*` page `src/app/admin/organization/layout.tsx:4`; no staff context redirects to `/` and an impersonated session to the exit route (`src/app/admin/layout.tsx:17-19,33`) |
| Growlity staff with `organizations.create` | – | yes (the create page also needs `organizations.view` through the layout) | – | – | `src/app/api/(admin)/organization/insert/route.tsx:34-44`, page guard `src/app/admin/organization/create/page.tsx:7` |
| Growlity staff with `organizations.update` | – | – | all fields | – | `src/app/api/(admin)/organization/update/route.tsx:77-81` |
| Growlity staff with `organizations.delete` | – | – | – | yes | `src/app/api/(admin)/organization/delete/route.tsx:14-18` |
| Growlity staff with `organizations.context_switch` | – | – | – | – | "Manage Data" impersonation button `src/app/admin/organization/OrganizationList.tsx:507-523` |
| Staff, not Super Admin | | | | | Create is not held; update and delete are held for Super Admin approval (`src/models/admin-models/ChangeRequests.ts:123`). Super Admin applies directly. Create always applies (no `holdForApproval` call in insert). |
| Org admin (`org_admin`) | – | – | Own org: profile, measurement year, logo, frameworks | – | `src/models/organization-models/organization-update-authorization.ts:30` |
| Owner / manager | – | – | Own org profile only while the org has no org admin | – | `src/models/organization-models/organization-update-authorization.ts:31`, `src/app/api/(admin)/organization/update/route.tsx:147-157` |
| Impersonated session | – | – | nothing | – | `src/app/api/(admin)/organization/update/route.tsx:71-74`, `src/app/api/organization/logo/route.ts:23` |

Staff-only fields (rejected with 403 for org users): `subscription`, `site_limit`, `user_limit`, `admin_*`, `company_image`, `feature_access`, `maker_checker_enabled` (`src/app/api/(admin)/organization/update/route.tsx:43-57,159-161`), `expiry_date` change (`:228-234`), `scope_3_selection` change (`:235-238`), and `sector`/`sub_sector`/`industry` change once they follow ISIC (`:239-248`).

List visibility of the list menu entries uses `can()` against the staff permission set (`src/app/admin/organization/OrganizationList.tsx:134,313,435,460,475,487,507`).

## Data

Table `organizations` (`src/db/db-types.ts:1553-1582`, see data-model.md). Fields written here:

| Field | Type | Required | Rule | Source |
|---|---|---|---|---|
| org_code | string | yes | 5–25 chars; immutable after create (update forces the stored value and rejects a different one with 403 "The organization code does not match the selected organization.") | `src/app/admin/organization/Validation.tsx:11-14`, `src/app/api/(admin)/organization/update/route.tsx:171-177` |
| company_name | string | yes | 3–50 | `Validation.tsx:15-18` |
| address | string | yes | 10–100 | `Validation.tsx:19-22` |
| country | string (country name) | yes | – | `Validation.tsx:23` |
| state | string | no | – | `Validation.tsx:24` |
| city | string | yes | 3–50 | `Validation.tsx:25-28` |
| zip_code | string | yes | – | `Validation.tsx:29` |
| website | string | yes | valid URL | `Validation.tsx:30` |
| sector | string | yes | one of `Config.organization_sector` values; legacy names mapped to ISIC (see Calculations) | `Validation.tsx:31-35` |
| sub_sector | string | yes | must belong to the chosen sector | `Validation.tsx:36-45` |
| industry | string | yes (stored null if empty) | – | `Validation.tsx:46`, `insert/route.tsx:225` |
| employee | string | yes | `Config.organization_employee` option value in the UI | `Validation.tsx:47`, `src/app/(user)/setting/UpdateOrganization.tsx:470-481` |
| subscription | string | yes on create | plans seen: basic, pro, premium, enterprise, custom | `Validation.tsx:48`, `OrganizationList.tsx:63-70` |
| site_limit / user_limit | int ≥ 1 or null | no | "" becomes null; null shown as ∞ | `Validation.tsx:51-60`, `OrganizationList.tsx:421,430` |
| expiry_date | date | yes (schema) | – | `Validation.tsx:61-70` |
| about | string | no | – | `Validation.tsx:71` |
| measurement_year | string | yes | UI values "Calendar Year" / "Financial Year" | `Validation.tsx:73-75` |
| scope_3_selection | defra / ghg_protocol / both | yes | – | `Validation.tsx:76-78` |
| maker_checker_enabled | bool | no, default false | stored via `saveMakerCheckerEnabled` | `Validation.tsx:50` |
| access | "all" | – | always written "all" | `insert/route.tsx:227`, `update/route.tsx:325` |
| company_image | R2 key or null | no | never accepted as a string from the client | `insert/route.tsx:80-87` |
| admin_name / admin_email / admin_mobile / admin_designation | – | create only | name 3–50, valid email, mobile exactly 10 chars, designation 3–25; they become the first `org_admin` user | `Validation.tsx:79-93` |

Related: `organization_frameworks(org_id, framework)`, `organization_feature_access(org_id, feature_key, state)` with states enabled / locked / hidden (`src/lib/feature-access/server.ts:138,162-169`). Soft delete uses `is_deleted`, `deleted_at`, `deleted_by`.

## Operations

### Create organization
- Trigger: "Create New Organization" button → `/admin/organization/create` → POST `/api/organization/insert` (`src/app/api/(admin)/organization/insert/route.tsx:29`).
- Inputs: multipart (with optional single `company_image` file) or JSON; all fields in Data plus `feature_access` (JSON, required when plan = custom) (`:49-115`).
- Validations in order: permission `organizations.create` else 401/403 "Unauthorized" (`:34-44`); unreadable upload 400 "We could not read the upload. Select the logo again and retry." (`:55-61`); more than one file 400 "Upload exactly one logo file." (`:64-73`); JSON `company_image` present 400 "Upload a logo file using the upload field, not a URL or storage key." (`:80-87`); form schema, first error returned 400 (`:115,387-395`); custom plan without `feature_access` "Feature access must be configured" with no status code, so HTTP 500 (`:117-123`, `src/utils/response-format.tsx:25-30`); logo checks (see Logo rules) (`:136-163`); admin email already a user, any org, 409 "user_already_exists" translation (`:165-178`).
- Ordered rules: custom plan takes the submitted matrix after `validateFeatureStates`; every other plan takes its preset (`:125-132`). Random 10-character password, bcrypt-hashed (`:180-181`). Logo uploaded to `<env>/organizations/<org_code sanitized>/images/` (`:183-197`). One transaction: insert organization with `access = all` (`:208-252`); defaults `site_limit`/`user_limit` = premium 20, pro 10, basic 5, otherwise null when not given (`:229-246`); expiry date = given value, else today + 90 days for basic, 365 otherwise (`:200-206`); `scope_3_selection` = derived from the matrix, falling back to the submitted value (`:247-250`, `src/lib/feature-access/catalog.ts:244-251`); save the feature matrix (`:260`); save maker-checker flag (`:261-266`); insert one `organization_frameworks` row for the default framework (GRI if enabled, else first enabled) (`:268-277`, `catalog.ts:28-36`); audit "insert" and notify all active Super Admins unless the actor is a Super Admin (`:279-311`); create the org admin user (`role=org_admin`, active) and its credential account row (`:313-344`).
- Side effects: credentials email "Login Credentials" to the admin address after commit (`:350-361`). Mail failure still succeeds with message "Organization created successfully, but failed to send login credentials email." (`:362-366`). Any failure before commit deletes the uploaded logo (`:375-386`).
- Result: `{data: true, message: translate("organization_inserted_successfully"), status: success}` (`:368-372`); failure 500 "We could not create the organization. Please retry; the logo was not saved." (`:387-395`). Everything except a Yup `ValidationError` ends in that 500, including an unparsable or invalid custom `feature_access` (`validateFeatureStates` throws a plain error, `src/lib/feature-access/server.ts:132-142`), a non-object JSON body, and a database failure.
- No check on `org_code` uniqueness exists in the handler (only the admin email is checked); whether the database enforces it is not visible from source (open question 8).

### Update organization (staff and org users)
- Trigger: staff edit dialog in the list; org admin Save on Settings → Organization tab. POST `/api/organization/update` (`src/app/api/(admin)/organization/update/route.tsx:65`).
- Ordered checks: no session or impersonated → 403 "You are not authorized to update this organization." (`:71-74`); staff need `organizations.update` (`:77-81`); invalid JSON/non-object 422 "Invalid request body." (`:107-115`); logo upload plus removal 400 "Choose either a replacement logo or removal, not both." (`:122-124`); org user sending `feature_access` 403 (`:125-127`); target id = body `id` for staff, own `org_id` for others, else 422 "A valid organization ID is required." / 403 "Invalid organization context." (`:128-134`, `organization-update-authorization.ts:11-18`); body `id`/`org_id` must equal the target for org users, `org_id` for staff (`:136-145`); `canUpdateOrganization` (`:147-157`); org users sending any staff-only field 403 "You are not authorized to update organization administration settings." (`:159-161`); organization must exist and not be deleted else 404 "Organization not found." (`:163-169`); org_code mismatch 403 (`:171-173`); when the request changes the logo and the stored key is neither an `https://` URL nor under this organization's `<env>/organizations/<org_code>/images/` prefix, 400 "The saved logo does not belong to this organization's storage scope. Please contact support." (`:197-212`).
- Validation: full schema when `admin_name` or `admin_email` present, else the schema without admin fields and `subscription` (`:175-177`, `Validation.tsx:99-105`); failures 422 with the first message (`:504-506`). Staff: custom plan needs a parsable `feature_access` (422 "Feature access settings are invalid." / "Feature access must be configured.") else plan preset (`:179-192`).
- Maker-checker guard: when staff turn it on and no admin details are supplied, an org admin must exist, else 400 "Add an org admin before turning on Maker-Checker: only an org admin can approve entries." (`:213-226`). Turning it off with entries in review fails 409 "Maker-Checker cannot be turned off while N entries are waiting for review (GHG: a, ESG: b). Approve or reject them first." (`:507-509`, `src/lib/maker-checker/setting.ts:88-106`). The save inside the transaction (`:369`, `setting.ts:16-43`) also changes data, for sites that are not locked (`is_deleted = 2`, `setting.ts:47`): turning it off soft-deletes every rejected GHG, GHG-protocol and ESG value row, plus any Q17 row whose Q4 parent was rejected, with audit action `maker_checker_disabled_delete` (`setting.ts:108-183`); turning it on sets every row that is not approved (review or rejected) to approved and clears the approver fields (`setting.ts:65-85`), and, when at least one ESG answer changed, deletes all of the organization's `esg_site_snapshots` rows so they rebuild from approved data (`setting.ts:32-35`). After commit, an off-to-on change also clears the organization's snapshot cache and rebuilds its totals in the background (`:449-453`). Staff always run this save, also when the flag is unchanged.
- Held changes: for staff who are not Super Admin the change is stored for approval, not applied (`:282-288`); "Nothing was changed." 400 if no field differs and no logo change (`ChangeRequests.ts:140-142`). Only one waiting change per record (`ChangeRequests.ts:160-168`).
- Write: single transaction updates profile fields, `access = all`, `updated_at` (`:313-332`); staff additionally write `expiry_date`, logo key (only when changed), limits (non-numeric → null), subscription (`:334-346`). Optimistic guard on id, org_code and not deleted, plus the previous logo key only when the request changes the logo; zero rows updated → 409 "The organization changed while saving. Reload it and try again." (`:348-363,501-503`). Staff with feature states save the matrix, and always save the maker-checker flag (`:365-370`). If all four admin fields are given: update the existing org admin's name/email/mobile/designation, or create a new org admin with a generated password and send credentials (`:372-430,470-481`); the new admin's email is not checked against existing users (a duplicate fails on the insert and rolls the whole save back, HTTP 500), and a mail failure is only logged, so the save still succeeds. Audit as staff change with Super Admin notification (type `admin.organization.changed`, title "Organization changed", skipped when no field changed), or as self change for org users (no notification) (`:432-445`, `OrganizationAudit.ts:110-173`). Unexpected errors, including an invalid custom `feature_access` raised by `validateFeatureStates`, return HTTP 500 "Organization could not be updated." (`:510-511`).
- After commit: previous logo file deleted if replaced/removed and inside the org's own prefix (`:454-468`). Result message `organization_updated_successfully` (`:483-487`); unexpected error 500 "Organization could not be updated." (`:510-511`).

### Delete organization
- Trigger: trash icon → confirm "Are you sure to delete organization?" → POST `/api/organization/delete` with `id`, `org_code` (`src/app/admin/organization/DeleteOrganization.tsx:16-22,41-43`, route `delete/route.tsx:10`).
- Needs `organizations.delete` (`:14-18`); non-Super-Admin staff are held for approval (`:19-20`); the dialog then shows the pending message (`DeleteOrganization.tsx:26`).
- One transaction: organization → `is_deleted=1`, deleted_at/by; all its sites likewise; every user of the org gets their email prefixed with 5 random characters, `is_deleted=1`, `active=0`; all their sessions are removed; audit "delete" with Super Admin notification unless actor is Super Admin (`:22-65`).
- Result `organization_deleted_successfully`; any exception returns its raw message or "error" with HTTP 500 (`:67-78`). The body is parsed before the permission check, so an unparsable body is a 500, not a 401/403 (`:12-14`). The organization read has no `is_deleted` filter, so deleting an already deleted organization runs again: it overwrites `deleted_at`/`deleted_by`, prefixes the already mangled emails a second time and writes another audit entry (`:23-65`). Users are selected by `org_id` only, so a wrong `org_code` leaves the organization and its sites untouched but still deletes all users of that organization and their sessions (`:30-56`).

### Org admin replaces logo
- Settings → Organization details; saved with the form's Save before the details, POST `/api/organization/logo` multipart with only `company_image` (`src/app/api/organization/logo/route.ts:17-37`, `src/app/(user)/setting/OrganizationLogo.tsx:20-42`).
- Rules: no session/org → 401 "Unauthorized"; impersonated or not `org_admin` → 403 "Only an org admin can change the organization logo" (`:18-25`); unreadable form 400 "Upload one logo file using the upload field." (`:27-32`); exactly one file and no other form keys → 400 "Upload exactly one logo file." (`:35-37`); logo checks (below); organization must exist, not deleted → 404 (`:50-58`); any other failure deletes the just-uploaded file and returns 500 "Could not save the logo. Please try again." (`:105-111`).
- Applies immediately without approval. Compare-and-set on the previous key; if changed meanwhile the new file is deleted and 409 "The logo was changed meanwhile. Reload the page and try again." (`:69-93`). Audit summary "Updated organization <name> · Logo" (`:78-87`). Previous file deleted if in the org's prefix (`:96-102`). Success `{key}` message "Logo updated" (`:104`). Removing a logo is staff only (`:15-16`).
- UI toasts map 409, 403 and issue codes to localized messages (`OrganizationLogo.tsx:30-41`).

### Check logo before saving
POST `/api/organization/validate-logo`: staff `admin` or `org_admin` only, else 403 "Administrator access required"; stores nothing; returns width, height, usableWidth, usableHeight with "Logo meets the upload requirements."; `Cache-Control: no-store` (`src/app/api/(admin)/organization/validate-logo/route.ts:6-88`).

### Serve logo
GET `/api/organization/image?key=`: key required (400 `{error}`), URL-decoded when decodable and leading slashes stripped, no `..` or backslash (400), must begin `organizations/` or `<local|development|staging|production>/organizations/` (403), must exist (404); redirects to a signed URL valid 3600 s with public cache 3600 s (`src/app/api/(admin)/organization/image/route.ts:4-56`). Org settings page signs the logo itself for org users (`src/app/(user)/setting/[tab]/page.tsx:87-89`). No session check in the handler.

### Change measurement year
- Settings → Measurement Details, Save → POST `/api/organization/measurement-year` `{measurement_year}` strict, must be "Calendar Year" or "Financial Year" else 400 "Choose Calendar Year or Financial Year" (`src/app/api/organization/measurement-year/route.ts:9-11,23-26`).
- `org_admin` only (401 without org, 403 "Only an org admin can change the measurement year") (`:16-21`); the body is parsed outside the error handler, so an unparsable body is an unhandled error (`:23`); same value returns success "Measurement year is unchanged" (`:39-41`); otherwise updates and audits "Updated organization <name> · Measurement year" (`:44-59`); success "Measurement year updated" (`:61`).
- No approval step, no lock after data exists (see open questions).

### Change reporting frameworks
- Settings → Framework tab, POST `/api/organization/framework` `{org_id?, frameworks[]}` strict (`src/app/api/(admin)/organization/framework/route.ts:16-19,21`).
- Rules: session with org else 401 (a staff user without an `org_id` therefore stops here) (`:22-25`); with a staff context the user needs `organizations.update`, without one the raw roles super_admin, admin and admin_user are refused, both 403 (`:27-30`); allowed when role is `admin` or `org_admin`, or the org has no org admin (`:37-41`); `org_id` if given must equal own (404) (`:56-58`); ids lower-cased, must be known and unique else 400 "One or more framework IDs are invalid" (`:60-67`); empty list allowed only if no framework is enabled for the org, else 400 "At least one framework must be selected" (`:69-75`); adding a framework not enabled in the feature matrix 403 "One or more frameworks are not enabled for your organization" (`:82-88`).
- Effect: delete removed rows, insert added rows, audit "Changed frameworks · added X · removed Y" in one transaction (`:90-121`); then clears aggregations of inactive frameworks, failure only logged (`:123-128`). Result "Frameworks updated successfully"; unexpected error HTTP 500 "Failed to update frameworks" (`:131-134`).
- Basic plan: tab shows a lock icon and a toast "Please upgrade your subscription to access Framework settings" instead of opening (`UpdateOrganization.tsx:168-186`).

### Lookups
POST `/api/countries` returns name, iso2, id for every country (`src/app/api/(utils)/countries/route.tsx:6-28`); POST `/api/states` `{country_code}` returns states of that country ordered by name (`src/app/api/(utils)/states/route.tsx:6-33`). Neither handler checks the session.

### Feature matrix and plan presets
Feature keys, parents and states: `src/lib/feature-access/catalog.ts:59-219`. Effective state of a key walks its dotted path from the root: any ancestor hidden → hidden; locked → locked; missing → hidden (`:225-234`). Presets for non-custom plans (`legacyFeatureStates`, `:277-311`):
- every catalog key enabled, except the plan-derived ones below;
- basic: `esg_data`, `materiality`, `ai_assistant`, `reports.esg`, `reports.brsr`, `reports.materiality`, `dashboards.environment.energy` locked (`:292-297`);
- not enterprise: `translation`, `supplier_assessment` locked (`:298-301`); supplier text translation hidden unless plan custom, where it starts locked (`:253-258`);
- decarbonization: enterprise enabled, custom as selected (default enabled), others hidden (`:260-265`);
- KPI Monitoring (`kpi_monitoring`) and the KPI report (`reports.kpi`) are new on main-dev: enterprise enabled, custom as selected (default enabled), every other plan hidden (`:267-275,305-307`). `kpi_monitoring` now has seven child features (dashboard, my KPIs, library, targets and baselines, analytics, insert data, custom KPI management) and `reports.kpi` has preview and download (`:138,186-196`);
- scope 3: selection `defra` hides the protocol key, `ghg_protocol` hides the defra key (`:308-309`).
Org users other than `org_admin` additionally see `decarbonization` and five org-admin dashboards hidden; the two KPI keys are also hidden unless the role is `admin` (`:321-327`). Saving replaces all rows of the org (`server.ts:144-171`) and overrides the submitted states of `decarbonization`, supplier text translation and the two KPI keys with the plan-derived ones, so a custom plan's choice for them is kept and any other plan's is forced (`server.ts:157-163`); reading a stored matrix applies the same KPI override, which hides KPI Monitoring for organizations whose saved matrix had it enabled on a non-enterprise plan (`server.ts:53-55,78`). A custom matrix must contain exactly every catalog key with valid state (`:132-142`).

## Calculations

**Default expiry** (create, when no value arrives): today + 90 days for basic, + 365 otherwise (`insert/route.tsx:200-206`). Example: basic created 2026-01-01 → 2026-04-01.

**Default limits** (create): premium 20, pro 10, basic 5, any other plan null (unlimited) for both site and user limits (`insert/route.tsx:229-246`).

**Measurement period for a reporting year Y** (`src/utils/measurement-year.ts:15-36`): Calendar Year = 1 Jan Y – 31 Dec Y; Financial Year = 1 Apr (Y−1) – 31 Mar Y. Label "Financial Year (Y−1)-Y" (`:60-72`). Example: Financial Year 2026 = 1 Apr 2025 – 31 Mar 2026. Unknown or missing value is treated as Calendar Year (`:11-13`). The settings page uses the `myear` query (`cy`/`fy`) over the stored value (`src/app/(user)/setting/[tab]/page.tsx:41-44`).

**Applicability anchor** (used by assessment): Financial Year → April of the starting year (months Jan–Mar belong to previous April), Calendar Year → January; cascade months run to the end of the same measurement year (`measurement-year.ts:42-58`). Example: FY, March 2026 → anchor April 2025, cascade May–Dec 2025 and Jan–Mar 2026.

**Scope 3 selection from matrix** (`catalog.ts:244-251`): defra and protocol both enabled → both; only defra → defra; only protocol → ghg_protocol; neither → submitted fallback.

**Sector classification** (`src/models/organization-models/organization-classification.ts:24-55`): legacy sector names map to an ISIC section (food_and_beverage→C subsectors 10,11; manufacturing_light→C; manufacturing_heavy→C; manufacturing_advanced→C; construction→F; transport→H; ict→J) (`:14-22`); other values match by value, name, code, slug or id (case and whitespace insensitive) (`:3-12`). An organization "follows ISIC" when its sector, sub-sector and industry values are each a valid entry nested in one another (`:59-63`); after that, non-staff cannot change them.

## Calculations: logo acceptance

Limits (`src/utils/companyLogoPolicy.ts:3-10`): file ≤ 10 MB, decoded ≤ 25,000,000 pixels, normalized longest edge 1600, visible logo longest side ≥ 220 and shortest ≥ 48, recommended 800.
1. File check: empty → "empty"; > 10 MB → "too_large"; extension must be png, jpg, jpeg, webp or svg and the declared type must match or be empty/octet-stream else "unsupported_format" (`:61-87`).
2. Content check (`src/server/organization/companyLogoValidation.ts:31-271`): format decoded from bytes must be png/jpeg/webp/svg (`:58-66`); SVG containing script, foreignObject, ENTITY, @import, on* handlers, or any href/url() that is not a `#` fragment or a `data:image/` URI is refused with code "unsupported_format" (`:21-29,73-82`); empty or over 10 MB bytes are refused again at this stage (`:34-50`); any exception while decoding yields code "corrupt" "We could not read this image…" (`:261-269`); SVG rendered at density min(2400, 72×1600/longest side) (`:83`); more than one page → "animated" (`:89-97`); over 25 M pixels → "too_many_pixels" (`:98-106`); normalized to sRGB PNG with alpha, rotated by EXIF, fit inside 1600×1600 without enlarging (`:107-121`).
3. Visible area = pixels with alpha ≥ 16 (`:146`). None → "invisible" (`:156-164`). No pixel with alpha below 250 and every colour channel spread ≤ 2 (a single colour) → "blank" (`:174-178`). With no pixel below alpha 250, a white (≥250) background matching ≥ 98% of the border and all corners: background is excluded and remaining pixels define the visible area; none → "blank" (`:179-219`).
4. Visible width/height under the minimums → "too_small" with the measured size (`:220-232`). The visible box (alpha ≥ 16) is cropped out only when some pixel has alpha below 16; every other image is kept whole, even when the white background was excluded from the measurement (`:233-240`). The normalized PNG and the cropped result are each refused as "too_large" above 10 MB (`:122-130,241-249`).
5. Extension must name the decoded format, else "unsupported_format" with "The image format does not match its filename…" (`companyLogoPolicy.ts:57-59`, `insert/route.tsx:154-161`).
6. Stored bytes: SVG and WebP are stored as the converted PNG (the normalized, possibly cropped image of step 2 and 4) with the extension changed to .png; PNG/JPEG are stored as uploaded (`companyLogoValidation.ts:275-283`). Stored name `<uuid>_<name>` (`insert/route.tsx:188-192`).
Worked examples: 1000×300 transparent PNG with a 900×280 mark → passes (long 900 ≥ 220, short 280 ≥ 48). 200×100 logo → fails "too_small" (long 200 < 220). 800×800 pure white opaque PNG → "blank".

## Screens

- **Settings, `/setting/[tab]`** (`src/app/(user)/setting/[tab]/page.tsx:17-114`, tabs `src/app/(user)/setting/tabs.ts:1`). Unknown tab → not found (`:19`). Pills: Organization Settings, Measurement Details, Sites & Users (title "List of Sites" for roles other than org_admin/admin/owner), Activity Logs (org_admin, owner), Framework (when editable), Operational Data (org_admin), Subscription (admin, org_admin) (`UpdateOrganization.tsx:42,73,76-78,123-211`). Subscription tab for others falls back to Organization (`:47`). Fields editable only when role is admin/org_admin, or org has no org admin (`:73`); org code and expiry date always read-only (`:303-312,450-465`); sector/sub-sector/industry disabled once ISIC-locked (`:75,500,521,545`); country change reloads states (`:355-367`). Logo: org admin sees an upload control, others see the logo image (nothing if none) (`OrganizationLogo.tsx:61-81`, `page.tsx:91`). Save: validates, switches to the failing tab with toast "Please fill all required fields" (`UpdateOrganization.tsx:661-672`); measurement tab calls the measurement-year route (`:227-236`); organization tab saves the logo first, then only calls update if a detail changed (`:237-247`). Sites & Users shows the site list plus the user list for admin/org_admin/owner or when no org admin (`:682-708`). Operational data tab and its calculations belong to the intensity module.
- **Admin organization list, `/admin/organization`** (`src/app/admin/organization/page.tsx:8-53`, `OrganizationList.tsx`). Filters: plan (All, Basic, Pro, Premium, Enterprise, Custom), country, free-text search over code, name, address, city, state, country, about, measurement year, subscription (`GetOrganizations.tsx:41-55`); page size 25 default or "all" (`page.tsx:14-15`, `GetOrganizations.tsx:77-81`); newest first (`:75`). Columns: logo/code/name/address, description, expiry, measurement year, plan ("Not Set" if empty), sites count / limit, users count / limit (∞ when no limit), actions (`OrganizationList.tsx:333-357,411-431`). Row badge "Waiting for approval" disables edit and delete while a change is pending (`:363,374-378,437,489`). Empty: "No Record Found" or "No organizations match your search" (`:531-537`). Counts include only sites and users with `is_deleted = 0`, so locked sites (state 2) are not counted here although the organization's sites page lists them (`GetOrganizations.tsx:21-30`, `src/lib/maker-checker/setting.ts:46`); the admin contact columns are an arbitrary one of the `org_admin`/`Admin` users (aggregate `MAX`, `:69-72`). A read error returns empty data with status error (`:99-101`). The page itself has no extra check beyond the `organizations.view` layout guard (`src/app/admin/organization/page.tsx:8-53`). Admin contact shown from users with role org_admin or Admin (`:69-72`).
- **Create, `/admin/organization/create`**: requires `organizations.create` (`create/page.tsx:7`). Form component `src/app/admin/organization/create/OrganizationForm.tsx` not traced in detail (see open questions).
- **Edit dialog** in the list: "Update Organization" popup (`OrganizationList.tsx:551-561`, `UpdateOrganizationForm.tsx`), same update route.
- **Delete dialog** (`DeleteOrganization.tsx`).
- **Organization sites, `/admin/organization/[sites]`**: redirects to current month/year when none given (`[sites]/page.tsx:15-21`); includes locked sites (`:26`); lock button only with `organizations.update` (`:44`). Site behavior belongs to the sites module.

## Reports and exports

None produced here. The logo and profile fields feed the report modules (the logo is stored as PNG/JPEG because Word reports cannot embed SVG or WebP, `companyLogoValidation.ts:273-283`).

## Edge cases and quirks

- Create calls the full schema, where `expiry_date` is required (`Validation.tsx:70`), so the 90/365-day default at `insert/route.tsx:200-206` appears unreachable. DECIDE: keep a default or keep the field required.
- Create audit snapshot stores the submitted `site_limit`/`user_limit`, not the defaulted values (`insert/route.tsx:302-303` vs `:229-246`). FIX.
- Create sends credentials with `role: "org_admin"`, update's new-admin mail does not (`insert/route.tsx:354-360`, `update/route.tsx:472-476`). DECIDE.
- `measurement_year` is validated as any non-empty string in create/update (`Validation.tsx:73-75`) but as an enum in the dedicated route (`measurement-year/route.ts:10`); the org-tab Save also sends it through update (`UpdateOrganization.tsx:266`). FIX: one rule.
- `measurement-year` route reads the organization without `is_deleted = 0` (`:31-35`) and `getOrganization` also ignores `is_deleted` (`GetOrganization.tsx:7-11`). FIX.
- Delete matches users by `org_id` only and treats a non-matching id/org_code as success (`delete/route.tsx:30-56`); error branch returns raw exception messages (`:73-77`). FIX.
- Delete mangles user emails by a 5-char random prefix, not reversible (`delete/route.tsx:45-46`). KEEP (frees the email); no restore exists in this module.
- Update sets `access = "all"` unconditionally, ignoring the posted `access` value (`update/route.tsx:325`, `UpdateOrganization.tsx:264`). KEEP (legacy column) or DECIDE.
- Pro and premium produce identical feature matrices; only default limits differ (`catalog.ts:277-311`, `insert/route.tsx:229-246`). DECIDE.
- Feature matrix saved only when the editor is staff; a plan change by staff without a Super Admin approval is held entirely (`update/route.tsx:365-367,282-288`). KEEP.
- `/api/countries`, `/api/states` and `/api/organization/image` do no session check in the handler. DECIDE.
- KPI Monitoring is hidden for every non-enterprise plan, including organizations whose saved matrix had it enabled before (`src/lib/feature-access/server.ts:53-55,78`, `catalog.ts:267-275`). DECIDE: confirm existing basic/pro/premium customers are meant to lose access.
- Turning maker-checker on deletes all of the organization's ESG snapshots when any ESG answer was newly approved, then clears the cache and rebuilds totals in the background after commit. Both run outside the transaction: a failing cache clear would surface as the generic 500 although the change is saved, while rebuild failures are only logged per year (`src/lib/site-lock/refreshOrgRollups.ts:44-46`) (`src/lib/maker-checker/setting.ts:32-35`, `update/route.tsx:449-453`). DECIDE.
- Zip code is a number input in the settings form though stored as string (`UpdateOrganization.tsx:416-418`), dropping leading zeros risk. FIX.
- Settings page loads intensity data for owner/manager too, but the tab is only shown to org_admin (`page.tsx:61` vs `UpdateOrganization.tsx:76`). FIX.

## Open questions

1. `OrganizationForm.tsx` (create) and `UpdateOrganizationForm.tsx` were not traced: exact plan options, feature matrix UI, default scope-3 and limit field behavior need confirming.
2. Closed: `expiry_date` blocks email sign-in when now is later than it ("subscription_end" message) (`src/lib/auth.ts:232-259`), the session status check reports "expired" (`src/app/api/auth/session-status/route.ts:36-38`) and every client page load redirects to `/login` (`src/app/(user)/layout.tsx:99-101`); an impersonated session is exempt in the last two. No read-only mode is involved.
3. Closed: `user_limit` is enforced when a user is added (400 "Please upgrade to add more.", see permissions.md). `site_limit` is enforced as a page-load gate: when live sites (`is_deleted = 0`) exceed the effective limit, every non-Super-Admin user is redirected, the org admin to `/lock-sites` and others to `/site-locked` (`src/app/(user)/layout.tsx:103-107`); the site-insert path was not traced here.
4. Can the measurement year change after entries exist, and what happens to already-recorded periods? No guard in the routes.
5. After a "waiting" change request, what does the caller see when another request is already pending (`ChangeRequests.ts:168` returns null inside the transaction; code after line 179 was not traced)? And how are approved changes applied to the org (`fullForm`, `ChangeRequests.ts:101-111`)?
6. Closed: a staff user without an `org_id` gets 401 at `src/app/api/(admin)/organization/framework/route.ts:23-25`, so staff reach this route only as an impersonated client (client role, no staff context) or when their own user row carries an organization and `organizations.update`.
7. Is there a restore path for a deleted organization? None found.
8. Is `org_code` unique in the database? The create route checks only the admin email (`src/app/api/(admin)/organization/insert/route.tsx:165-178`).

## Sources

- `src/app/api/(admin)/organization/{insert,update,delete,framework,image,validate-logo}/route.ts(x)`
- `src/app/api/organization/{logo,measurement-year}/route.ts`
- `src/app/api/(utils)/{countries,states}/route.tsx`
- `src/app/admin/organization/{page.tsx,OrganizationList.tsx,DeleteOrganization.tsx,Validation.tsx,create/page.tsx,[sites]/page.tsx}`
- `src/app/(user)/setting/{[tab]/page.tsx,tabs.ts,UpdateOrganization.tsx,OrganizationLogo.tsx}`
- `src/models/organization-models/{GetOrganizations.tsx,GetOrganization.tsx,organization-classification.ts,organization-update-authorization.ts}`
- `src/models/admin-models/{OrganizationAudit.ts,ChangeRequests.ts}`
- `src/lib/feature-access/{catalog.ts,server.ts}`, `src/lib/maker-checker/setting.ts`
- `src/utils/{companyLogoPolicy.ts,measurement-year.ts}`, `src/server/organization/companyLogoValidation.ts`
- `inventory.md` module "organizations"; `_platform/auth-and-permissions.md:36`
