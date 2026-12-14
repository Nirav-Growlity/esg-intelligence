# Review: permissions.md

Reviewer: independent, fresh. Selection method: every distinct factual claim in the Actors, Operations, Calculations and Edge cases sections was enumerated and sampled across all operations (access requests, role management, client users, org users, feature flags, gate). 25 claims were read at source in D:/esgtech-main-dev (read only); claims 1-15 are the logged sample, 16-25 are extra. Inventory section `permissions` (D:/esgtech-rebuild/docs/spec/inventory.md:101-127) was compared with the spec: all 6 pages and 17 API handlers are covered. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|24 permission keys, in this order|src/types/admin-access.ts:7-32|CONFIRMED|
|2|Admin and Admin User default key lists|src/types/admin-access.ts:52-76|CONFIRMED|
|3|Super Admin keys computed, not stored; staff context needs active, undeleted user, known role, role not is_active 0|src/models/user-models/AdminAccess.ts:40-43, :64-90|CONFIRMED|
|4|No staff context while impersonating; 401/403 and page redirect rules|src/models/user-models/AdminAccess.ts:56-61, :92-114|CONFIRMED|
|5|Access-request list views, 400 "Invalid view", non-SA 403, 200 row cap, state derivation, history definition|src/app/api/admin/org-access-requests/route.ts:16-37; src/models/admin-models/OrgAccessRequests.ts:155-193|CONFIRMED|
|6|Create request validation, SA refusal, 409 for any model failure, 201 `{id}`|src/app/api/admin/org-access-requests/route.ts:10-60|CONFIRMED|
|7|Create rules order, duplicate message, audit and notification fields (1000-character cut, dedupe key)|src/models/admin-models/OrgAccessRequests.ts:54-122|CONFIRMED|
|8|Cancel only own pending request, audit text|src/app/api/admin/org-access-requests/[id]/cancel/route.ts:8-23; OrgAccessRequests.ts:124-153|CONFIRMED|
|9|Decide: SA re-check, body per decision, 409 "already decided", expires_at = NOW() + hours, summaries|src/app/api/admin/org-access-requests/[id]/decision/route.ts:8-50; OrgAccessRequests.ts:204-252|CONFIRMED|
|10|Read-only block, allowed-write patterns, AI chat excluded|src/lib/impersonation/readOnlyRoutes.ts:1-22; src/proxy.tsx:29-38|CONFIRMED|
|11|Route-to-permission map (all 17 prefix rules and the `super_admin` marker fallback)|src/lib/admin-access/routes.ts:7-63|CONFIRMED|
|12|Gate response codes and org self-service exemption (lock open to all, unlock staff only)|src/proxy.tsx:40-71|CONFIRMED|
|13|Platform user list filters, visible roles, array-only permission read|src/app/api/admin/role-management/users/route.ts:11-43|CONFIRMED|
|14|Create platform user, give existing staff access: validations, messages, effects|src/app/api/admin/role-management/users/route.ts:45-203|CONFIRMED|
|15|Rename and delete/remove platform user, permission replace errors in order, audit summary|src/app/api/admin/role-management/users/[userId]/route.ts:10-132; .../[userId]/permissions/route.ts:19-79|CONFIRMED|
|16|Shared user insert: gate, order (409, org admin, limit, hold), limit rule, messages|src/app/api/(admin)/user/insert/route.tsx:16-186|CONFIRMED|
|17|Shared user update: gate, role-change 403, org-admin invariants, demotion|src/app/api/(admin)/user/update/route.tsx:13-110|CONFIRMED|
|18|Shared user delete: org-admin refusal, 404, soft delete filters, no session delete|src/app/api/(admin)/user/delete/route.tsx:13-90|CONFIRMED|
|19|Org-user insert gate, rules in order, duplicate email answers success|src/app/api/(user)/org-users/insert/route.tsx:13-181|CONFIRMED|
|20|Org-user list gate and query|src/app/api/(user)/org-users/list/route.tsx:7-67|CONFIRMED|
|21|Organization members: errors, rate limit 30 per 60 s, page size clamp 1 to 100, filters|src/app/api/user/organization-members/route.ts:15-132|CONFIRMED|
|22|Feature-access read and admin catalog read, plan-switch rule|src/app/api/feature-access/route.ts:8-23; src/app/api/admin/organization-feature-access/route.ts:7-47|CONFIRMED|
|23|Effective feature state, plan defaults, decarbonization, role filter, question mapping|src/lib/feature-access/catalog.ts:216-304|CONFIRMED|
|24|Saved matrix merge, validate and save, standalone decarbonization grant|src/lib/feature-access/server.ts:50-166|CONFIRMED|
|25|Org-admin-only test at the gate applies to "decarbonization, any reports.brsr, the five dashboards"|src/proxy.tsx:144|CONTRADICTED in precision: exact `decarbonization` only, per-tab keys skip it (fixed)|

## Agreement with _platform/auth-and-permissions.md

