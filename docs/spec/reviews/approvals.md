# Review: approvals.md

Reviewer: independent (not the writer). Source root `D:/esgtech-main-dev/`. No live requests, no secrets read, source untouched.

## Selection method
40 distinct factual claims in the original spec were numbered in document order (actors 1-5, data 6-7, status on write 8-12, GHG list 13-15, GHG decide 16-19, ESG list 20-21, ESG detail 22, ESG decide 23-28, maker-checker switch 29-31, read visibility 32, change requests 33-39, pending-review screen 40). Python `random.seed(20261212); random.sample(range(1, 41), 15)` gave claims 1, 6, 7, 8, 9, 11, 12, 15, 16, 18, 19, 20, 24, 30, 32. Each was read at its source line and checked against behavior.

## Checked claims (15)
| # | Claim | Citation read | Verdict |
|---|---|---|---|
| 1 | Org admin only for queues, detail and decisions; others get "Unauthorized" 403 | `src/app/api/approvals/ghg-emissions/route.ts:210-212`, `src/app/api/approvals/ghg-emissions/decision/route.ts:36-38`, `src/app/api/approvals/esg-data-management/route.ts:25-27`, `src/app/api/approvals/esg-data-management/decision/route.ts:40-42`, `src/app/api/approvals/esg-data-management/[packetId]/route.ts:17-19` | Confirmed. Citations were abbreviated (`.../decision/route.ts`), now expanded. |
| 6 | Governed tables are `entries`, `ghg_protocol_entries`, `esg_data_management_question_values` | `src/lib/maker-checker/registry.ts:5-12` | Confirmed. ESG table reaches org through `esg_data_management_submissions` (added). |
| 7 | Flag is `organizations.maker_checker_enabled`, enabled only when value is 1 | `src/lib/maker-checker/setting.ts:9-14` | Confirmed. |
| 8 | GHG update: unchanged save of approved entry keeps approval | `src/app/api/assessment/v2/update/route.ts:227-250` | Confirmed but incomplete. "Unchanged" was undefined: it compares answers (non-file fields), emission, emission factor and file upload/removal (`:229-234`). Added. |
| 9 | ESG save: unchanged approved packet keeps status, rejected resaved goes to review | `src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:373-402` | Confirmed. Missed: with maker-checker on, workforce reset and applicability cascade are deferred to approval (`:422-423`, `:489-490`). Added. |
| 11 | ESG lock message while packet is in review | `src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:323-325` | Confirmed; applies only when maker-checker is on (`:323`). |
| 12 | Revision token = first 16 hex of sha256(`values_json:status`) | `src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:55-60` | Confirmed. Missing fallbacks added: `"v0_empty"` when no values, status `"none"` when null. |
| 15 | GHG queue sorted year, month, site, scope, question | `src/app/api/approvals/ghg-emissions/route.ts:307-313` | Correction: directions were missing. Year desc, month desc, site name asc, scope asc, question code asc. |
| 16 | GHG decision body schema | `src/app/api/approvals/ghg-emissions/decision/route.ts:12-20` | Confirmed. |
| 18 | GHG per-row 404/403/409 checks and messages | `src/app/api/approvals/ghg-emissions/decision/route.ts:92-121` | Confirmed. Also site must be live in the org (`:99-107`), not only allowed. |
| 19 | Approve/reject field writes | `src/app/api/approvals/ghg-emissions/decision/route.ts:123-131` | Confirmed. |
| 20 | ESG list inputs and "messages mirror GHG" | `src/app/api/approvals/esg-data-management/route.ts:35-79` | Correction: ESG has no "Site not found." 404. A site outside access gives "You do not have access to this site." 403 (`:77-79`); an unknown site returns an empty list. Pillar/category only check integer. Response also has `total`, `page`, `limit` (`:117-128`). |
| 24 | ESG per-row stale checks | `src/app/api/approvals/esg-data-management/decision/route.ts:166-176` | Confirmed. |
| 30 | Turn-off blocked message | `src/lib/maker-checker/setting.ts:96-99` | Confirmed. Missing: the organization update route returns it as HTTP 409 (`src/app/api/(admin)/organization/update/route.tsx:500-502`). Added. |
| 32 | Normal reads return only approved rows via Kysely plugin | `src/lib/maker-checker/plugin.ts:31-52`, `src/lib/maker-checker/predicate.ts:11-17` | Confirmed. Applies to SELECT queries only; joined governed tables are filtered in the ON clause (`plugin.ts:45-49`). Added. |

Result: 15 of 15 checked; 12 confirmed as written, 3 needed correction (15, 20, 30) and 3 were confirmed but incomplete (8, 9, 12).

