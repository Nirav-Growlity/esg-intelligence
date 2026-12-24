# assistant

The chat assistant beside every organization page (ADR 0038). A person asks, Claude Haiku looks things up with typed tools and writes the answer as a stream, and the server builds every table, chart and link in it. It reads; it saves nothing but its own conversations.

## Owns

- `models.py`: `Conversation` and `Message` (kind `person`: only their owner reaches them) and `DailyUse` (kind `org`: tokens per day, no text and no person).
- `access.py`: who may use it (`person`, `may_use`) and what an answer runs as: `acting` opens a short transaction as the person's agent after checking them again, `own` one on their own conversations.
- `operations.py`: `assistant.ask` and `assistant.delete_conversation`.
- `api.py` (session only, under `/api/v1/assistant/`): `conversations`, `conversations/{id}` and `answers/{id}/stream`, a POST that answers with server-sent events and is not in the OpenAPI schema.
- `answering.py`: `claim` takes a waiting answer once; `stream` writes it. Events: `text`, `part`, `step`, `rewind` (keep the first `parts` parts, the last cut to `length`) and `end`.
- `tools.py`: `get_emissions`, `list_entries`, `find_gaps`. `parts.py`: what an answer is made of. `wording.py`: a result as the model reads it. `marks.py`: the `[[table:r1]]` marks that place a result. `pages.py`: the pages a link may name. `prompt.py`: the instructions and the conversation as sent.
- `figures.py`: figures in the person's own notation, and the check that an answer states only figures it was given.
- `model.py`: `HaikuChat`, the only call to Anthropic; `use(...)` for tests.

## Invariants

- No SQL from the model, and no save: tools are typed reads that run as an agent principal, which `run_operation` refuses every save. A new tool applies its screen's feature gates and `reachable_sites`, like the three here.
- The model's tool input is untrusted and is validated before use. Sites go by number from the list it was given, never by id.
- Text a person typed (remarks, comments, free text answers, an entry's own source label) never reaches the model from a tool. A result field that could hold some is matched against our own lists first.
- An answer runs after its request has ended. Never `yield` inside `acting`, `own` or any transaction, and hold no connection while Claude writes.
- Access, the feature and whether the answer is still wanted are checked before every lookup. A newer question stops the running answer; a closed tab stores it as stopped.
- Earlier turns are sent as text and never change within a conversation, or the cached prefix is lost. A declined question leaves the conversation.
- Staff can't open it, also not while logged in as a client. The audit log gets ids and counts; error messages and logs never quote a conversation (`parts.Private`). An error reporter added later must not send local variables.
- Limits: 8 requests an answer, each under 90,000 tokens (past 100,000 the price is five times higher), 30 questions in 5 minutes per person, `DAILY_TOKENS` per organization. A request cut short is counted by its size.
- The panel must render an answer's text without HTML, images or outside links: it is stored as the model wrote it.

## Running it

The web process needs `CLAUDE_API_KEY`; without one the assistant is hidden. Tests never call Anthropic.

## Tests

`tests/test_assistant_answers.py` (routes, streaming, stopping, limits, privacy), `tests/test_assistant_tools.py`, `tests/test_assistant_text.py` (marks and figures), `tests/test_assistant_model.py` (the request against a fake API) and the person rows in `tests/test_tenant_isolation.py`.
