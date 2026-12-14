# Review: accounts.md

Reviewer: fresh independent reviewer. Date 2026-12-12. Source root `D:/esgtech-main-dev`. No live requests.

Selection method: spec lines 7-213 that carry a `src/` citation (113 lines), `shuf --random-source=<(yes 20261212) -n 15`. Selected spec lines: 18, 34, 47, 103, 104, 109, 110, 112, 116, 117, 118, 119, 120, 125, 134.

## Claims checked (15)

|#|Spec line|Claim|Citation read|Verdict|
|---|---|---|---|---|
|1|18|Impersonating staff: staff context dropped; writes blocked unless Super Admin or approved grant|`src/models/user-models/AdminAccess.ts:59`, `src/proxy.tsx:29`, `src/models/admin-models/OrgAccessRequests.ts:42`|Confirmed (`getAdminAccessContext` returns null when `isImpersonated`; `staffRole !== "super_admin"` and no active grant). "Staff context" was never defined in the spec; definition added from `AdminAccess.ts:64`-`:82`.|
|2|34|login_logs row per ordinary new session: user_id, device, browser, ip_address, ip_check|`src/lib/auth.ts:375`|Confirmed (`:375`-`:384`). Impersonation start/stop excluded (`:354`).|
|3|47|Login password minimum from config 8, message says 6, max 50|`src/app/(auth)/login/Validation.tsx:5`, `src/config.tsx:726`, `src/translate/index.ts:57`|Confirmed. Added: login validation uses the fixed English `translate` file while toasts use the `auth.login` message catalog.|
|4|103|Impersonated = impersonatedBy, or is_impersonate, or session row lookup|`src/models/user-models/AuthUser.ts:37`|Confirmed (`:37`-`:48`).|
|5|104|Proxy only checks cookie existence for `/dashboard`, `/sites`, `/report`, `/esg`|`src/proxy.tsx:190`-`:199`|Confirmed.|
|6|109|Name required, 3-50, messages|`src/app/admin/user/setting/Validation.tsx:8`|Confirmed (`:9`-`:11`; catalog `src/messages/en/settings.json:462`-`:464`).|
|7|110|Change-name: 401, update only caller row|`src/app/api/(admin)/user/change-name/route.tsx:13`, `:24`|Confirmed. 401 body has `data:false` (`:15`).|
|8|112|Change-name result text|`src/app/api/(admin)/user/change-name/route.tsx:40`|Confirmed server text. Missing: on success the client toasts its own catalog text "User Name Updated successfully" (`src/app/admin/user/setting/ChangeName.tsx:44`, `src/messages/en/settings.json:612`); on failure it passes `res.message` through the translator (`ChangeName.tsx:47`-`:51`). Added.|
|9|116|Form always sends its own user id|`src/app/admin/user/setting/ChangePassword.tsx:30`|Confirmed (`id: user ? user.id : ""`, `:33`; empty falls back to caller server side, `route.tsx:24`).|
|10|117|Current, new, confirmation inputs, confirmation client only|`src/app/admin/user/setting/Validation.tsx:17`-`:36`|Confirmed; `getBackendPasswordFormSchema` (`:40`-`:56`) omits confirmation.|
|11|118|Current password 1-50 though message says eight; new 8-50 plus rules|`src/app/admin/user/setting/Validation.tsx:22`, `:26`-`:34`|Confirmed. Confirmation mismatch text in this form is "Passwords must match" (`:34`, `settings.json:527`), unlike the reset page "Passwords do not match." (`src/translate/index.ts:205`). Added.|
|12|119|Ordered change-password rules|`src/app/api/(admin)/user/change-password/route.tsx:16`-`:132`|Confirmed. Missing: audit actor is the staff actor when the caller has a staff context, otherwise the user actor (`:83`-`:84`). Added.|
|13|120|Result messages, other sessions stay valid|`src/app/api/(admin)/user/change-password/route.tsx:134`-`:146`|Confirmed. Cache is invalidated (`:132`), not sessions.|
|14|125|Impersonation triggers|`src/app/admin/organization/OrganizationList.tsx:201`, `src/app/admin/access-requests/AccessRequests.tsx:68`|Confirmed (`startImpersonation(org_id)` / `(orgId)`).|
|15|134|Badge text, exit, collapse, per-tab state|`src/components/DraggableImpersonateBadge.tsx:159`-`:213`, `:38`|Confirmed (`company_name \|\| name`, sessionStorage `impersonate_badge_pos`). Exit also removes `active_impersonation` (`:188`).|

