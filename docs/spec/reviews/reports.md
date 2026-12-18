# Review log: reports.md

Reviewer: fresh independent reviewer, not the writer. Spec reviewed: `docs/spec/reports.md`. Source root `D:/esgtech-main-dev`, read only. No live requests.

Selection method: the spec's factual claims were numbered in document order; every third claim was taken, then replaced where a claim was a bare route name with the nearest claim that states behaviour. Claims 12 and 16 were added on purpose because they carry the numbers the rebuild needs. 16 claims checked (15 required).

## Claims checked

|#|Claim in spec|Source read|Verdict|
|---|---|---|---|
|1|`POST /api/report/generate`: no user 401 "Unauthorized", unparsable body 400 "Invalid request body"|`src/app/api/(user)/report/generate/route.tsx:77`, `src/app/api/(user)/report/generate/route.tsx:86`|Confirmed. Body is `{success:false, error}`, not `commonResponse`.|
|2|Measurement year: body `myear` wins, else organization setting, else calendar|`src/app/api/(user)/report/generate/route.tsx:53`, `src/app/api/(user)/report/generate/route.tsx:244`|Confirmed.|
|3|Start/end swapped when start > end, entry year = start's year|`src/app/api/(user)/report/generate/route.tsx:252`, `src/app/api/(user)/report/generate/route.tsx:258`|Confirmed. Time part after `T` is dropped (`src/app/api/(user)/report/generate/route.tsx:44`).|
|4|Scope-3 selection removes "3 (GHG Protocol)" when defra, "3" when ghg_protocol, from scope list and detail rows|`src/app/api/(user)/report/generate/route.tsx:332`, `src/app/api/(user)/report/generate/route.tsx:348`|Confirmed.|
|5|A2 landscape; hi, ja, zh buffered and repaired, other locales streamed|`src/app/api/(user)/report/generate/route.tsx:387`, `src/app/api/(user)/report/generate/route.tsx:388`, `src/app/api/(user)/report/generate/route.tsx:448`|Confirmed.|
|6|Max duration 300 s, signed link 3600 s, 500 returns the stack|`src/app/api/(user)/report/generate/route.tsx:11`, `src/app/api/(user)/report/generate/route.tsx:473`, `src/app/api/(user)/report/generate/route.tsx:488`|Confirmed.|
|7|Excel: POST with neither body nor query 400; no data after scope-3 filter 404|`src/app/api/(user)/report/export-excel/route.tsx:178`, `src/app/api/(user)/report/export-excel/route.tsx:376`|Confirmed. Also 401 `{error:"Unauthorized"}` (`src/app/api/(user)/report/export-excel/route.tsx:167`), omitted by spec.|
|8|Excel sheet named by site, 28 characters then "..."|`src/app/api/(user)/report/export-excel/route.tsx:423`|Confirmed. Sheet has a frozen pane at row 10 (`src/app/api/(user)/report/export-excel/route.tsx:429`).|
|9|Excel question total = sum of `formPayload.emissions` else `emission`|`src/app/api/(user)/report/export-excel/route.tsx:771`, `src/app/api/(user)/report/export-excel/route.tsx:923`|Partly wrong. True for non-"C" questions. Questions whose id starts with "C" are labelled "Total Category Emissions" and also use a plain sum over all methodologies, while the PDF uses the month-wise minimum. Corrected.|
|10|Excel detail splits "C" questions by methodology, missing = "Unknown Methodology", numeric columns numbers, unparsable "-"|`src/app/api/(user)/report/export-excel/route.tsx:762`, `src/app/api/(user)/report/export-excel/route.tsx:987`, `src/app/api/(user)/report/export-excel/route.tsx:886`|Confirmed. Label is the methodology with underscores replaced by spaces and title-cased (`src/app/api/(user)/report/export-excel/route.tsx:1000`).|
|11|Client-ready request messages|`src/app/api/(user)/report/client-ready/generate/route.ts:38`|Incomplete. Two more schema messages exist ("Financial year must be a valid year number.", "Financial year must be an integer."). The later checks at `src/app/api/(user)/report/client-ready/generate/route.ts:113` to `src/app/api/(user)/report/client-ready/generate/route.ts:137` repeat the rules with different wording but cannot be reached after the schema passes. Corrected.|
|12|Timing: Word aborts at 295 s, cover deadline 270 s minus reserve, label translation 150 s|`src/app/api/(user)/report/client-ready/generate/route.ts:104`, `src/app/api/(user)/report/client-ready/generate/route.ts:222`, `src/app/api/(user)/report/client-ready/generate/route.ts:261`|Wrong. Cover deadline is the smaller of (start + 240 s - reserve) and (now + 240 s); label translation deadline is start + 150 s - reserve; narratives deadline is start + 295 s - reserve; logo preparation is capped at 35 s. Corrected.|
|13|Client-ready file name and key|`src/app/api/(user)/report/client-ready/generate/route.ts:303`, `src/app/api/(user)/report/client-ready/generate/route.ts:311`|Confirmed. Org-name cut to 130 characters applies only to Word and PDF (`src/app/api/(user)/report/client-ready/generate/route.ts:310`).|
|14|Financial year = month >= April same year; month index April 0 to March 11; Feb 2025 is FY 2024-25, index 10|`src/server/pptx/ghg-client-ready-report.ts:212`, `src/server/pptx/ghg-client-ready-report.ts:216`|Confirmed. February: `2 + 8 = 10`.|
|15|Options: years with a non-deleted entry with an emission in either entries table|`src/server/pptx/ghg-client-ready-report.ts:306`, `src/server/pptx/ghg-client-ready-report.ts:249`, `src/app/api/(user)/report/client-ready/options/route.ts:57`|Incomplete. Entries dated in a future month are ignored, start year must be 2021 or later and not after the current FY, `isComplete` needs all 12 months, `periodLabel` spans first to last month with data. `siteIds` absent means all accessible sites (`src/app/api/(user)/report/client-ready/options/route.ts:33`). Corrected.|
|16|Scope total is the sum of row emissions; Total GHG Protocol = scope 1 + scope 2 + scope 3 (GHG Protocol)|`src/models/report-models/GetReportSummary.tsx:381`, `src/models/report-models/GetReportSummary.tsx:406`, `src/models/report-models/GetReportSummary.tsx:428`, `src/utils/ghgProtocolServerCalculator.ts:35`|Partly wrong. Scope "3 (GHG Protocol)" is not a row sum: rows with emission > 0 are grouped per question code, per site-month and per methodology, and each site-month takes the smallest methodology total above zero. Q19 avoided is summed only for scopes other than "3 (GHG Protocol)". Corrected.|

