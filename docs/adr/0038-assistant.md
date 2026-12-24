# 0038 The assistant: one panel for questions and data entry

- Status: accepted; amended by ADR 0040
- Date: 2026-12-24
- Decided by: the owner, from three clickable designs and a research pass
- Settles: where people work with the built-in agent, whether it is a chatbot, who gets it, and what carries over from today's assistant. Amends ADR 0037 (its review screen, and "fixed steps over a free tool loop" for typed messages only) and ADR 0025 (a second built-in client; tools shared as functions). Overrides `docs/spec/assistant.md` where decisions 3, 4, 6, 9 and 10 say so.

## Context

- The owner rejected ADR 0037's "Bills and invoices" screens: they read as one more admin form. They asked for an assistant that does the work, then chose a panel docked beside every page over rows prepared in the entry pages and over an inbox page, with a full chatbot in it.
- Today's assistant lets the model write SQL behind a text rewrite (S17), trusts a session id chosen by the browser (S27), shows errors as answers, embeds every question with OpenAI and fine-tunes an OpenAI model that Claude answers never use. It only reads.
- The rebuild has the parts it lacked: views that apply site access, features and the approval rule; operations with a dry run; proposals a person confirms.

## Options

| Choice | Option | Trade-off |
|---|---|---|
| Place | **Panel beside every page** | Follows the person and feels like an agent; narrow, so big batches need a full-width view |
| | Rows prepared in the entry pages | Nothing new to learn; no conversation, work spread over pages |
| | Inbox page | Fastest for bulk; closest to the rejected screens |
| Who gets it | **Every plan with `ai_assistant`, as today** | No extra step per customer; data goes to Anthropic without a decision per customer |
| | A staff switch, off at first | A decision per customer; slower to roll out |
| Learning | **Ratings, reviewed corrections, knowledge base; no fine-tuning** | One vendor; fine-tuning never reached a Claude answer |
| | All of today's, with fine-tuning | Questions sent to a second vendor for no gain |
| Formatted answers | **Streamdown** (Apache-2.0) | Made for text that is still arriving; larger, and brings parts we switch off |
| | react-markdown (MIT) | Smaller and older; unfinished bold can flicker |
| Streaming | **Server-sent events from the web process** | First words at once, no new process; holds a server thread per answer |
| | Written by the worker, polled | Survives a closed tab; shares four slots with reports that run up to 295 s |

## Decision

1. **One panel.** Docked beside every organization page where the window leaves the page the width it is laid out for (1536px, or 1336px with the sidebar folded), over the page's edge on narrower ones, a full-screen sheet on phones, full width for large batches. It keeps its place and its running work while the person moves between pages. It replaces ADR 0037's screens once bills work in it; until then they stay behind their switch. "Agent proposals" stays for outside agents.
2. **Gate.** The `ai_assistant` feature, as today, and a Claude key. Bills also need `documents_enabled`, since a whole customer document leaves the server. It is on unless Growlity staff turned it off (ADR 0040, decision 4).
3. **Tools, never SQL.** The model gets a fixed set of typed tools. Each calls the same function as a screen, as the signed-in person. The chat and `/mcp` share those functions, not one tool list: the chat's results are compact and capped, and adding a chat tool never widens what an outside agent's token may read.
4. **The model acts as an agent.** Its tools run as an agent principal under a built-in client id, so the operation layer refuses every save except a proposal. The person's access and the feature are checked again before each tool.
5. **Typed messages may use a tool loop; documents may not.** A dropped file is read by ADR 0037's fixed steps on the worker, and its text never enters the conversation. Free text that people typed into entries (remarks, comments) is left out of tool results, and so is a factor source or option that is not one of ours, which an entry sent with its own factor can name.
6. **It proposes creates and updates.** A quantity must be one the person typed. The site, period, unit and old and new values show on the card. Nothing is prorated or converted. An entry the assistant is unsure of, and every update, starts unticked. A similar entry or waiting proposal is pointed out. Deleting and skipping are not offered: the assistant links to the entry. Flights wait for a distance source on the server (ADR 0037).
7. **Streaming.** Server-sent events from the web process. A spike showed the web server passes each piece on within 3 ms, notices a closed tab within a quarter of a second, and finishes 100 answers at once. The message is stored before the answer starts. No transaction, scope or database connection is held while the model writes. One answer runs at a time per person; an answer cut off by a closed tab is stored as stopped.
8. **Figures come from the server.** Tables, charts and entry cards are built from a tool's full result, chosen by the model by reference, and name their metric, sites, period, unit, Scope 3 method and time. Differences and percentages are computed on the server. DEFRA and GHG Protocol Scope 3 are never added together. Entry cards read the live proposal.
9. **Output.** No raw HTML and no images. The model names a page and the server writes the link; any other address stays plain text.
10. **Conversations are private.** A row policy per person, not per organization: colleagues, org admins and staff can't read them, and staff logged in as a client can't open the assistant. They are kept until the person deletes them, as today. The audit log records ids and counts, never the text. Entries the assistant can list include ones waiting for approval, which today's hides, because the person sees them in the grid; totals keep the approval rule.
11. **Limits.** `claude-haiku-5-5`, each request under 90,000 tokens, at most 8 model calls an answer, 30 messages in 5 minutes per person, and 20 million tokens a day per organization (about $2 of input). A request cut short is counted too. Older turns leave the request first.
12. **Ratings, corrections and knowledge** come last: thumbs, corrections that staff with `ai_settings.view` review before they are used, and Growlity articles and uploads searched with Postgres full text. No embeddings, no OpenAI, no fine-tuning.

## Consequences

- New Django app `assistant`; new frontend dependency `streamdown`.
- Build order: bills backend (ADR 0037) committed; the streaming spike with about 30 real questions; the chat; typed entries; bills in the panel; ratings and knowledge.
- Costs are small per message (tens of thousands of input tokens at $0.10 per million) but unbounded without decision 11, so tokens are stored per message.
- An accuracy set for chat (right tool, right site and period, right figure, refuses what it should) sits beside the one for bills. Both need a key.
