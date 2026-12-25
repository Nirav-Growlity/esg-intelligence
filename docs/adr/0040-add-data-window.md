# 0040 Add data: bills and spreadsheets from the assistant

- Status: accepted
- Date: 2026-12-24
- Decided by: the owner
- Amended by: ADR 0041 (decisions 1, 5, 6 and 7: several files and entry types at once, guesses filled in, rows added up, exact metric conversions)
- Settles: where a person adds files from the assistant, how a customer's own spreadsheet becomes entries, and what of it reaches Anthropic. Amends ADR 0017 (any sheet, not only the template; `.xls` and `.csv` too; its first rows leave the browser), ADR 0037 decisions 5 (the browser fills the rows, not the server, and the model also names the entry type and matches words) and 6 (on by default) and ADR 0038 decisions 1, 2 and 5 (a window of its own; the bills switch covers spreadsheets; a spreadsheet is not read on the worker). New behaviour with no counterpart in today's app, so it overrides nothing in the specs.

## Context

- Bills can be sent on `/documents` (ADR 0037). The assistant (ADR 0038) could only answer questions.
- The bulk import reads a sheet only when its headings are our template's. Customers keep their own registers: other headings, titles above them, a column for each month, totals between the rows, their own words for fuels and units.
- One sheet can hold thousands of amounts. A model that copies them can get one wrong, and nobody would see which.

## Options

| Choice | Option | Trade-off |
|---|---|---|
| Place | **A window over the page, opened from the assistant** | Room for a table, and the page stays where it was; one more surface beside `/documents` |
| | In the panel | Nothing opens; too narrow for a sheet's columns |
| Who reads the cells | **The browser; the model names the columns** | No amount comes from the model, and a long file costs what a short one does; the rules for dates, totals and units are ours to keep |
| | The model, from the whole file | Copes with any layout; cost grows with the rows, amounts pass through a model, all of the file leaves |
| | A parser and a job on the server | One place for the rules; an upload, a queue and a second parser that may convert cells differently (ADR 0017) |
| The file afterwards | **Not stored** | Nothing to keep or delete; an entry has no link back to its sheet |
| | Stored like a bill | A record to look back at; a customer's whole register kept for the few columns used |

## Decision

1. **One window for files.** Bills, invoices and spreadsheets are added from the assistant in a pop-up window. It keeps its uploads and a half-checked sheet while it is closed; a reload loses the sheet. One spreadsheet is open at a time. The `/documents` pages stay as they are. The owner decides later which place stays ("for now keep it in both the places we'll decide what to keep", 2026-12-24). Typed entries in the chat (ADR 0038, decision 6) are not part of this.
2. **The spreadsheet stays in the browser.** `.xlsx`, `.xls` and `.csv`, at most 5,000 rows and 60 columns a sheet. SheetJS opens it, and our code makes the entries from its cells. No amount is taken from an answer of the model.
3. **What goes to Anthropic**, through our server:
   - the first 20 rows that hold anything, 80 characters a cell, with the file's and the sheet's name. A site column or an amount in those rows is part of the sample;
   - the questions the organization has on, the form's field names, and up to 30 options of each list;
   - the words that match no option, from any row, with the options of their list. The words of a site column are not sent this way.

   The organization's own list of sites is never sent: the browser matches site names itself.
4. **On for every organization with the AI assistant.** Bills and spreadsheets come with the `ai_assistant` feature; nobody has to turn them on first. This replaces ADR 0037's "off by default". `documents_enabled` stays as an off switch for Growlity staff, for a customer who doesn't want files sent to Anthropic. An organization without the assistant has neither, whatever the switch says. Spreadsheets also need `ghg.bulk_import`; without it the window takes bills only. Outside agents stay off until staff turn them on.
5. **Three closed questions.** Which entry type, which column fills which field, and which option a word means. The server drops any answer that was not on offer, a word taken from a heading must stand in the rows that were sent, and one known unit is never matched to another (`documents/units.py`; Claude took MWh for kWh when the list had nothing else), nor is "'000 kWh" to "kWh". The person sees the answers and can change each one before anything is saved. When Claude doesn't answer, the person chooses.
6. **Nothing is guessed.**
   - Dates that can be read two ways (03/04/2026) are asked about once for the sheet. So are amounts (1.234), unless the sheet's other amounts or a comma-separated file settle it.
   - A period over two months keeps its month open. It is never divided.
   - A column whose heading, or a title above it, counts thousands, lakhs or millions is refused: the person writes the amounts in full in the file, or leaves the column out. So is a column in kg for a field whose label says tonnes.
   - A month that shows no year ("Apr", though Excel holds a whole date behind it) keeps the year open. A day shown without its year ("15-Apr") takes the one the workbook holds. "FY 2025" is no year, since it can end or begin in 2025, and a month whose own year differs from the one beside it stays open.
   - A unit in the heading, a title or the sheet's name goes before Claude's reading. When the sheet names none, the person is shown the unit even where the form has only one.
   - Total rows, hidden rows, rows without an amount and rows of a year without a form are left out and listed by their row number. Hidden sheets are not offered. A row that is the sum of those above it is a total row, whatever it is called, when it says less than they do or is the last one and has no date. "Total Energies" as a supplier is none while its row says where, when and what.
   - An amount merged over several rows or months is one entry. What those rows say differently stays open.
   - A decimal comma is read when the amount or its column can only mean one ("1,5"). In a column that shows both marks, "1,234" stays as it is written and is flagged. So is "1200 kWh", a number whose format prints a unit that neither the heading nor the row names, and one whose format shows another number than the cell holds (12500 as 12.5, 0.12 as 12%).
   - A word is matched only when an option means the same, and by its name only when one option has it. The rest wait for the person.
7. **Saved by the existing bulk create.** A batch holds one site and year, and one month for a GHG Protocol category, with at most 50 rows. Each is saved whole or not at all. Each has its own import id and `once: true`, which refuses an import id that already holds entries, so a batch whose answer got lost can be sent again without being saved twice. Rows for a month that already holds entries are pointed out, not blocked.
8. **No pending action.** The person who presses Add enters the data, as in the bulk import. The model has no tool and saves nothing. Maker-checker applies as it does to any entry.

## Consequences

- A customer's bills and the first rows of its spreadsheets can reach Anthropic as soon as one of its people sends a file, with no agreement asked for in the app. Migration `agents.0004` turned the switch on for the organizations that already had a row.
- Three routes under `/api/v1/assistant/sheets/`. They answer after the request's transaction has ended, so a failure comes as an `error` in a 200. Like the chat, each holds a server thread while Claude works.
- Their tokens count towards the organization's 20 million a day (ADR 0038, decision 11). A person can make 60 of these requests in 5 minutes; a file takes about five.
- Every request leaves an audit row: the file's or the list's name and how many rows or words were sent, never their contents. The saved entries are audited as bulk import rows. Each batch is its own import there, so a long sheet shows as several.
- Vehicle fuel bought by volume is offered to Stationary Combustion (Q1): Mobile Combustion (Q2) takes only distance by type of vehicle. This holds for bills too, whose hint said the opposite. The person can choose otherwise.
- The bill reader has the same check of units: an amount printed in MWh can't be entered as kWh, nor one in kg in a field whose label says tonnes. It covers every amount of a form that has a unit of its own, not only the main one.
- With both Scope 3 methods on, Claude is offered the DEFRA questions only, as with bills (ADR 0037). The person can still choose a category.
- The bulk import dialog keeps its template and its rules. Both now draw their rows with the same table.
- The rules for headings, dates and totals are written for the layouts we know. A layout they don't cover ends in open cells for the person, not in a wrong amount.
