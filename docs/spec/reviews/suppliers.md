# Review: suppliers.md

Method: independent reviewer (not the writer). Claims taken in document order, the first 20 distinct source-checkable claims that carried a citation or a testable rule (no random seed available). Each source was read at the cited lines and the actual behaviour compared. All paths relative to D:/esgtech-main-dev.

| # | Claim | Citation | Verdict |
|---|---|---|---|
| 1 | Client routes use `requireOrgAdmin`: 401 unauthorized, 403 `orgAdminOnly` for non-org_admin or no org id | src/lib/supplier-assessment/routeAuth.ts:31-37 | Confirmed |
| 2 | Growlity admin: GET needs `.view`, other methods `.manage`; list pages `.view`, import pages `.manage` | src/lib/admin-access/routes.ts:31-33; src/app/admin/supplier-assessment/*/page.tsx | Corrected: `questionnaires/builder` also needs `.manage`; list pages show write controls only with `canManage` |
| 3 | "Every plan except enterprise locks the module" | src/lib/feature-access/catalog.ts:264,279-282 | Wrong: the custom plan returns early (`:264`) with every key enabled except `text_translation`; only non-custom, non-enterprise plans lock the module |
| 4 | Route-to-section mapping for feature gating | src/lib/feature-access/routes.ts:90-104 | Confirmed; added which paths fall to the module key (`how-it-works`, `files`) |
| 5 | Sqids refs: kind tags 1-9, min length 8, decode must re-encode to itself | src/lib/supplier-assessment/refs.ts:6-34 | Confirmed |
| 6 | Portal layout redirects: no supplier → `/login`; no password or pending consent → welcome | src/app/(supplier)/supplier/(portal)/layout.tsx:9-15 | Confirmed |
| 7 | Levels 0/50/100 and `levelFor` thresholds 75/50; verdict→level map | src/lib/supplier-assessment/scoring.ts:8-20 | Confirmed |
| 8 | Bands, supplier categories, risk regex, due days 30/60/90 | src/lib/supplier-assessment/themes.ts:21-25,50-102 | Confirmed (16 categories) |
| 9 | Question max points, answer points, self percent with evidence cap, grid per-row cap | src/lib/supplier-assessment/scoring.ts:116-179 | Confirmed |
| 10 | Overall score, gaps, red flags, `meetsRequired`, `accuracy` | src/lib/supplier-assessment/scoring.ts:203-287 | Corrected: `meetsRequired` base differs by mode (self-levelled in auto, verdict-carrying in validated); unlevelled validated questions score 0, are not gaps but still raise red flags |
| 11 | `recalcScores` persists auto/validated scores, band and gaps by status | src/models/supplier-models/Assessments.ts:165-189 | Confirmed |
| 12 | Submit: missing = shown questions with max>0 not answered; stores weights; recalcs | src/models/supplier-models/Assessments.ts:292-310 | Confirmed |
| 13 | Approve needs `submitted`, `checkReviewDone`, then `closed` | src/models/supplier-models/Assessments.ts:142-148,360-375 | Confirmed |
| 14 | "Accept all" fills every empty verdict from self percent | src/models/supplier-models/Assessments.ts:336-357 | Confirmed; added exclusions (no answer row, hidden, null self percent) and that notes are untouched |
| 15 | Send actions rules, baseline score once, reviewed_at/by | src/models/supplier-models/Actions.ts:118-185 | Confirmed |
| 16 | Close/reopen/extension decision | src/models/supplier-models/Actions.ts:192-267 | Confirmed; added decline keeps date, status unchanged |
| 17 | Send questionnaire: `alreadyAnswering` when "an assessment exists that is not invited" | src/models/supplier-models/Campaigns.ts:37,84-100 | Corrected: only the same questionnaire and only in_progress/submitted/action_plan_sent (`closed` does not block) |
| 18 | C2/C3/C6 route paths `PATCH/DELETE suppliers`, `POST suppliers/resend-login`; C5 lookup by registration number | src/app/api/supplier-assessment/suppliers/[ref]/route.ts, .../[ref]/resend-login/route.ts, .../lookup/route.ts:9-16 | Wrong paths: all three live under `suppliers/[ref]`; lookup needs registration_no and country |
| 19 | Add supplier creates a supplier row and link only | src/app/api/supplier-assessment/suppliers/route.ts:21-46 | Incomplete: add also creates the login and sends the login or linked mail (or reports a blocked email) |
| 20 | Peer average needs ≥3 peers, same org and questionnaire, result statuses | src/models/supplier-models/SupplierPortal.ts:99-122 | Confirmed |
| 21 | Environment dashboard: org_admin only, latest submission per site+year+month, field keys, 2-decimal rounding | src/app/api/esg-dashboard/environmental/supplier-env/route.ts:18-20,90-104,159-229,349-350 | Confirmed; added only values >0 count, `year_type` affects corporate rows only, no-user branch has no status code |
| 22 | "A legacy JSON-blob table is also parsed" | src/app/api/esg-dashboard/environmental/supplier-env/route.ts:159-162,231-262 | Wrong: the field-key filter drops `supplier_screening_table`, so the branch is unreachable |
| 23 | Cron every 15 min, Bearer secret, 5 attempts, oldest 50 jobs older than 2 minutes | vercel.json:36-37; src/app/api/cron/supplier-translations/route.ts:5-18; src/lib/supplier-assessment/translation.ts:262,384-406 | Confirmed |
| 24 | Evidence limits, extensions, folder, signed 300 s, claim checks | src/models/supplier-models/Files.ts:8-52 | Confirmed; added stored content-type match and the empty answer row created by early evidence |

Checked: 24 (15 required). Not verified here: email wording and layout (`src/lib/supplier-assessment/emails.ts`, messages JSON), the client-side screens under `src/app/(user)/supplier-assessment/**` (dashboard, reviews, actions, send, campaigns) beyond what was already cited, the Excel question import details, audit helper internals, Questionnaires.ts ordering helpers.

## Corrections applied to suppliers.md
- Permissions: admin builder page needs `.manage`; list pages gate write controls by `canManage`; added line citations for each page guard.
- Plan gating: custom plan is not locked; section mapping and labels added.
- C1: login is created at add time with three outcomes (created, exists, blocked); global supplier name and city are not updated on link; email replacement rule and its source function.
- C2, C3, C6 route paths corrected to `suppliers/[ref]`; C5 lookup parameters and form behaviour; C4 per-row outcomes, login handling, audit rule and rollback behaviour.
- C7 `alreadyAnswering` scope; C14 note and level overwrite semantics; C14b exclusions; C19 and P10 extension rules (re-request after decline, one approval); P2 consent filtering; P4 type-specific storage.
- Calculations: `meetsRequired` and `accuracy` bases by mode; unlevelled validated questions; dashboard KPI formulas (spend covered, red flag suppliers, status counts, extras).
- Environment dashboard: full filter semantics, per-field rules, response shape, error branches; dead legacy parser.
- Question rules: complete follow-up error list, exact lock rule (scoring structure frozen, wording free), code numbering, copy-to-bank detail.
- Screens: portal requests, actions (with respond dialog), results, welcome and header described from source; admin side navigation, pillars and topics, question bank, standard questionnaires, builder, client questions, client question creation and imports described from source.
- Citations: every bare file name replaced by its full relative path (script-expanded), and function-name-only citations given line ranges.
- Added quirks Q16-Q19; revised Q13; closed the two open questions about admin screens and portal views.

## Residual gaps
- Shared components under `src/components/supplier-assessment/` (QuestionForm, QuestionnaireBuilder, QuestionCard, QuestionFilters, QuestionImport, AnswerView, ScoreRing, ThemeBars) not read; their exact field layout is unconfirmed.
- Client-side screens (reviews, send, campaigns, dashboard) were not re-read in this pass; their descriptions are as the writer left them.
- Open questions on `sa_campaigns.translations` writers, several logins per supplier, and the Excel dropdown lists remain.

## main-dev update (d4a35ffd2)

Source now `D:/esgtech-maindev`. Drift list: 3 of 48 cited files.

Re-verified: `ImportView.tsx:44` (error text classes only; import behaviour unchanged). `catalog.ts:114-123` supplier feature keys unchanged (the edits start at `:136`). `routes.ts` supplier mapping: `supplierSections` and `supplierFeature` still `:90-104`; API call now `:150`, page call now `:200`.

Changed: base-path sentence now names the main-dev snapshot; two route cites.

Removed or added: nothing. Supplier portal and admin files changed on main-dev are styling only.

Gaps: files outside the drift list were not re-read.
