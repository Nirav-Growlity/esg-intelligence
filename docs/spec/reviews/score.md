# Review: score.md

Method: independent reviewer; claims picked by scanning the spec top to bottom and taking the first 15 distinct, source-checkable factual claims that carried a code citation (no random seed available; selection is document order). All paths relative to D:/esgtech-main-dev.

| # | Claim | Citation | Verdict |
|---|---|---|---|
| 1 | Site access: admin, org_admin, super admin see all; others only `site_ids`; "-1", "NaN", blank means none | src/utils/site-filter.ts:3-20 | Confirmed |
| 2 | Start assessment requires own-org, non-deleted site and site access, else 404 "Site not found" | src/app/api/(user)/esg/assessment/insert/route.tsx:16-25 | Confirmed |
| 3 | Due date is start plus 15 days; status `in_progress`; esg_type stored as JSON | src/app/api/(user)/esg/assessment/insert/route.tsx:28-44 | Confirmed |
| 4 | First question is first by sort_order of first selected pillar (Environmental, Social, Governance) | src/app/api/(user)/esg/assessment/insert/route.tsx:62-80 | Confirmed; added substring-match and undefined-question detail |
| 5 | Non-staff need org match (404) and site access (403) to answer | src/app/api/(user)/esg/entries/insert/route.tsx:64-73 | Confirmed |
| 6 | Score is the sum of chosen option scores over non-deleted entries by assessment id, null when nothing joined | src/app/api/(user)/esg/entries/insert/route.tsx:13-23, :170, :216, :249 | Confirmed |
| 7 | Uploaded file name uses original base name plus last extension | src/app/api/(user)/esg/entries/insert/route.tsx:81-104 | Corrected: base name is the part before the first dot, spaces become underscores |
| 8 | Submit requires `in_progress` (409), sets submission fields, emails "ESG Review" | src/app/api/(user)/esg/assessment/update_status/route.tsx:31-77 | Confirmed; added `{id,status}` input, 404s, generic error |
| 9 | Publish via status route requires `organizations.update` (403) and in_review/ready_for_publish (409), "Invalid status" 400 | src/app/api/(user)/esg/assessment/update_status/route.tsx:79-102 | Confirmed |
| 10 | Status list in_progress, in_review, ready_for_publish, published; report status preview/published | src/config.tsx:266-280 | Confirmed |
| 11 | Report totals sum by period, org, site, grouped by esg_type; total questions counts whole catalogue | src/models/esg-report-models/GetESGReport.tsx:7-57 | Confirmed |
| 12 | Summary reads `esg_type[0..2]` and interpolates ids into raw SQL | src/models/esg-summary-models/GetESGSummary.tsx:18-37 | Confirmed |
| 13 | PDF timeouts 120 s / 30 s / 120 s; `%PDF-` check; R2 verification failure message | src/services/esg-score-report/generate.ts:21-137 | Confirmed |
| 14 | Print page errors "Invalid ESG Score PDF report request." and "ESG Score report not found." | src/app/(esg-score)/esg-score/esg-score-report-pdf/page.tsx:79-94 | Confirmed |
| 15 | "No rounding is applied" and page contents include cover image | src/esg-score-pdf-new/esg-score-pdf/EsgScorePdfRenderer.tsx:118-128, :579-597 | Wrong: pillar scores are rounded with Math.round; cover_image is never rendered |
| 16 | Framework pillars cached per sorted framework set, default `gri` | src/models/ESG_Data_Management-models/GetFrameworkPillars.ts:11-42 | Confirmed |
| 17 | Storage key gets `_<locale>` before `.pdf` for non-English | src/services/esg-score-report/storageKey.ts:3-10 | Confirmed |

Checked: 17 (15 required). Not verified here: preview, report insert/update/generate and organization routes, UI list and report page citations, platform-doc citations.

## Corrections applied to score.md
- Rounding: pillar PDF scores rounded, totals not; added fixed maximums 600/600/300/1500, meter geometry and worked example.
- PDF contents were one sentence and partly wrong (cover image). Replaced with full page-by-page contents: cover, purpose, executive summary, approach, 27 terms, per-pillar poster, meter, topic pages, per-question evidence pages, annexures, closing page, pagination, generation errors.
- Maturity labels: six names, assigned by option position, no score bands; open questions 4 and 5 closed.
- File naming rule, entry-save error message, status route inputs and errors, start-assessment edge cases.
- Added 9 quirks with KEEP/FIX/DECIDE (hard-coded maxima, cover image unused, annexure numbering and headers, duplicate Governance list, unordered options, organization notes absent, unselected pillars show 0).

## Residual gaps
- Scoring-mechanism ranges live in locale messages (`getEsgReportMessages`), not read.
- Preview/publish/update/organization routes and UI citations not re-verified in this pass.

## main-dev update (d4a35ffd2)

Of the 25 cited files only `src/app/(user)/esg/sites/ESGAssessmentList.tsx` changed, in 18 dark-mode class lines; `is_admin_submit` is still at lines 363, 750 and 793. No files were added or deleted under the ESG score pages, API, `esg-score-pdf-new` or `services/esg-score-report`. No doc edit needed. Gaps: none.