|Topic|Result|
|---|---|
|Permission keys, three default sets, Super Admin computed|Agree (src/types/admin-access.ts:49-76)|
|Staff context rules, 401/403 behaviour, super_admin marker|Agree (src/models/user-models/AdminAccess.ts:56-114, src/proxy.tsx:57-70)|
|Path-to-key map|Agree (src/lib/admin-access/routes.ts:7-63)|
|Edit-access rules (hours, SA decides, duplicate refusal, expiry by database clock)|Agree|
|Read-only exemptions and 403 body|Agree|
|Org-admin-only gate test|DISAGREE. permissions.md wrote "decarbonization" as a general key; the platform document correctly says only the exact key, `reports.brsr*` and the five dashboards (src/proxy.tsx:144). Source supports the platform document. permissions.md fixed.|
|"No status code" replies|The platform document (auth-and-permissions.md lines 16 and 78) says these return no status code; permissions.md said the default was unknown. Source: `commonResponse` returns HTTP 500 for errors and 200 for success when `statusCode` is omitted (src/utils/response-format.tsx:25-44). permissions.md now states this; the platform document was not edited (not assigned) and its wording stays accurate only as "no explicit code".|
|Org-user list roles|Platform matrix lists org_admin and owner; source also admits raw role `admin` (src/app/api/(user)/org-users/list/route.tsx:10). permissions.md already had it; platform document is incomplete.|

## Corrections applied to permissions.md

1. Operations preamble and former open question 1: `commonResponse` defaults to HTTP 500 for errors and 200 for success and adds `status_code` to the body (src/utils/response-format.tsx:25-44). All "no status code" rejections are 500. Open question removed and the list renumbered.
2. Enforce at the gate step 3: the org-admin role test applies only to exact `decarbonization`, `reports.brsr*` and the five dashboard keys; per-tab decarbonization keys skip it (src/proxy.tsx:144). Added the 401/login case when the session has no organization.
3. Enforce at the gate step 4: added the 401/login case when the session has no organization (src/proxy.tsx:161-167).
4. Hold for approval: the one-waiting-change check and the "Nothing was changed." diff apply only to update and delete (they have a target); a held user insert has no target, skips both, and can be queued repeatedly (src/models/admin-models/ChangeRequests.ts:130-146, :159-168; src/lib/admin-approvals/changeTypes.ts:19).
5. Read-only enforcement: added that the block is re-checked on every request against the database clock, so an open session turns read-only after expiry or revoke and is not ended; closes former open question 5 (src/proxy.tsx:29-38, src/models/admin-models/OrgAccessRequests.ts:42-44).
6. Quirk: the permission-replace route reads its "before" list only from an array, so for a string or byte-stored row its audit lists every key as granted (src/app/api/admin/role-management/users/[userId]/permissions/route.ts:48).

## Residual gaps

- Column types, nullability, defaults and the unique key on growlity_admin_user_permission need the schema (open question 1).
- Whether the role `user` is ever stored, whether `/users` is linked anywhere, the framework dashboard item table, the first sign-in of a platform-created Admin User, the Super Admin approvals page, and the field-level client validation of the user forms were not traced.
- The change-request decision and apply path (src/models/admin-models/ChangeRequests.ts beyond line 243) belongs to another module and was not re-read.

## main-dev update (d4a35ffd2)

Re-verified against D:/esgtech-maindev: all 15 drifted cited files. The ten user, org-user, role-management, access-requests, feature-unavailable and access-denied UI files changed only in dark-mode classes (equal add/delete counts, no cited line moved), so their citations and screen descriptions stand.

Changed:
- `src/proxy.tsx`: staff context in the API gate now keyed on the session user's `is_impersonate` flag (:50-52); org-admin test covers `decarbonization.*` (:144-145); `x-required-features` header cite :206.
- `src/lib/feature-access/{catalog,routes,server}.ts`: all cites renumbered; KPI keys (`kpi_monitoring` with seven children, `reports.kpi`), their plan rule (enterprise enabled, custom saved or enabled, else hidden), the saved-matrix re-derivation, the role filter for non-org_admin and non-admin roles, and the KPI route map were added. Org-admin-only gate step 3 rewritten (per-tab keys now covered).
- Who-may-do-what: new row for KPI Monitoring and report access. Calculations: plan defaults gained rule 7 (KPI), saved matrix merge no longer defaults kpi_monitoring to enabled.

Removed: the statement that per-tab keys skip the gate role test.

Added edge cases (KPI limited to org_admin/raw admin; decarbonisation role test now complete) and open questions 8 and 9 (KPI report page only listed in local or development; section=reports gate mapping versus page redirect).

Gaps: the admin permission map (`src/lib/admin-access/routes.ts`) and `AdminAccess.ts` are unchanged and were not re-read. Field-level validation of the user forms still untraced (open question 7).


## Rebuild notes (M2)

- Org users insert with an email already in use: today the route answers success and saves nothing. The rebuild answers 409 "A user with this email address already exists.", as the staff user form does (AGENTS.md exception 2, a wrong message; nothing saved changes).
- Org users insert and update check that every site belongs to the caller's org, which today they don't (permissions.md FIX).