Also confirmed by search: no screen calls `/api/report/export`; the report screen calls only `/api/report/generate` and `/api/report/export-excel` (`src/app/(user)/report/TableData.tsx:254`, `src/app/(user)/report/TableData.tsx:316`).

## Corrections applied to reports.md

1. Calculations: GHG Protocol scope 3 minimum-methodology rule with worked example; avoided emission scope; number formats per output.
2. Client-ready timing line replaced with the real deadlines.
3. Client-ready request messages completed; unreachable duplicate checks noted.
4. Options rule completed (future months, FY bounds, completeness, period label).
5. Word to PDF engine named (`ghgWordReportToPdf`), not a generic conversion; organization-missing message added.
6. GHG PDF: response bodies, header filename, unused site code and type noted.
7. Excel: 401 shape, organization detail rows, footer, GHG Protocol totals difference.
8. Open question on Excel exports corrected: other workbook writers exist in other modules (assessment download, emission-factor template, supplier template, audit log export).
9. New quirks recorded: Excel versus PDF GHG Protocol totals, unprinted site code and type, deck scope 3 mixing under "both", fixed branding and copyright year, fixed English deck text.
10. Open question on section contents closed for the GHG PDF, Excel, PPTX, client-ready Word and ESG Word; remaining gaps listed.

## Missing behaviour added

Section-by-section contents and number sources for GHG PDF, GHG Excel, client-ready PPTX, client-ready Word and PDF, ESG data Word and PDF (new "Reports and exports" subsections).

## Residual gaps

- Word and PDF label text for non-English locales is machine translated; exact strings are not enumerated.
- ESG Word topic tables depend on the stored ESG schema; field lists per topic are covered by the ESG data module, not here.
- Default HTTP status of `commonResponse` without `statusCode` still unverified in this review.
- `src/server/reports/esg-word/pdf.ts` (the ESG PDF converter) was not read.

