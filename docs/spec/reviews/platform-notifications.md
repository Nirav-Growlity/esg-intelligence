# Review: _platform/notifications.md

Reviewer: fresh independent reviewer. Source: D:/esgtech-main-dev (read only). No live requests.

## Selection method

The original spec held 35 atomic claims, numbered C1–C35 in document order (7 account-mail rows, 7 survey/supplier sentences, 7 supplier-table rows, 13 in-app bullet claims, 1 open question). Fifteen were drawn with `python random.Random(20261212).sample(range(1,36),15)`, giving C1, C6, C7, C16, C18, C19, C20, C21, C23, C25, C27, C29, C31, C34, C35.

## Claims checked (15)

| # | Claim | Citation | Verdict |
|---|---|---|---|
| C1 | Account email receives the reset URL under "Reset Password" | src/lib/auth.ts:172, src/lib/auth.ts:173 | Confirmed, incomplete. A request inside a 3-minute cooldown, or the losing one of two simultaneous requests, sends nothing and deletes its own token (src/lib/auth.ts:158, src/lib/auth.ts:167, src/lib/auth.ts:168). Older links are deleted only after the send succeeds (src/lib/auth.ts:178). Links expire after 300 s (src/lib/auth.ts:184). Added. |
| C6 | Entering review from in progress mails the configured address "ESG Review" with organization and site | src/app/api/(user)/esg/assessment/update_status/route.tsx:35, src/app/api/(user)/esg/assessment/update_status/route.tsx:70 | Partly wrong. The recipient is `mail_email`, which is also the sender address (route.tsx:71, src/utils/send-mail.tsx:79). The mail also carries the quarter and a link to `admin/organization/esg/<org_id>` (route.tsx:75, route.tsx:76, src/utils/send-mail.tsx:289, src/utils/send-mail.tsx:295). The send is not wrapped in try/catch, so a delivery failure happens after the status write (route.tsx:39, route.tsx:70). Corrected. |
| C7 | Site or consolidated report publication mails all active undeleted org users | src/app/api/(user)/esg/report/insert/route.tsx:471, src/app/api/(user)/esg/report/insert/route.tsx:482, src/app/api/(user)/esg/report/organization/insert/route.tsx:31, src/app/api/(user)/esg/report/organization/insert/route.tsx:103 | Confirmed, incomplete. Site publication catches and logs each failed recipient (insert/route.tsx:481, insert/route.tsx:491). Consolidated publication does not catch, only platform role "admin" may call it, the quarter field is today's date, and the PDF is requested fire-and-forget before mailing (organization/insert/route.tsx:16, organization/insert/route.tsx:83, organization/insert/route.tsx:99, organization/insert/route.tsx:101, organization/insert/route.tsx:108). Added. |
| C16 | Login issued: supplier, client and login details | src/lib/supplier-assessment/emails.ts:94 | Confirmed. Subject `emails.login.subject` with client; body names supplier, the username/temporary password block and first-login note (emails.ts:98, emails.ts:105, emails.ts:106, emails.ts:107). Triggers were missing: new supplier with a new login (src/app/api/supplier-assessment/suppliers/route.ts:43), bulk import (src/app/api/supplier-assessment/suppliers/bulk/route.ts:77) and resend-login with no earlier assessment (src/app/api/supplier-assessment/suppliers/[ref]/resend-login/route.ts:50). Added. |
| C18 | Reminder: outstanding request without original password or custom message | src/lib/supplier-assessment/emails.ts:137 | Confirmed (`Omit<RequestMail, "password" | "message">`). Recipients were missing: contacts of assessments in status invited or in_progress whose org supplier is not deleted (src/models/supplier-models/Campaigns.ts:232, src/models/supplier-models/Campaigns.ts:233; trigger src/app/api/supplier-assessment/campaigns/[ref]/remind/route.ts:25). Added. |
| C19 | Corrective actions assigned: code, text, severity, due date | src/lib/supplier-assessment/emails.ts:154 | Confirmed (emails.ts:161). Trigger and recipient added: src/app/api/supplier-assessment/assessments/[ref]/actions/route.ts:65, one mail to the assessment's supplier contact, waiting for text translation. |
| C20 | Action reopened: action and reopening note | src/lib/supplier-assessment/emails.ts:180 | Confirmed (emails.ts:191, emails.ts:193). Trigger added: src/app/api/supplier-assessment/actions/[ref]/reopen/route.ts:44. |
| C21 | Extension decision: approval or refusal and due date | src/lib/supplier-assessment/emails.ts:200 | Confirmed (emails.ts:201, emails.ts:213). The date is the due date after the decision (src/app/api/supplier-assessment/actions/[ref]/extension/route.ts:48). Trigger added (extension/route.ts:41). |
| C23 | Delivery errors are logged for in-app events | src/lib/supplier-assessment/notify.ts:15 | Confirmed (notify.ts:15, notify.ts:16). Also true for supplier mail (src/lib/supplier-assessment/emails.ts:252, emails.ts:253). |
| C25 | Super administrators receive "Approval needed" | src/models/admin-models/ChangeRequests.ts:202, src/models/admin-models/ChangeRequests.ts:213 | Confirmed. Active, undeleted super admins; type `admin.change.requested`; message "<name or email> (Admin or Admin User): <summary>"; org_id is empty text when no organization; dedupe key `admin-change:<id>` (ChangeRequests.ts:198, ChangeRequests.ts:201 to ChangeRequests.ts:217). Details added. |
| C27 | Org create/update/delete by a non-super administrator alerts super administrators | src/app/api/(admin)/organization/insert/route.tsx:310, src/app/api/(admin)/organization/update/route.tsx:439, src/app/api/(admin)/organization/delete/route.tsx:63 | Confirmed (`platformRole !== "super_admin"`). Type, title and dedupe key added (src/models/admin-models/OrganizationAudit.ts:151, OrganizationAudit.ts:152, OrganizationAudit.ts:143). |
| C29 | Notifications carry type, title, message, data and optional dedupe key scoped by recipient and organization | src/lib/notifications/notificationRepository.ts:119, src/lib/notifications/notificationRepository.ts:138; migrations/2026_08_create_notifications.sql:12 | Confirmed (unique key user_id, org_id, dedupe_key; duplicate insert returns the existing row, notificationRepository.ts:121, notificationRepository.ts:134 to notificationRepository.ts:143). The three admin notification types bypass this repository and insert directly (ChangeRequests.ts:207, OrgAccessRequests.ts:101, OrganizationAudit.ts:145). Added. |
| C31 | Lists return items in descending creation and ID order | src/lib/notifications/notificationRepository.ts:166 | Confirmed. Missing details added: default limit 20, clamp 1–50, invalid cursor answers 400, unauthorized 401 (src/app/api/notifications/route.ts:11, src/app/api/notifications/route.ts:14, src/app/api/notifications/route.ts:19, src/app/api/notifications/route.ts:44 to src/app/api/notifications/route.ts:52). |
| C34 | DECIDE whether emailing passwords should survive | src/app/api/(admin)/user/insert/route.tsx:158 | Confirmed. Aggravating fact added: the whole ZeptoMail request, including the HTML with the password, is written to the console log (src/utils/send-mail.tsx:453, src/utils/send-mail.tsx:454, src/utils/send-mail.tsx:248, src/utils/send-mail.tsx:265). Marked FIX. |
| C35 | Super administrators alerted are active and undeleted | src/models/admin-models/OrganizationAudit.ts:134 | Confirmed (OrganizationAudit.ts:138, OrganizationAudit.ts:139, OrganizationAudit.ts:140). |

