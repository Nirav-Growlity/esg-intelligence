# Accounts

All paths are relative to the product source root. Platform-wide rules live in [auth and permissions](_platform/auth-and-permissions.md) and are only repeated here where this module implements them.

## Purpose

Signing in and out, keeping a session alive, resetting or changing a password, changing the display name, choosing between the client panel and the staff panel, and staff "login as" (impersonation) of a client organization. It also decides where a signed-in user lands and what the "no sites assigned" dead end shows. `src/lib/auth.ts:92`, `src/app/page.tsx:9`, `src/app/no-assign/page.tsx:11`.

## Actors and permissions

| Actor | Can | Source |
|---|---|---|
| Visitor (no session) | Sign in, request a reset link, use a reset link | `src/app/(auth)/login/page.tsx:4`, `src/app/(auth)/reset-password/page.tsx:5` |
| Any signed-in user | Change own name; change own password; sign out | `src/app/api/(admin)/user/change-name/route.tsx:13`, `src/app/api/(admin)/user/change-password/route.tsx:24` |
| User with raw role `admin` | Also change any user's password by passing that user's id; no organization check on the target | `src/app/api/(admin)/user/change-password/route.tsx:24`, `src/app/api/(admin)/user/change-password/route.tsx:31`, `src/app/api/(admin)/user/change-password/route.tsx:36` |
| Staff with `organizations.context_switch` (not already impersonating) | Look up an organization's first active Org Admin and log in as them | `src/app/api/admin/get-org-user/route.ts:7`, `src/lib/auth.ts:208`, `src/lib/auth.ts:213` |
| Staff who also hold a client account | Choose organization panel or admin panel after sign-in | `src/app/page.tsx:28`, `src/app/(auth)/choose-panel/page.tsx:12` |
| Impersonating staff | Act as the client; staff context is dropped; writes are blocked unless they are Super Admin or hold an approved grant | `src/models/user-models/AdminAccess.ts:59`, `src/proxy.tsx:29`, `src/models/admin-models/OrgAccessRequests.ts:42` |

