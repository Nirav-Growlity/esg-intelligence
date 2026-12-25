"""The text model behind the Word report's narratives and label translation (ADR 0021; today's
providers/anthropic.ts and ghg-word-report/callBudget.ts).

- Anthropic only, read with `CLAUDE_API_KEY`; no key gives no model, and the report uses its
  template text.
- The SDK never retries (`max_retries=0`): the report waits on the call and has its template text
  to fall back on. A second attempt with the rejection reasons is the caller's business.
- Each call's SDK timeout is the time left before the caller's deadline, less the reserve, never
  above the call's cap (`time_for_call`), and with nothing left no call starts. The SDK applies
  the timeout to each wait (connect, send, read), so it bounds a call without making it exact.
- Claude's structured output takes no `maxItems` and no `minItems` above 1; callers check the
  counts themselves.
"""

import json
import time
from typing import Any, Final, Protocol, cast

from django.conf import settings

# Time left after a model call for rendering the English fallback and saving the file.
FALLBACK_RESERVE: Final = 30.0
# A second attempt only pays off when a whole call still fits before the deadline.
MIN_RETRY: Final = 25.0
MAX_TOKENS: Final = 16000


class TextModel(Protocol):
    def generate_json(
        self, *, system: str, input: str, schema_name: str, schema: dict[str, Any], timeout: float
    ) -> Any:
        """The parsed JSON object; raises on an HTTP error, a timeout, a refusal or cut-off
        output."""


def call_budget(cap: float, deadline_at: float = float("inf")) -> float:
    """Seconds a call may take: its own cap, less what the deadline leaves after the reserve."""
    return max(0.0, min(cap, deadline_at - time.monotonic() - FALLBACK_RESERVE))


def time_for_call(cap: float, deadline_at: float) -> float:
    """The call's timeout (`call_budget`), or TimeoutError before a call with no time left."""
    budget = call_budget(cap, deadline_at)
    if budget <= 0:
        raise TimeoutError("No time is left for the model call.")
    return budget


def _without_item_counts(schema: Any) -> Any:
    if isinstance(schema, list):
        return [_without_item_counts(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    return {
        key: _without_item_counts(value)
        for key, value in schema.items()
        if key != "maxItems" and not (key == "minItems" and value > 1)
    }


class AnthropicModel:
    def __init__(self, model: str, api_key: str) -> None:
        # Loads thousands of modules, so only a report that uses it pays, not every startup.
        from anthropic import Anthropic

        self.model = model
        self.client = Anthropic(api_key=api_key, max_retries=0)

    def generate_json(
        self, *, system: str, input: str, schema_name: str, schema: dict[str, Any], timeout: float
    ) -> Any:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": input}],
            output_config={
                "effort": "low",
                "format": {
                    "type": "json_schema",
                    "schema": cast(dict[str, object], _without_item_counts(schema)),
                },
            },
            timeout=timeout,
        )
        text = next((block.text for block in response.content if block.type == "text"), None)
        if response.stop_reason != "end_turn" or not text:
            raise RuntimeError(f"Claude output was refused or incomplete ({response.stop_reason}).")
        return json.loads(text)


def text_model() -> TextModel | None:
    conf = settings.REPORT_AI
    if not conf["claude_api_key"]:
        return None
    return AnthropicModel(conf["claude_model"], conf["claude_api_key"])
