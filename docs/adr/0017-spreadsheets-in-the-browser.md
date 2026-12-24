# 0017 Spreadsheets in the browser

- Status: accepted; amended by ADR 0040
- Date: 2026-12-15
- Decided by: the owner, during M4

## Context

GHG bulk entry (`entries.md`, E8 and the bulk import dialog) lets a user download a template workbook for a question and upload a filled `.xlsx`, which the dialog turns into editable grid rows before sending them in batches of 50. Today the dialog parses the workbook in the browser with SheetJS 0.20.1, so cell conversion (dates, numbers, the period cell) is SheetJS's. The stack had no library that writes workbooks, and python-calamine (ADR 0014) only reads.

## Options

| Option | Trade-off |
|---|---|
| SheetJS Community Edition 0.20.3 in the browser, for parsing and the template | The parser today's users rely on, so cells convert the same way; Apache-2.0; published on cdn.sheetjs.com, not npm (npm stops at 0.18.5, which has known vulnerabilities) |
| python-calamine on the server, XlsxWriter 3.3.6 for the template | Server-side control, but a different parser, so dates and numbers may convert differently than today |
| No `.xlsx` in M4, a paste-only grid | No library, but a feature today's users have goes missing |

## Decision

SheetJS CE 0.20.3, installed from the official tarball `https://cdn.sheetjs.com/xlsx-0.20.3/xlsx-0.20.3.tgz` (pinned in `package.json` and the lockfile), parses uploaded workbooks and writes the template workbook, both in the browser. The template's columns and option lists come from the forms API, which needs sign-in (v1-ghg-decisions A39). Uploaded files never reach the server: the dialog sends grid rows to the bulk create operation, which validates every row.

## Consequences

- Renovate does not track a tarball URL; check cdn.sheetjs.com for releases when dependencies are reviewed.
- The workbook parser runs on untrusted files in the user's own browser only.