Result: 15 checked; 9 confirmed with additions, 3 partly wrong or incomplete (C6, C7, C1), none wholly false. One further error found outside the sample: the super-admin feed (C32) also requires platform role super_admin, not only role_management.view (src/app/api/admin/notifications/route.ts:12, src/app/api/admin/notifications/route.ts:13).

## Corrections applied to the spec

1. Missing triggers, materiality: launch, adding stakeholders, reminder (pending or picked) and "resend new link" (rotates the token, sends an invitation kind).
2. Missing triggers, supplier: questionnaire send, reminder, add supplier (new login, linked existing, blocked sends nothing), bulk import (only when `send_logins`), resend login, actions, reopen, extension decision.
3. Recipient and language rules for supplier mail (saved portal language, English before one is chosen) and send-after-response.
4. Missing recipients: ESG Review goes to the sender address; consolidated report is platform-admin only; Contact Us uses `admin_email`.
5. Failure behavior per trigger (user messages changed, logged only, or unguarded).
6. Reset-password cooldown and expiry.
7. In-app: types, titles, dedupe keys (response and extension keys include a timestamp, so never deduplicate), recipient role for supplier events, BRSR skip when no requester, failed-message override.
8. Feeds: user feed endpoints (read, clear), admin feed restricted to super_admin, admin read quirk (overwrites `read_at`), clear audited.
9. New Delivery section: dev redirect, Mailtrap, retry, ZeptoMail template versus HTML, error on non-OK.

## Residual gaps

- Subject and body text of the five named ZeptoMail templates (Contact Us, ESG Review) live in the vendor dashboard, not source. Template keys are config names only (src/utils/send-mail.tsx:5 to src/utils/send-mail.tsx:11).
- The page at `/notifications` (src/app/(user)/notifications/page.tsx:3) was not reviewed here; owned by the screens spec.
- Whether the ESG Review failure surfaces an error to the user depends on the outer catch, not read.

## main-dev update (d4a35ffd2)

Source now `D:/esgtech-maindev`. Drift list: 1 of 43 cited files (`organization/update/route.tsx`).

Re-verified: the credentials mail and its logged-only failure, and the super-admin notification line. The route gained two imports and a block after commit that rebuilds snapshots when approvals are turned on; it sends no mail or notification.

Changed: cites `:463` to `:470`, `:471` to `:478`, `:439` to `:441`.

Removed or added: nothing.

Gaps: none new.