Also read and confirmed beyond the sample: `src/lib/auth.ts` (whole file), `src/app/page.tsx`, `src/app/(auth)/login/layout.tsx`, `src/app/(auth)/choose-panel/page.tsx`, `src/app/api/auth/session-status/route.ts`, `src/app/api/admin/get-org-user/route.ts`, `src/app/api/admin/exit-impersonation/route.ts`, `src/lib/impersonation/*`, `src/lib/admin-access/routes.ts`, `src/app/no-assign/*`, `src/app/(user)/layout.tsx:20`-`:114`, login, forgot and reset forms.

## Corrections applied

1. **Legacy hash upgrade (KEEP line)** overstated. The sign-in hook rewrites `users.password` only (`src/lib/auth.ts:129`-`:133`). The auth service verifies against the `account` credential row (`src/lib/auth.ts:509`-`:518`), which this code never rewrites, so if that row still holds SHA-256 the warning and rewrite repeat on every sign-in. Reworded; open question added.
2. **Staff context** was used throughout but never defined. Added: active, not deleted, has an admin role with a valid platform role key and the role is not inactive; Super Admin gets every permission; null while impersonating (`src/models/user-models/AdminAccess.ts:41`-`:82`).
3. **Sign-in does not check active or deleted.** The before hook only checks expiry (`src/lib/auth.ts:233`-`:262`); inactive or deleted users get a session, the success toast, then are bounced by layouts (`src/app/(user)/layout.tsx:41`). Added as rule and DECIDE.
4. **Remember me is honoured by the library**: `false` makes the session row expire in 1 day and the cookie a browser-session cookie (`node_modules/better-auth/dist/api/routes/sign-in.mjs:352`, `node_modules/better-auth/dist/db/internal-adapter.mjs:283`, `node_modules/better-auth/dist/cookies/index.mjs:173`). Open question 1 closed.
5. **Impersonating role-admin targets** is refused by the library unless the actor has `impersonate-admins`, granted to no role (`node_modules/better-auth/dist/plugins/admin/routes.mjs:587`-`:594`, `src/lib/auth.ts:88`, `:397`); `get-org-user` only returns `org_admin` targets so it never arises. Open question 2 closed.
6. **Original staff session** is kept: library stores its token in the `admin_session` cookie and creates a second session row for the target; stop restores it (`node_modules/better-auth/dist/plugins/admin/routes.mjs:596`-`:606`, `:630`-`:641`). Open question 3 closed.
7. **Message catalogs located** (`src/messages/<locale>/{auth,nav,settings}.json`, six locales da, de, en, es, fi, fr) and English texts added. Open question 4 closed.
8. **Change-name/password staff permission**: deliberately outside the staff boundary (`src/lib/admin-access/routes.ts:56`-`:57`). Open question 6 closed.
9. `get-org-user` error bodies and the client quirk that every non-success reply shows the "No active Org Admin" text (`src/lib/startImpersonation.ts:9`) added.
10. Sign-out and no-sites screen details, audit summary texts, choose-panel sub-labels, and login layout vs `/` staff test mismatch added.

## Residual gaps

- Whether credential `account` rows of legacy users hold SHA-256 or bcrypt (data, not code).
- Whether the library's reset-password writes `account.password` only, leaving `users.password` stale (`src/app/api/(admin)/user/change-password/route.tsx:67`-`:74` fallback suggests so); library file not read.
- Texts for locales other than English not recorded.

## main-dev update (d4a35ffd2)

Re-verified against D:/esgtech-maindev: all 13 drifted cited files. Style-only changes (dark-mode classes, no line shifts): `AccessRequests.tsx`, `OrganizationList.tsx`, `NoAssignClient.tsx`, `DraggableImpersonateBadge.tsx`, `DropdownList.tsx`, `AdminLayout.tsx`, `UserLayout.tsx` (its KPI menu change removes 32 lines but no cited line in this module; the 10-second status poll cites are unchanged).

Changed:
- Sign in page load (`LoginForm.tsx:23`): now reads the session first; a valid session sends the user to `/` with no sign-out; only a missing session clears locale, impersonation storage keys and signs out. The old DECIDE about the form ending a session is now a KEEP. Cites after the new effect moved by 8 lines (:49, :166, :171, :185, :196, :197).
- Session status (`session-status/route.ts`): reads the throwing `readAuthSession`, logs errors, and a failed session lookup now answers active instead of no_session (:7, :44).
- Session identity (`AuthUser.ts`): reader split into `readAuthSession` (:13) and the cached `getAuthSession` (:57); `isImpersonated` rule unchanged (:37).
- `writeAction.ts`: result type keeps an action's own type when it already allows a failure (:10-15). Proxy staff-context drop uses `is_impersonate` (:52). `(user)/layout.tsx` cites moved by one line; `proxy.tsx` cites after :144 moved by one.

Removed: the claim that opening `/login` ends any current session. Added: the same-origin redirect behaviour above.

Gaps: library code for reset-password and remember-me not re-read (unchanged); no new open questions.
