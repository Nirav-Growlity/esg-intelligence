# documents

Bills and invoices a person sends to be read into GHG entries (ADR 0037). Claude Haiku reads the file on the worker, each line becomes a proposal in the review queue (`agents`), and the person confirms it beside the bill. New in the rebuild.

## Owns

- `models.py`: `Document` (`documents_document`, kind `org`: file, sender, status, supplier, invoice number, tokens used, `repeat_of`) and `DocumentLine` (`documents_line`, kind `org`: what was read, the entry made from it, and its problem or its proposal).
- `reading.py`: `run`, the fixed steps: read the file into lines, fill each line's form, store the lines and submit the proposals in one transaction. `proposal` is the one place a line becomes a `ghg.create_entry` input.
- `filling.py`: `fill`, one line's compact form (`ghg.brief`) answered step by step, with one correction.
- `model.py`: `HaikuModel.ask`, the only call to Anthropic; `available()` (a `CLAUDE_API_KEY` is set) and `use(...)` for tests. `prompts.py`: the prompts and their output schemas.
- Shared with `assistant/sheets.py` (ADR 0040): `model()` with its `TooLong` and `Unreadable` (`tokens` is what the failed request cost), `units.differ`, `prompts.FORMS` (what each question's form takes), `prompts.object_schema` and `reading.codes_offered` (the questions the org has on). A change to one of them changes how spreadsheets are read.
- `prompts.py`: `QUESTIONS` says what each question is about, for the assistant's chat too; `FORMS` says what its form takes, for sorting lines and rows.
- `units.py`: `differ`, whether an option is a known unit and the text another one, or many of it ("'000 kWh"); `other_size`, the same only within one kind of measure; `named_in`, the unit a field's label gives. A unit it doesn't know is let through.
- `lines.py`: `state_of`, a line's state (`open`, `ready`, `confirmed`, `dismissed`), read from its proposal and never stored.
- `tasks.py`: `documents.read` (two lanes by org), `documents.recover_stalled` (every 5 minutes) and `documents.discard_old` (daily at 00:45).
- `api.py` (session only, under `/api/v1/documents/`): `list`, `document/{id}` and `document/{id}/file` (a redirect to a fresh signed link). An org admin sees the org's documents, others their own.

## Operations

`documents.start_upload`, `documents.read`, `documents.complete_line` (the person settles an open line, which then waits in the queue) and `documents.dismiss_line`. Confirming, editing and rejecting a proposal are the queue's own (`agents.confirm`, `agents.edit`, `agents.reject`).

## Invariants

- The model has no tools and saves nothing. Text in a document can at most word a proposal, which a person confirms.
- Nothing is sent to Anthropic unless the org has the `ai_assistant` feature and staff haven't turned its `documents_enabled` switch off (`agents.auth.agents_enabled`). The rows of a spreadsheet need the same, checked in `assistant/sheets.py`. The switch and the person's access are checked again before the file is sent, every 2 seconds while lines are filled, and before the proposals are stored; a request already sent still finishes. Staff can't send documents, also not while logged in as a client.
- The model chooses a site and question by number from what the person can reach and the org has on; anything else is dropped. With both Scope 3 methods on, only the DEFRA questions are offered.
- A number in a filled form must be one of the first reading's. That reading is the model's own, and nothing compares it with the file: the person does, with the bill beside it. An amount printed in one known unit can't be filled in as another, whether the form asks for the unit or its label names it (`filling._in_other_units`). Nothing is prorated or converted: a period over two months, or a unit the form lacks, leaves the line open. So does a flight.
- A request is counted before it is sent and refused above 90,000 tokens; past 100,000 the price is five times higher.
- An org sends at most 500 documents a day. When the person chose the site, no other site's name or address is sent.
- No transaction is open during a request. A run stores all its lines or none, so a retry can't duplicate proposals, and only the first run to finish counts. A line the model fails on is stored open; the others are kept.
- Only the sender settles or confirms a document's lines. A repeat is flagged across the org, but names the other file only to someone who may see it.
- An entry made from a document keeps the file as its Supporting Document. `Context.attachment_key` carries it and only the server sets it. One file serves every entry read from it, so an entry that drops it leaves the object; only `discard_old` deletes it, 30 days on, when no entry or waiting proposal uses it.

## Running it

The worker needs `CLAUDE_API_KEY`, and so does the web process, which hides the screen without one. Tests never call Anthropic.

## Tests

`tests/test_documents.py` (reading, settling, dismissing, access, the switch, repeats, cleanup), `tests/test_documents_queue.py` (lanes and recovery of a dead worker's job) and `tests/test_documents_model.py` (the request, the token limit, refusals).
