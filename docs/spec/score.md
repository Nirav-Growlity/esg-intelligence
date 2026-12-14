# Score (ESG score assessment)

## Purpose

An organization answers a fixed catalogue of ESG questions per site and period (a "quarter"). Each answer is one pre-scored option. Growlity staff review the answers with their own option, the system sums points for both, and a PDF report is previewed and published to the organization. The module also exposes the ESG framework pillars an organization's frameworks cover (used by the ESG data module, not by scoring). Owned inventory: `inventory.md:501-530`, `inventory.md:877` (S15).

## Actors and permissions

Roles and feature keys are defined in `_platform/auth-and-permissions.md`. Feature key `score` maps to catalog key `esg_score`, view and edit style access (`_platform/auth-and-permissions.md:113`). Report preview and download use `reports.esg_score` keys (`_platform/auth-and-permissions.md:112`).

| Action | Who | Citation |
|---|---|---|
| Start assessment | Org user with access to the site (site must be in the user's own org, not deleted) | `src/app/api/(user)/esg/assessment/insert/route.tsx:16-25` |
| Edit period/types, due date, delete | Growlity staff holding admin permission `organizations.update` (any org), or an org user on a site they can access | `src/models/esg-assessment-models/GetAccessibleAssessment.ts:7-17` |
| Answer questions (client answer, comment, file) | Same rule as above; org user needs site access (403 "You do not have access to this site." otherwise) | `src/app/api/(user)/esg/entries/insert/route.tsx:64-73` |
| Review answers (system answer, observations, recommendations) | Only callers passing `organizations.update` and only on an existing entry | `src/app/api/(user)/esg/entries/insert/route.tsx:64-66`, `:136` |
| Submit for review (`in_review`) | Org user of the same org with site access | `src/app/api/(user)/esg/assessment/update_status/route.tsx:31-34` |
| Publish via status route | `organizations.update` only: "Only Growlity can publish an assessment." (403) | `src/app/api/(user)/esg/assessment/update_status/route.tsx:79-82` |
| Create or update report preview, publish report, edit report text, organization report | `user.role === "admin"` only | `src/app/api/(user)/esg/report/insert/route.tsx:42-44`, `preview/route.tsx:13`, `update/route.tsx:16`, `organization/insert/route.tsx:16` |
| Regenerate PDF | A draft (`preview: true`): own org and site only, and report `created_by` must equal the caller. A published report: own org and site, or role admin | `src/app/api/(user)/esg/report/generate/route.ts:40-58` |
| View published reports | Org user; restricted to allowed sites (admins and org admins see all, others only their `site_ids`) | `src/app/(user)/esg/report/page.tsx:23`, `src/utils/site-filter.ts:3-13` |
| Framework pillars | Any signed-in user with an org | `src/app/api/esg-framework-pillars/route.ts:9` |

Site access: admin, org_admin and super admin see every site; other users only ids in `site_ids`; a missing, "-1", "NaN" or blank list means none (`src/utils/site-filter.ts:3-20`).

All unauthenticated calls return "Unauthorized" with 401 (403 on the report routes that require admin).

## Data

Detailed columns are in `_platform/data-model.md`; only meaning is added here.

- `esg_questions` (`_platform/data-model.md:1858`): global catalogue, no org column. `ques_code`, `esg_type` (Environmental, Social or Governance), `sub_type`, `sort_order`, `title`, localized variants.
- `esg_options` (`_platform/data-model.md:1822`): global answer choices per `ques_code`, each with `option_label`, integer `option_score`, `option_type`, observation and recommendation text.
- `esg_assessment` (`_platform/data-model.md:1555`): one row per site and period. `status` in_progress, in_review, ready_for_publish, published (`src/config.tsx:266-276`). `esg_type` is a JSON text array of selected pillars, e.g. `["Environmental","Social"]` (`insert/route.tsx:43`). `quarter` is a label string. `due_date` and `start_date` are datetimes. `user_score` and `system_score` are stored sums. Columns also track client and system submission and publication actors and dates.
- `esg_entries` (`_platform/data-model.md:1780`): one row per assessment and question. `self_assessment_id` (client option id), `system_assessment_id` (Growlity option id, nullable), `comment`, `file_url` (storage key), `observation`, `recommendation`, `organization_observation`, `organization_recommendation`, `quarter` copied from the assessment, soft delete columns.
- `esg_report` (`_platform/data-model.md:1889`): `status` is `preview` or `published` (`src/config.tsx:277-280`). `site_id` and `site_code` are JSON text arrays; `quarter` is a plain label for a single-site report or a JSON array for an organization report. `report_url` is a storage key. Free-text sections: executive_summary, environmental_description, social_description, governance_description, conclusion, scope_assessment, purpose_conclusion, executive_conclusion, `cover_image`, `date`.

Storage keys:
- Preview: `reports/<org_code>/<period>/<site_id>_<period>.pdf` (`preview/route.tsx:91`, `insert/route.tsx:185-186`).
- Published: `esg-score-reports/<org_code>/<period>/<site_id>_<period>.pdf` (`insert/route.tsx:188-189`).
- Non-English locale: `_<locale>` is inserted before `.pdf` (`src/services/esg-score-report/storageKey.ts:3-10`).
- Organization report: `reports/<org_code>/organization_report/<slug(org_id_siteIds_dd_MM_yyyy)>.pdf` (`organization/insert/route.tsx:45-49`).

## Operations

### Start assessment
Trigger: POST `/api/esg/assessment/insert`. Inputs: `site_id`, `quarter`, `selectedType` (array of pillar names). Rules, in order: 401 if no user; load site by id, own org, not deleted, and check site access, else 404 "Site not found"; insert row with status `in_progress`, `start_date` now, `due_date` now plus 15 days, `client_started_by` the caller, `esg_type` as JSON of `selectedType`; reload and return `{assessment, question}` where `question` is the first `ques_code` by `sort_order` of the first selected pillar in the fixed order Environmental, Social, Governance. No check that `quarter` or `selectedType` is present or valid, nor that an assessment already exists for the site and period. Pillar choice uses substring match on the stored JSON text; if no pillar matches, `question` is undefined. Any thrown error returns its raw message (or "error"). Citations: `src/app/api/(user)/esg/assessment/insert/route.tsx:8-96`.

### Choose available sites
`getESGSites` lists non-deleted sites of the org (limited to the user's site ids unless admin or org_admin) and removes sites that already have an assessment whose status is not `published`. Citations: `src/models/organization-models/GetESGsites.tsx:7-50`, `src/app/(user)/esg/sites/page.tsx:22-28`.

### Available periods when editing
Offers the rolling quarter range minus periods already used by other assessments of the same site, plus the current assessment's own period, sorted by year then quarter. Citations: `src/models/esg-assessment-models/GetEditAssessmentQuarterList.tsx:12-56`, `src/utils/quarter-range.tsx:29-56`.

### Edit period and pillars
POST `/api/esg/assessment/update`, inputs `assessment_id`, `quarter` (string, or object whose `value` is used), `selectedType`. Updates the assessment and rewrites `quarter` on all its non-deleted entries. Does not recompute scores and does not delete entries of a pillar that was deselected. Error message "Failed to update the assessment. Please try again." Citations: `update/route.tsx:14-44`.

### Edit due date
POST `/api/esg/assessment/edit`, inputs `assessment_id`, `due_date`. Stores the value converted to `YYYY-MM-DD HH:mm:ss` from its ISO UTC form. Citations: `edit/route.tsx:14-34`.

### Delete assessment
POST `/api/esg/assessment/delete`, input `id`. Soft deletes the assessment and all its entries (`is_deleted`, `deleted_at`, `deleted_by`). Message key `assessment_deleted_successfully`. Citations: `delete/route.tsx:15-45`.

### Load one option
POST `/api/esg/assessment/fetch`, input `id` must be a positive integer (400 "Invalid option ID"); returns the localized option row, 404 "ESG option not found". Not org scoped because options are global. Success message reuses the key `assessment_updated_successfully`. Citations: `fetch/route.tsx:20-50`.

### Save answer (client) or review (Growlity)
POST `/api/esg/entries/insert`, multipart form. Fields: `assessment`, `question_code`, `answer`, `system_answer`, `comment`, `file`, `remove_file`, `observation`, `recommendation`, `organization_observation`, `organization_recommendation`. Ordered rules:
1. Assessment (not deleted) and question must exist, else 404 "Assessment not found".
2. Non-staff callers must belong to the assessment's org (404) and have site access (403).
3. Org, site and codes come from the assessment row, never the form.
4. If a file is supplied it is uploaded under org code, site code and assessment id with the name `<first letter of pillar>_<sub_type>_<ques_code>_<part of the original file name before its first dot>` with spaces turned to underscores, then slugified, plus the original last dot-separated segment as extension (`a.b.pdf` becomes `..._a.pdf`; a name with no dot gets its whole name as extension). The stored value is the storage key. Citations: `insert/route.tsx:81-104`, `_platform/files-and-storage.md:12`.
5. Staff with an existing entry: set `system_assessment_id`, the four observation and recommendation fields; write an audit record "Reviewed ..."; set `system_score` on the assessment (see Calculations).
6. Everyone else, existing entry: set `self_assessment_id`, `comment`, pillar, sub type, quarter and `file_url` (`""` when `remove_file === "true"`, else the new key, else the previous key); audit "Updated answer to ..."; set `user_score`. Message `assessment_updated_successfully`.
7. No entry yet: insert one with the client fields, audit "Answered ...", set `user_score`. Message `assessment_inserted_successfully`.
A staff caller with no existing entry falls into branch 7 and writes a client answer. Any unexpected error returns "Failed to save the answer. Please try again." and is logged (`insert/route.tsx:261-267`). Staff review never changes `comment` or `file_url`; a client update never changes the review fields. Citations: `insert/route.tsx:136-260`.

### Submit for review
POST `/api/esg/assessment/update_status`, JSON body `{id, status}`; an unknown or deleted assessment returns 404 "Assessment not found" (`update_status/route.tsx:18-28`). With `status: "in_review"` a caller outside the org or site also gets that 404. Requires current status `in_progress` (409 "Only an assessment in progress can be submitted."). Sets status, `client_submission_by`, `client_submission_date`, `system_start_date`. Emails the configured shared mailbox with subject "ESG Review" and a link to `admin/organization/esg/<org_id>`. Citations: `update_status/route.tsx:31-77`. The client first maps its `in_progress` button to `in_review` (`src/app/(user)/esg/sites/ESGAssessmentList.tsx:102-107`).

### Publish via status route
Same route with `status: "published"`; requires `organizations.update`, and current status `in_review` or `ready_for_publish` (409 "Only a submitted assessment can be published."). Sets status, system submission and publication actor and date. Any other status value returns 400 "Invalid status". Unexpected errors return the translated `internal_server_error`. Success message `assessment_updated_successfully`. Citations: `update_status/route.tsx:79-116`. Note this does not touch `esg_report` and generates no PDF.

### Create preview report
POST `/api/esg/report/preview` (admin). Inputs `assessment_id`, `period`, `org_id`, `site_id`, `company_name`. Validates positive integers and non-empty period ("Invalid report parameters"); assessment must match org, site, period, and have status exactly `ready_for_publish` ("Assessment is not ready for preview"). Finds or creates the single `preview` esg_report row for that org, site and period (name defaults to the site name), sets the preview key, then fires an unawaited request to `/api/pdf/generate` carrying the caller's cookie. Returns `{report_id}`. Citations: `preview/route.tsx:21-169`.

### Publish report
POST `/api/esg/report/insert` (admin). In order:
1. Validate ids and period; assessment status must be `in_review` or `ready_for_publish`.
2. Completeness: for every pillar in the assessment's `esg_type`, the number of questions of that pillar must be greater than zero, and both the count of non-null `self_assessment_id` and of non-null `system_assessment_id` entries must equal it. Otherwise "Assessment is not ready for publication".
3. Find the preview row by id (must match single site, period, and preview key), else by org, site and period; else create one.
4. Rewrite the row's `report_url` to the published key.
5. Reject concurrent publication of the same report in the same process (in-memory set).
6. Generate the PDF, upload and verify it (see Reports).
7. In one transaction, set the report `published` with `published_at`, and the assessment `published` with submission and publication actors, only if its status is still in_review or ready_for_publish.
8. Email every active, non-deleted user of the org, subject "ESG Report Published"; failures are logged and ignored.
Message `report_inserted_successfully`; errors return the thrown message. Citations: `insert/route.tsx:37-520`.

### Update report content
POST `/api/esg/report/update` (admin), multipart. Updates the text sections, `company_name`, `date` and optionally the cover image (uploaded under `reports/cover_images`; an empty string clears it; absent keeps the old one). A published report is regenerated synchronously and must have one site and a key beginning `esg-score-reports/`; a preview is regenerated through a fire-and-forget call. Returns nothing (undefined) if the report is not found. Citations: `update/route.tsx:19-181`.

### Regenerate PDF
POST `/api/esg/report/generate`. Body validated with a schema: `report_id`, `org_id`, `site_id` positive integers, `period` non-empty, optional `locale`, `preview`, `all_locales`. The report must be in the requested state (`preview` or `published`), match period and a single site, and its site and organization must exist (404 "Report not found", "Report site not found"). Renders one locale, or all supported locales with two workers. Returns `{results:[{key,bytes}]}`. Citations: `generate/route.ts:11-133`.

### Organization (multi-site) report
POST `/api/esg/report/organization/insert` (admin). Loads reports by the supplied ids, merges their site ids and codes, inserts a `published` row whose `quarter` is a JSON array of the source periods, triggers generation without waiting, and emails org users. It does not check that the reports belong to `org_id`. Citations: `organization/insert/route.tsx:19-112`.

### Framework pillars
GET `/api/esg-framework-pillars`: returns `{site: [...], corporate: [...]}`, each a subset of environment, social, governance. A pillar is listed when at least one of its categories has a section with at least one field in the form schema built from the org's frameworks (default `gri`). Results are cached per sorted framework set. Citations: `src/models/ESG_Data_Management-models/GetFrameworkPillars.ts:11-42`.

## Calculations

Each option carries an integer `option_score` (`_platform/data-model.md:1845`).

**Assessment score** = sum of `option_score` of the option chosen on every non-deleted entry of the assessment. `user_score` uses `self_assessment_id`, `system_score` uses `system_assessment_id`; the sum is null when nothing is joined. Stored as text on the assessment. Citations: `src/app/api/(user)/esg/entries/insert/route.tsx:13-23`, `:170`, `:216`, `:249`.
Example: three answered entries whose chosen options score 4, 2 and 5 give `user_score` "11".

**Per pillar and report score**: same sum, filtered by period, org and site (not by assessment id), grouped by `esg_type`; reports show client and Growlity totals and per-pillar totals next to the total question count (all questions in the catalogue, all pillars). Citations: `src/models/esg-report-models/GetESGReport.tsx:7-57`.

**Progress** (assessment and pillar screens): attempted = count of non-null `system_assessment_id` for admins, else `self_assessment_id`; total = number of questions in the pillar(s). Grouped by pillar or sub type ordered by lowest `sort_order`. The score card shows `attempted / total` with locale formatting. Citations: `src/models/esg-summary-models/GetESGSummary.tsx:13-83`, `GetTypeWiseSummary.tsx:13-79`, `src/app/(user)/esg/assessment/summary/TotalScoreCard.tsx:12-25`.
Example: 7 answered of 40 questions shows "7 / 40".

**PDF score figures** (`src/esg-score-pdf-new/esg-score-pdf/EsgScorePdfRenderer.tsx`):
- Pillar score = the `score` in the matching `esg_type` row of the totals (case-insensitive), rounded with `Math.round`; missing or non-numeric gives "0" (`:118-128`). Pillar scores use the Growlity (system) totals for the meter and "final" lines and the client totals for the "self assessment" lines (`:553-576`).
- Overall totals are printed as returned by the query (`String(value ?? "0")`, no rounding), so a decimal sum prints as is (`:673-685`).
- Maximums are fixed in code: Environmental 600, Social 600, Governance 300, total 1500 (`:193`, `:647-665`, `:676`, `:685`). They are not derived from the catalogue.
- Meter: score clamped to 0..max; needle angle = 270 + (score/max) × 180 degrees; six equal 30-degree coloured bands (black, red, yellow, green, light blue, blue) with scale numbers at max/6 steps rounded (0, 100 ... 600 for Environmental and Social; 0, 50 ... 300 for Governance); the six maturity names are printed along the arc (`:193-282`).
Example: Environmental Growlity score 390 of 600 gives needle angle 270 + 0.65 × 180 = 387 degrees, which lies in the fourth band (green, 360 to 390).

**Maturity labels**: six levels Beginner, Struggler, Intermediate, Organized, Achiever, World Class (`src/config.tsx:281-288`). The PDF assigns them by the option's position (index 0 to 5) in the question's option list as returned, not by score value; a question with more than six options falls back to the option's `option_type` for the extra rows (`EsgScorePdfRenderer.tsx:384-390`). No score-to-band computation exists. Options are not explicitly ordered in the query (`GetSingleSiteSummary.tsx:78-82`), so position depends on database row order.

Score arithmetic has no other rounding.

## Screens

- `/esg/sites` (`src/app/(user)/esg/sites/page.tsx:11`): lists assessments with search by site name, code, type, address or city; actions start, edit, delete, submit; admin sees review and publish. A non-admin and non-org_admin with exactly one site and one assessment is redirected to that assessment (`page.tsx:42-45`). Row status label: an admin looking at an `in_review` row with `is_admin_submit` true sees `ready_for_publish` (`ESGAssessmentList.tsx:360-366`). Edit and submit are offered to non-admins only while status is in_progress and today is before `due_date` (`:374-378`).
- `/esg/assessment` (`src/app/(user)/esg/assessment/page.tsx:15`): question by question answering with side and menu navigation, FAQ link, file attach.
- `/esg/assessment/summary` (`.../summary/page.tsx:16`): overall or per-pillar dashboard with progress cards and answer tables. Shows not found when the assessment is not the org's own (`:33-35`).
- `/esg/report` (`src/app/(user)/esg/report/page.tsx:11`): signed-URL PDF viewer; picks the first available report if none is requested; `?preview=1` shows only the caller's own draft; a missing file shows an unavailable state. Signed link lifetime 3600 seconds (`:48`, `:130`).
- `/admin/organization/esg/[sites]`, `/assessment`, `/assessment/summary`, `/report` (`inventory.md:510-513`): Growlity review, report editing and publishing views.
- `/esg-score/esg-score-report-pdf` (`src/app/(esg-score)/esg-score/esg-score-report-pdf/page.tsx:62`): print template used only by the PDF generator.

## Reports and exports

The ESG score PDF is A4, no margins, backgrounds printed, tagged. Pipeline: open the print page with `org_id`, `site_id`, `report_id`, `period`, `locale`; wait for pages, fonts and images; paginate; repair text; print; require the `%PDF-` header; upload to the target key; verify the object exists. Timeouts: navigation 120 s, page readiness 30 s, print 120 s. Failure messages "ESG Score PDF generation failed" or "R2 PDF verification failed". Citations: `src/services/esg-score-report/generate.ts:21-137`.

Print page (`esg-score-report-pdf/page.tsx:62-139`): query `org_id`, `site_id`, `report_id` must be positive safe integers, else "Invalid ESG Score PDF report request."; the report must exist for that org and its `site_id` (plain id or JSON array) must contain the site, else "ESG Score report not found." (`:40-60`, `:79-94`). It then loads, for the report's own `quarter` as the period: totals (`getESGReport`, `src/models/esg-report-models/GetESGReport.tsx:5-76`), answers grouped by pillar and sub type (`getSingleSiteSummary`, `GetSingleSiteSummary.tsx:10-142`), annexures (`GetSingleSiteAnnexure.tsx:6-80`), site details and the locale's messages. It logs the report date to the server console (`:116`). The `period` query parameter is passed to the renderer but unused.

Page order and contents (`EsgScorePdfRenderer.tsx:542-1157`). Organization name is `company_name`, else site name, else "ESG TECH" (`:552`). Every page has a frame and a footer with the copyright year (current year) and "submitted to <organization>" (`:298-315`).
1. Cover: fixed poster image, "ESG", "Maturity Assessment of", organization, date, "conducted by" (`:579-597`). Date is `report.date`, else `published_at`, formatted dd/mm/yyyy (en-GB), empty if invalid (`:133-143`). The report's `cover_image` is typed but never rendered.
2. Purpose, two pages: fixed introduction, `scope_assessment` text under the scope heading, fixed purpose, context, methodology, significance, key objectives, then `purpose_conclusion` under "Conclusion" (`:598-634`).
3. Executive summary: `executive_summary`; per pillar a block with client score of max and Growlity score of max plus the pillar description (`environmental_description`, `social_description`, `governance_description`); fixed sentence; total client and Growlity score of 1500; `conclusion`; a conclusion heading with `executive_conclusion` (`:635-691`).
4. Growlity approach, fixed text: environmental, social and governance core component lists, a methodology image, scoring mechanism (min, max and total ranges from translations) and a worked example of 780 of 1500 (52 percent) (`:692-803`).
5. Terms and definitions, three pages with 10, 10 and 7 fixed terms; each term and definition comes from the locale messages, else an English fallback in code (`:804-1036`).
6. For each pillar present in the site's entries, in order of first appearance by question sort order (`GetSingleSiteSummary.tsx:63-129`): a pillar poster page, a score meter page (Growlity pillar score, "Rated by Growlity"), then for each sub type a topic page (title, image and two descriptions from `Config.esg_report` entry with id `<sub_type>_<esg_type>`, translated; plain sub type name when no config entry) followed by one page per answered question (`:1037-1082`).
7. Question page: question title; table of every option with columns level (maturity name), current status (option label), self-assessment score, Growlity score; the option the client chose and the option Growlity chose are highlighted; both score columns print the option's own `option_score` (`:365-424`). Then a client table with the comment ("-" if empty) and evidence (a link whose file name is the last segment of the storage key, href `/document/ghg/<encoded key>`, or a fixed "not required for beginner" text when no file), then a Growlity table with observation and recommendation ("-" if empty) (`:425-501`). `organization_observation` and `organization_recommendation` are not shown.
8. Annexures: poster page, then for each annexure type (those where Growlity's chosen option has a non-null `annexure_type`, sorted by the number in "Annexure N") a table with columns Category (sub type), ISO standard (`iso_standards`) and Topic (entry `annexure`, else the annexure type); 16 rows per page, continuation pages marked "continued" (`:1083-1136`; `GetSingleSiteAnnexure.tsx:8-70`). The heading number is the position in the list (1, 2, ...), not the number in the annexure type, and the column headings are always the same three even where `Config.esg_annexure_header` defines other columns (`src/config.tsx:602-613`).
9. Closing page: fixed Growlity logo text, company name, two phone numbers, website, email, two postal addresses and a confidentiality notice (locale message, else a fixed English text ending "Copyright 2024") (`:1137-1155`).

Pages marked flow are paginated in the browser: blocks move to a continuation page when they pass the footer; tables split by row and repeat their header (and the question title for the option table); long text is split at word boundaries; images are shrunk to fit; generation fails with "ESG report content exceeds printable area on pages ..." if anything still overflows or "An ESG report text fragment cannot fit on a printable page" (`src/services/esg-score-report/paginate.ts:1-218`).

Generation details: the browser waits for network idle, emulates print media, sets session cookies plus locale cookies and waits for at least one page marker (`generate.ts:56-96`); an invalid or empty result throws "PDF generation returned an invalid document" (`:109-111`). Incomplete context (missing period, org code, company name, app URL or report URL) throws "Incomplete ESG Score PDF generation context" (`:37-45`).

Number sources: `GetESGReport` for totals (summed by report period, org and site over non-deleted entries, `LEFT JOIN` so unanswered entries add nothing), `getSingleSiteSummary` for answers.

Emails: review request (to shared mailbox) and publication notice, see Operations.

## Edge cases and quirks

- Preview needs status `ready_for_publish` but publish accepts `in_review` too, so preview is not mandatory. KEEP flexibility, DECIDE whether preview must be required.
- Two publish paths exist: the status route publishes the assessment without a report or PDF; the report route does both. FIX or DECIDE which is canonical.
- Staff review without an existing entry creates a client answer instead (`insert/route.tsx:136`, `:226-259`). FIX.
- Assessment scores are summed by assessment id; report scores by period, org and site. Duplicate assessments for one site and period would mix. FIX by decision (no uniqueness is enforced at start, `insert/route.tsx:45`).
- Total question count includes every pillar even if only some were selected (`GetESGReport.tsx:7`); summary totals use only selected pillars but break if fewer than three pillars are selected, because it reads `esg_type[0..2]` and interpolates "undefined" (`GetESGSummary.tsx:18-20`). FIX.
- Summary queries interpolate ids into raw SQL (`GetESGSummary.tsx:28-37`). FIX in rebuild; the page guards ownership first (`summary/page.tsx:33`).
- Update period/types leaves entries of removed pillars and old scores. DECIDE.
- Preview and generation are fire-and-forget; a failure is only logged and the UI cannot tell (`preview/route.tsx:148-164`). DECIDE.
- Publish concurrency guard is in process memory only (`insert/route.tsx:11`, `:371-377`). FIX.
- Publish message: errors surface raw exception text to the user (`insert/route.tsx:513-518`). FIX.
- Organization report does not verify report ownership (`organization/insert/route.tsx:21-25`). FIX.
- Publish transaction updates `esg_report` without checking `org_code`; harmless but note route filters by `org_id`. KEEP.
- Option fetch success message is "assessment updated" (`fetch/route.tsx:48`). FIX.
- Quarter labels are text like `Q2, (Apr-26 - Jun-26)`, window is three quarters back to one ahead (`quarter-range.tsx:33`); calendar quarters only. KEEP.
- Entry insert never validates that `answer` is an option of that question. DECIDE.
- Report `date` is parsed with `new Date(date)` with no check (`update/route.tsx:88`). FIX.
- PDF maximums 600/600/300/1500 are hard-coded (`EsgScorePdfRenderer.tsx:193`, `:676`) and the worked example 780 of 1500 is fixed text; a catalogue change silently invalidates them. DECIDE (derive from catalogue or keep).
- PDF always shows all three pillars in the executive summary, scoring "0" for unselected ones (`:553-576`), while meters and question pages cover only pillars with entries. FIX.
- Report `cover_image` can be uploaded and stored but is not drawn on the cover (`:579-597`). FIX or drop the field.
- Annexure headings are numbered by position and use one fixed three-column layout, ignoring the per-annexure headers in config (`:1111-1129`, `src/config.tsx:602-613`). FIX.
- The Growlity column of the option table prints the option's own score for every row (`:416`), so the page does not show a distinct Growlity score. KEEP as design, DECIDE if intended.
- Maturity level names come from option position, not score (`:384-390`); the option query has no explicit order (`GetSingleSiteSummary.tsx:78-82`). FIX by ordering options (e.g. by score).
- The Governance core-components list repeats five entries from the Social list (`:737-750`). FIX copy.
- `organization_observation` and `organization_recommendation` are collected on review but never appear in the PDF. DECIDE.
- Option-table level label for each row is highlighted using Growlity's chosen option only, the client's choice is marked on the score column (`:393-408`). KEEP.

## Open questions

1. Where `is_admin_submit` is set; it is read at `ESGAssessmentList.tsx:363` but not in any route read here, so the `ready_for_publish` transition is unclear. No route in the files read sets `ready_for_publish`.
2. Is `esg_assessment.user_progress` / `system_progress` still used? Not written in the routes read.
3. Allowed values and ordering of `esg_type` and `sub_type` are data, not code; catalogue content is in `catalog/` (not covered here).
4. Closed: no score-to-label mapping exists; labels are assigned by option position in the PDF (`EsgScorePdfRenderer.tsx:384-390`) and colours by `src/config.tsx:281-288`.
5. Closed: the renderer applies only the pillar rounding and clamping described under Calculations. Remaining: the numeric ranges in the scoring-mechanism text (`mechanism.envRange` and others) live in locale messages from `getEsgReportMessages`, which were not read.
6. Whether `esg_assessment.report_url` is used (column exists, `_platform/data-model.md:1581`).
7. How `/api/pdf/generate` handles the preview request (belongs to reports module).

## Sources

- `src/app/api/(user)/esg/assessment/{insert,edit,update,delete,fetch,update_status}/route.tsx`
- `src/app/api/(user)/esg/entries/insert/route.tsx`
- `src/app/api/(user)/esg/report/{preview,insert,update,generate,organization/insert}/route.ts(x)`
- `src/app/api/esg-framework-pillars/route.ts`
- `src/models/esg-assessment-models/GetAccessibleAssessment.ts`, `GetEditAssessmentQuarterList.tsx`, `GetESGAssessment.tsx`
- `src/models/esg-summary-models/GetESGSummary.tsx`, `GetTypeWiseSummary.tsx`, `GetTypeWiseSummaryEntries.tsx`
- `src/models/esg-report-models/GetESGReport.tsx`
- `src/models/organization-models/GetESGsites.tsx`
- `src/models/ESG_Data_Management-models/GetFrameworkPillars.ts`
- `src/services/esg-score-report/generate.ts`, `storageKey.ts`
- `src/app/(user)/esg/sites/page.tsx`, `ESGAssessmentList.tsx`; `.../esg/report/page.tsx`; `.../summary/page.tsx`, `TotalScoreCard.tsx`
- `src/app/(esg-score)/esg-score/esg-score-report-pdf/page.tsx`
- `src/esg-score-pdf-new/esg-score-pdf/EsgScorePdfRenderer.tsx`, `src/services/esg-score-report/paginate.ts`
- `src/models/esg-report-models/GetESGReportData.tsx`, `GetSingleSiteSummary.tsx`, `GetSingleSiteAnnexure.tsx`
- `src/utils/site-filter.ts`, `src/utils/quarter-range.tsx`, `src/config.tsx`
- `_platform/data-model.md`, `_platform/auth-and-permissions.md`, `_platform/files-and-storage.md`, `inventory.md`
