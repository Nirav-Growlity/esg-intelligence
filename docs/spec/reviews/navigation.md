# Review: navigation.md

Reviewer: independent, fresh. Selection method: every distinct claim in the spec was enumerated in document order and the first 15 read at source in D:/esgtech-main-dev (read only); 16-18 are extras found while looking for omissions. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|Admin layout: anonymous to login, impersonated ends impersonation, staff admitted, others home|src/app/admin/layout.tsx:13-33|CONFIRMED|
|2|Dashboard APIs need dashboard.view|src/lib/admin-access/routes.ts:14|CONFIRMED|
|3|First value of repeated params|src/app/admin/dashboard/page.tsx:12-15|CONFIRMED|
|4|Page and size parse, fallbacks 1 and 10, cap 100|page.tsx:6-8,17-20,64-74|CONFIRMED|
|5|Dates need real YYYY-MM-DD|page.tsx:22-37|CONFIRMED|
|6|Default UTC month start to today when neither supplied|page.tsx:45-53,75-81|CONFIRMED|
|7|Explicit filter: invalid/omitted bounds open|page.tsx:76-81|CONFIRMED|
|8|Reversed valid dates discard both|page.tsx:82-87|CONFIRMED|
|9|Final day included via exclusive next day|page.tsx:97, GetRecentCreatedDetail.tsx:186-191|CONFIRMED|
|10|Latest five orgs, ten sites|GetRecentCreatedDetail.tsx:104,122|CONFIRMED, deleted-org site case missing (fixed)|
|11|Ten non-supplier users excluding admins without org|GetRecentCreatedDetail.tsx:138-150|CONFIRMED|
|12|Login sort newest then highest id|GetRecentCreatedDetail.tsx:195-196|CONFIRMED|
|13|Counts: orgs, sites, non-supplier users undeleted; all ESG rows|src/models/admin-models/GetTotalDetail.tsx:70-73|CONFIRMED|
|14|DEFRA sum: approved, undeleted, not Q19, scopes 1-3|GetTotalDetail.tsx:80-93|CONFIRMED, approval rule not stated (fixed)|
|15|Protocol = scope 1+2 + processed protocol scope 3, absent methodology Default|GetTotalDetail.tsx:95-123|CONFIRMED; example 12 and 15 re-derived|
|16|Excel sheets and headers for four exports|src/app/admin/dashboard/Dashboard.tsx:204-290|CONFIRMED|
|17|Export failure text|Dashboard.tsx:218|CONFIRMED, endpoint rules missing (fixed)|
|18|Bare /admin shows "Admin"; error screen "Go To Home" to /|src/app/admin/page.tsx:4, src/app/(pages)/error-screen/page.tsx:20-24|CONFIRMED|

## Corrections applied to navigation.md

1. Recent records: sites of deleted organizations still listed; login rows include deleted users; page clamped to last page (GetRecentCreatedDetail.tsx:108-111,160,165-168).
2. Calculations: approved-only rule and undeleted protocol rows added; example scopes made explicit.
3. Screens: title, five cards, GHG switch default DEFRA, client-side range error and reset behavior.
4. Exports: login export endpoint permission, validations and messages, unpaged rows, name/email/IP fallbacks, "(Deleted)" suffix, True/False active.

## Residual gaps

- Coming-soon renders only an image; no text claim to verify.
- Admin AdminLayout menu and per-page permission for /admin/dashboard not re-read (page itself has no dashboard.view check, only layout admission).
- Spec open question on user count unchanged.

## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev`. Drift list: 1 of 10 cited files changed, `src/app/admin/dashboard/Dashboard.tsx` (8 lines replaced one for one, dark-mode colour classes only; `git diff --numstat 344299c81 origin/main-dev` shows 8 added, 8 removed). The components `DashboardCard.tsx` and `DashboardTable.tsx` also changed but are not cited and carry no rule.

Re-verified against main-dev: the card titles and values (`Dashboard.tsx:295`-`:314`), the From/To validation message and reset (`:153`-`:176`), the four export sheets and their headers (`:204`, `:235`, `:255`, `:275`, `:278`), "Not detected", "Unknown user", "(Deleted)", "Unknown email" and True/False (`:45`-`:57`, `:284`), and the export failure message (`:218`). The other nine cited files are unchanged on main-dev, so their cites stand.

Changed: nothing. Removed: nothing. Added: nothing. No new files in the admin dashboard, pages or admin-models directories beyond the styled components above.

Gaps: unchanged from the first review (per-page permission for `/admin/dashboard` still rests on the layout admission; user-count open question stays open).

## M9 build notes

The staff landing is rebuilt at `/admin/dashboard` (A7). Differences from today:

- **GHG total.** The card counts the A9/A10 row set (`ghg.totals.rows.counted_everywhere`, the per-org `counted_entries` rule over every undeleted org) through the totals engine, so it agrees with every org's dashboard and reports. Today's raw SQL counts rows of locked sites and of deleted orgs; the rebuild leaves both out. A deleted org's sites are already `deleted` after its delete operation, so the org filter only guards imported data. Two smaller differences follow from the engine: a protocol row whose `methodology` is JSON `null` or `""` groups with Default (today `COALESCE(JSON_UNQUOTE(...), 'Default')` keeps them as `"null"` and `""`), and the sums are exact `Decimal` where today adds JS floats.
- **No ESG card.** The first release is GHG only, so Total ESG Report is not shown.
- **Landing.** Staff land on `/admin`, which opens the dashboard for anyone with `dashboard.view`. Staff without it open their first allowed section, where today `/admin/dashboard` sends them to access denied.
- **Formats.** Dates show in the reader's locale and time zone (medium date) on screen and in the four files, where today prints `9 - December - 2026` from the browser's local day. Counts and the GHG figure use the reader's locale (two decimals, sign kept) where today the GHG figure is always `en-IN`, and switches to exponent notation from 1e21, which the rebuild doesn't.
- **Wording.** The login table's column reads "IP Address", as today's file does (today's screen says "Ip Address"). Each table has an "Excel" button in place of today's one-option "Select Export Type" list. An empty table says "No Record Found" where today shows an empty body.
- **Login reads.** The page is a new paged route, `GET /api/v1/dashboard/staff/logins`: the screen parses the URL as today (`lib/staff-dashboard.ts`), so the route can be strict (a page size over 100 is 422). The export route keeps today's 400 messages. "Unknown email" cannot happen: every sign-in log row has its user (the user foreign key cascades).
- **URL.** The filter keys are `page`, `pageSize`, `from` and `to` (today `login_page`, `login_page_size`, `login_from`, `login_to`), so a link saved from today's app opens on the default month.
- **Excel buttons** on the three recent tables are disabled while the data loads or after it failed to load; a failed file shows "Something went wrong" (today's three have no error handling).
- **Index.** `audit_login_log` gets a `(-created_at, -id)` index for the date range, the count and the order.
