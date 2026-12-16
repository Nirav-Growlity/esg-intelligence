# Review: sites.md

Method: independent reviewer, not the writer. I numbered 40 source-checkable claims in the spec and drew 15 with `seq 1 40 | shuf -n 15 --random-source=<(yes 20261107)`. Seed 20261107, draw 5 7 8 14 18 22 23 24 27 29 32 34 37 38 39. I then read every route, model, screen and dialog the spec cites, so extra findings from outside the draw are listed separately. All paths relative to D:/esgtech-main-dev. No live requests.

## 15 drawn claims

| # | Claim | Citation | Verdict |
|---|---|---|---|
| 5 | Field rules: site_code 5 to 25, name 3 to 50, address 10 to 100, landmark 2 to 100, city 3 to 50, country, zip_code and type required, state and about optional | src/app/admin/organization/[sites]/Validation.tsx:8 to :32 | Confirmed. Missing: the exact messages and the fallback order, now added |
| 7 | Create denies only raw names super_admin, admin, admin_user when no staff context | src/app/api/(admin)/site/insert/route.tsx:19 | Confirmed |
| 8 | Create: limit check runs before the approval hold, 400 "Please upgrade to add more." | src/app/api/(admin)/site/insert/route.tsx:56, :66, :76 | Confirmed |
| 14 | Delete: zero or non-numeric org or site id gives 400 "Invalid organization or site ID" | src/app/api/(admin)/site/delete/route.tsx:34 | Confirmed |
| 18 | Site token resolves only for a live site in the caller's org, 403 when a non-admin lacks the id, 404 otherwise | src/utils/site-token-resolver.ts:34, :47, :72 | Confirmed. Messages added |
| 22 | Completion % = distinct answered ques_code over questions rows of the scope, zero when no match | src/models/organization-models/GetSites.tsx:44, :45, :78 | Corrected. Zero only when the site has no answered code for the scope. If answers exist but `questions` has no row for that scope key the division is by 0 and the value is Infinity (`GetSites.tsx:73`, `GetSites.tsx:80`) |
| 23 | Scope emission sums approved, non-deleted entries plus ghg_protocol_entries for month and year, by site and scope key | src/models/organization-models/GetSites.tsx:31 to :43 | Confirmed |
| 24 | /sites redirects to current month and year when both are missing or the pair is a future period | src/app/(user)/sites/page.tsx:21, src/utils/date-boundary-validator.ts:18 | Confirmed. Missing: year without month keeps the current month number (`page.tsx:26`) |
| 27 | /lock-sites: org_admin, not impersonated, with org; otherwise `/`, no session `/login` | src/app/lock-sites/page.tsx:14, :18 | Confirmed. Missing: an org row that is missing or deleted goes to `/login` (`page.tsx:28`) |
| 29 | User layout sends no-assignment to /no-assign, none live to /site-locked or /no-assign | src/app/(user)/layout.tsx:49, :72 | Confirmed |
| 32 | Non-Super staff hold: 202 "Sent to Super Admin for approval", 409 when a change waits, notify Super Admins | src/models/admin-models/ChangeRequests.ts:123, :160, :206, :227, :235 | Confirmed. Notification and audit fields added |
| 34 | Redis key `esg_report:org_<org>:site_<site>:<year>:<FY|CY>`, 30 day TTL | src/lib/cache/site-snapshot-cache.ts:47, :91 | Confirmed |
| 37 | Generated-report list and report site detail exclude is_deleted = 2 | src/models/esg-report-models/GetGeneratedReportList.tsx:42, src/models/site-models/GetReportSiteDetail.tsx:12 | Confirmed |
| 38 | Org user form needs at least one site | src/app/api/(user)/org-users/insert/route.tsx:27 | Corrected citation. Line 27 is the role check ("Invalid role specified."). The site check is `route.tsx:35` with message "At least one site must be assigned to the user." |
| 39 | Held delete may proceed for an already locked or deleted site (open question 3) | src/lib/admin-approvals/changeTypes.ts:89, src/models/admin-models/ChangeRequests.ts:131 | Answered. The hold loads sites with is_deleted 0 or 2. A locked site is accepted. A deleted site (1) returns 404 "Record not found". Open question closed |

