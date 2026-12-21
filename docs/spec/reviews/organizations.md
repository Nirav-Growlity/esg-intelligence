# Review: organizations.md

Reviewer: independent, fresh. Selection method: every distinct factual claim in Actors, Data, Operations, Calculations and Screens was enumerated and sampled across all operations (create, update, delete, logo, logo check, image, measurement year, frameworks, lookups, presets, listing). 22 claims were read at source in D:/esgtech-main-dev (read only); claims 1-15 are the logged sample, 16-22 are extra. Inventory section `organizations` (D:/esgtech-rebuild/docs/spec/inventory.md:701-721) was compared with the spec: all 3 admin pages, the settings pages and 10 API handlers are covered; the server action `GetCountries` is covered by the lookups. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Create needs organizations.create, 401/403 "Unauthorized"; Super Admin-only notification rule; create never held for approval|src/app/api/(admin)/organization/insert/route.tsx:34-44, :279-311|CONFIRMED|
|2|Create validation order, messages, logo and admin-email checks|insert/route.tsx:49-178|CONFIRMED, status of "Feature access must be configured" missing (fixed: 500)|
|3|Create default limits (premium 20, pro 10, basic 5, else null) and default expiry (90 or 365 days)|insert/route.tsx:200-246|CONFIRMED|
|4|Create audit snapshot stores submitted, not defaulted limits|insert/route.tsx:229-246, :302-303|CONFIRMED|
|5|Update ordered checks and messages (403/422/404)|src/app/api/(admin)/organization/update/route.tsx:69-171|CONFIRMED, logo-scope 400 check missing (fixed)|
|6|Staff-only fields, expiry, scope 3 and ISIC locks for org users|update/route.tsx:41-55, :157-159, :226-246|CONFIRMED|
|7|Update write rules, optimistic guard, 409|update/route.tsx:310-361, :494-496|CONFIRMED, guard on logo key applies only when the logo changes (fixed)|
|8|Maker-checker guard on turn-on, 409 on turn-off with entries in review|update/route.tsx:211-224, :500-502; src/lib/maker-checker/setting.ts:83-101|CONFIRMED, data side effects missing (fixed)|
|9|Held change for non-Super staff, "Nothing was changed.", one waiting change per record|update/route.tsx:280-286; src/models/admin-models/ChangeRequests.ts:140-168|CONFIRMED|
|10|Delete: permission, hold, one transaction, mangled emails, sessions removed|src/app/api/(admin)/organization/delete/route.tsx:14-65|CONFIRMED, re-delete and wrong org_code consequences missing (fixed)|
|11|Org admin logo route rules, compare-and-set, audit text, success message|src/app/api/organization/logo/route.ts:17-104|CONFIRMED, 500 message missing (fixed)|
|12|Logo check route: roles, 403 text, result fields, no-store|src/app/api/(admin)/organization/validate-logo/route.ts:6-88|CONFIRMED|
|13|Image route: key rules, allowed prefixes, signed URL 3600 s, no session check|src/app/api/(admin)/organization/image/route.ts:4-56|CONFIRMED, decoding step added|
|14|Measurement year route: enum, org_admin only, unchanged reply, audit|src/app/api/organization/measurement-year/route.ts:9-61|CONFIRMED|
|15|Framework route rules, messages and effect|src/app/api/(admin)/organization/framework/route.ts:21-130|CONFIRMED, staff without org_id behaviour and 500 added|
|16|Measurement period ranges, labels, anchor and cascade, default calendar|src/utils/measurement-year.ts:11-72|CONFIRMED (examples re-derived)|
|17|Logo limits (10 MB, 25 M pixels, 1600, 220, 48, 800)|src/utils/companyLogoPolicy.ts:3-10|CONFIRMED|
|18|Logo "fully opaque and single-colour" blank rule|src/server/organization/companyLogoValidation.ts:174-178|CONTRADICTED in precision: the test is minAlpha >= 250 (fixed)|
|19|Logo crop "transparent padding cropped, opaque kept whole"|companyLogoValidation.ts:233-240|CONTRADICTED in precision: crop only when some pixel has alpha < 16 (fixed)|
|20|Sector classification legacy map and ISIC test|src/models/organization-models/organization-classification.ts:14-63|CONFIRMED|
|21|Field validations table (lengths, required, enums, limits min 1)|src/app/admin/organization/Validation.tsx:11-93|CONFIRMED|
|22|Actors: "staff with organizations.update can view the list"|src/app/admin/organization/layout.tsx:4|CONTRADICTED: the list and sites pages are guarded by organizations.view (fixed)|

