# 0021 AI providers for reports

- Status: accepted
- Date: 2026-12-16
- Decided by: the owner, before M8
- Settles: "AI provider" in the open items of `docs/adr/README.md`, for reports only. The product's agents (M10) decide their own.

## Context

The client-ready Word report has AI-written narratives and an AI cover (`_platform/ai-features.md`, "Report authoring"). Today the text comes from Anthropic, `claude-haiku-5-5` by default, read with `CLAUDE_API_KEY` only, with no retries; with no key, or in tests, or when the output fails its checks, the report uses fixed template text. The cover is planned by an OpenAI text model and drawn by an OpenAI image model (`gpt-image-2.5-flare`, 1120 × 1584 PNG, the logo edited in when there is one); a cover failure stops the report with a 503. Anthropic offers no image generation. Checked on 2026-12-16: `anthropic` 2.21.0 has structured outputs; `openai` 3.70.0; Haiku 5.5 costs $0.10 input and $0.50 output per million tokens.

## Options

| Option | Trade-off |
|---|---|
| **Anthropic SDK for text, OpenAI SDK for the cover** | Same vendors and models as today; two keys |
| pydantic-ai for text, OpenAI SDK for the cover | Provider switch by setting, at the cost of an extra layer nobody needs yet |
| Anthropic text only, a designed cover | One vendor, but drops today's AI cover, so it would override behaviour |

## Decision

- **`anthropic`** writes the Word narratives with `claude-haiku-5-5`, structured output checked by Pydantic, today's prompt rules, limits and template fallback. The key is `CLAUDE_API_KEY`; the model can be set with `CLAUDE_MODEL`.
- **`openai`** plans and draws the cover with today's models, pinned to dated snapshots in settings. The key is `OPENAI_API_KEY`. A cover failure stops the report, as today.
- Only the facts listed in `ai-features.md` leave the server. Messages API calls qualify for zero data retention.

## Consequences

- Tests never call a provider; a fake client stands in, and the template path is tested on its own.
- Variable names go in `.env.example`; values never enter the repository.