Checked: 15 drawn.

## Further claims verified outside the draw

- Confirmed: unlock order and messages (`src/app/api/(admin)/site/unlock/route.tsx:25` to `:77`), lock transaction and org-admin exact-limit rule (`lock/route.tsx:74` to `:78`), delete cascade and post-commit rebuild (`delete/route.tsx:79` to `:209`), site filter (`src/utils/site-filter.ts:5` to `:11`), lock plugin table list (`src/lib/site-lock/plugin.ts:33` to `:51`), proxy self-service regexes (`src/proxy.tsx:57`, `:59`), J15 refresh (`src/lib/site-lock/refreshOrgRollups.ts:9` to `:47`), J41/J42 (`package.json:36`, `:37`), delete dialog gate (`src/app/admin/organization/[sites]/DeleteSite.tsx:76`).
- Corrected: type values. The create dialog stores the display name (`CreateSite.tsx:271` stores `e.name`, list `Config.type` at `src/config.tsx:4` to `:12`), so stored values are "Head Quarter", "Factory", "R&D / Analytical Lab" and so on, not the snake case keys.
- Corrected: edit and delete buttons "disabled while a change request is pending". Source disables delete (`SitesList.tsx:487`) and lock (`SitesList.tsx:467`); edit has no disabled state (`SitesList.tsx:396`).
- Corrected: "Maker-checker pending counts use their own not-locked predicate" (`src/lib/maker-checker/setting.ts:46`). The predicate guards turning maker-checker off (`setting.ts:87`) and the approve-all on switching on (`setting.ts:33`); it is not a pending count.
- Missing behavior found: editing a site through the edit dialog sends no `facility_area_sqm` (`src/app/(user)/sites/UpdateSite.tsx:82` to `:94`), and the route writes null for a missing value (`update/route.tsx:50`), so every edit clears the area.
- Missing behavior found: the edit dialog shows "Something went wrong" for any response whose data is not `true`, including the 202 hold, "Nothing was changed." and 404 (`UpdateSite.tsx:96` to `:100`). Create and delete show the server message for a hold.
- Missing behavior found: no in-app caller of GET `/api/site/get` or POST `/api/site/update-facility-area`. The intensity dashboard saves the area through `/api/org-intensity-metrics/*` (`src/app/(user)/setting/OrgIntensityMetricsDashboard.tsx:232`). Readers of `sites.facility_area_sqm` remain (`src/app/(user)/ESG_Data_Management/Esg_data_Assesmnent_form/EsgFormEngine.tsx:430`).
- Open question 1 closed from `src/translate/index.ts:171` to `:176`.

## Corrections applied to sites.md

- Added validation messages (keys, fallback text, behavior of empty versus missing), create, edit, delete, lock and unlock dialog contents with every button, toast and error string, lock-sites and site-locked page texts and mail subjects.
- Fixed the type values, pending-button states, maker-checker predicate description, org-user citation, scope-3 column layout by `scope_3_selection`, and `/sites` year-only rule.
- Added success texts, delete audit summary, hold notification and audit fields, and approval replay handler map.
- Added completion divide-by-zero, facility area wipe on edit, edit toast, unused endpoints, first-org-admin selection and literal-key quirks.
- Closed open questions 1 and 3. Added new ones for FY-style year, the literal "Contact Growlity to unlock" key and settings-namespace texts.

## Residual gaps

- Texts shown from `settings` and `common` namespaces are the code defaults; their en values in `src/messages/en/settings.json` were checked only for `siteDeletedSuccess` (`settings.json:115`).
- Approval apply path (replay of the stored request) belongs to the admin approvals spec and was not traced.
- `users.site_ids` rewrite on delete or lock still not found (open question 2).


## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev` (origin/main-dev). Drift list `tmp/drift/sites.md` (13 files).