## Agreement with the platform documents

|Topic|Result|
|---|---|
|Plan presets, effective state, scope 3 selection|Agree with src/lib/feature-access/catalog.ts:216-304|
|Organization row in the role matrix (_platform/auth-and-permissions.md:101)|Agree: org admin edits own org, not plan, limits or expiry; framework editing admin or org admin or no admin. Staff create/update/delete held for non-Super: update and delete only, create is applied directly (src/app/api/(admin)/organization/insert/route.tsx has no hold call). The platform matrix says "create/update/delete (non-Super held)", which overstates create.|

## Corrections applied to organizations.md

1. Actors: list and sites pages need organizations.view through the layout, not organizations.update; create page needs view plus create (src/app/admin/organization/layout.tsx:4, src/app/admin/layout.tsx:17-33).
2. Create: HTTP 500 for the missing custom matrix; every non-Yup failure is the generic 500; no org_code uniqueness check in code (new open question 8).
3. Update: added the 400 logo-storage-scope check (update/route.tsx:195-210); optimistic guard on the logo key only when the logo changes; staff maker-checker save also deletes rejected rows when turned off and approves non-approved rows when turned on, for unlocked sites only (setting.ts:16-178); new admin email not checked, duplicate rolls back with 500; mail failure swallowed; notification skipped when nothing changed; invalid custom matrix is a 500.
4. Delete: re-deleting an already deleted organization repeats the writes; a wrong org_code still deletes the organization's users and sessions; parse before permission check; errors are HTTP 500.
5. Logo and measurement year: added the logo route's unreadable-form and 500 messages; measurement-year body parse is unguarded.
6. Image route: decoding and leading-slash stripping.
7. Framework route: staff without org_id stop at 401; 500 "Failed to update frameworks". Open question 6 closed.
8. Logo acceptance: blank rule is minAlpha >= 250, crop rule is minAlpha < 16, SVG href/url allow-list, "corrupt" code, post-normalization 10 MB checks, stored PNG is the normalized image.
9. Screens: list site count excludes locked sites, admin contact columns use aggregate MAX.
10. Open questions 2 and 3 closed from src/lib/auth.ts:232-259, src/app/api/auth/session-status/route.ts:36-38 and src/app/(user)/layout.tsx:100-108.

## Residual gaps

- OrganizationForm.tsx (create) and UpdateOrganizationForm.tsx field behaviour (open question 1) were not traced.
- Whether org_code is unique, and how approved held changes are applied (ChangeRequests apply path beyond line 243), need the schema or another module.
- The site insert path for the site limit, the settings page tab logic and the OrganizationList cell details were not re-read line by line.


## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev` (origin/main-dev). Drift list `tmp/drift/organizations.md` (11 files).

**Re-verified (against main-dev):** every claim citing `src/app/api/(admin)/organization/update/route.tsx`, `src/lib/maker-checker/setting.ts`, `src/lib/feature-access/catalog.ts`, `src/lib/feature-access/server.ts`, `src/app/(user)/layout.tsx`, `src/app/api/auth/session-status/route.ts`, `src/db/db-types.ts`. `UpdateOrganization.tsx`, `DeleteOrganization.tsx`, `OrganizationList.tsx` and `create/OrganizationForm.tsx` differ only in styling classes (normalized diff is empty), so their citations are unchanged.

