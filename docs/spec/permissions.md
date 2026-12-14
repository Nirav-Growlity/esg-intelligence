# Permissions

All citations are relative to the source repository root. Cross-cutting sign-in, session and navigation rules live in [_platform/auth-and-permissions.md](_platform/auth-and-permissions.md); this module covers the operations and screens that manage users, platform staff grants, edit-access requests and feature flags.

## Purpose

Decides who may do what in three layers, which are independent of each other:

1. Platform staff grants: a platform role (Super Admin, Admin, Admin User) plus a stored list of permission keys that open admin-panel areas (`src/types/admin-access.ts:1`, `src/types/admin-access.ts:7`).
2. Organization roles: the client role stored on each user (org_admin, owner, manager, and others), managed by the org admin or by staff (`src/app/api/(user)/org-users/insert/route.tsx:27`, `src/app/api/(admin)/user/insert/route.tsx:23`).
3. Feature flags: a per-organization state (enabled, locked, hidden) for each catalog key, enforced at the shared request gate (`src/lib/feature-access/catalog.ts:3`, `src/proxy.tsx:140`).

It also covers time-limited edit access: staff who log in as a client are read-only unless a Super Admin grants edit access (`src/models/admin-models/OrgAccessRequests.ts:42`).

## Actors and permissions

Legend: SA Super Admin, AD Admin, AU Admin User (platform staff); OA org_admin; OW owner; MG manager; staff key = permission key from the stored list. Super Admin holds every key regardless of stored rows (`src/models/user-models/AdminAccess.ts:41`). Defaults for new staff are initial grants only (`src/types/admin-access.ts:52`).

### Permission keys (24)

`dashboard.view`; `organizations.view|create|update|delete|context_switch`; `users.view|create|update|delete`; `attachments.view`; `resources.view`; `audit_logs.view`; `admin_logs.view`; `materiality_assessment.view|manage`; `supplier_assessment.view|manage`; `emission_factors.view`; `question_builder.view`; `ai_settings.view`; `duckdb_analytics.view`; `role_management.view|manage` (`src/types/admin-access.ts:7`).

|Role|Default keys|Source|
|---|---|---|
|Super Admin|all 24, computed not stored|`src/types/admin-access.ts:49`|
|Admin|dashboard.view, organizations.view/create/update/context_switch, users.view/create/update, audit_logs.view, emission_factors.view, question_builder.view|`src/types/admin-access.ts:56`|
|Admin User|dashboard.view, organizations.view/update/context_switch, users.view|`src/types/admin-access.ts:69`|

### Who may do what

