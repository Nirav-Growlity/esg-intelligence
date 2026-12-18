# reports

The GHG reports (M8, `docs/spec/reports.md`, `docs/spec/dashboard.md#reports-and-exports`; ADRs 0020 to 0022): the GHG report as PDF and Excel, the client-ready report as PowerPoint, PDF deck and Word, and the dashboard PDF. No models: files go to temporary object storage, jobs to status files.

## Owns

- `summary.py`: the GHG report's data (today's `getReportSummary`) from `ghg.totals`. Scope blocks of counted entries, scope totals, grand totals and avoided emissions from the engine, the Scope 3 choice applied.
- `numbers.py`: shown numbers (`formatReportNumber`, 2-place figures, shares, change against baseline), rounded in `Decimal` (ADR 0016).
- `access.py`: feature keys per route, the caller's sites, the read-only "login as" refusal.
- `gotenberg.py`: HTML to PDF or PNG, and PDF merge, through Gotenberg.
- `after_commit.py`: `AfterCommit`, the response a route finishes once the request's transaction has committed.
- `storage.py`: report files through `files.storage` (R2, RustFS locally), signed links valid 3600 s, cleanup.
- `jobs.py`, `tasks.py`, `builders.py`: report jobs on the Procrastinate worker, their status files, the daily cleanup.
- `api.py`, mounted at `/api/v1/reports`, with one router per area in `routes/` and `GET /jobs/{job_id}` (`reports_job`):
  - `routes/ghg.py`: `GET /ghg/preview` (the report page's data), `POST /ghg/pdf` (signed link), `GET|POST /ghg/xlsx` (the file itself).
  - `routes/client_ready.py`: `GET /client-ready/options` (financial years), `POST /client-ready/generate` (pptx and pdf: signed link; docx: 202 and a job).
  - `routes/dashboard.py`: `POST /dashboard/pdf` (202 and a job).
- The GHG report: `ghg_report.py` (request rules, header details), `columns.py` (detail table columns and cells from the question's form for the report's start year), `ghg_pdf.py` with `templates/reports/ghg_report.html` and `ghg_footer.html` (A2 landscape), `ghg_excel.py` (XlsxWriter).
- The client-ready report: `client_ready.py` (financial-year options, sites, the year reports, sources, the compacted rows for Word), `deck_pptx.py` (python-pptx, native charts), `deck_pdf.py` with `templates/reports/deck*.html` and `assets/` (16:9 slides, ECharts from `frontend/node_modules`), `word/` (python-docx, the native Word chart, AI narratives and labels, the cover).
- The dashboard PDF: `dashboard_pdf.py`, printed from the frontend's print entry (`frontend/print`, built by `bun run build:print` into `REPORT_PRINT_DIR`) with `dashboard.api.build`'s figures.
- Labels: the GHG PDF, Excel and page preview read `reports.ghgFile` in the request cookie's locale (`ReportRequest.ui_locale`, set in `routes/ghg.py` from `core.locale.request_locale`), as today's next-intl config does. Question names follow the body's `locale`; so do the Excel's fixed English-or-German labels (`excel_text`) and today's German header table, which apply only when that locale is exactly `de`. The Word report's labels are translated by the model at run time (`word/labels.py`, as today); the deck stays English.
- `sums.py`: the sums today's renderers make from entries themselves (ADR 0022), each with its source line: the GHG PDF's per-entry sums (`info.emissions || emission`), the Excel question total (`info.emissions ?? emission`, every methodology for a C code), and the client-ready source emissions and Facility Contribution (by site name).

## Invariants

- Report figures come from `ghg.totals` (`summary.build`, `summary.question_total`, `engine.by_financial_year`). The only exceptions are the sums today's renderers make from entries themselves, kept on purpose (ADR 0022) and listed in `sums.py`; each has its own test.
- What counts is `counted_entries`: live sites, undeleted, approved only under maker-checker, with a stored emission. Today's report query applies the same through its default connection (`database.tsx:42`).
- No render runs inside a database transaction. A synchronous route reads its data, checks access and builds its HTML in the view, inside the request's transaction and org scope, then returns `AfterCommit(request, finish)`. Django renders it after the commit: the request's connection is closed, then `finish` renders, uploads and signs, reading nothing from the database. Its result and errors go through the API's own handlers, so the answer is the view's. Jobs read in `JobContext.scope()` and render after it.
- Every Gotenberg render carries all it needs in the request. The service runs without network access; chart data goes in as JSON (`json_script`) and client text is escaped.
- A job's status is read only by the user who started it, only while its feature keys stay enabled. Failures show a fixed message, never the raw error. The worker stamps `startedAt` when it picks a job up; a build still `processing` past `BUILD_LIMIT_SECONDS` reads as failed (its worker died), without the status file being changed. A job still queued is never failed by age.
- Errors are problem+json; no stack trace leaves the server (today's GHG PDF route returned it: FIX).
- No Word AI call starts after its deadline, and each has the time left as its SDK timeout (applied per connect, send and read wait, so a bound, not an exact cut). Anthropic calls take `ai.time_for_call` as their SDK timeout (today's budget: the time left less the 30 s reserve, under the call's cap) and are not started with none left. The cover's OpenAI calls run through `cover._within`: the time left as the timeout, today's openai-node 6.49.0 retries made there by its rules (`retryRequest`: any Retry-After the server sends, at once for zero or less, else node's backoff; `max_retries=0` on the Python client), none started past the deadline.

## Tests

- `tests/test_golden_reports.py` and `tests/test_golden_client_ready.py`: report and year-report figures per golden org and financial year against the golden yearly file (skipped unless `GOLDEN_DIR` is set).
- `tests/test_reports_ghg.py`, `test_reports_client_ready.py`, `test_reports_dashboard_pdf.py`: each has one real render through Gotenberg, skipped when `http://localhost:3000` does not answer.
- `tests/test_reports_word.py`: the document, its chart, the narratives, labels and cover with fake providers, and the job end to end. Word needs no Gotenberg.
