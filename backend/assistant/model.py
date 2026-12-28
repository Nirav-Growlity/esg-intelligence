"""Claude Haiku 5.5 writing an answer, streamed, with the assistant's tools (ADR 0038)."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Final, Protocol, cast

import httpx2
import structlog
from django.conf import settings

log = structlog.get_logger(__name__)

MODEL: Final = "claude-haiku-5-5"
# Thinking counts towards it.
MAX_OUTPUT_TOKENS: Final = 8_000
# Between two events of a stream, not for the whole answer.
TIMEOUT_SECONDS: Final = 60.0


@dataclass(frozen=True)
class Text:
    text: str


@dataclass(frozen=True)
class Working:
    """The model thinks or writes a tool call: nothing to show, but it is alive."""


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    input: Any


@dataclass(frozen=True)
class Reply:
    """The end of one request."""

    stop_reason: str
    # The reply's blocks as the next request sends them back, thinking included.
    content: Any = ()
    calls: list[ToolCall] = field(default_factory=list)
    # Cached tokens included: they fill the window like the others.
    input_tokens: int = 0
    output_tokens: int = 0


Piece = Text | Working | Reply


class Interrupted(Exception):
    """The reply broke off after it began; asking again may work."""


class Unreachable(Exception):
    """Claude refused the request or could not be reached; the SDK has already tried again."""


class ChatModel(Protocol):
    def stream(
        self,
        *,
        system: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        answer_now: bool,
    ) -> Iterator[Piece]: ...

    def count(
        self,
        *,
        system: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> int: ...


class HaikuChat:
    def __init__(self, api_key: str) -> None:
        # Loads thousands of modules, so only the first question pays, not every startup.
        from anthropic import Anthropic

        self.client = Anthropic(api_key=api_key, max_retries=2, timeout=TIMEOUT_SECONDS)

    def stream(
        self,
        *,
        system: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        answer_now: bool,
    ) -> Iterator[Piece]:
        """The reply piece by piece, a `Reply` last. Closing the iterator ends the request."""
        from anthropic import APIError

        begun = False
        try:
            for piece in self._stream(system, messages, tools, answer_now):
                begun = True
                yield piece
        # ValueError: a tool call whose JSON can't be read, which eager input streaming allows.
        except (APIError, httpx2.HTTPError, ValueError) as err:
            log.warning("assistant_model_failed", begun=begun, error=type(err).__name__)
            raise (Interrupted if begun else Unreachable) from err

    def _stream(
        self,
        system: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        answer_now: bool,
    ) -> Iterator[Piece]:
        with self.client.messages.stream(
            model=MODEL,
            max_tokens=MAX_OUTPUT_TOKENS,
            # The SDK's own TypedDicts; the blocks here are plain dicts.
            system=cast(Any, system),
            messages=cast(Any, messages),
            tools=cast(Any, [{**tool, "eager_input_streaming": True} for tool in tools]),
            tool_choice={"type": "none"} if answer_now else {"type": "auto"},
            output_config={"effort": "medium"},
            # The conversation so far is read from the cache by the next request.
            cache_control={"type": "ephemeral"},
        ) as events:
            for event in events:
                yield Text(event.text) if event.type == "text" else Working()
            message = events.get_final_message()
        if message.stop_reason is None:
            raise Interrupted
        usage = message.usage
        yield Reply(
            stop_reason=message.stop_reason,
            content=message.content,
            calls=[
                ToolCall(block.id, block.name, block.input)
                for block in message.content
                if block.type == "tool_use"
            ],
            input_tokens=usage.input_tokens
            + (usage.cache_creation_input_tokens or 0)
            + (usage.cache_read_input_tokens or 0),
            output_tokens=usage.output_tokens,
        )

    def count(
        self,
        *,
        system: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> int:
        from anthropic import APIError

        try:
            counted = self.client.messages.count_tokens(
                model=MODEL,
                system=cast(Any, system),
                messages=cast(Any, messages),
                tools=cast(Any, tools),
            )
        except APIError as err:
            raise Unreachable from err
        return counted.input_tokens


_model: ChatModel | None = None


def available() -> bool:
    return _model is not None or bool(settings.REPORT_AI["claude_api_key"])


def model() -> ChatModel:
    global _model
    if _model is None:
        _model = HaikuChat(settings.REPORT_AI["claude_api_key"])
    return _model


def use(replacement: ChatModel | None) -> None:
    """Replaces the configured model (tests); `None` goes back to it."""
    global _model
    _model = replacement