## Further corrections found while comparing with sources and `inventory.md`
1. Abbreviated citations (`.../decision/route.ts`, `update/route.ts`, `SaveESG...tsx`, `ChangeRequests.ts`, `PendingReviewSummary.ts` with no directory, `GhgApprovalQueue.tsx`, `PendingReviewView.tsx`) replaced with full relative paths. `PendingReviewSummary.ts` is `src/models/approval-models/PendingReviewSummary.ts`, not under `src/app/(user)/approval/pending-review/`.
2. Pending-review badge copy was wrong: "{n} entries" is actually "{n} entries in review" (singular "1 entry in review"), `src/messages/en/ghg.json:1255`. Column headings, empty state and off message were not transcribed (`src/messages/en/ghg.json:1251-1268`).
3. Non-org-admin redirect for the ESG tab goes to `/ESG_Data_Management/sites`, not `/sites` (`src/app/(user)/approval/pending-review/page.tsx:34`).
4. GHG queue Scope filter defaults to "Scope 1", not all scopes (`src/app/(user)/approval/ghg-emission/GhgApprovalQueue.tsx:138`).
5. GHG success toast differs from API text: toast "Selected GHG entries approved." / "Selected GHG entries rejected." (`src/messages/en/ghg.json:1361-1362`) vs API "GHG entries approved." ESG toast uses the API text.
6. ESG decision result also returns `corporateAnswersReset` (`src/app/api/approvals/esg-data-management/decision/route.ts:357`), which the screen uses to show the warning toast (`src/app/(user)/approval/esg-data-management/EsgApprovalQueue.tsx:209-211`).
7. Turning maker-checker on is not blocked when the same request supplies `admin_name` and `admin_email` (`src/app/api/(admin)/organization/update/route.tsx:214-215`); the org-admin check also applies only on an off-to-on change and counts non-deleted `org_admin` users.
8. Site-unlock catch-up runs only while the flag is off; it deletes the site's rejected rows and approves its review rows (`src/lib/maker-checker/setting.ts:50-59`). "Catches up" was vague.
9. Change requests: the one-open-request check applies only to types with a target record (`src/models/admin-models/ChangeRequests.ts:159-168`); rejecting also deletes the held logo (`:363`); no notification goes to the requester on a decision (only types `admin.organization.changed`, `admin.change.requested`, `admin.org_access.requested` exist for admin notifications, `src/models/admin-models/AdminNotifications.ts:3`).
10. "FIX candidate" edge case about `approved_at` and comment was not a real defect: both decision routes always overwrite the comment with the reason (`ghg-emissions/decision/route.ts:130`, `esg-data-management/decision/route.ts:194`). Replaced.
11. Role matrix cross-check against `_platform/auth-and-permissions.md:101`: consistent (org admin only decides, reason required, flag required).

## Open questions closed
- Dialog and toast copy: transcribed (`src/messages/en/ghg.json:1290-1381`, `src/messages/en/esg.json:240-300`).
- Access requests: fully traced (`src/app/api/admin/org-access-requests/route.ts`, `.../[id]/decision/route.ts`, `.../[id]/cancel/route.ts`, `src/models/admin-models/OrgAccessRequests.ts`, `src/app/admin/approvals/AccessRequestReview.tsx`, `src/app/admin/access-requests/AccessRequests.tsx`).
- `PendingApprovalsCount` and notification bell: traced (`src/components/notifications/PendingApprovalsCount.tsx`, `AdminNotificationsProvider.tsx`, `src/app/api/admin/notifications/route.ts`).
- KPI monitoring: not governed itself; it reads source approval status and returns a pending note (`src/app/(kpi)/kpi-monitoring/insert-data/actions.ts:1184-1216`).

## Residual gaps
- Non-English message files not transcribed (`src/messages/*/ghg.json`, `esg.json`, `common.json`).
- `src/models/admin-models/AdminNotifications.ts` list/clear logic and the read-only impersonation proxy guard (`READ_ONLY_MESSAGE` use) not traced.
- ESG detail preview and decision-history rendering inside `EsgApprovalQueue.tsx` only partly read.


## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev` (origin/main-dev). Drift list `tmp/drift/approvals.md` (16 files).

**Re-verified:** every claim citing the 16 listed files. UI files (`GhgApprovalQueue`, `EsgApprovalQueue`, `PendingReviewView`, `AccessRequests`, `AccessRequestReview`, `ChangeRequestList`, `admin/approvals/page`, `SitesList`, `ESG_Data_ManagementSiteList`, `AdminLayout`, `AdminNotificationBell`) differ only in styling classes, so copy and citations stand. The org-update route, `setting.ts`, `[packetId]/route.ts` and `SaveESG_Data_ManagementSubmission.tsx` changed in behaviour or line numbers.

**Maker-checker re-check (`src/lib/maker-checker/setting.ts`):**
- Turning approvals on: `approveAll` now returns whether any ESG answer changed; if so all `esg_site_snapshots` of the organization are deleted in the same transaction (`:32-35,64-85`). The org update route then clears the cache and rebuilds totals after commit (`update/route.tsx:449-453`).
- Unlocking a site with approvals off: same check, deleting only that site's snapshots (`:59-61`); the unlock route additionally clears the corporate snapshot and rebuilds totals (`site/unlock/route.tsx:87-113`).
- Turning approvals off is unchanged: blocked while anything is in review, rejected rows soft-deleted, no snapshot delete. Locked sites remain untouched.
- GHG rows approved by the switch do not trigger a snapshot delete (logged as a FIX candidate to confirm).

