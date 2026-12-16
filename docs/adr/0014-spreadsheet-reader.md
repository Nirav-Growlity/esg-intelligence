# 0014 Spreadsheet reader

- Status: accepted
- Date: 2026-12-15
- Decided by: the owner, during M3

## Context

Staff import the yearly DESNZ ("DEFRA") conversion factors into a factor draft (ADR 0013). DESNZ publishes the machine-readable "flat file" as `.xlsx` only, and the stack had no spreadsheet library. The file is uploaded by staff, so the parser handles untrusted input.

## Options

| Option | Trade-off |
|---|---|
| python-calamine 0.10 (MIT, Rust) | Fast, wheels for Python 3.15, no XML parsing in Python, so no XML-bomb exposure; reads only |
| openpyxl 3.1.5 (MIT) | Reads and writes, but last released June 2024, not tested past Python 3.11, and needs defusedxml for uploads |
| CSV only | No library, but staff would convert DESNZ's workbook by hand |

## Decision

python-calamine reads uploaded workbooks. Writing spreadsheets (M9 audit export) is a separate choice, made then.