**Line numbers fixed:** update route (+2 from line 24, +7 from line 447; POST now at 65, maker-checker 409 at 507-509); `catalog.ts` (preset and selection functions moved by +9 to +19); `server.ts` (+4 to +5); `(user)/layout.tsx` (-1, now 99-107); `organizations` table in `db-types.ts` now 1553-1582.

**Behaviour changed:**
- Turning maker-checker on now also deletes all of the organization's `esg_site_snapshots` when at least one ESG answer was newly approved, and after commit clears the snapshot cache and rebuilds totals in the background (`setting.ts:32-35,64-85`, `update/route.tsx:449-453`).
- KPI Monitoring (`kpi_monitoring`, seven children) and KPI reports (`reports.kpi`) are plan-gated: enterprise enabled, custom as selected, every other plan hidden. Saving and reading a matrix both apply this override, and the two keys are hidden for every role except `admin` (`catalog.ts:267-275,305-307,325`, `server.ts:53-55,78,157-163`).
- `(user)/layout.tsx` no longer renders the report-generation overlay (that component exists only on the older branch). `session-status` now logs errors before its fallback; behaviour unchanged.

**Removed:** nothing from the module. **Added:** the two behaviours above, plus two edge cases (KPI hidden for existing non-enterprise matrices; snapshot delete is organization-wide).

**Gaps:** no new non-route files were found in the module directories other than feature-access and test files. `OrganizationForm.tsx` and `UpdateOrganizationForm.tsx` are still not traced in detail (open question 1). Whether existing non-enterprise customers should lose KPI access is a product decision.

## M9 rebuild notes (logo)

Built against `companyLogoPolicy.ts`, `companyLogoValidation.ts`, `organization/{insert,update,logo,image,validate-logo}` at d4a35ffd2.

- **Keys.** The rebuild writes `organizations/<code>/images/<ms>_<uuid>_<name>` with no environment prefix, since each environment has its own bucket. Imported keys with today's `<local|development|staging|production>/` prefix count as the organization's own; anything else (an `https://` link, another org's folder) is never fetched, signed or deleted. The Word cover never fetches an `https://` logo.
- **Serving.** Today's `GET /api/organization/image?key=` needs no session (S25). The rebuild serves `GET /api/v1/orgs/{id}/logo`, readable by whoever can read the organization, with a private cache instead of a public one. The client never sends a key.
- **Check route.** Today's `validate-logo` is `POST /api/v1/orgs/check_logo`; same roles, same answer, `no-store`.
- **Animated images.** Today's sharp reads the first page of an animated PNG and accepts it; only animated WebP is refused as `animated`. The rebuild does the same.
- **SVG.** Today rasterizes with sharp (librsvg); the rebuild draws it with Gotenberg's screenshot route without network access (ADR 0024). Sizes measured from `width`, `height` and `viewBox` at 72 dpi, as librsvg does.
- **Held logo, kept as today.** `company_image` is never in a held request's `before` (`ChangeRequests.ts:71-90,104`), so approving a held logo replaces a logo saved after the request without the "record changed" refusal. A held removal counts as a change even when the org has no logo (`:139-141`).
- **Failed put.** Today uploads before the row is saved and deletes the file when the save fails. The rebuild puts after commit (storage writes never run in a rolled-back transaction); a failed put points the org back at its previous logo with an audit row, then fails the request (create only logs it). A held logo whose put fails cancels its request; an approved one whose put fails goes back to pending with "The change could not be applied", keeping its held file, as today's approve does when the save fails.
- **Over 10 MB through the API.** The multipart mount refuses a body over 10 MB with the generic 413 "The file is larger than 10 MB." before the logo check runs, not today's 400 "This file exceeds 10 MB. Upload a smaller logo file."; the screen checks the size first, so only direct API callers see it.
- **Word cover.** Today's cover reads the saved logo with two retries on 429, 5xx and timeouts; the rebuild reads once, and a failure gives a cover without the logo.
- **Held logo preview** is signed as an attachment; an `<img>` still shows it, and an SVG never runs on its own page.