**Re-verified:** every claim citing the 13 listed files. `CreateSite`, `DeleteSite`, `LockSite`, `UpdateSite`, `SitesList`, `LockSitesClient`, `SiteLockedClient` and `OrgIntensityMetricsDashboard` differ only in styling classes (normalized diff empty), so their copy and citations stand. No site routes, `site-lock` files or site models changed.

**Behaviour changed:**
- Unlock with approvals off now also deletes that site's `esg_site_snapshots` when an ESG answer became approved (`src/lib/maker-checker/setting.ts:51-62`); the unlock route's own org-rollup delete and rebuild are unchanged (`site/unlock/route.tsx:87-113`).
- Switching approvals on deletes all the organization's snapshots when an ESG answer was newly approved (`setting.ts:32-35`); documented in the maker-checker bullet.
- The proxy decides "login as" from the session user's `is_impersonate` flag instead of `session.session.impersonatedBy` (`src/proxy.tsx:49-52`); the self-service route gate (57-65) is unchanged.
- `site-snapshot-cache.ts` only lost its `console.log` lines.

**Line numbers fixed:** `(user)/layout.tsx` -1 (45, 48, 71, 87, 103); `site-snapshot-cache.ts` (47, 90, 118, 139); `setting.ts` (33, 45, 47, 51, 55, 92); `EsgFormEngine.tsx` facility-area read now 440 (the file gained a reporting-currency block around lines 545-575 that this module does not use).

**Removed:** none. **Added:** the snapshot behaviour above and one DECIDE edge case. **Gaps:** `/api/site/get` and `/api/site/update-facility-area` still have no caller in `src`; `users.site_ids` rewrite on delete or lock still not found; approval apply path stays with the approvals spec.


## Rebuild notes (M2)

- The lock count message is `Select exactly N site` with an `s` only when N is not 1 (`site/lock/route.tsx:77`, and `site-lock.db.test.ts:157` expects "Select exactly 1 site to lock"). The spec's "site(s)" is shorthand; the rebuild follows the code.
- Country and state are stored as ISO codes chosen from lists (ADR 0012), which overrides today's free text.
- Org-side create, edit and delete are limited to the org admin, or an owner or manager while the org has no org admin (the rule for editing the org profile). Today the routes refuse only named staff roles and the list lets any role edit when no org admin exists (`SitesList.tsx:136`); `_platform/auth-and-permissions.md` marks that FIX.
- The settings badge counts the org's live sites; today's counts the listed rows, so a manager saw only their assigned sites counted against the org-wide limit (a wrong display, AGENTS.md exception 2).
- Setting the facility area writes an audit row (AGENTS.md: every write is audited).
- The edit dialog shows the server's message for a refused save instead of "Something went wrong" (sites.md FIX, a wrong message).

## Corrections found while building M7

- **Site list emissions move onto the totals engine (A9, A10; ADR 0019).** Today `GetSites.tsx:31` sums `emission` per scope key over `entries` and `ghg_protocol_entries`. The rebuild takes each site's figures for the month from `ghg.totals.engine`, the dashboard and report path, so the list gives the same numbers as the dashboard:
  - Q19 is in no scope: it no longer adds to the Scope 2 emission (`GetReportSummary.tsx:406-416`, `GetGHGDashboardData.ts:222`). It still counts as an answered Scope 2 question in completion, which counts distinct codes as today.
  - "3-ghg" emission is GHG Protocol Scope 3 by the lowest-method rule per category and site-month (`ghgProtocolServerCalculator.ts:35-57`), not the plain sum of every method's rows.
  - Rows are counted as today: undeleted rows of live sites, approved only while maker-checker is on (`approvedSql`, `predicate.ts:6-18`); skipped rows add nothing to emission but count as answered.
- C1 to C15 rows now share `ghg_entry` with scope "3-ghg" (ADR 0019). Completion and emission tell them apart by code (C*), not by scope; "3-ghg completion" is the number of distinct categories with a counted row, out of 15, as today's `COUNT(DISTINCT ques_code)` over `ghg_protocol_entries`.
- Tests: `tests/test_site_summary_totals.py` (Q19, the lowest-method rule, approval and lock transitions, the list endpoint); `tests/test_sites_access.py` needed no change, since its rows hold one method and no Q19.
