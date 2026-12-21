# 0020 Report files on the server

- Status: accepted
- Date: 2026-12-16
- Decided by: the owner, before M8

## Context

M8 writes the GHG report as Excel, the client-ready report as PowerPoint and Word, and PDFs through Gotenberg (ADR 0005, D7). Today's app uses ExcelJS, pptxgenjs (native charts) and the `docx` package, and patches a native, editable clustered column chart into the Word file (`reports.md`, "GHG client-ready Word"). Reports are stored under `reports/temp/` and handed out as signed links valid 3600 s; the GHG PDF and every client-ready format do this, the Excel file downloads directly, and a daily job removes report objects older than 24 hours (`reports.md`, "Cleanup"). The stack had no Office writer, no HTTP client for Gotenberg and no object storage client. Versions were checked on 2026-12-16.

## Options

| Need | Option | Trade-off |
|---|---|---|
| Excel | **XlsxWriter 3.3.6** | Active, write-only, covers images, merged cells, freeze panes and real numbers; python-pptx already depends on it |
| | openpyxl 3.1.5 | Reads too, which we don't need (python-calamine reads, ADR 0014); last release 2024 |
| PowerPoint | **python-pptx 1.0.2** | Stable, MIT, typed, native bar charts with number formats, tables, notes |
| | python-pptx2 | A one-maintainer fork; supply-chain risk |
| Word | **python-docx 1.2.0**, native chart built from python-pptx's chart XML | Typed, MIT; headers, page fields, borders and linked contents need low-level XML; keeps today's editable chart |
| | docxtpl | Designer templates, but LGPL, beta, and no chart help |
| | python-docx with the chart as an image | Simpler, but the chart is no longer editable as it is today |
| HTTP | **httpx** | Already a dependency of both AI SDKs (ADR 0021) |
| Object storage | **boto3** | The standard S3 client; works with R2 and RustFS; a large dependency |
| | minio-py, aiobotocore | Lighter, less common against R2 |
| | No storage in M8 | Every report synchronous; a 100 s proxy limit would cut off the Word report |

## Decision

- **XlsxWriter** writes the GHG report workbook.
- **python-pptx** writes the client-ready deck with native charts.
- **python-docx** writes the client-ready Word report. One small module in `reports/` turns python-pptx's chart XML writer into an inline Word chart part, so Figure 1 stays a native chart.
- **httpx** calls Gotenberg.
- **boto3** stores report files in R2 (RustFS locally) under `reports/temp/` and `reports/jobs/` and signs links valid 3600 s, as today. A Procrastinate cron job removes report objects older than 24 hours, listing every page (today's job read only the first 1,000 keys; crash fix).
- The Word report and the dashboard PDF run as Procrastinate jobs that the browser polls; a job and its status belong to the user who started it (S28). The GHG PDF, the deck and the PPTX return a signed link from the request, as today; the Excel file downloads directly.

## Consequences

- Five new backend dependencies; lxml and Pillow come with python-pptx and python-docx. CI proves they install on Python 3.15.
- The organization logo upload (M9) uses the same storage client.
- Poppins in the Word report shows only where the reader has the font installed, as today; python-docx does not embed fonts.