## main-dev update (d4a35ffd2)

Source: `D:/esgtech-maindev` (origin/main-dev d4a35ffd2). Drift list: 9 cited files changed (8 modified, `src/server/pdf/ghgWordReportPdf.ts` deleted); new non-route files read: `src/server/pdf/generate-ghg-client-ready-pdf.ts`, `src/server/pdf/kpi-dashboard-readiness.ts`. The old branch tip 344299c81 (GHG summary PDF printed from the Word report, generation overlay) is not on main-dev; every statement from it was replaced.

Claims re-verified against main-dev (cite shifted or text fixed): feature-gate table (all rows moved, `src/lib/feature-access/routes.ts:169`-`:255`), hub card gating and links, hub list/filter/empty states, `/reports?report=kpi` redirect, client-ready generate inputs/messages/rules 1 to 7, result, timing, UI, storage key, dashboard capture POST/GET/background/client polling, number-format and share-of-total rules (now also for the PDF deck), section-number sentence, quirks on branding, fixed English text, hub dev-only cards, cookie forwarding.

Changed behaviour:
- Client-ready PDF is a separate English slide-deck renderer (headless Chrome prints HTML slides, 1920 × 1080 pages, 60-slide chunks merged, one retry), built from the presentation data like the PPTX. No Word conversion, no 60 s reserve, no overlay or background-generation store; all three formats use a loading toast. Compacted summary is requested only for Word. Word-only timing (295 s abort, 270 s − 30 s cover margin, 150 s labels, 35 s logo). File-name 130-character cut applies to Word only.
- Spec text for Word/PDF split: "GHG client-ready Word and PDF" became "GHG client-ready Word"; new section "GHG client-ready PDF" lists its slides. Word's "redrawn in the PDF" note removed.
- Dashboard capture: new optional `downloadName`; KPI targets use `location` (not `siteId`) and keys `kpi_monitoring.*` checked individually; KPI pages wait through `navigateToKpiDashboardForPdf` (15 s marker, error marker fails the job); browser closed in `finally`.
- Hub: KPI card is now "ESG KPI Roadmap" linking to `/reports/kpi` (key `reports.kpi.preview`), no in-page workspace; new KPI routes in the gate table (`/api/kpi-report-preview`, `/api/export-kpi-report-docx`).
- Hub empty-state and locked-report wording captured (closes the old gap).

Added: PDF deck section; KPI gate row; redirect rule; DECIDE on PDF having no deadline/abort signal; open question on English-only branded PDF versus translated Word.
Removed: overlay, `reportGenerationStore`, `ghgWordReportToPdf`, 60 s PDF reserve, docx-preview description.

Gaps: the PDF deck's CSS layout and the chart SVG drawing (bar, grouped bar) were not enumerated; the KPI roadmap report itself belongs to [kpi](../kpi.md) and was not read. Earlier review rows 12, 13 and 21 cite the old line numbers and Word-and-PDF wording; the spec text above supersedes them.

## M8 rebuild corrections (2026-12-16)

