# Review: notifications.md

Reviewer: independent, fresh. Selection method: every distinct factual claim in Actors, Data, Operations and Edge cases was enumerated; the first 15 plus every claim touching an email send or an in-app insert were read at source in D:/esgtech-main-dev (read only). Plus a full grep of the source for every `SendMail(` call and every insert into `notifications` (src/ ; 13 email call sites, 6 in-app insert sites). No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|`createNotification`: UUID, UTC time, `ON DUPLICATE KEY UPDATE id = id`, read back, error text|src/lib/notifications/notificationRepository.ts:112-148|CONFIRMED|
|2|Unique key (user, org, dedupe key), indexes, NOT NULL columns|migrations/2026_08_create_notifications.sql:1-15|CONFIRMED|
|3|User list: limit default 20 clamp 1-50, 401, 400 for bad cursor, 500 otherwise|src/app/api/notifications/route.ts:11-54|CONFIRMED|
|4|User list ordering, limit+1, unread count, cursor shape|src/lib/notifications/notificationRepository.ts:150-190|CONFIRMED, cursor is raw DB text (added)|
|5|Unreadable `created_at` becomes 1970|src/lib/notifications/notificationRepository.ts:48-52, :68|CONTRADICTED: only a missing value does, a malformed one throws (fixed)|
|6|Mark read keeps first read time|src/lib/notifications/notificationRepository.ts:197-211|CONFIRMED|
|7|Clear deletes all of user's rows in the org|src/lib/notifications/notificationRepository.ts:214-222, src/app/api/notifications/route.ts:57-84|CONFIRMED|
|8|Failed BRSR rows always show "XLSM generation has failed."|src/lib/notifications/notificationRepository.ts:62-65|CONFIRMED|
|9|Admin inbox: 403 unless `super_admin` with `role_management.view`; pending counts|src/app/api/admin/notifications/route.ts:12-25|CONFIRMED, success messages added|
|10|Admin list: three types, left join, ISO cursor, unread admin-only|src/models/admin-models/AdminNotifications.ts:3, :31-88|CONFIRMED|
|11|Admin mark-read overwrites, returns `{id}`, no error handling|src/models/admin-models/AdminNotifications.ts:109-122, src/app/api/admin/notifications/[notificationId]/read/route.ts:9-16|CONFIRMED|
|12|Admin clear audits count|src/app/api/admin/notifications/route.ts:39-48|CONFIRMED|
|13|BRSR ready/failed producers, titles, dedupe keys, skip without requester|src/lib/brsr-xbrl/jobRepository.ts:92-137|CONFIRMED|
|14|Supplier producers: recipients undeleted `org_admin`, messages, URLs, dedupe keys, failures swallowed|src/lib/supplier-assessment/notify.ts:5-17, src/app/api/supplier-portal/assessments/[ref]/submit/route.ts:46-52, src/app/api/supplier-portal/actions/[ref]/respond/route.ts:66-72, src/app/api/supplier-portal/actions/[ref]/extension/route.ts:49-55|CONFIRMED|
|15|Change request notification: recipients active undeleted super admins, message, empty org, transaction|src/models/admin-models/ChangeRequests.ts:198-221|CONFIRMED|
|16|Access request notification, 1000 char cut|src/models/admin-models/OrgAccessRequests.ts:92-115|CONFIRMED|
|17|Organization change notification only when asked and when a field changed|src/models/admin-models/OrganizationAudit.ts:132, :143-171|CONFIRMED; spec edge "no duplicate-safe path" CONTRADICTED: this insert uses `onDuplicateKeyUpdate` (fixed)|
|18|`SendMail`: dev override, Mailtrap, `[TESTING]`, retry|src/utils/send-mail.tsx:85-225|CONFIRMED, retry also on 550 and simplified bodies (fixed)|
|19|`html` wins over named subjects; materiality subject branch|src/utils/send-mail.tsx:239, :389|CONFIRMED, branch is unreachable (every materiality mail passes `html`) (fixed)|
|20|Login Credentials body by role, password shown|src/utils/send-mail.tsx:244-278|CONFIRMED|
|21|Templated subjects: Contact Us, ESG Review merge fields; others custom HTML|src/utils/send-mail.tsx:279-297, :442-451|CONFIRMED|
|22|Failure thrown after logging; bodies logged|src/utils/send-mail.tsx:453-485|CONFIRMED|

## Email send and in-app insert coverage (source grep)

|Site|In spec before review|Action|
|---|---|---|
|`SendMail` at src/lib/auth.ts:173, organization insert :354, organization update :465, user insert :158, org-users insert :154, role-management :126 and :191, help insert :61, update_status :70, report insert :482, report organization insert :103, materiality emails.ts:115, supplier emails.ts:249|Subjects and content only; triggers and recipients deferred to `_platform/notifications.md`|Added a table of all 13 call sites with trigger, recipient, subject, failure and source|
|In-app inserts: jobRepository.ts:98, :122; notify.ts:14; ChangeRequests.ts:208; OrgAccessRequests.ts:102; OrganizationAudit.ts:146|All six present with trigger, recipients, dedupe key|CONFIRMED, listed again for completeness|

## Corrections applied to notifications.md

