# assistant

The chat assistant beside every organization page (ADR 0038). A person asks, Claude Haiku looks things up with typed tools and writes the answer as a stream, and the server builds every table, chart and link in it. It reads; it saves nothing but its own conversations. It also reads the layout of a spreadsheet for the Add data window (ADRs 0040 and 0041) and remembers what its words were entered as; the browser makes the entries.

## Owns

- `models.py`: `Conversation` and `Message` (kind `person`: only their owner reaches them), `DailyUse` (kind `org`: tokens per day, no text and no person) and `SheetAnswer` (kind `org`: the option or site that a spreadsheet's word was entered as, once per question, field and word).
- `access.py`: who may use it (`person`, `may_use`), who may add spreadsheets (`sheet_person`) and what an answer runs as: `acting` opens a short transaction as the person's agent after checking them again, `own` one on their own conversations.
- `operations.py`: `assistant.ask`, `assistant.delete_conversation` and `assistant.remember_sheet_answers`, and `one_at_a_time` with `within_limits`, the lock and the limits per person and per organization that `sheets.py` shares.
- `api.py` (session only, under `/api/v1/assistant/`): `conversations`, `conversations/{id}`, `sheets/question`, `sheets/columns` and `sheets/words` (POSTs), `sheets/answers` (what is remembered), and `answers/{id}/stream`, a POST that answers with server-sent events and is not in the OpenAPI schema.
- `answering.py`: `claim` takes a waiting answer once; `stream` writes it. Events: `text`, `part`, `step`, `rewind` (keep the first `parts` parts, the last cut to `length`) and `end`.
- `tools.py`: `get_emissions`, `list_entries`, `find_gaps`. `parts.py`: what an answer is made of. `wording.py`: a result as the model reads it. `marks.py`: the `[[table:r1]]` marks that place a result. `pages.py`: the pages a link may name. `prompt.py`: the instructions and the conversation as sent.
- `sheets.py`: three closed questions about a spreadsheet's sample: `question` (whether its rows are entries, and a read for each kind of entry they make: the entry type, a category's method and the columns of its amounts), `columns` (for one read: the heading row, what each column fills, the words a heading gives for every row) and `words` (which option a word is entered as: sure, a best choice for the person to check, or leave the row out). They are reads, not operations. `PLACES` are the uses of a column that are no field of the form (`@site`, `@date`, `@month_amount`, ...).
- `figures.py`: figures in the person's own notation, and the check that an answer states only figures it was given.
- `model.py`: `HaikuChat`, the chat's call to Anthropic; `use(...)` for tests. `sheets.py` asks through `documents.model` instead.

## Invariants

- No SQL from the model, and no save: tools are typed reads that run as an agent principal, which `run_operation` refuses every save. A new tool applies its screen's feature gates and `reachable_sites`, like the three here.
- The model's tool input is untrusted and is validated before use. Sites go by number from the list it was given, never by id.
- Text a person typed (remarks, comments, free text answers, an entry's own source label) never reaches the model from a tool. A result field that could hold some is matched against our own lists first.
- An answer runs after its request has ended. Never `yield` inside `acting`, `own` or any transaction, and hold no connection while Claude writes.
- Access, the feature and whether the answer is still wanted are checked before every lookup. A newer question stops the running answer; a closed tab stores it as stopped.
- Earlier turns are sent as text and never change within a conversation, or the cached prefix is lost. A declined question leaves the conversation.
- `add-data` in `pages.py` is a window, not an address: the panel opens it. It is offered unless staff turned the organization's `documents_enabled` off. Asked to add data, the model links it and never says it added something.
- A sheet request, and reading or saving remembered answers, needs the assistant, `ghg.bulk_import` and `documents_enabled`. A request takes at most 20 rows, 60 columns and 80 characters a cell. The organization's list of sites and its remembered answers are no part of it: the browser looks those up itself.
- A sheet's answer is checked against what was offered: a question, field, column or option that was not is dropped, a word from a heading must stand in the sample, and one known unit never stands for another (`documents.units.differ`). A column of amounts belongs to one read, or it would be entered twice. A cell left blank (`NOT_STATED`) is never sure, never left out and never gets a unit. No answer holds an amount.
- A remembered word is stored as it is looked up: lower case, single spaces. `@leave_out` is never remembered. A site is saved and given only to people who reach it. An organization keeps the `MOST_REMEMBERED` answers used last. The browser checks each one against the list of today before it uses it.
- A sheet request also runs after its own request has ended, so the status is out by then: a failure is the `error` of a 200.
- Staff can't open it, also not while logged in as a client. The audit log gets ids and counts, and for each sheet request the file's or list's name and how many rows or words were sent; error messages and logs never quote a conversation (`parts.Private`). An error reporter added later must not send local variables.
- Limits: 8 requests an answer, each under 90,000 tokens (past 100,000 the price is five times higher), 30 questions in 5 minutes per person, 400 sheet requests in 5 minutes per person, `DAILY_TOKENS` per organization for both. A request cut short is counted by its size.
- The panel must render an answer's text without HTML, images or outside links: it is stored as the model wrote it.

## Running it

The web process needs `CLAUDE_API_KEY`; without one the assistant is hidden. Tests never call Anthropic.

## Tests

`tests/test_assistant_answers.py` (routes, streaming, stopping, limits, privacy), `tests/test_assistant_tools.py`, `tests/test_assistant_text.py` (marks and figures), `tests/test_assistant_model.py` (the request against a fake API), `tests/test_assistant_sheets.py` (the three questions, switches, limits, audit), `tests/test_assistant_sheet_answers.py` (what is remembered, for whom) and the assistant's rows in `tests/test_tenant_isolation.py`.