- English labels are the message files' text, not the spec's fallbacks: a missing key prints the key itself (`src/i18n/request.ts:87`). The PDF title is "GHG Inventory Report - <site>" (`src/app/api/(user)/report/generate/route.tsx:217`); header lines read "Prepared for:: ", "Generated On:: " and, for the measurement year, "Reporting Period: " (`src/app/api/(user)/report/generate/route.tsx:219`, `:225`, `:227`); methodology lines read "methodology: <label>" and "Total:: <n> TCO2Eq" (`src/app/api/(user)/report/generate/route.tsx:237`, `:238`, `src/server/pdf/generate-pdfkit-report.ts:533`); PDF column headers are renamed by `ghg.excelHeaders`, e.g. "GHG Emissions (tCO2e)", "Fuel Type", "Country" (`src/app/api/(user)/report/generate/route.tsx:153`). The Excel title is "GHG INVENTORY REPORT" (`src/app/api/(user)/report/export-excel/route.tsx:488`); its headers go through `translateHeader`, which for GHG form headers changes only "consumption" to "Consumption" (`src/app/api/(user)/report/export-excel/route.tsx:191`).
- The Excel sheet freezes nothing: `views: [{ ySplit: 10 }]` has no `state`, and ExcelJS 4.4 writes a view without a state as a plain view with no pane (`src/app/api/(user)/report/export-excel/route.tsx:429`).
- POST export-excel accepts filters in the query, the JSON body or both, the query winning per field; it is 400 "Invalid request body" only when neither a body nor a query is sent (`src/app/api/(user)/report/export-excel/route.tsx:178`).
- The site and organization addresses join the stored state and country; the rebuild stores ISO codes (ADR 0012) and shows their names, as the other screens do (`src/app/api/(user)/report/generate/route.tsx:304`, `src/app/api/(user)/report/export-excel/route.tsx:307`).
- Word headings are numbered "1. Introduction", "2. Purpose & Objectives of the Report", "3. …", "5. GHG Emissions Results", "6. Conclusion & Sign-Off" (with a dot), and sub-headings "2.1 Purpose of the Report", "5.1 Scope 1: Direct Emissions" and so on; "Review Mechanism" is a heading of its own (`src/server/docx/generate-ghg-client-ready-docx.ts:717`). A results cell partly reported reads "<value> (partial)" (`partialSuffix`, `src/server/ai/ghg-word-report/labels.ts:37`).
- A job whose worker dies mid-build stays "processing" today until the daily cleanup deletes its status file; the screens stop polling at their own limits (`ExportPDFButton.tsx:254`, `useWordReportExport.ts:8`). The rebuild answers such a build as failed with "Unable to generate the report." once it has run past the longest build (360 s), a hang fix that changes no number (M9).

## M9 build notes

Two carried items from `docs/adr/README.md` are closed. No number, file, status code, message or audit row changes.

- **Renders after the request's transaction.** The GHG PDF (`POST /api/v1/reports/ghg/pdf`) and the client-ready deck and PDF deck (`POST /api/v1/reports/client-ready/generate`, pptx and pdf) read their data, check access and build the report's HTML inside the request's transaction, in the caller's org scope. The view then returns `reports.after_commit.AfterCommit`, which Django renders only after the `ATOMIC_REQUESTS` block has committed (deferred rendering, as for `TemplateResponse`). The request's database connection is closed there (Django opens another if a later step needs one), then Gotenberg, python-pptx, the upload and the signed link run, so no connection or transaction is held for the length of a render. The answer goes through the API's own response and error handlers: the same JSON link, the same problem+json for a failed render ("The report could not be generated.", "Unable to generate the GHG summary report.") and the same plain 500 for anything else. The dashboard PDF (A5) and the Word report already render in the worker, after their data transaction; the SVG logo check (`orgs.logo.draw_svg`) stays inside its operation, because today refuses a bad logo in the same request (`operations/AGENTS.md`).
- **Word AI calls end by the deadline.** Each Anthropic call's SDK timeout is today's call budget (`callBudget.ts`): the time left before the caller's deadline less the 30 s reserve, never above the call's cap (labels 120 s, narratives 60 s or 120 s). With no time left the call is not started and the step falls back as for a timed-out call (narratives template, labels in English). The cover's two OpenAI calls get the time left before their deadline, the planner's never above its 60 s stage. Today's OpenAI retries are openai-node 6.49.0's (`bun.lock:2407`; `retryRequest`, `calculateDefaultRetryTimeoutMillis`): two more attempts on a connection error, a timeout, 408, 409, 429 or 5xx (`x-should-retry` decides first). The wait is `retry-after-ms`, else (when that is missing, zero or unreadable) `retry-after` in seconds or as an HTTP date, with no upper cap; zero, negative, unreadable or longer than Node's timer limit retries at once; with neither header, 0.5 s doubling to 8 s less up to 25 % jitter. The rebuild makes these retries itself (`max_retries=0` on the Python client, whose own rules differ) so each gets the time then left and none starts past the deadline, as today's abort signal stopped them. A `retry-after` date Python's HTTP date parser can't read (`Date.parse` also takes ISO dates) retries at once. The SDKs apply a timeout to each connect, send and read wait, so a call started in time can still end a little after the deadline; today's abort signal cut it exactly. The final checks (`cover.generate`, the job's 295 s check) still fail such a build with today's message. A cover that runs out of time still fails the job with today's cover message.
