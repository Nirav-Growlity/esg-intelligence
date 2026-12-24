# 0037 Built-in data entry agent and compact forms

- Status: accepted; amended by ADRs 0038 and 0040
- Date: 2026-12-23
- Decided by: the owner
- Settles: the product agent's model and where it runs (ADR 0021 left both open), what customer data it may send, and how ERP rows will arrive. Amends ADR 0025 (a second, built-in agent beside outside agents) and ADR 0021 (whole documents may leave the server for this agent only). New behaviour with no counterpart in today's app, so it overrides nothing in the specs.

## Context

- M10 lets outside agents read forms and propose entries that a person confirms. Nothing in the product reads a customer's own bills or spreadsheets.
- Claude Haiku 5.5 costs $0.10 / $0.50 per million input / output tokens for a prompt up to 100,000 tokens, and five times that for a longer one. Cached tokens count towards the length.
- A 2026 form with its factors is up to 496 KB of JSON (C1; Q8 is 171 KB), so one `get_form` call can pass that limit alone. Most of it is factors, long option lists (Q8 has 415 materials) and fields another methodology uses.
- `ghg.create_entry` has no duplicate check, and a proposal's confirm needs the outside-agent switch.

## Options

| Choice | Option | Trade-off |
|---|---|---|
| Where it runs | **Our Procrastinate worker, Messages API** | Org scope, live checks and audit stay in our code; we maintain the steps |
| | Anthropic Managed Agents | Less code; beta, $0.08 per running hour, session history kept until deleted |
| Shape | **Fixed steps, the server submits** | The model gets no write tool, so text in a document can't cause a write; a retry can't word a proposal differently |
| | Free tool loop | More flexible; resends the document every turn, retries can duplicate |
| Customer documents | **Sent whole, per-org switch** | Reads photos and scans; the customer's document reaches Anthropic |
| | Extracted text only | Less leaves the server; no photos or scans, and a new PDF library |
| ERP rows | **Wait for a person** | Same rule as agents; someone confirms each batch |
| | Saved directly | Automatic; a wrong mapping reaches the totals unseen |

## Decision

1. **Model.** `claude-haiku-5-5`, under 100,000 tokens a request. Requests are counted before they are sent and refused above 90,000.
2. **Compact forms.** `ghg.brief` returns the fields the answers so far make visible, at most 40 options a field with a word search, and what is still wrong. It holds no factors. The rules are `ghg.validation`'s own, plus two things the entry form does in the browser: a flight must give its distance (the browser works it out from the airports, ADR 0018; the server has none), and a calculated field comes with its formula. Outside agents get it as the MCP tool `get_form_fields`; `get_form` stays. No step of any 2026 form passes 8 KB; a test walks each one.
3. **Bills and invoices** (PDF or image) run as fixed steps on our worker: read the document into lines, fill each line's compact form, validate on the server with one correction, then submit `ghg.create_entry` proposals under the key `<document>:<line>`. The person confirms in the queue, with the document beside the values.
4. **Never prorated or converted.** A bill that covers two months, or a unit the form doesn't have, is flagged for the person.
5. **Spreadsheets.** The model only maps the customer's columns; server code fills the existing bulk import grid and the person saves it, so today's bulk rules hold.
6. **Its own switch**, per organization, set by Growlity staff, apart from the outside-agent switch. Off by default at first; on for every organization with the AI assistant since ADR 0040, decision 4.
7. **Documents** belong to the run. A confirmed entry keeps its document as the Supporting Document; the rest are deleted after 30 days. The same file sent again in an organization is flagged.
8. **ERP systems** come later as their own milestone and ADR: credentials per organization, and rows that wait in the same queue for a person.

## Consequences

- Steps 2, 3, 4, 6 and 7 are built (`backend/documents`). Spreadsheets (5) follow. Accuracy is still to be measured on made-up documents: ADR 0040 turned reading on for everyone with the assistant before that was done.
- Documents are read on two lanes of the worker that also builds reports, one org always on the same lane, so a pile of bills can't hold up reports. A job whose worker died is let go within 5 minutes and tried once more.
- With both Scope 3 methods on, the reader uses the DEFRA questions only, so one bill isn't entered under each.
- A number that isn't in the first reading of the bill is refused when its form is filled. The reading itself is the model's and isn't compared with the file, so a bill with hidden or misleading text can still be read wrong: the person checks it beside the bill.
- Flights read by the built-in agent need a distance source on the server before they can be proposed; until then a flight is left for the person.
- The owner sees a preview of the review screen before it is built.