1. List rule 5: only a missing `created_at` becomes 1970; cursor holds raw DB text.
2. Edge case on duplicate-safe inserts: change and access request inserts are plain; organization change insert is duplicate-safe.
3. Send email rule 2: retry on 550 too, per-subject Mailtrap bodies, fallback `<subject> URL: <text>`.
4. Survey invitation built-in body: unreachable today; materiality mail passes its own `html`.
5. Added the complete email call-site table and the in-app insert site list.
6. Added admin success messages "Admin notifications retrieved" and "Admin notifications cleared".

## Residual gaps

- Content of the supplier and materiality mail bodies and their individual triggers remain in `_platform/notifications.md` (not re-read; per instructions not edited).
- Screen claims in src/components/notifications/* (bell, list, providers) and the 30 s refresh were not re-read.
- Time zone open question (UTC for user rows vs driver time for admin rows) needs database configuration, not source.

## main-dev update (d4a35ffd2)

Source now `D:/esgtech-maindev`. Drift list: 9 of 40 cited files.

Re-verified: `NotificationBell.tsx`, `NotificationList.tsx`, `AdminNotificationBell.tsx`, `NotificationsPageClient.tsx`, `ChangeRequestList.tsx`, `approvals/page.tsx`, `AdminLayout.tsx`: dark-mode classes only, line counts unchanged. `UserLayout.tsx`: the provider and bell moved because the KPI menu was rewritten; `AdminLayout.tsx:142` super-admin-only bell unchanged. `organization/update/route.tsx` login-credentials mail failure branch.

Changed: `UserLayout.tsx:578, :654, :743` to `:546, :622, :711`; `organization/update/route.tsx:465` to `:472`.

Removed or added: nothing. No notification trigger was added or removed on main-dev.

Gaps: the unchanged notification files were not re-read.

## M9 rebuild notes

- **Organization changes.** The spec says `admin.organization.changed` fires on create, update or delete by a non-Super Admin (`_platform/notifications.md`). In the code, an Admin's or Admin User's update and delete are always held (`organization/update/route.tsx`, `delete/route.tsx:19`), and approve runs the route inside the Super Admin's request (`ChangeRequests.ts:383`), so `notifySuperAdmins` is false there. Only a create by Admin or Admin User notifies (`organization/insert/route.tsx:310`).
- **No org.** Today's admin rows store the target organization as text in `org_id`, empty when there is none. The rebuild stores no org on a Super Admin's row (only platform scope reaches it) and the target in `about_org`; the admin list joins its name from there.
- **Fixes (wrong message or crash):** the admin list answers 400 "Invalid notification cursor" for a bad cursor, as the user list does; the cursor keeps microseconds; admin mark-read returns the row. Admin mark-read still sets the read time again, as today. A cursor whose date has no UTC value (for example `0001-01-01T00:00:00+05:00`) is 400 too, where today the query fails.
- **Limits.** The two routes read `limit` differently and both are kept: the user list takes JavaScript's `Number`, 20 when not finite, then floors into 1-50 (`notifications/route.ts:11-15`), so `0` is 1 and `Infinity` is 20; the admin list takes `Number(limit || 20) || 20` before the same floor and clamp (`admin/notifications/route.ts:19`, `AdminNotifications.ts:44`), so `0` is 20 and `Infinity` is 50.
- **Audit.** Marking read and clearing the user inbox write audit rows (ADR 0024 point 4), module `notifications`, hidden from the organization's Audit Logs. Admin mark-read is audited too, module `admin`.
- **Login as** follows the operation layer's read-only rule (A41): a logged-in-as session reads the client's inbox, and marks read or clears it only when its staff member is Super Admin or holds an active edit-access grant. Today's routes never check.

## M9 mail notes

- **Layout.** Every mail uses today's card (`send-mail.tsx`: logo header, heading, text, blue button, copyright footer) with the plain text beside it. The invitation replaces "Login Credentials" (ADR 0010): today's welcome heading and role wording ("admin account" for an org admin, "user account" otherwise), a "Set your password" button in place of the credentials box. The sign-in code, new with ADR 0010, shows the code in today's grey box. The reset and invitation cards add one muted line with the link lifetime ADR 0010 sets ("expires in 1 hour", "expires in 72 hours"), as their plain text already does. Today's org update sends the new admin no role, so the mail says "user account"; the rebuild says "admin account" for an org admin wherever the invite comes from (wrong message).
- **Failed sends.** Today's create routes catch a failed send and keep the change, with a different reply. The rebuild sends as the last step of the operation and answers `mailSent: false`, and the screen shows today's reply with "invitation email" in place of "login credentials email": "Organization created successfully, but failed to send the invitation email.", "User created successfully, but failed to send the invitation email.", "Platform user created, but failed to send the invitation email.", and "Admin access given, but failed to send the email." as today. A failed send after an org update is ignored, as today (`organization/update/route.tsx:470-480`). Resending an invitation (new with ADR 0010) does nothing but send, so a failure answers 502 "Failed to send the invitation email." and the earlier link keeps working. Approving a held "Add user" answers with the replayed route's message today (`ChangeRequests.ts:422`), so the approval screen shows the same "…but failed to send…" text.
- **Reset and code mails.** Today a failed reset send shows "Failed to send reset email", but only for an address that has an account, which tells who has one. The rebuild logs the failure and gives the usual reply (ADR 0010: a reply never reveals whether the email exists).
- **Not carried over.** The dev-only recipient override and the "[TESTING]" subject prefix: local mail goes to Mailpit.