|Operation|Gate|Source|
|---|---|---|
|List own edit-access requests|any staff with organizations.context_switch|`src/app/api/admin/org-access-requests/route.ts:17`|
|List pending/active/history requests|SA only (plus context_switch, which SA holds)|`src/app/api/admin/org-access-requests/route.ts:24`|
|Create edit-access request|context_switch and not SA|`src/app/api/admin/org-access-requests/route.ts:40`, `src/app/api/admin/org-access-requests/route.ts:42`|
|Cancel request|context_switch; only the requester's own pending request|`src/app/api/admin/org-access-requests/[id]/cancel/route.ts:9`, `src/models/admin-models/OrgAccessRequests.ts:131`|
|Approve, reject, revoke|SA only, re-checked in the operation|`src/app/api/admin/org-access-requests/[id]/decision/route.ts:29`|
|Look up an org's admin for login-as|organizations.context_switch|`src/app/api/admin/get-org-user/route.ts:7`|
|List platform users, get one|role_management.view|`src/app/api/admin/role-management/users/route.ts:12`, `src/app/api/admin/role-management/users/[userId]/route.ts:11`|
|Search Growlity staff to add|role_management.manage|`src/app/api/admin/role-management/staff/route.ts:7`|
|Create, add staff, rename, delete platform user|role_management.manage|`src/app/api/admin/role-management/users/route.ts:46`, `src/app/api/admin/role-management/users/[userId]/route.ts:29`, `src/app/api/admin/role-management/users/[userId]/route.ts:72`|
|Replace a person's permission list|role_management.manage and SA|`src/app/api/admin/role-management/users/[userId]/permissions/route.ts:20`, `src/app/api/admin/role-management/users/[userId]/permissions/route.ts:22`|
|Create / update / delete a client user (shared routes)|staff: users.create / users.update / users.delete; no staff context: anyone authenticated except the role names super_admin, admin, admin_user, supplier|`src/app/api/(admin)/user/insert/route.tsx:23`, `src/app/api/(admin)/user/update/route.tsx:20`, `src/app/api/(admin)/user/delete/route.tsx:20`|
|Staff user changes by non-SA|held as a change request for SA approval|`src/models/admin-models/ChangeRequests.ts:123`|
|Org users list|OA, owner, raw role admin|`src/app/api/(user)/org-users/list/route.tsx:10`|
|Org users insert / update|OA only|`src/app/api/(user)/org-users/insert/route.tsx:16`, `src/app/api/(user)/org-users/update/route.tsx:12`|
|Organization members dropdown|any signed-in user with an organization except raw role admin|`src/app/api/user/organization-members/route.ts:25`, `src/app/api/user/organization-members/route.ts:33`|
|Read own feature states|any signed-in, active, same-org user|`src/app/api/feature-access/route.ts:12`|
|Read feature catalog and editable states for an org|organizations.create or organizations.update|`src/app/api/admin/organization-feature-access/route.ts:8`|
|Open an org-admin-only feature (decarbonization and every decarbonization.* tab key, reports.brsr keys, five dashboards)|live stored role org_admin, active, undeleted, same org|`src/proxy.tsx:144`, `src/proxy.tsx:145`|
|Open KPI Monitoring or the KPI report|org_admin or raw admin, enforced by the user-state filter, the pages and the actions (not by the gate's role test); KPI keys also need to be enabled for the org|`src/lib/feature-access/catalog.ts:325`, `src/app/(user)/kpi-monitoring/actions.ts:27`, `src/server/reports/kpi-roadmap/response.ts:70`|

### Route-to-permission map used by the shared gate

For API paths only. Unmatched `/api/admin/*` paths carry the literal marker `super_admin`, which the gate treats as "any established staff context" (`src/lib/admin-access/routes.ts:43`, `src/proxy.tsx:62`).

|Path prefix|Required|Source|
|---|---|---|
|`/api/admin/exit-impersonation`|none|`src/lib/admin-access/routes.ts:7`|
|`/api/admin/role-management`|GET role_management.view, else role_management.manage|`src/lib/admin-access/routes.ts:9`|
|`/api/admin/notifications`|marker super_admin|`src/lib/admin-access/routes.ts:13`|
|`/api/admin/dashboard`|dashboard.view|`src/lib/admin-access/routes.ts:14`|
|`/api/admin/get-org-user`|organizations.context_switch|`src/lib/admin-access/routes.ts:15`|
|`/api/admin/org-access-requests`|path ends `/decision`: marker super_admin; else context_switch|`src/lib/admin-access/routes.ts:18`|
|`/api/admin/audit-logs`, `/api/admin/admin-logs`|audit_logs.view, admin_logs.view|`src/lib/admin-access/routes.ts:21`|
|`/api/admin/emission-factor*`, `/api/exceptional-factors`|emission_factors.view|`src/lib/admin-access/routes.ts:23`|
|`/api/admin/form-versions`|question_builder.view|`src/lib/admin-access/routes.ts:25`|
|`/api/admin/materiality-assessment`|GET view else manage|`src/lib/admin-access/routes.ts:27`|
|`/api/admin/materiality-`|materiality_assessment.view (all methods)|`src/lib/admin-access/routes.ts:30`|
|`/api/admin/supplier-assessment`|GET view else manage|`src/lib/admin-access/routes.ts:31`|
|`/api/admin/knowledge`, `/api/admin/growlity-sync`, assistant corrections/fine-tune/eval/status-check|ai_settings.view|`src/lib/admin-access/routes.ts:34`|
|`/api/admin/duckdb-visual`|duckdb_analytics.view|`src/lib/admin-access/routes.ts:42`|
|any other `/api/admin/`|marker super_admin (this includes `/api/admin/organization-feature-access`, which the operation then checks itself)|`src/lib/admin-access/routes.ts:43`|
|`/api/organization/(insert\|update\|delete\|image)`|insert: organizations.create; delete: organizations.delete; else organizations.update|`src/lib/admin-access/routes.ts:46`|
|`/api/site/(insert\|update\|delete\|lock\|unlock)`|same mapping as organizations|`src/lib/admin-access/routes.ts:51`|
|`/api/user/(insert\|update\|delete)`|users.create / users.delete / users.update|`src/lib/admin-access/routes.ts:57`|

Org self-service exemption: when the caller has no staff context, `/api/site/(insert|update|delete)`, `/api/user/(insert|update|delete)` and `/api/organization/update` pass the gate; `/api/site/lock` passes for everyone. The operation must do the real check (`src/proxy.tsx:57`).

Gate response codes: no session cookie 401 "Unauthorized"; not allowed 403 "Forbidden" when a staff context exists, otherwise 401 "Forbidden" (`src/proxy.tsx:42`, `src/proxy.tsx:65`).

## Data

Table shapes are in [_platform/data-model.md](_platform/data-model.md). Fields this module reads or writes, as observed in code (column types and defaults were not read from a schema; see Open questions):

|Entity|Fields used|Notes|
|---|---|---|
|users|id, name, email, role, org_id (string), org_code, active (0/1), is_deleted (0/1), site_ids (comma string), admin_role_id, designation, mobile, is_super_admin, deleted_at, deleted_by, updated_at, password|Platform staff are created with role `admin`, org_id "" and is_super_admin 0 (`src/app/api/admin/role-management/users/route.ts:87`). Client-side site list is a comma-joined string; `-1` means none (`src/app/api/(user)/org-users/insert/route.tsx:113`).|
|growlity_admin_role|id, role_key (super_admin, admin, admin_user), is_active|Role with is_active = 0 yields no staff context (`src/models/user-models/AdminAccess.ts:82`).|
|growlity_admin_user_permission|user_id, permissions_json, updated_by|JSON list of permission keys. Read as JSON string, bytes, or array; unknown keys dropped and duplicates removed (`src/models/user-models/AdminAccess.ts:14`).|
|admin_org_access_requests|id, requester_id, org_id, reason, requested_hours, granted_hours, expires_at, status, decided_by, decided_at, decision_note, created_at, updated_at|status stored: pending, approved, rejected, revoked, cancelled; "expired" is derived when approved and expires_at <= now (`src/models/admin-models/OrgAccessRequests.ts:173`). Allowed hours 1, 2, 4, 8, 24, 48 (`src/types/admin-access.ts:36`).|
|organization_feature_access|org_id, feature_key, state, updated_by|One row per key; saving deletes all rows for the org then inserts (`src/lib/feature-access/server.ts:162`). States: enabled, locked, hidden (`src/lib/feature-access/catalog.ts:3`).|
|organizations (read)|subscription, user_limit, scope_3_selection, access, is_deleted, company_name|Plan names: basic, pro, premium, enterprise, custom (`src/config.tsx:19`).|
|account, session, notifications|credential account row on user creation; sessions deleted on platform-user delete; notification rows for Super Admins|`src/app/api/admin/role-management/users/route.ts:102`, `src/app/api/admin/role-management/users/[userId]/route.ts:116`, `src/models/admin-models/OrgAccessRequests.ts:101`|

Client role values offered by the admin user form: org_admin, owner, manager (`src/config.tsx:13`). The org user form creates only manager or owner (`src/app/api/(user)/org-users/insert/route.tsx:27`).

## Operations

Response envelope is `{data, message, status, status_code}`. When a handler gives no `statusCode`, `commonResponse` uses HTTP 500 for `status: "error"` and 200 for `status: "success"` (`src/utils/response-format.tsx:25-44`). Every rejection below marked "no status code" is therefore HTTP 500 (for example "Unauthorized" from the org-user and feature-access routes, org-admin rules, "User not found."); a success with data true such as the org-user duplicate-email reply is HTTP 200. Routes that call `NextResponse.json` directly (get-org-user, organization-members) use the codes stated for them.

### Platform staff context and authorization

- Trigger: every staff-gated API and admin page.
- Rules, in order (`src/models/user-models/AdminAccess.ts:56`):
  1. While logged in as a client (impersonated session) there is no staff context, even for staff (`src/models/user-models/AdminAccess.ts:59`). The shared API gate applies the same rule using the `is_impersonate` flag on the session user (`src/proxy.tsx:50`, `src/proxy.tsx:52`).
  2. The user must be active = 1 and not deleted; must hold a role whose key is one of super_admin, admin, admin_user; the role must not have is_active = 0 (`src/models/user-models/AdminAccess.ts:76`, `src/models/user-models/AdminAccess.ts:81`).
  3. Permissions = all keys for Super Admin, else the parsed stored list (`src/models/user-models/AdminAccess.ts:40`).
- API result: no context gives 403 if a session user exists, else 401; a context lacking the key gives 403 (`src/models/user-models/AdminAccess.ts:96`). Page result: 401 redirects to /login, anything else to /admin/access-denied (`src/models/user-models/AdminAccess.ts:110`).

### Edit-access requests (read-only login-as)

**List requests** `GET /api/admin/org-access-requests?view=` (`src/app/api/admin/org-access-requests/route.ts:16`)
- Input: view in mine (default), pending, active, history. Invalid: 400 "Invalid view". Non-mine view by non-SA: 403 "Forbidden". Gate failure: "Forbidden" with 401/403 (`src/app/api/admin/org-access-requests/route.ts:18`, `src/app/api/admin/org-access-requests/route.ts:21`, `src/app/api/admin/org-access-requests/route.ts:24`).
- Result: `{requests}`, message "Access requests retrieved". Failure: 500 "Unable to load access requests".
- Rules: up to 200 rows, newest first by created_at then id; organization must exist (inner join, so rows for hard-deleted orgs vanish); `state` derived as in Data. pending = status pending; active = approved with expires_at in the future by database clock; history = status not pending and not active, so expired approvals appear in history (`src/models/admin-models/OrgAccessRequests.ts:155`, `src/models/admin-models/OrgAccessRequests.ts:184`, `src/models/admin-models/OrgAccessRequests.ts:188`).

**Create request** `POST /api/admin/org-access-requests` (`src/app/api/admin/org-access-requests/route.ts:39`)
- Inputs: org_id positive integer; reason trimmed, 10 to 1000 characters; hours one of 1, 2, 4, 8, 24, 48 (`src/app/api/admin/org-access-requests/route.ts:10`).
- Errors: gate 401/403 "Forbidden"; SA caller 400 "Super Admin already has full access"; validation 400 with first issue ("Reason must be at least 10 characters", "Pick a valid duration") or "Invalid request" for unparseable body; any failure of the model call 409 with its message; 500 "Unable to send the request".
- Rules in order (`src/models/admin-models/OrgAccessRequests.ts:54`): organization must exist and not be deleted, else message "Organization not found" (returned as 409 by the route, `src/app/api/admin/org-access-requests/route.ts:55`); inside one transaction lock rows for the same requester and org that are pending or currently active, if any exist message "You already have a pending request or active access for this organization." (409); insert row with requested_hours (status default pending, not set in code).
- Side effects: an admin-log audit entry (action org_access_request, module admin, no org id so it stays off the organization's log) with summary "Asked for {hours} h edit access to {company}"; a notification to every active, undeleted Super Admin: type `admin.org_access.requested`, title "Edit access requested", message "{name or email} (Admin|Admin User) asked for {hours} h edit access: {reason}" cut to 1000 characters, dedupe key `admin-org-access:{id}` (`src/models/admin-models/OrgAccessRequests.ts:82`, `src/models/admin-models/OrgAccessRequests.ts:100`).
- Success: 201 `{id}` "Sent to Super Admin for approval".

**Cancel request** `POST /api/admin/org-access-requests/[id]/cancel` (`src/app/api/admin/org-access-requests/[id]/cancel/route.ts:8`)
- Non-integer id 400 "Invalid request". Only the requester's own pending request can be cancelled, else 409 "Only your own pending requests can be cancelled". Success "Request cancelled" `{id}`; 500 "Unable to cancel the request".
- Effects: status cancelled; audit action org_access_cancel, summary "Cancelled an edit access request" (`src/models/admin-models/OrgAccessRequests.ts:124`).

**Decide request** `POST /api/admin/org-access-requests/[id]/decision` (`src/app/api/admin/org-access-requests/[id]/decision/route.ts:27`)
- Caller not SA (checked in the operation, not only the gate): 403 "Only Super Admin can decide access requests". Non-integer id 400 "Invalid request".
- Body by decision (`src/app/api/admin/org-access-requests/[id]/decision/route.ts:9`): approve needs hours in the allowed list ("Pick a valid duration") and optional note up to 1000; reject needs note of at least 1 character after trimming ("A reason is required to reject"); revoke has optional note. Invalid body: 400 first issue message or "Invalid decision".
- Rules (`src/models/admin-models/OrgAccessRequests.ts:204`): row is locked; approve and reject need status pending; revoke needs currently active approval; otherwise 409 "This request was already decided". Approve sets status approved, granted_hours, expires_at = database now plus hours (the decider may choose different hours than requested). Reject sets rejected; revoke sets revoked. Always records decided_by, decided_at and the note (empty becomes null).
- Messages: "Access approved", "Request rejected", "Access ended"; 500 "Unable to save the decision".
- Audit: action org_access_{approve|reject|revoke}, summary "Gave {requester} {n} h edit access to {company}", "Refused {requester} edit access to {company}", "Ended {requester}'s edit access to {company}". No notification to the requester was found in code.

**Find the org admin to log in as** `GET /api/admin/get-org-user?org_id=` (`src/app/api/admin/get-org-user/route.ts:5`)
- Responses use a different shape: `{error}` with 401 "Unauthorized" or 403 "Forbidden"; missing org_id 400 "Organization ID is required"; org missing or deleted 404 "Organization not found"; 500 `{error}` message or "Failed to get organization user".
- Rule: the oldest (lowest id) active, undeleted org_admin of that org. None found: HTTP 200 `{data: null, message: "No active Org Admin found for this organization. Please assign or activate an Org Admin first."}` with no status field (`src/app/api/admin/get-org-user/route.ts:35`). Success `{data:{user:{id,name,email,role,org_id}}, message:"ok", status:"success"}`.

**Read-only enforcement while logged in as a client**
- Applies to every non-GET/HEAD/OPTIONS API call except the allowed writes, and to Server Actions via a separate reason check (`src/proxy.tsx:29`, `src/models/admin-models/OrgAccessRequests.ts:47`).
- The session row (not the cookie cache) identifies the impersonating staff member and the viewed organization (`src/models/admin-models/OrgAccessRequests.ts:19`). Read-only unless the staff role is Super Admin or an active grant exists for that staff id and org (`src/models/admin-models/OrgAccessRequests.ts:42`).
- The block is re-evaluated on every request against the database clock, so a session that is already open turns read-only on its next write once the grant expires or is revoked; it is not ended (`src/proxy.tsx:29-38`, `src/models/admin-models/OrgAccessRequests.ts:42-44`). The proxy test runs only when a session cookie is present and the path starts with `/api/`.
- Blocked response: 403 `{data:{code:"impersonation_read_only"}, message:"Read-only mode. Request edit access to make changes.", status:"error"}` (`src/proxy.tsx:33`).
- Allowed writes (patterns): /api/countries, /api/states; /api/esg/assessment/fetch; /api/pdf/extract-text; /api/report/generate|export|export-excel; /api/export-dashboard-pdf; /api/esg-data-report-docx; /api/brsr/report/generate; /api/brsr/xbrl/jobs; /api/materiality-assessment/assessments/{n}/report/pdf; /api/user/locale; /api/translate and /api/translate/bundle; /api/auth/sign-out and /api/auth/admin/stop-impersonating (`src/lib/impersonation/readOnlyRoutes.ts:3`). AI chat is intentionally blocked (`src/lib/impersonation/readOnlyRoutes.ts:2`).
- Starting login-as requires organizations.context_switch; see [_platform/auth-and-permissions.md](_platform/auth-and-permissions.md) for the 30-day session and the "You are not allowed to log in as this user" message.

### Platform users (role management)

**List** `GET /api/admin/role-management/users` (`src/app/api/admin/role-management/users/route.ts:11`)
- Returns undeleted users holding a platform role, ordered by name. SA sees super_admin, admin, admin_user; others see admin and admin_user only. Fields id, name, email, org_id, role_key, permissions. Super Admin rows always show all 24 keys; others show the stored list filtered to known keys, but only if the stored value is already an array (strings or bytes give an empty list here, unlike the access resolver) (`src/app/api/admin/role-management/users/route.ts:35`). Inactive users are included (no active filter).
- Message "Platform users retrieved".

**Search Growlity staff** `GET /api/admin/role-management/staff?q=` (`src/app/api/admin/role-management/staff/route.ts:6`)
- Requires role_management.manage even though the gate only requires view for GET (`src/lib/admin-access/routes.ts:10`). Returns up to 20 active undeleted users whose email contains "growlity" and who hold no platform role, ordered by name; q matches name or email substring. Message "Growlity staff retrieved".

**Create platform user** `POST /api/admin/role-management/users` without userId (`src/app/api/admin/role-management/users/route.ts:45`)
- Inputs: name (trimmed, non-empty), email (trimmed, lowercased, must match a simple x@y.z pattern), roleKey must equal `admin_user`, permissions list (used only if the caller is SA, filtered to known keys, deduped; otherwise stored as empty) (`src/app/api/admin/role-management/users/route.ts:53`).
- Errors: 400 "This form can create Admin User platform accounts only" (for any of bad name, bad email, other role); 409 "Existing platform users are read-only; use a new email" when any user, deleted or not, has the email; 500 "Unable to create platform user".
- Effects, one transaction: insert user (role admin, active 1, blank designation/mobile/org, hashed random 10-character password at bcrypt cost 10, admin_role_id of the active admin_user role); credential account row; permission row; platform-user audit insert. Then email "Login Credentials" with the password. Success message "Platform user created. Login credentials were sent by email."; if mail fails "Platform user created, but failed to send login credentials email." (still success). Data `{userId, roleKey}`.

**Give existing staff admin access** `POST .../users` with userId (`src/app/api/admin/role-management/users/route.ts:147`)
- Errors: non-integer userId or roleKey not admin_user: 400 "Pick a Growlity staff member to add as Admin User"; not found (email contains growlity, active, undeleted) 404 "Growlity staff member not found"; already has any role 409 "This person already has a Growlity role"; 500 "Unable to give admin access".
- Effects: set admin_role_id, insert permission row (SA-provided list or empty), audit; email "Admin Access Granted". Messages "Admin access given. An email was sent." or "Admin access given, but failed to send the email." Data `{userId, roleKey}`. Existing password and org login are untouched.

**Get one** `GET .../users/[userId]` (`src/app/api/admin/role-management/users/[userId]/route.ts:10`): same visible-role filter as list; 404 "User not found"; message "Platform user retrieved". No undeleted filter.

**Rename** `PUT .../users/[userId]` (`src/app/api/admin/role-management/users/[userId]/route.ts:28`): non-integer 400 "Invalid user"; target must be undeleted with role admin_user else 404 "Only platform Admin User accounts can be edited" (so Admin and Super Admin rows are read-only here); name trimmed non-empty else 400 "A valid name is required" (no length rule). Updates name only; audit before/after. Message "User name updated successfully"; 500 "Unable to update user".

**Delete / remove** `DELETE .../users/[userId]` (`src/app/api/admin/role-management/users/[userId]/route.ts:71`): target must be an undeleted admin_user else 404 "Only platform Admin User accounts can be deleted". If the user has an org_id (added from an organization): clear admin_role_id and delete the permission row, keep the account, message "Admin access removed. Their organization login still works." Otherwise soft delete: email prefixed with 5 random characters, is_deleted 1, deleted_at/by, active 0, all sessions deleted, permission row deleted, message "User deleted successfully". Both audit. 500 "Unable to delete user". Note a non-SA holding role_management.manage can do these.

**Replace permission list** `PUT .../users/[userId]/permissions` (`src/app/api/admin/role-management/users/[userId]/permissions/route.ts:19`)
- Errors in order: gate 401/403 "Forbidden"; non-SA 403 "Only Super Admin can change a person's access"; non-integer id 400 "Invalid user"; body not `{permissions: [known keys]}` 400 "Invalid permission list"; target not an undeleted admin or admin_user 404 "Only Admin and Admin User access can be edited"; 500 "Unable to update access".
- Effects: upsert the stored list (deduped); audit module roles, action update, before/after as key maps; summary "Granted a, b · removed c for {name}". Result `{userId, permissions}`, message "{name}'s access updated". The change takes effect on the target's next request because access is read per request (`src/models/user-models/AdminAccess.ts:56`); the drawer states "Changes apply on their next page load" (`src/components/admin-role-management/UserPermissionsDrawer.tsx:186`).

### Client users (shared by staff and org admins)

**Insert** `POST /api/user/insert` (`src/app/api/(admin)/user/insert/route.tsx:16`)
- Gate: no session 401 "Unauthorized"; staff context lacking users.create, or non-staff caller whose own role is super_admin/admin/admin_user/supplier: 403 "Unauthorized".
- Validation (Yup, first failure surfaces as the message with no status code): name 3 to 50 ("Name must be at least 3 characters.", "Name cannot exceed the maximum allowed length.", "Name is required."); email valid ("Please enter a valid email address.", "Email address is required."); mobile exactly 10 characters ("Mobile number must contain at least 10 digits.", "Mobile number cannot exceed the maximum allowed length.", "Mobile number is required."); role required ("Role is required."); designation 3 to 25; org_id required ("Organization is required."); org_code 5 to 25 (`src/app/admin/user/Validation.tsx:4`, `src/translate/index.ts:4`). The role value is not checked against a list.
- Organization: staff supply org_id and org_code in the body; others use the caller's own (`src/app/api/(admin)/user/insert/route.tsx:29`).
- Rules in order: email already used by any user (including deleted) 409 "A user with this email address already exists."; role org_admin while the org already has an undeleted org_admin: "An organization admin already exists for this organization." (no status code); user limit: explicit organization user_limit, else premium 20, pro 10, basic 5, else no limit; a limit of 0 or less means unlimited; if the count of undeleted users (all roles, active or not) is at least the limit, 400 "Please upgrade to add more."; staff other than SA: held for approval (see below); otherwise insert active 1 with random 10-character bcrypt password, credential account row, audit (module org_users, summary "Added user {name} ({role label})"); email "Login Credentials".
- Success: data true, "User created successfully."; if mail fails "User created successfully, but failed to send login credentials email." Site assignment is not set by this route.

**Update** `POST /api/user/update` (`src/app/api/(admin)/user/update/route.tsx:13`)
- Gate as insert with users.update. Body id, active (number, "Status is required."), role ("Role is required.").
- Target lookup: staff any org; others only within the caller's org. Missing: "User not found." (no status code). Non-staff trying to change the role: 403 "Only Growlity admins can change a user's role."
- Org-admin invariants: changing an org_admin to another role or inactive: "This user is the organization's only org admin. Make another user org admin first."; making someone org_admin while inactive: "An org admin must be active."; promoting someone else to org_admin demotes the current undeleted org_admin to manager in the same transaction (`src/app/api/(admin)/user/update/route.tsx:39`, `src/app/api/(admin)/user/update/route.tsx:78`).
- Effects: update active and role; audit (plus one for the demoted admin, "{prev} handed org admin to {name}"); invalidate both users' cached sessions. Success "User updated successfully."

**Delete** `POST /api/user/delete` (`src/app/api/(admin)/user/delete/route.tsx:13`)
- Gate with users.delete. Body id, email; staff also send org_id/org_code, others use the caller's.
- Target looked up by id and org. org_admin: "Organization Admin cannot be deleted. Make another user org admin first." (no status code). Not found 404 "User not found." (data false).
- Effects: soft delete (email prefixed with 5 random characters plus the email from the request body, is_deleted 1, deleted_at, deleted_by, active 0), audit "Removed user {name}". The update is filtered on id, org_id, org_code and the request's email. Success "User deleted successfully." Sessions are not deleted by this route.

**Hold for approval** (`src/models/admin-models/ChangeRequests.ts:118`): applies when the caller has a staff context that is not Super Admin; org callers and logged-in-as sessions have no staff context so they apply directly. Update changes are diffed against current values (name, email, mobile, role, designation, active per `src/lib/admin-approvals/changeTypes.ts:35`); no difference: 400 "Nothing was changed."; target missing 404 "Record not found"; for update and delete only (they have a target record), an existing pending or applying request for the same target 409 "This record already has a change waiting for Super Admin approval." (checked inside the transaction, `src/models/admin-models/ChangeRequests.ts:159-168`, `src/models/admin-models/ChangeRequests.ts:225-233`); a held insert has no target, so it skips the diff and the waiting check and the same person can queue repeated inserts; success 202 `{pending: true, changeRequestId}` "Sent to Super Admin for approval", audit action change_request, notification type `admin.change.requested` title "Approval needed" to every active Super Admin. Decision endpoints belong to another module (inventory lists them outside this one).

### Org users (org admin's own screen)

**List** `GET /api/org-users/list` (`src/app/api/(user)/org-users/list/route.tsx:7`)
- Gate: role org_admin, admin or owner, else "Unauthorized" (no status code).
- Query: page (default 1), page_size ("all" or number, default 25), search (name or email substring). Filter: undeleted users whose org_id equals the caller's (includes inactive users and the org admin). Order created_at descending. Returns id, name, email, role, active, site_ids, org_id, org_code. Data `{data, page, pageSize, total, totalPages}`, message "ok". Errors return the exception message.

**Insert** `POST /api/org-users/insert` (`src/app/api/(user)/org-users/insert/route.tsx:13`)
- Gate: role org_admin with an org id, else "Unauthorized" (no status code).
- Rules in order: role must be manager or owner, "Invalid role specified."; site_ids must be a non-empty array, "At least one site must be assigned to the user."; email already used: success status, data true, "A user with this email address already exists." and nothing is created; user limit as above, 400 "Please upgrade to add more."; insert active 1, org from the caller, site_ids joined with commas, random password, credential account, audit "Added user {name} ({role label})", email "Login Credentials". Success and mail-failure messages as the shared insert. Name, email, mobile and designation are not validated server-side, and site ids are not checked against the caller's organization.

**Update** `POST /api/org-users/update` (`src/app/api/(user)/org-users/update/route.tsx:9`)
- Gate org_admin. id required ("User ID is required"); target must be in the caller's org ("User not found."); org_admin target: "Organization Admin details cannot be modified here." (data false). Updates active (taken from the body unvalidated) and, when provided, site_ids (non-empty array, else "At least one site must be assigned to the user."). Role cannot be changed. Audit with before/after of changed keys; session cache invalidated. Success "User updated successfully."

**Organization members** `GET /api/user/organization-members` (`src/app/api/user/organization-members/route.ts:15`)
- Errors are `{error}`: 401 "Unauthorized"; raw role admin 403 "This endpoint is for regular users only"; no org 403 "Organization access required"; more than 30 calls per user per 60 seconds 429 `{error: "Too many requests", retry_after}`.
- Inputs: page (default 1), page_size (default 25, clamped to 1 to 100), search (name, email or designation substring). Returns active undeleted users of the caller's org whose role is not admin, ordered by name; fields id, name, email, role, designation, displayName (name, or email when the name is empty); plus page, page_size, total, total_pages.

### Feature flags

**Read own states** `GET /api/feature-access` (`src/app/api/feature-access/route.ts:8`)
- No user or org: "Unauthorized" (no status code); the stored user must be active, undeleted and in the same org, else 401 "Unauthorized". Result: the org's states, with decarbonization and the five org-admin dashboards forced to hidden for any role other than org_admin, and kpi_monitoring and reports.kpi forced to hidden for any role other than org_admin and raw admin, then adjusted for the org's chosen frameworks (see Calculations). Message "Feature access loaded"; failure "Unable to load feature access".

**Admin catalog and editable states** `GET /api/admin/organization-feature-access?org_id=&subscription=&scope_3_selection=` (`src/app/api/admin/organization-feature-access/route.ts:7`)
- Needs organizations.create or organizations.update (401/403 "Unauthorized"). Unknown or deleted org_id: "Organization not found" (no status code). Returns `{catalog, states}`; the catalog includes one extra key per ESG category loaded from the database under each pillar, in both esg_data and esg_data.corporate (`src/lib/feature-access/server.ts:23`). When the requested plan differs from the saved one and is not custom, saved rows are ignored and plan defaults are returned (`src/app/api/admin/organization-feature-access/route.ts:33`).

**Validate and save** (consumed by organization save routes owned elsewhere): the input must be an object with exactly one valid state per catalog key, else "Feature access contains missing or invalid settings" or "Feature access must be an object"; saving locks the organization row, forces decarbonization and supplier text translation to the plan-derived state, deletes every existing row for the org and inserts the full set (`src/lib/feature-access/server.ts:132`, `src/lib/feature-access/server.ts:144`).

**Enforce at the gate** (`src/proxy.tsx:73`)
1. The URL (and method) maps to a feature key; per-pillar and per-category keys for ESG data pages are resolved from the database, unknown categories map to `...__unknown` which is never enabled (`src/proxy.tsx:79`, `src/proxy.tsx:134`).
2. Mapped route without a session: API 401 "Unauthorized"; page redirect to /login.
3. Org-admin-only test, applied when the mapped key is `decarbonization` or starts with `decarbonization.` (so per-tab keys such as `decarbonization.targets` are covered), starts with `reports.brsr`, or is exactly one of the five dashboard keys (materials, decarbonization, supplier, labour_mgmt, csr_local) (`src/proxy.tsx:144`, `src/proxy.tsx:145`, `src/lib/feature-access/catalog.ts:313`). KPI keys are not in this test. It needs a session user with an organization (else API 401 "Unauthorized" or redirect to /login) and a live stored role org_admin that is active, undeleted and in the same organization; otherwise API 403 "Decarbonisation is available only to organization administrators." / "BRSR is available only to organization administrators." / "This dashboard is available only to organization administrators."; page redirect to /feature-unavailable (`src/proxy.tsx:145`).
4. Unless the raw session role is admin (decarbonization is checked even for raw admin), the session must carry an organization (else API 401 "Unauthorized" or redirect to /login) and every required key must be enabled; otherwise API 403 "Feature unavailable" or redirect to /feature-unavailable. Dashboard keys also require their module key (ghg for GHG pages, else esg_data) (`src/lib/feature-access/routes.ts:273`). KPI report keys require `reports`, `reports.kpi` and the key itself, and the download key also requires `reports.kpi.preview` (`src/lib/feature-access/routes.ts:267`).
5. The required keys are also sent downstream in header `x-required-features` (`src/proxy.tsx:206`).
Locked and hidden both block at the gate; the client chooses how to present them. The full URL-to-key mapping is `src/lib/feature-access/routes.ts:130`; the weekly assistant evaluation route is exempt (`src/lib/feature-access/routes.ts:148`).

KPI mapping (`src/lib/feature-access/routes.ts:107`): `/kpi-monitoring` takes its key from the `section` query value (library; sites, my-kpis, analytics to my_kpis; targets, targets-baselines to targets_baselines; create-custom-kpi to custom_kpi_management; reports to reports.kpi.preview; otherwise dashboard), `/kpi-monitoring/library` and `/kpi-monitoring/my-kpis` map directly, `/experimental/kpi-monitoring` to the dashboard key (`src/lib/feature-access/routes.ts:239`). `/api/kpi-monitoring*` maps by path (contains report: reports.kpi.preview; contains insert-data: insert_data; else dashboard); no handlers exist under that prefix (`src/lib/feature-access/routes.ts:182`). `/reports?report=kpi` and `/reports/kpi/...` map to reports.kpi.preview, `/api/kpi-report-preview` to preview and `/api/export-kpi-report-docx` to reports.kpi.download (`src/lib/feature-access/routes.ts:139`, `src/lib/feature-access/routes.ts:196`). The analytics key has no URL of its own.

Feature catalog keys (`src/lib/feature-access/catalog.ts:59`, `src/lib/feature-access/catalog.ts:138`, `src/lib/feature-access/catalog.ts:186`): ghg (scope1, scope2, scope3 with defra and protocol, bulk_import, intensity); organization_frameworks (one key per framework id); esg_data (environment, social, governance, corporate with the three pillars; plus database category keys); esg_score; materiality (stakeholders, survey); supplier_assessment (dashboard, suppliers, questionnaires, campaigns, reviews, actions, text_translation); ai_assistant; translation; reports (ghg_client_ready; ghg, esg, brsr, materiality, esg_score and kpi, each with preview and download); dashboards (ghg; environment: energy, ghg, water, waste, materials, decarbonization, supplier; social: employment, learning_dev, diversity, occ_health_safety, human_rights, labour_mgmt, csr_local; governance: economic_performance, fair_ethical, board_governance, stakeholder_engagement, privacy_data_security); kpi_monitoring (dashboard, my_kpis, library, targets_baselines, analytics, insert_data, custom_kpi_management); theme_switch; decarbonization (dashboard, targets, pathway, actions, roadmap, tracking, report with preview and download).

## Calculations

**Effective feature state** (`src/lib/feature-access/catalog.ts:225`): split the key on dots; for each ancestor from the root down to the key itself: hidden returns hidden; locked returns locked; any value other than enabled (including missing) returns hidden. If every level is enabled the key is enabled.
Example: states `{reports: enabled, reports.brsr: locked, reports.brsr.download: enabled}`; key `reports.brsr.download` is locked because the ancestor `reports.brsr` is locked. Key `reports.ghg` with no saved value is hidden.

**Plan defaults when an org has no saved rows** (`src/lib/feature-access/catalog.ts:277`), applied in order:
1. Every key enabled; supplier_assessment.text_translation: locked on custom, otherwise hidden.
2. custom plan: stop here (no further rules, including scope 3 selection).
3. No plan and access not "all": every key except theme_switch and framework keys becomes hidden, except for access ghg_emission: ghg, dashboards, dashboards.ghg, reports, reports.ghg*, reports.ghg_client_ready stay enabled; for access esg_score: esg_score, reports, reports.esg_score* stay enabled.
4. basic: esg_data, materiality, ai_assistant, reports.esg, reports.brsr, reports.materiality and dashboards.environment.energy are locked.
5. Any plan other than enterprise (including basic, pro, premium and no plan): translation and supplier_assessment are locked.
6. decarbonization: enterprise enabled; custom keeps the saved choice (default enabled); everything else hidden (`src/lib/feature-access/catalog.ts:260`).
7. kpi_monitoring and reports.kpi, each on its own: enterprise enabled; everything else hidden. A custom plan returns at rule 2 with every key enabled, and a saved custom matrix keeps each KPI key as chosen (default enabled) (`src/lib/feature-access/catalog.ts:267`, `src/lib/feature-access/catalog.ts:270`, `src/lib/feature-access/catalog.ts:305`).
8. scope_3_selection defra hides ghg.scope3.protocol; ghg_protocol hides ghg.scope3.defra.
Example: plan pro, scope 3 "defra": all keys enabled except translation and supplier_assessment locked, decarbonization, kpi_monitoring and reports.kpi hidden, ghg.scope3.protocol hidden. Plan enterprise: KPI Monitoring and KPI Reports enabled with every child.

**Saved matrix merge** (`src/lib/feature-access/server.ts:57`): when rows exist, any catalog key missing from them takes the plan default; framework keys default to enabled; decarbonization, supplier text translation, kpi_monitoring and reports.kpi are re-derived from the plan, so an old matrix that held KPI Monitoring enabled on every plan now reads hidden on plans other than enterprise and custom (`src/lib/feature-access/server.ts:53`, `src/lib/feature-access/server.ts:78`). When the only saved rows are decarbonization and framework keys (a standalone decarbonization grant), the editable form returns plan defaults overlaid with those rows (`src/lib/feature-access/server.ts:109`).

**Role filter** (`src/lib/feature-access/catalog.ts:321`): non-org_admin roles get decarbonization hidden and these dashboards hidden: environment.materials, environment.decarbonization, environment.supplier, social.labour_mgmt, social.csr_local; roles other than org_admin and raw admin also get kpi_monitoring and reports.kpi hidden (`src/lib/feature-access/catalog.ts:325`).

**Framework filter** (`src/lib/feature-access/frameworkDashboards.ts:7`): with the org's chosen frameworks (trimmed, lowercased): a dashboard item with a non-empty framework mapping is hidden unless one of its frameworks is chosen; an item mapped to none stays visible; a dashboard tab with no covered item is hidden; a pillar with no covered tab is hidden. No chosen frameworks: nothing changes. The item-to-framework table is in `src/lib/feature-access/dashboardItemFrameworks.ts` (not read here).

**Default framework** (`src/lib/feature-access/catalog.ts:28`): `gri` if its framework key is enabled, else the first enabled framework, else none.

**Question to feature** (`src/lib/feature-access/catalog.ts:236`): C1 to C15 map to ghg.scope3.protocol; Q1 to Q3 ghg.scope1; Q4 to Q5 ghg.scope2; Q6 to Q19 ghg.scope3.defra; other codes none.

**Scope 3 selection from states** (`src/lib/feature-access/catalog.ts:244`): both when defra and protocol are enabled; defra or ghg_protocol when only one; otherwise the stored fallback.

**User limit** (`src/app/api/(admin)/user/insert/route.tsx:72`): limit = organization user_limit if set (including 0), else 20 premium, 10 pro, 5 basic, else none. Enforced only when limit > 0: reject when the count of undeleted users in the org (all roles, active or not) is at least the limit. Example: basic org with 5 undeleted users: the sixth insert gets 400 "Please upgrade to add more."; user_limit 0 never blocks.

**Edit-access expiry**: expires_at = database NOW() plus granted hours at approval; active means status approved and expires_at later than the database NOW(); no job closes the row, expiry is evaluated at read time (`src/models/admin-models/OrgAccessRequests.ts:16`, `src/models/admin-models/OrgAccessRequests.ts:225`). Example: approved at 10:00 for 4 hours is active until 14:00; at 14:00 it reads as expired and the requester may submit a new request.

## Screens

|Screen|Access|Content and actions|Empty and error states|Source|
|---|---|---|---|---|
|/admin/role-management|role_management.view (page), manage enables actions|Title "Role Management"; link to Admin Logs for SA or admin_logs.view; table Name, Email, Role (Super Admin, Admin, Admin User), Access ("All" or "n of 24"); with manage: "Add user" form with two modes (New user: name and email; From Growlity staff: search with 300 ms debounce), role fixed to Admin User, access checklist shown to SA only and preselected with the Admin User default list; per row edit-access icon (SA, non-Super targets), rename and delete (Admin User rows only; other roles show "Read only"); delete confirm shows "Delete User" or "Remove Access" depending on whether the person has an org_id|"No platform users yet."; "No Growlity staff without a role found."; toast shows the server message|`src/app/admin/role-management/page.tsx:4`, `src/components/admin-role-management/RoleManagementClient.tsx:130`|
|Permissions drawer|SA|Right-hand panel "Access for {name}"; six groups (General, Organizations, Users, Content, Logs, Platform) with per-group Select all / Clear; Save disabled until the list changes; counter "n of 24 selected"|toast server message|`src/components/admin-role-management/UserPermissionsDrawer.tsx:11`|
|/admin/access-requests|organizations.context_switch; SA is redirected to /admin/approvals?tab=access|Card "Request Edit Access": organization (searchable, optional org_id query preselects), duration (1, 2, 4, 8, 24, 48 hours; default 1 hour), reason (placeholder "What do you need to change, and why?", hint "10 to 1000 characters"), Send Request disabled when saving, no org, reason under 10 trimmed characters, or an open request exists; hints "You already have a pending request for this organization", "You already have access to this organization"; card "My Requests": Organization, Reason, Duration, Sent, Status badge (Pending, Active until HH:MM, Expired, Rejected, Revoked, Cancelled; plus the decision note), Actions: cancel (pending) and "Manage Data" (approved; starts login-as for that org)|"No Record Found"; spinner while loading|`src/app/admin/access-requests/page.tsx:8`, `src/app/admin/access-requests/AccessRequests.tsx:72`, `src/utils/access-requests.ts:30`|
|/admin/user|users.view|Staff list of all non-supplier users across organizations (staff admin rows without an org are hidden), organization filter, search by name, email, company or org code, pagination; "Create New User" with users.create (lock icon and toast "Please upgrade to add more." when the selected org is at its limit, using the same limit rule); Actions column with users.update/users.delete; rows with a pending change request show "Waiting for approval" and disable edit and delete|"No Record Found"|`src/app/admin/user/page.tsx:11`, `src/app/admin/user/UserList.tsx:243`, `src/app/admin/user/UserList.tsx:301`, `src/models/user-models/GetUsers.tsx:20`|
|Organization users table (inside organization settings)|renders for any role; data call is limited to org_admin, admin or owner; create and row actions only for org_admin or raw admin|Search, "{total} / {limit or ∞} Users Created" badge, Create New User (lock icon and toast "Please upgrade to add more." at limit), columns Name, Email, Role, Status (Active/Inactive), Assigned Sites ("All Sites" for org_admin and admin, "No sites assigned" for -1/NaN/empty, "All Sites" when the list covers every site, otherwise site names), Actions; org_admin row offers a read-only view only; edit and delete otherwise; pagination|"No users found"|`src/components/org-users/OrgUserList.tsx:27`, `src/app/(user)/setting/UpdateOrganization.tsx:700`|
|/users|no page-level check (client layout only)|Older copy of the admin user list (organization filter, search, create, edit, delete for every row, no permission gating)|"No Record Found"|`src/app/(user)/users/page.tsx:8`, `src/app/(user)/users/UserList.tsx:293`|
|/feature-unavailable|any visitor reaching it|Lock icon, label "Workspace access", heading "This feature is unavailable", text "Contact your administrator or account manager if you need access.", button "Return to home" to /|none|`src/app/(user)/feature-unavailable/page.tsx:4`|
|/admin/access-denied|any|Heading "Access denied", text "Your platform role does not grant access to this admin area."; no link|none|`src/app/admin/access-denied/page.tsx:1`|

## Reports and exports

None. This module produces no downloadable report or export. Access changes appear in the admin log (modules admin, roles, platform_users) and, for client user changes, the organization audit log (module org_users) (`src/models/admin-models/PlatformUserAudit.ts:20`, `src/app/api/(admin)/user/insert/route.tsx:139`).

## Edge cases and quirks

- FIX: the shared user routes only refuse callers whose own role is a staff or supplier name; any authenticated org user (owner, manager, user) passes the gate and the operation, so they can insert, update (active) and delete users in their organization. The role being created is not validated either, so a client caller could submit the role `admin` or `org_admin` (the latter blocked only while an org admin exists) (`src/app/api/(admin)/user/insert/route.tsx:23`, `src/app/api/(admin)/user/insert/route.tsx:28`, `src/proxy.tsx:57`). Code read only, not exercised.
- FIX: `GET /api/org-users/list` and `getUsers` build SQL by string concatenation; only single quotes are doubled in search and `org_id` is interpolated without any escaping (`src/app/api/(user)/org-users/list/route.tsx:23`, `src/models/user-models/GetUsers.tsx:26`, `src/models/user-models/GetUsers.tsx:32`).
- FIX: `/users` reads the organization from the query string and, with no org parameter, lists users of every organization, with no role check on the page (`src/app/(user)/users/page.tsx:12`, `src/models/user-models/GetUsers.tsx:25`). No navigation link to `/users` was found in the source searched.
- FIX: org-user insert and update accept site ids without checking they belong to the organization, and update takes `active` unvalidated (`src/app/api/(user)/org-users/insert/route.tsx:35`, `src/app/api/(user)/org-users/update/route.tsx:46`).
- FIX: user delete reports success and writes an audit entry even when no row matched, because the update is filtered on the client-supplied email and org code (`src/app/api/(admin)/user/delete/route.tsx:63`).
- FIX: several rejections carry no status code (org admin duplicate, org admin delete, user not found, validation failures, org-users "Unauthorized") (`src/app/api/(admin)/user/insert/route.tsx:57`, `src/app/api/(user)/org-users/insert/route.tsx:16`).
- FIX: the permission-change audit summary reads " for {name}" with a leading space when nothing was granted or removed (`src/app/api/admin/role-management/users/[userId]/permissions/route.ts:65`).
- FIX: role-management list shows an empty access list for stored string or byte values that the access resolver would honour; the permission-replace route reads its "before" list the same way, so for such a row the audit entry lists every key as granted and none as removed (`src/app/api/admin/role-management/users/route.ts:39`, `src/app/api/admin/role-management/users/[userId]/permissions/route.ts:48`, `src/models/user-models/AdminAccess.ts:14`).
- KEEP: the org always keeps exactly one active org admin; promoting another user demotes the previous one to manager in the same save (`src/app/api/(admin)/user/update/route.tsx:39`).
- KEEP: staff edits by non-Super Admins are held for approval, with one waiting change per record and stale "applying" rows decidable again after 10 minutes (`src/models/admin-models/ChangeRequests.ts:19`, `src/models/admin-models/ChangeRequests.ts:160`).
- KEEP: edit access expiry uses the database clock and is never stored as "expired" (`src/models/admin-models/OrgAccessRequests.ts:15`).
- KEEP: Super Admin permissions are computed, never stored; only Admin and Admin User lists are editable and only by Super Admin (`src/app/api/admin/role-management/users/[userId]/permissions/route.ts:43`).
- DECIDE: Super Admin-only routes rely on the operation re-checking, because the gate marker admits any staff (`src/lib/admin-access/routes.ts:43`, `src/proxy.tsx:62`). The decision endpoint and notifications do re-check (`src/app/api/admin/org-access-requests/[id]/decision/route.ts:29`).
- DECIDE: staff search requires manage while the gate only requires view for GET; a view-only person can load the page but not search (`src/app/api/admin/role-management/staff/route.ts:7`, `src/lib/admin-access/routes.ts:10`).
- DECIDE: the "Growlity staff" criterion is an email containing "growlity" anywhere (`src/app/api/admin/role-management/staff/route.ts:16`, `src/app/api/admin/role-management/users/route.ts:157`).
- DECIDE: org-user insert for an existing email answers success without creating anything, while the shared insert answers 409 (`src/app/api/(user)/org-users/insert/route.tsx:52`, `src/app/api/(admin)/user/insert/route.tsx:39`).
- DECIDE: for a plan-less org with restricted access, rules 3 and 5 of the plan defaults conflict: translation and supplier_assessment end up locked, not hidden, because the non-enterprise rule runs after the hiding rule (`src/lib/feature-access/catalog.ts:284`, `src/lib/feature-access/catalog.ts:298`).
- DECIDE: the feature-state read treats an ancestor locked as final even if a child is hidden or enabled, so locked wins over a deeper hidden (`src/lib/feature-access/catalog.ts:228`).
- DECIDE: the org-user screen can label roles site_contributor and auditor that no creation path produces (`src/components/org-users/OrgUserList.tsx:92`).
- DECIDE: no notification is sent to the requester when a request is approved, rejected or revoked; the requester must reopen the page (`src/models/admin-models/OrgAccessRequests.ts:204`).

- DECIDE: KPI Monitoring and KPI Reports can be switched on per organization like any feature, but only org_admin and raw admin can use them, because the client state list hides them for other roles and the KPI actions and report routes refuse other roles; the gate does not test the role (`src/lib/feature-access/catalog.ts:325`, `src/app/(user)/kpi-monitoring/actions.ts:27`, `src/server/reports/kpi-roadmap/response.ts:70`).
- KEEP: the live org-admin role test at the gate now covers every decarbonization.* key, so the earlier gap for per-tab keys is closed (`src/proxy.tsx:145`).

## Open questions

1. Column types, nullability and defaults for the tables above were not read from a schema (admin_org_access_requests.status default, growlity_admin_user_permission unique key). Does inserting a permission row for a user who already has a stale row fail? (`src/app/api/admin/role-management/users/route.ts:176`).
2. Is the role set for client users meant to be closed (org_admin, owner, manager) with a server-side allow-list, and is `user` ever stored? (`src/app/api/(admin)/user/insert/route.tsx:28`, `src/lib/auth.ts:414`).
3. Is `/users` reachable by any navigation or link, and is its cross-organization listing intended for any role? (`src/app/(user)/users/page.tsx:8`).
4. The unchanged per-framework dashboard item table was not read (`src/lib/feature-access/dashboardItemFrameworks.ts`).
5. Where does the platform-user-created Admin User first sign in, and does the emailed password force a change? Only the email send was read (`src/app/api/admin/role-management/users/route.ts:126`).
6. The Super Admin approvals page that hosts the access-request decision UI (`/admin/approvals?tab=access`) was not covered by this module's inventory (`src/app/admin/access-requests/page.tsx:9`).
7. `UpdateUserForm`, `UserForm`, `DeleteUser` and the org user forms were not read beyond which endpoint they call, so their field-level client validation is undocumented (`src/app/admin/user/UserForm.tsx:51`, `src/components/org-users/OrgUserForm.tsx:54`).
8. The KPI report page redirects to /reports unless the app environment is local or development, but its APIs and feature keys work everywhere. Is the report meant to stay hidden in production? (`src/app/(user)/reports/kpi/[[...location]]/page.tsx:25`.)
9. `/kpi-monitoring?section=reports` maps to reports.kpi.preview at the gate but the page redirects that value to the dashboard (`src/lib/feature-access/routes.ts:108`, `src/app/(user)/kpi-monitoring/page.tsx:34`).

## Sources

`src/types/admin-access.ts`; `src/lib/admin-access/routes.ts`; `src/models/user-models/AdminAccess.ts`; `src/models/user-models/GetUsers.tsx`; `src/models/admin-models/OrgAccessRequests.ts`; `src/models/admin-models/ChangeRequests.ts`; `src/models/admin-models/PlatformUserAudit.ts`; `src/lib/admin-approvals/changeTypes.ts`; `src/lib/impersonation/readOnlyRoutes.ts`; `src/lib/feature-access/{catalog,server,routes,frameworkDashboards}.ts`; `src/proxy.tsx`; `src/app/api/admin/org-access-requests/**`; `src/app/api/admin/role-management/**`; `src/app/api/admin/get-org-user/route.ts`; `src/app/api/admin/organization-feature-access/route.ts`; `src/app/api/feature-access/route.ts`; `src/app/api/(admin)/user/{insert,update,delete}/route.tsx`; `src/app/api/(user)/org-users/{insert,list,update}/route.tsx`; `src/app/api/user/organization-members/route.ts`; `src/app/admin/{access-requests,access-denied,role-management,user}/**`; `src/app/(user)/{feature-unavailable,users}/**`; `src/app/(user)/kpi-monitoring/**`; `src/app/(user)/reports/kpi/**`; `src/server/reports/kpi-roadmap/response.ts`; `src/components/admin-role-management/*`; `src/components/org-users/OrgUserList.tsx`; `src/utils/access-requests.ts`; `src/translate/index.ts`; `src/config.tsx`.