Permission keys, grants and the read-only exemptions: [auth and permissions](_platform/auth-and-permissions.md#login-as-and-temporary-edit-access). There is no approval step in this module.

**Staff context** (used throughout this module): the signed-in user is active, not deleted, has an admin role whose key is a valid platform role and which is not inactive; Super Admin gets every permission; the context is null while impersonating. `src/models/user-models/AdminAccess.ts:41`–`src/models/user-models/AdminAccess.ts:43`, `src/models/user-models/AdminAccess.ts:56`–`src/models/user-models/AdminAccess.ts:82`.

## Data

Tables are described in [data model](_platform/data-model.md): `users` (line 1043), `account` (232), `session` (865), `verification` (1084), `login_logs` (615).

| Entity and field | Use here | Source |
|---|---|---|
| users.email, name, role, org_id, org_code, mobile, designation, phone, site_ids, active, is_super_admin, admin_role_id | Auth service exposes these as user fields; all optional at creation | `src/lib/auth.ts:456`, `src/lib/auth.ts:469` |
| users.emailVerified | Mapped onto the `active` column, so "active" doubles as the auth service's verified flag | `src/lib/auth.ts:462` |
| users.password | bcrypt cost 10, or legacy 64-hex SHA-256 | `src/lib/auth.ts:109`, `src/lib/auth.ts:117` |
| account (providerId `credential`) | Auth service reads the password from here at sign-in; the change-password route keeps it in step with users.password | `src/lib/auth.ts:509`, `src/app/api/(admin)/user/change-password/route.tsx:47` |
| session.token, userId, expiresAt, ipAddress, userAgent, impersonatedBy | One row per session; impersonatedBy holds the staff user id for a "login as" session | `src/lib/auth.ts:520`, `src/lib/auth.ts:60` |
| verification.identifier `reset-password:<token>`, value = user id, createdAt, expiresAt | Reset link record | `src/lib/auth.ts:157`, `src/lib/auth.ts:158` |
| login_logs.user_id, device, browser, ip_address, ip_check (JSON) | One row per ordinary new session | `src/lib/auth.ts:375` |
| Customised session user: access, subscription, site_limit, user_limit (from the organization), is_impersonate, admin_role_id | Added to every session read | `src/lib/auth.ts:427`, `src/lib/auth.ts:441` |

Constants: session lifetime 30 days, refresh window 1 day, cookie cache 90 days; reset link 300 s; impersonation session 30 days; reset cooldown 3 minutes. `src/lib/auth.ts:521`, `src/lib/auth.ts:522`, `src/lib/auth.ts:534`, `src/lib/auth.ts:184`, `src/lib/auth.ts:425`, `src/lib/auth.ts:162`.

Roles known to the auth service: admin, org_admin, owner, manager, user, supplier. `src/lib/auth.ts:397`–`src/lib/auth.ts:421`.

## Operations

### Sign in (email and password)

- **Trigger**: Sign-in button on `/login`. `src/app/(auth)/login/LoginForm.tsx:171`.
- **Inputs**: email, password, "remember me" checkbox (default unchecked). `src/app/(auth)/login/LoginForm.tsx:20`, `src/app/(auth)/login/LoginForm.tsx:166`.
- **Form validation** (message source in parentheses): email required (`translate email_required`, "Email address is required.") and valid format ("Please enter a valid email address."); password required ("Password is required."), minimum from config = 8 but its message reads "Password must be at least 6 characters.", maximum 50 ("Password cannot exceed the maximum allowed length."). No complexity rule. `src/app/(auth)/login/Validation.tsx:5`, `src/config.tsx:726`, `src/translate/index.ts:56`, `src/translate/index.ts:57`, `src/translate/index.ts:58`, `src/translate/index.ts:70`, `src/translate/index.ts:71`.
- **Server-side rules**, in order:
  1. Before hook: if the email matches a user with an organization whose expiry date exists and now is later than it, reject with "Your subscription has expired." A user without an organization, an organization not found, or no expiry date passes. `src/lib/auth.ts:233`, `src/lib/auth.ts:243`, `src/lib/auth.ts:250`, `src/lib/auth.ts:254`, `src/translate/index.ts:212`.
  2. The auth service checks the password: 8–128 characters allowed, registration enabled, e-mail verification not required. A 64-hex stored value is compared as SHA-256; on success with a user id it rewrites users.password as bcrypt (failure to rewrite is logged, login continues). Any other stored value is compared with bcrypt. The rewrite touches `users.password` only; the credential `account` row, which the auth service reads, is not rewritten here. No step checks `users.active` or `users.is_deleted`, so a deactivated or deleted user with the right password still gets a session (layouts turn them away afterwards). With "remember me" off the library makes the session row expire in 1 day and the cookie a browser-session cookie. `src/lib/auth.ts:101`, `src/lib/auth.ts:105`, `src/lib/auth.ts:114`, `src/lib/auth.ts:117`, `src/lib/auth.ts:126`, `src/lib/auth.ts:137`, `src/lib/auth.ts:149`, `node_modules/better-auth/dist/api/routes/sign-in.mjs:352`, `node_modules/better-auth/dist/db/internal-adapter.mjs:283`.
  3. After hook, on failure: audit `login_failed` (module auth) for the known account or the typed email, with the error message. `src/lib/auth.ts:267`.
  4. After hook, on success of an ordinary session: asynchronously look up IP details and insert a login_logs row (device = "vendor model" or empty; browser = value of header `x-client-browser` if valid, else parsed user agent; IP skipped when blank or all zeros, in development defaults to 127.0.0.1). Errors are logged and ignored. `src/lib/auth.ts:352`, `src/lib/auth.ts:357`, `src/lib/auth.ts:360`, `src/lib/auth.ts:365`, `src/lib/auth.ts:371`, `src/lib/auth.ts:386`, `src/lib/auth.ts:17`.
- **Messages**: a server error equal to "Your subscription has expired." toasts "Your subscription has ended. Please contact your administrator."; every other error toasts "Invalid email or password" (wrong password, unknown email and other failures are indistinguishable). Success toasts "Logged in successfully" and loads the site root `/`. Form validation texts come from the fixed English file above; toasts and labels come from the `auth.login` catalog. `src/messages/en/auth.json:26`–`src/messages/en/auth.json:30`. `src/app/(auth)/login/LoginForm.tsx:185`, `src/app/(auth)/login/LoginForm.tsx:197`.
- **Side effects on page load**: the form first reads the current session. If the lookup fails it does nothing. If a valid session exists it replaces the page with the site root `/` and does not sign out, because the session cookie is shared by every browser tab and signing out would end them all. Only when no session exists does it clear the stored locale and the impersonation flags in session storage and call sign-out, to remove a stale cookie. `src/app/(auth)/login/LoginForm.tsx:23`.
- **Result**: session cookie; `/` then routes the user (see Landing).
- **No lockout, throttling or MFA**; sign-up is enabled in the auth service but no public registration page exists. `src/lib/auth.ts:104`, `src/lib/auth.ts:392`, [auth and permissions](_platform/auth-and-permissions.md#sign-in-methods-mfa-and-password-rules-summary).

### Landing for a signed-in user

- **`/login` layout**: a session whose user is missing, deleted, inactive, or whose organization is missing, deleted or expired, still sees the login form. Otherwise redirect: staff without organization → `/admin/dashboard`; staff with an organization → `/`; everyone else → the all-sites GHG dashboard for the current year. `src/app/(auth)/login/layout.tsx:16`, `src/app/(auth)/login/layout.tsx:27`, `src/app/(auth)/login/layout.tsx:38`.
- **`/` routing**, first match wins: no session → `/login`; role admin or is_super_admin = 1 → `/admin/dashboard`; role supplier → `/supplier`; impersonated session → `/api/admin/exit-impersonation`; has an organization, `panel` is not `org`, and a valid staff context exists → `/choose-panel`; role org_admin → landing URL; empty/-1/NaN site list or no positive IDs → `/no-assign`; none of the assigned sites in the same organization with is_deleted 0 or 2 → `/no-assign`; only locked (2) ones → `/site-locked`; otherwise landing URL. `src/app/page.tsx:12`–`src/app/page.tsx:75`.
- **Landing URL**: GHG dashboard enabled → `/ghg-emission/dashboard/allsites?year=<current year>`; else GHG enabled → `/sites?month=<current month 1–12>&year=<current year>`; else `/feature-unavailable`. `src/app/page.tsx:33`.

### Choose panel (role switching for staff who hold a client account)

- **Trigger**: redirected from `/`. `src/app/page.tsx:29`.
- **Rules**: no session → `/login`; impersonated session, no organization, or no staff context → `/`. `src/app/(auth)/choose-panel/page.tsx:14`, `src/app/(auth)/choose-panel/page.tsx:17`.
- **Screen**: welcome with the user's name, two choices: "My organization" (shows organization name; goes to `/?panel=org`) and "Admin panel" (goes to `/admin/dashboard`). Texts: "Welcome, <name>", "Where do you want to go?", "My organization", "Admin panel" with sub-label "Growlity admin console". There is no switch control inside either panel; returning to `/` without `panel=org` shows the picker again. `src/app/(auth)/choose-panel/page.tsx:35`, `src/app/(auth)/choose-panel/page.tsx:39`, `src/app/(auth)/choose-panel/page.tsx:46`, `src/messages/en/auth.json:58`–`src/messages/en/auth.json:64`.
- **Guards after the choice**: `/admin/*` requires a staff context, otherwise redirects to `/`; an impersonated session is sent to exit. `src/app/admin/layout.tsx:13`–`src/app/admin/layout.tsx:33`. Client pages redirect role admin to `/`. `src/app/(user)/layout.tsx:25`.

### Request password reset

- **Trigger**: `/reset-password` without a `token` query value. An `error` value of `INVALID_TOKEN` shows a "link expired" banner. `src/app/(auth)/reset-password/page.tsx:9`, `src/app/(auth)/reset-password/ForgotPasswordForm.tsx:146`.
- **Inputs**: email (required, valid format, same messages as sign-in). `src/app/(auth)/reset-password/Validation.tsx:4`.
- **Rules**: link target is `<origin>/reset-password`. Token valid 300 s. In `sendResetPassword`: if another reset record for the same user (identifier `reset-password:%`) was created in the last 3 minutes and is older than the new one (or equal time and smaller identifier), the new record is deleted and nothing is mailed; otherwise a mail "Reset Password" whose body is the URL is sent, then all other reset records for that user are deleted. `src/app/(auth)/reset-password/ForgotPasswordForm.tsx:174`, `src/lib/auth.ts:184`, `src/lib/auth.ts:158`–`src/lib/auth.ts:170`, `src/lib/auth.ts:172`–`src/lib/auth.ts:182`.
- **Results**: on no error (including unknown email and suppressed send) toast "mail sent", go to `/login`; on error toast the error message or "send error". Audit `password_reset_request` is written for success, naming the account or "unknown email". Texts: success "Password reset link has been sent to your email."; fallback "Failed to send reset email"; banner "Link Expired" / "This password reset link has expired or has already been used. Please enter your email below to request a new one." The audit is also written when the cooldown suppressed the mail. `src/app/(auth)/reset-password/ForgotPasswordForm.tsx:180`, `src/lib/auth.ts:283`, `src/messages/en/auth.json:38`–`src/messages/en/auth.json:41`.
- **Mail provider** is the shared mail sender. [integrations](_platform/integrations.md).

### Set new password from the link

- **Trigger**: `/reset-password?token=…`. `src/app/(auth)/reset-password/page.tsx:10`.
- **Inputs**: new password, confirmation, token.
- **Validation**: new password required ("New password is required."), 8–50 ("Password must be at least 8 characters", "New password cannot exceed the maximum allowed length."), at least one A–Z ("Password must contain at least one uppercase letter"), one digit, one character outside a–z A–Z 0–9 ("…special character"); confirmation required ("Please confirm your new password.") and equal ("Passwords do not match."). No lowercase test. `src/app/(auth)/reset-password/[token]/Validation.tsx:5`–`src/app/(auth)/reset-password/[token]/Validation.tsx:15`, `src/translate/index.ts:61`, `src/translate/index.ts:64`, `src/translate/index.ts:67`, `src/translate/index.ts:205`.
- **Rules**: before the auth service consumes the token, the user id of the reset record is remembered in memory. The auth service enforces 8–128 and token validity. `src/lib/auth.ts:223`, `src/lib/auth.ts:105`.
- **Results**: success toast and go to `/login`; an error containing "invalid" or "expire" (any case) shows the "expired token" text, other errors show their message or "update failed". Audit `password_reset` ("Reset password from the emailed link") written only when the in-memory entry exists and the call succeeded. `src/app/(auth)/reset-password/[token]/ResetPasswordForm.tsx:159`–`src/app/(auth)/reset-password/[token]/ResetPasswordForm.tsx:175`, `src/lib/auth.ts:298`.
- Texts: hint "Must be at least 8 chars, 1 uppercase, 1 number, and 1 special char."; success "Password updated successfully"; fallback "Failed to update password"; expired "This password reset link has expired or has already been used. Please request a new one." `src/messages/en/auth.json:48`, `src/messages/en/auth.json:54`–`src/messages/en/auth.json:56`.
- The reset does not touch other sessions; no session revocation is performed in this code. `src/lib/auth.ts:298`.

### Sign out

- **Trigger**: profile menu item "Sign out", or the no-sites page. `src/components/DropdownList.tsx:65`, `src/app/no-assign/NoAssignClient.tsx:80`.
- **Rules**: client clears `esg_dashboard_year`, `esg_dashboard_year_type`, `esg_dashboard_pillar`, `esg_dashboard_site_token`, `app_user_locale`, sets cookie `app_locale=en` (one year), then signs out and loads `/login`. Server writes audit `logout` ("Signed out", with the impersonator if any) before the session is deleted. Toast "Logged out successfully" (shown after the redirect is set). `src/components/DropdownList.tsx:72`–`src/components/DropdownList.tsx:89`, `src/lib/auth.ts:189`–`src/lib/auth.ts:205`, `src/messages/en/nav.json:56`.
- While impersonating, the same menu item is labelled "Stop Impersonating" and ends the impersonation instead (toast "Returned to admin account", load `/`); the same storage keys and locale cookie are cleared first, but `active_impersonation` and `impersonate_badge_pos` are not removed on this path (the login page removes them). `src/components/DropdownList.tsx:72`–`src/components/DropdownList.tsx:84`, `src/messages/en/nav.json:54`–`src/messages/en/nav.json:55`.
- The profile menu's "Manage Profile" link goes to `/admin/user/setting` for raw role `admin`, else `/user/setting`. `src/components/DropdownList.tsx:52`–`src/components/DropdownList.tsx:62`.

### Check session status (periodic)

- **Trigger**: `GET /api/auth/session-status`, called by client and admin layouts every 10 s, on window focus and when the tab becomes visible. `src/components/layouts/UserLayout.tsx:140`, `src/components/layouts/UserLayout.tsx:153`, `src/components/layouts/UserLayout.tsx:159`, `src/components/layouts/AdminLayout.tsx:40`, `src/components/layouts/AdminLayout.tsx:58`.
- **Rules**, in order: no session → `{active:false, reason:"no_session"}`; user missing, deleted, or (not impersonating) inactive → `user_deleted`; user has an organization: missing → `org_deleted`; (not impersonating) deleted → `org_deleted`; (not impersonating) expiry date in the past → `expired`; else `{active:true, isImpersonated}`. Any thrown error is logged and answers `{active:true}`. The endpoint reads the session through the variant that throws when the lookup fails, so a failed session lookup also answers `{active:true}` rather than `no_session`. `src/app/api/auth/session-status/route.ts:7`–`src/app/api/auth/session-status/route.ts:45`.
- **Client reaction**: the client layout goes to `/login` without signing out; the admin layout signs out then goes to `/login`. The reason is not shown. `src/components/layouts/UserLayout.tsx:143`, `src/components/layouts/AdminLayout.tsx:43`.

### Session identity (every request)

- The session is read from the cookie; no cookie context or no session → no identity. The page-facing reader wraps the lookup so an error also gives no identity (logged unless it is the prerender error); the status endpoint uses the unwrapped reader that throws. `src/models/user-models/AuthUser.ts:13`–`src/models/user-models/AuthUser.ts:70`.
- Impersonated = session.impersonatedBy set, or user.is_impersonate set, or (when neither is present) the session row for the token has impersonatedBy. `src/models/user-models/AuthUser.ts:37`.
- The proxy only checks that a session cookie exists for the protected prefixes `/dashboard`, `/sites`, `/report`, `/esg`; page layouts do the real check. `src/proxy.tsx:191`–`src/proxy.tsx:200`.

### Change own name

- **Trigger**: Save on the Name card of `/user/setting` or `/admin/user/setting`. `src/app/admin/user/setting/ChangeName.tsx:28`.
- **Inputs**: name; required ("Name is required"), 3–50 ("Name is too short!", "Name is too long!"). No trimming. `src/app/admin/user/setting/Validation.tsx:8`.
- **Rules**: no session → 401 "Unauthorized". The update targets only the caller's own users row. `src/app/api/(admin)/user/change-name/route.tsx:13`, `src/app/api/(admin)/user/change-name/route.tsx:24`.
- **Side effects**: audit `update` with module `platform_users` when the caller has a staff context, else `org_users`, recording old and new name, then the user cache for that id is cleared. The page also calls the auth client's update-user with the same name and refreshes. `src/app/api/(admin)/user/change-name/route.tsx:21`–`src/app/api/(admin)/user/change-name/route.tsx:38`, `src/app/admin/user/setting/ChangeName.tsx:41`.
- **Results**: data true and "User name updated successfully."; on failure the error message (the 401 body has `data:false`). The page itself toasts "User Name Updated successfully" on success and, on failure, the server message passed through its translator or "Something went wrong". `src/app/api/(admin)/user/change-name/route.tsx:15`, `src/app/api/(admin)/user/change-name/route.tsx:40`, `src/app/admin/user/setting/ChangeName.tsx:44`–`src/app/admin/user/setting/ChangeName.tsx:51`, `src/messages/en/settings.json:612`.
- Name form messages: "Name is required", "Name is too short!", "Name is too long!". The password form's confirmation mismatch reads "Passwords must match" (the reset page reads "Passwords do not match."). `src/messages/en/settings.json:462`–`src/messages/en/settings.json:464`, `src/messages/en/settings.json:527`, `src/translate/index.ts:205`.

### Change password (settings)

- **Trigger**: Save on the Password card. The form always sends its own user id. `src/app/admin/user/setting/ChangePassword.tsx:30`.
- **Inputs**: current password, new password, confirmation (client only). `src/app/admin/user/setting/Validation.tsx:17`–`src/app/admin/user/setting/Validation.tsx:36`.
- **Validation**: current password required, 1–50 characters (the message says eight, and the hint says "8 to 50"); new password required, 8–50, one capital, one digit, one non-alphanumeric; confirmation required and equal (client). The server repeats current/new rules but not confirmation. `src/app/admin/user/setting/Validation.tsx:22`, `src/app/admin/user/setting/Validation.tsx:26`–`src/app/admin/user/setting/Validation.tsx:34`, `src/app/admin/user/setting/Validation.tsx:44`–`src/app/admin/user/setting/Validation.tsx:54`, `src/app/admin/user/setting/ChangePassword.tsx:70`.
- **Ordered rules**: no session → 401. Validate body. Subject = `id` in body else caller. A caller whose id differs and whose role is not `admin` fails with "Unauthorized". Load the users row by id (not found → "User not found."). Current password must match users.password (SHA-256 or bcrypt) or, failing that, the credential account password; otherwise "The current password you entered is incorrect." Hash the new value with bcrypt cost 10. The audit actor is the staff actor when the caller has a staff context, otherwise the user. In one transaction update users.password, update the credential account (set updatedAt) or insert one (random UUID id, accountId and userId = user id), and write audit `password_change` (module auth; "Changed own password" or "Changed the password of <name>", after = by_admin flag, no password data). Then clear the user cache. `src/app/api/(admin)/user/change-password/route.tsx:16`–`src/app/api/(admin)/user/change-password/route.tsx:132`, `src/translate/index.ts:228`, `src/translate/index.ts:411`.
- **Results**: success data true "User password updated successfully."; every failure returns the exception text with status "error"; unexpected errors are logged. Other sessions of the user stay valid. `src/app/api/(admin)/user/change-password/route.tsx:134`–`src/app/api/(admin)/user/change-password/route.tsx:146`, `src/translate/index.ts:190`.
- **Client**: toast "User Password Updated successfully" on success, else the server message or "Something went wrong"; the form is reset either way. Change-name and change-password have no staff permission mapping at the shared gate; they are deliberately outside it. `src/lib/admin-access/routes.ts:56`–`src/lib/admin-access/routes.ts:57`, `src/messages/en/settings.json:625`. `src/app/admin/user/setting/ChangePassword.tsx:38`–`src/app/admin/user/setting/ChangePassword.tsx:43`.

### Start "login as" (impersonation)

- **Trigger**: organization list and access-request screens call `startImpersonation(orgId)`. `src/app/admin/organization/OrganizationList.tsx:201`, `src/app/admin/access-requests/AccessRequests.tsx:68`.
- **Steps**: (1) `GET /api/admin/get-org-user?org_id=`: requires `organizations.context_switch` (401 Unauthorized / 403 Forbidden), org_id required (400), organization must exist and be undeleted (404), picks the lowest-id user of that organization with role org_admin, active, not deleted; none → `{data:null, message:"No active Org Admin found for this organization. Please assign or activate an Org Admin first."}`. Error bodies are `{error:"Unauthorized"|"Forbidden"|"Organization ID is required"|"Organization not found"}`, and 500 `{error: message or "Failed to get organization user"}`. (2) The auth client asks to impersonate that user. The before hook refuses unless the current session is not itself impersonated and its user has `organizations.context_switch`: 403 "You are not allowed to log in as this user". (3) On success the after hook audits `impersonate_start` (target name, email, role, organization name) under the staff actor; the session lasts 30 days; no login_logs row is written for it. (4) The client stores `active_impersonation` in session storage and loads the all-sites GHG dashboard for the current year. `src/app/api/admin/get-org-user/route.ts:7`–`src/app/api/admin/get-org-user/route.ts:51`, `src/lib/startImpersonation.ts:6`–`src/lib/startImpersonation.ts:22`, `src/lib/auth.ts:208`–`src/lib/auth.ts:216`, `src/lib/auth.ts:318`–`src/lib/auth.ts:334`, `src/lib/auth.ts:354`, `src/lib/auth.ts:425`.
- Failures toast the server message or "Failed to impersonate user". Because error bodies carry `error`, not `message`, a 401, 403, 404 or 400 from the lookup toasts the "No active Org Admin found" text. `src/lib/startImpersonation.ts:9`, `src/lib/startImpersonation.ts:17`.
- The impersonation audit summary reads `Started "login as" <name> (<company>)` with after = target name, email, role; the library keeps the staff member's own session (token in the `admin_session` cookie) next to the new target session, and stop restores it. An `admin`-role target would be refused by the library (`impersonate-admins` is granted to no role), but the lookup only returns `org_admin` users. `src/lib/auth.ts:326`–`src/lib/auth.ts:333`, `node_modules/better-auth/dist/plugins/admin/routes.mjs:587`–`node_modules/better-auth/dist/plugins/admin/routes.mjs:606`.
- The auth service's role table gives `impersonate` to admin, org_admin, owner and manager; the hook is the real gate. `src/lib/auth.ts:397`–`src/lib/auth.ts:420`.

### While impersonating

- Staff context is null, so `/admin/*` redirects to exit and staff checks fail. `src/models/user-models/AdminAccess.ts:59`, `src/app/admin/layout.tsx:17`.
- Client pages treat impersonation like an administrator: inactive users, deleted or expired organizations, the site-assignment gate and the site-limit gate are all bypassed (a missing organization or deleted user still redirects to login). `src/app/(user)/layout.tsx:40`, `src/app/(user)/layout.tsx:45`, `src/app/(user)/layout.tsx:95`, `src/app/(user)/layout.tsx:99`, `src/app/(user)/layout.tsx:105`.
- A draggable "Viewing: <organization or user name>" badge shows with an "Exit to Admin" button and a collapse control; position and collapsed state are kept per browser tab. `src/components/DraggableImpersonateBadge.tsx:159`–`src/components/DraggableImpersonateBadge.tsx:213`, `src/components/DraggableImpersonateBadge.tsx:38`.
- API writes: for the shared read-only rule see [auth and permissions](_platform/auth-and-permissions.md#login-as-and-temporary-edit-access). The proxy looks up the session row, and returns 403 `impersonation_read_only` "Read-only mode. Request edit access to make changes." when the staff member is not Super Admin and has no approved unexpired grant for that organization (expiry measured by the database clock). Allowed non-read methods are listed in `ALLOWED_WRITES`. Server actions are guarded by `writeAction` using the same reason; the wrapper returns `{success:false, error:<reason>}` and keeps the wrapped action's own result type when that type already allows such a failure. The proxy drops the staff context for the staff-permission check from the `is_impersonate` flag on the session user. `src/proxy.tsx:29`–`src/proxy.tsx:38`, `src/proxy.tsx:52`, `src/models/admin-models/OrgAccessRequests.ts:13`–`src/models/admin-models/OrgAccessRequests.ts:52`, `src/lib/impersonation/readOnlyRoutes.ts:3`–`src/lib/impersonation/readOnlyRoutes.ts:22`, `src/lib/impersonation/writeAction.ts:10`–`src/lib/impersonation/writeAction.ts:15`.
- Because change-name and change-password are not in the allowed list, both are blocked in read-only impersonation. `src/lib/impersonation/readOnlyRoutes.ts:3`.
- Visiting `/` while impersonating sends the user to exit. `src/app/page.tsx:24`.

### Stop "login as"

- **Triggers**: (a) "Exit to Admin" on the badge: stop, toast "Returned to admin account", load `/admin/dashboard`; (b) profile menu item "stop impersonating": stop, toast, load the site root; (c) `GET /api/admin/exit-impersonation` (used by `/` and `/admin/*` redirects): stop, errors only logged, always redirect to `/admin/dashboard`. `src/components/DraggableImpersonateBadge.tsx:185`–`src/components/DraggableImpersonateBadge.tsx:194`, `src/components/DropdownList.tsx:81`–`src/components/DropdownList.tsx:84`, `src/app/api/admin/exit-impersonation/route.ts:5`–`src/app/api/admin/exit-impersonation/route.ts:13`.
- **Rules**: stop is allowed in read-only mode and needs no staff permission. The before hook records the staff id and target id from the session; the after hook audits `impersonate_stop` ("Stopped "login as" <name>") under the staff actor when the call did not fail. `src/lib/impersonation/readOnlyRoutes.ts:15`, `src/lib/admin-access/routes.ts:7`, `src/lib/auth.ts:218`–`src/lib/auth.ts:221`, `src/lib/auth.ts:336`–`src/lib/auth.ts:350`.

### No sites assigned screen

- **Trigger**: redirect from `/` or the client layout. `src/app/page.tsx:46`, `src/app/(user)/layout.tsx:50`.
- **Rules**: no session → `/login`; role admin or super admin → admin dashboard; org_admin → all-sites GHG dashboard; user missing, deleted or inactive → `/login`; if the stored site list now has any assigned site that is live (is_deleted 0) in the user's organization → all-sites GHG dashboard; only locked ones → `/site-locked`; otherwise show the screen. `src/app/no-assign/page.tsx:14`–`src/app/no-assign/page.tsx:63`.
- **Content**: "No Sites Assigned", the exact message "You do not have access to any site in this organization. Kindly contact your organization admin.", organization name and code, contact box with the first active undeleted org_admin (by query order; name falls back to "Organization Administrator", titled "Organization Administrator" / "Primary Contact") or, when none exists, "Growlity Support Team" at contact@growlity.com ("Growlity Support" / "Access Assistance"). Also: header with the user's name or email and role badge, an "Access Pending" badge, "Your account is linked to <company or "your organization"> (<code>)". Actions: copy email (toast "<Admin|Support> email copied to clipboard!"), email (prefilled request), "Check Access / Refresh" (toast "Checking updated site permissions...", waits 600 ms then loads `/`), "Sign Out" (clears four dashboard keys and locale, signs out, loads `/login`; a sign-out error still loads `/login`). `src/app/no-assign/page.tsx:84`–`src/app/no-assign/page.tsx:98`, `src/app/no-assign/NoAssignClient.tsx:50`–`src/app/no-assign/NoAssignClient.tsx:98`, `src/app/no-assign/NoAssignClient.tsx:167`.

### Auth catch-all endpoint

`GET`/`POST /api/auth/[...all]` forwards everything under `/api/auth` (sign-in, sign-out, reset, update-user, impersonation) to the auth service. `src/app/api/auth/[...all]/route.ts:4`, `src/lib/auth.ts:95`.

### Developer sign-in (outside this module's inventory owner)

Documented in [auth and permissions](_platform/auth-and-permissions.md#accounts-and-sessions); not repeated here.

## Calculations

No numeric formulas. Derived values only:

- **Subscription expired** = now > organization.expiry_date; strict, so the whole expiry day is not special-cased beyond the stored timestamp. Example: expiry 2026-03-31 00:00, sign-in at 2026-03-31 09:00 → rejected. `src/lib/auth.ts:251`–`src/lib/auth.ts:254`.
- **Reset cooldown** = another reset record for the same user created within the previous 3 minutes (UTC clock in SQL). Example: requests at 10:00:00 and 10:02:00 → only the first mail is sent; a request at 10:03:01 sends again. `src/lib/auth.ts:162`.
- **Assigned sites** = site list split on commas, converted to numbers, keeping numbers greater than 0. Example: `"4,x,-1,7"` → [4, 7]. `src/app/page.tsx:49`–`src/app/page.tsx:52`.

## Screens

| Screen | Content and actions | States | Access |
|---|---|---|---|
| `/login` | Rotating background of five images every 5 s, value-proposition panel, email, password, remember me, "forgot password" link, sign-in button, "request a demo" external link | Field errors under inputs; toasts for failures | Public; redirected away when a valid session exists `src/app/(auth)/login/LoginForm.tsx:49`, `src/app/(auth)/login/layout.tsx:8` |
| `/reset-password` | Email field, submit, link back to login; expired-link banner when `error=INVALID_TOKEN` | Field error; toasts | Public `src/app/(auth)/reset-password/ForgotPasswordForm.tsx:146` |
| `/reset-password?token=` | New password and confirmation with a hint, submit | Field errors; expired token toast | Public `src/app/(auth)/reset-password/[token]/ResetPasswordForm.tsx:146` |
| `/choose-panel` | Two cards | None | Signed in, not impersonated, has organization and staff context `src/app/(auth)/choose-panel/page.tsx:17` |
| `/user/setting`, `/admin/user/setting` | Name card and Password card (identical components); breadcrumb "<name> › Setting" | Field errors; toasts | Client layout or staff layout respectively; the menu link picks by raw role admin `src/components/DropdownList.tsx:54`, `src/app/(user)/user/setting/page.tsx:21` |
| `/no-assign` | See operation above | Contact falls back to support | Signed in `src/app/no-assign/page.tsx:14` |
| Impersonation badge | See above | Collapsed or expanded | Impersonated sessions only |

There are no filters in this module.

## Reports and exports

None. Audit entries written by this module (all module `auth` unless stated): `login_failed`, `logout`, `password_reset_request`, `password_reset`, `password_change`, `impersonate_start`, `impersonate_stop`, and `update` (name change, module `platform_users` or `org_users`). Summaries: `Failed sign-in for <email>` (after.reason = error message), `Requested a password reset link` or `Password reset requested for unknown email <email>`, `Reset password from the emailed link`, `Signed out`, `Changed own name to <name>` (before/after name). A failed audit write never blocks the action. `src/lib/auth.ts:26`–`src/lib/auth.ts:37`, `src/app/api/(admin)/user/change-name/route.tsx:25`. Viewing is in the audit module.

## Edge cases and quirks

- **FIX**: the login form's password-minimum message says 6 while the configured minimum is 8. `src/translate/index.ts:57`, `src/config.tsx:726`.
- **FIX**: settings hints say current password is "8 to 50 characters" but only 1–50 is enforced. `src/app/admin/user/setting/ChangePassword.tsx:70`, `src/app/admin/user/setting/Validation.tsx:22`.
- **FIX**: password change by role `admin` loads the target by id with no organization filter; any admin can change any user, including client users in any organization. `src/app/api/(admin)/user/change-password/route.tsx:36`.
- **FIX**: no sessions are revoked after a password change or reset. `src/app/api/(admin)/user/change-password/route.tsx:131`.
- **FIX**: no lockout or throttling; sign-in errors other than expiry all show "invalid credentials". `src/app/(auth)/login/LoginForm.tsx:185`.
- **FIX**: `GET /api/admin/exit-impersonation` changes state on a GET. `src/app/api/admin/exit-impersonation/route.ts:5`.
- **FIX**: reset and impersonation-stop audit rely on in-memory maps; with more than one server process or a restart between the before and after hooks, the audit row is silently skipped. `src/lib/auth.ts:56`, `src/lib/auth.ts:58`, `src/lib/auth.ts:299`.
- **KEEP**: the reset reply never reveals whether an email exists; older reset links are deleted only after the new mail is sent; the audit records no password data. `src/lib/auth.ts:152`, `src/lib/auth.ts:178`, `src/app/api/(admin)/user/change-password/route.tsx:119`.
- **FIX**: the legacy SHA-256 upgrade rewrites only `users.password`; the credential `account` row the auth service verifies against is untouched, so the upgrade may never take effect for sign-in and its warning repeats each login. `src/lib/auth.ts:117`, `src/lib/auth.ts:129`–`src/lib/auth.ts:133`, `src/lib/auth.ts:509`.
- **FIX**: sign-in accepts deactivated and deleted users; they see "Logged in successfully" and are then sent back to `/login` with no reason. `src/lib/auth.ts:233`–`src/lib/auth.ts:262`, `src/app/(auth)/login/LoginForm.tsx:196`, `src/app/(user)/layout.tsx:40`.
- **FIX**: a failed "login as" lookup (401, 403, 404, 400) toasts the "No active Org Admin found" text. `src/lib/startImpersonation.ts:9`.
- **DECIDE**: `/login`'s layout treats any user with an admin role id as staff, while `/` and the picker require a full staff context (active, valid and active role). `src/app/(auth)/login/layout.tsx:32`–`src/app/(auth)/login/layout.tsx:42`, `src/app/page.tsx:29`.
- **DECIDE**: the profile-menu "Stop Impersonating" leaves `active_impersonation` and the badge position in session storage; the badge button removes them. `src/components/DropdownList.tsx:81`–`src/components/DropdownList.tsx:84`, `src/components/DraggableImpersonateBadge.tsx:188`.
- **KEEP**: impersonation cannot be started from an impersonated session and cannot be done by a client-role user without `organizations.context_switch`. `src/lib/auth.ts:212`.
- **DECIDE**: expiry is enforced at sign-in and by the 10-second status poll, not at each request; a user keeps working until the poll or a page navigation notices. `src/lib/auth.ts:233`, `src/app/api/auth/session-status/route.ts:36`, `src/app/(user)/layout.tsx:99`.
- **DECIDE**: status check swallows errors as "active" (now logging them), including a failed session lookup, so a database outage never signs anyone out. `src/app/api/auth/session-status/route.ts:43`, `src/app/api/auth/session-status/route.ts:44`.
- **DECIDE**: the no-sites page redirects to the GHG dashboard regardless of feature state, while `/` uses the feature-aware landing URL. `src/app/no-assign/page.tsx:58`, `src/app/page.tsx:33`.
- **KEEP**: `/login` no longer signs out on load when a valid session exists (it goes to `/`); it clears local state and signs out only when no session is found, so other tabs stay signed in. `src/app/(auth)/login/LoginForm.tsx:23`, `src/app/(auth)/login/layout.tsx:38`.
- **DECIDE**: name change writes twice (the route, then the auth client's update-user). `src/app/admin/user/setting/ChangeName.tsx:41`.
- **DECIDE**: the client layout does not sign out on an inactive status; sign-out happens only when `/login` loads. `src/components/layouts/UserLayout.tsx:143`.
- **DECIDE**: the user model's `userDetail` lookup (first user with a role) is in the module's inventory but no caller was found. `src/models/user-models/UserDetail.tsx:4`.
- Unused leftover: `logLoginAttempt` is defined but not called from the sign-in path; login_logs rows come only from the auth hook. `src/utils/login-logger.ts:12`, `src/lib/auth.ts:375`.

## Open questions

1. Do credential `account` rows of legacy users hold SHA-256 or bcrypt hashes? Data question; the code only rewrites `users.password`. `src/lib/auth.ts:129`–`src/lib/auth.ts:133`.
2. Does the auth service's reset-password write `account.password` only, leaving `users.password` stale? The settings route checks `users.password` first and falls back to the account row, which suggests it can drift. Library code not read. `src/app/api/(admin)/user/change-password/route.tsx:67`–`src/app/api/(admin)/user/change-password/route.tsx:74`.
3. Message texts for locales other than English (da, de, es, fi, fr) were not recorded; keys are the same files under `src/messages/<locale>/`. `src/messages/en/auth.json:1`.
4. `emailVerified` is mapped onto `active` but e-mail verification is not required, so the library does not refuse inactive users; the refusal happens only in layouts and the status poll. Is that intended? `src/lib/auth.ts:103`, `src/lib/auth.ts:462`.
5. Is any other path setting `banned`/`banExpires` on users? The columns exist but nothing here reads them. `src/models/user-models/AdminAccess.ts:76`.
6. The supplier role's sign-in lands at `/supplier`; its own account actions (password) live in the supplier portal, outside this module. `src/app/page.tsx:19`.

## Sources

`src/lib/auth.ts`, `src/lib/startImpersonation.ts`, `src/lib/impersonation/{readOnlyRoutes,writeAction}.ts`, `src/lib/admin-access/routes.ts`, `src/proxy.tsx`, `src/config.tsx:726`, `src/translate/index.ts`, `src/app/page.tsx`, `src/app/no-assign/{page,NoAssignClient}.tsx`, `src/app/(auth)/{login,choose-panel,reset-password}/**`, `src/app/(user)/user/setting/page.tsx`, `src/app/(user)/layout.tsx`, `src/app/admin/layout.tsx`, `src/app/admin/user/setting/*`, `src/app/api/(admin)/user/{change-name,change-password}/route.tsx`, `src/app/api/admin/{exit-impersonation,get-org-user}/route.ts`, `src/app/api/auth/**`, `src/models/user-models/{AuthUser,AdminAccess,UserDetail}.ts*`, `src/models/admin-models/OrgAccessRequests.ts`, `src/components/{DraggableImpersonateBadge,DropdownList}.tsx`, `src/components/layouts/{UserLayout,AdminLayout}.tsx`, `src/utils/login-logger.ts`.
