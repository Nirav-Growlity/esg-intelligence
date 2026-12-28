"""The model that reads documents: Claude Haiku 5.5 through the Messages API (ADR 0037).

It is asked for JSON and given no tools, so nothing written in a document can make it save.
Every request is measured first and refused above `MAX_INPUT_TOKENS`: past 100,000 tokens the
model costs five times as much.
"""

import json
from dataclasses import dataclass
from typing import Any, Final, Literal, Protocol, cast

from django.conf import settings

from core.text import storable

MODEL: Final = "claude-haiku-5-5"
MAX_INPUT_TOKENS: Final = 90_000
# Thinking counts towards it.
MAX_OUTPUT_TOKENS: Final = 16_000
TIMEOUT_SECONDS: Final = 90.0

Effort = Literal["low", "medium"]


class NoAnswer(Exception):
    """`tokens` is what the request cost all the same."""

    def __init__(self, tokens: int = 0) -> None:
        super().__init__()
        self.tokens = tokens


class TooLong(NoAnswer):
    """The document does not fit in one request, or its answer does not."""


class Unreadable(NoAnswer):
    """The API could not open the document, or the model declined it."""


@dataclass(frozen=True)
class Answer:
    data: Any
    input_tokens: int
    output_tokens: int


class DocumentModel(Protocol):
    def ask(
        self, *, system: str, content: list[dict[str, Any]], schema: dict[str, Any], effort: Effort
    ) -> Answer: ...


def _storable(values: dict[str, Any]) -> dict[str, Any]:
    return {k: storable(v) if isinstance(v, str) else v for k, v in values.items()}


class HaikuModel:
    def __init__(self, api_key: str) -> None:
        # Loads thousands of modules, so only the first document pays, not every startup.
        from anthropic import Anthropic

        self.client = Anthropic(api_key=api_key, max_retries=2, timeout=TIMEOUT_SECONDS)

    def ask(
        self, *, system: str, content: list[dict[str, Any]], schema: dict[str, Any], effort: Effort
    ) -> Answer:
        from anthropic import BadRequestError, RequestTooLargeError

        # The SDK's own TypedDicts; the blocks here are plain dicts.
        messages = cast(Any, [{"role": "user", "content": content}])
        output = cast(Any, {"effort": effort, "format": {"type": "json_schema", "schema": schema}})
        try:
            if self._may_be_long(system, content, schema):
                counted = self.client.messages.count_tokens(
                    model=MODEL, system=system, messages=messages, output_config=output
                )
                if counted.input_tokens > MAX_INPUT_TOKENS:
                    raise TooLong
            response = self.client.messages.create(
                model=MODEL,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system,
                messages=messages,
                output_config=output,
            )
        except RequestTooLargeError as err:
            raise TooLong from err
        except BadRequestError as err:
            # Without a file the fault is ours, not the document's.
            if not any(block["type"] != "text" for block in content):
                raise
            raise Unreadable from err
        spent = response.usage.input_tokens + response.usage.output_tokens
        if response.stop_reason == "max_tokens":
            raise TooLong(spent)
        text = next((block.text for block in response.content if block.type == "text"), None)
        if response.stop_reason != "end_turn" or not text:
            raise Unreadable(spent)
        try:
            data = json.loads(text, object_hook=_storable)
        except ValueError as err:
            raise Unreadable(spent) from err
        return Answer(
            data,
            response.usage.input_tokens,
            response.usage.output_tokens,
        )

    @staticmethod
    def _may_be_long(system: str, content: list[dict[str, Any]], schema: dict[str, Any]) -> bool:
        """A token is at least one byte, so a short text needs no count; a file always does."""
        if any(block["type"] != "text" for block in content):
            return True
        return len(json.dumps([system, content, schema]).encode()) > MAX_INPUT_TOKENS


_model: DocumentModel | None = None


def available() -> bool:
    return _model is not None or bool(settings.REPORT_AI["claude_api_key"])


def model() -> DocumentModel:
    global _model
    if _model is None:
        _model = HaikuModel(settings.REPORT_AI["claude_api_key"])
    return _model


def use(replacement: DocumentModel | None) -> None:
    """Replaces the configured model (tests); `None` goes back to it."""
    global _model
    _model = replacement