**Other changes:** ESG detail now renders the form with the packet's reporting currency (`[packetId]/route.ts:41-48`, `getReportingCurrency.ts`). The ESG save no longer supersedes manual KPI actuals (block removed), which shifted `SaveESG...tsx` citations by -4. The KPI insert-data action moved from `src/app/(kpi)/` to `src/app/(user)/kpi-monitoring/` (`actions.ts:1169-1210`); the "pending approval" outcome and notes are unchanged in meaning.

**Line numbers fixed:** `SaveESG...tsx` (265, 374, 105, 395, 369-399, 319-321, 418-419, 485-486, 592-606, 51-55), org update route (216-224, 507-509), `[packetId]/route.ts` (18-85), `setting.ts` (47, 51-62, 108-183).

**Removed:** the stale KPI path. **Added:** snapshot behaviour, reporting currency, two edge cases. **Gaps:** non-English message files, `AdminNotifications.ts` list/clear logic and the read-only proxy guard remain untraced; no new non-route files appeared in `src/lib/maker-checker` beyond tests.

## M6 build: staff change and edit-access requests

Read against `src/models/admin-models/ChangeRequests.ts`, `src/lib/admin-approvals/changeTypes.ts`, `src/models/admin-models/OrgAccessRequests.ts` and the admin routes that call `holdForApproval`. Clarifications the spec leaves out:

1. Where each route holds (the rebuild calls the hold at the same point): organization delete right after the permission check (`src/app/api/(admin)/organization/delete/route.tsx:19`); organization update after validation, the feature matrix, the logo checks and the "Add an org admin" check (`organization/update/route.tsx:282`); site create after the site-limit check (`site/insert/route.tsx:76`); site update after its own live-site lookup (`site/update/route.tsx:65`); site delete, lock and unlock before any site lookup (`site/delete/route.tsx:43`, `site/lock/route.tsx:48`, `site/unlock/route.tsx:41`), so the hold's own lookup (live or locked site, else 404 "Record not found") decides: a held delete of a locked site and a held lock of a locked site are both queued, and the lock then fails on approve; user create after the email, existing-org-admin and user-limit checks (`user/insert/route.tsx:102`); user update after the only-org-admin and must-be-active checks (`user/update/route.tsx:62`); user delete after "Organization Admin cannot be deleted" (`user/delete/route.tsx:48`).
2. The lock route holds only on the staff path: without `org_id` there is no admin context, so an org admin who also has a staff role locks without approval (`site/lock/route.tsx:32-34`).
3. "Nothing was changed." is skipped for every `.delete` type (users too), plus `site.lock` and `site.unlock` (`ChangeRequests.ts:137`).
4. The changed-since check on approve runs for every type with a record except `.delete` types, so lock and unlock are checked too (`ChangeRequests.ts:409`). It compares only the fields stored in `before`: for an update, the fields the request changes; for lock and unlock, the whole record (`ChangeRequests.ts:92-98`). A change to another field does not stop the approve.
5. Deciding an unknown id answers 409 "This request was already decided", not 404: both decisions select by id and decidable status (`ChangeRequests.ts:338-345`, `:385-392`).
6. An access request for a missing organization answers 409 (`org-access-requests/route.ts:55`), as the spec says; the rebuild keeps it.

Decisions in the rebuild (AGENTS.md exceptions 2 and the audit rule):

- An approve is one transaction: the applied operation runs in a savepoint inside the decision. Today's approve claims the request as `applying` and saves in separate transactions, so a cut-off approve could leave a request stuck (the 10-minute stale rule exists for that). The rebuild never writes `applying`; it keeps the status for migrated rows, which read as pending with "The last approve did not finish. Check the record before approving again." once stale and are decidable again.
- A failed approve also writes an audit row (`change_approve_failed`, module `admin`, no org). Today's code writes none; every write here is audited.
- The "Applied, but the approval could not be written to Admin Logs" path does not exist: the approval's audit row is written in the same transaction as the change.
- Validation messages keep today's 400 status ("A reason is required to reject", "Reason must be at least 10 characters", "Pick a valid duration"); a note or reason over 1000 characters uses zod 4's text, "Too big: expected string to have <=1000 characters".
- The held logo (`file_json`) and the notifications to Super Admins are not built yet (logo with M8 or M9, notifications with M9).
- An approve replays the whole form, as today's `fullForm` does (`src/models/admin-models/ChangeRequests.ts:101-111,415`): the requested changes are laid over every current value, the org admin's name, email, mobile and designation and the site's `facility_area_sqm` included. So an approved org update re-checks and rewrites the org admin's details even when the request never touched them, and fails with the field error when the stored ones no longer pass. An approved site update keeps `facility_area_sqm`, while the same edit saved directly by a Super Admin clears it, because the site dialog never sends it. Both kept as today.
