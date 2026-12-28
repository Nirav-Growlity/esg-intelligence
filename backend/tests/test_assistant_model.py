"""The streamed Haiku request, against a fake Anthropic API. No database and no network."""

import json
from collections.abc import Callable
from typing import Any

import httpx2 as httpx
import pytest
from anthropic import Anthropic

from assistant.model import HaikuChat, Interrupted, Reply, Text, ToolCall, Unreachable, Working
from assistant.tools import specs

SYSTEM = [{"type": "text", "text": "Help."}]
ASKED = [{"role": "user", "content": "How much?"}]
Respond = Callable[[httpx.Request], httpx.Response]


def sse(*events: dict[str, Any]) -> bytes:
    return b"".join(
        f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode() for event in events
    )


def start() -> dict[str, Any]:
    return {
        "type": "message_start",
        "message": {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-haiku-5-5",
            "content": [],
            "stop_reason": None,
            "stop_sequence": None,
            "usage": {
                "input_tokens": 200,
                "cache_creation_input_tokens": 30,
                "cache_read_input_tokens": 4_000,
                "output_tokens": 1,
            },
        },
    }


def block(index: int, body: dict[str, Any], *deltas: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"type": "content_block_start", "index": index, "content_block": body},
        *({"type": "content_block_delta", "index": index, "delta": d} for d in deltas),
        {"type": "content_block_stop", "index": index},
    ]


def thinking(index: int) -> list[dict[str, Any]]:
    return block(
        index,
        {"type": "thinking", "thinking": "", "signature": ""},
        {"type": "signature_delta", "signature": "signed"},
    )


def words(index: int, *texts: str) -> list[dict[str, Any]]:
    return block(
        index,
        {"type": "text", "text": ""},
        *({"type": "text_delta", "text": text} for text in texts),
    )


def tool(index: int, *json_parts: str) -> list[dict[str, Any]]:
    return block(
        index,
        {"type": "tool_use", "id": "toolu_1", "name": "find_gaps", "input": {}},
        *({"type": "input_json_delta", "partial_json": part} for part in json_parts),
    )


def finish(reason: str) -> list[dict[str, Any]]:
    return [
        {
            "type": "message_delta",
            "delta": {"stop_reason": reason, "stop_sequence": None},
            "usage": {"output_tokens": 60},
        },
        {"type": "message_stop"},
    ]


def chat(respond: Respond) -> HaikuChat:
    made = HaikuChat("test")
    made.client = Anthropic(
        api_key="test",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(respond)),
    )
    return made


def replies(*events: dict[str, Any], answer_now: bool = False) -> tuple[list[Any], dict[str, Any]]:
    sent: dict[str, Any] = {}

    def respond(request: httpx.Request) -> httpx.Response:
        sent.update(json.loads(request.content))
        return httpx.Response(
            200, content=sse(*events), headers={"content-type": "text/event-stream"}
        )

    pieces = chat(respond).stream(
        system=SYSTEM, messages=ASKED, tools=specs(), answer_now=answer_now
    )
    return list(pieces), sent


def test_words_arrive_one_by_one_and_the_reply_last() -> None:
    pieces, sent = replies(start(), *thinking(0), *words(1, "It is ", "12."), *finish("end_turn"))

    assert [p.text for p in pieces if isinstance(p, Text)] == ["It is ", "12."]
    assert Working() in pieces
    reply = pieces[-1]
    assert isinstance(reply, Reply)
    assert (reply.stop_reason, reply.calls) == ("end_turn", [])
    # Cached tokens fill the window too.
    assert (reply.input_tokens, reply.output_tokens) == (4_230, 60)
    assert [b.type for b in reply.content] == ["thinking", "text"]
    assert reply.content[0].signature == "signed"
    assert sent["model"] == "claude-haiku-5-5"
    assert sent["tool_choice"] == {"type": "auto"}
    assert "thinking" not in sent


def test_a_tool_call_comes_with_its_input() -> None:
    pieces, _ = replies(
        start(), *tool(0, '{"start": "2025-01"', ', "end": "2025-12"}'), *finish("tool_use")
    )

    assert pieces[-1].calls == [
        ToolCall("toolu_1", "find_gaps", {"start": "2025-01", "end": "2025-12"})
    ]


def test_the_last_request_may_not_call_a_tool() -> None:
    _, sent = replies(start(), *words(0, "12."), *finish("end_turn"), answer_now=True)

    assert sent["tool_choice"] == {"type": "none"}
    # Still named: earlier calls in the conversation refer to them.
    assert {t["name"] for t in sent["tools"]} == {"get_emissions", "list_entries", "find_gaps"}


@pytest.mark.parametrize(
    "events",
    [
        # The connection ends in the middle.
        [start(), *words(0, "Hal")],
        [start(), *tool(0, '{"start": nonsense')],
        [
            start(),
            *words(0, "Hal"),
            {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}},
        ],
    ],
)
def test_a_reply_that_breaks_off(events: list[dict[str, Any]]) -> None:
    with pytest.raises(Interrupted):
        replies(*events)


@pytest.mark.parametrize("status", [400, 401, 429, 529])
def test_a_refused_request(status: int) -> None:
    def respond(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status, json={"type": "error", "error": {"type": "x", "message": "no"}}
        )

    with pytest.raises(Unreachable):
        list(chat(respond).stream(system=SYSTEM, messages=ASKED, tools=[], answer_now=False))
    with pytest.raises(Unreachable):
        chat(respond).count(system=SYSTEM, messages=ASKED, tools=[])


def test_no_answer_at_all() -> None:
    def respond(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    with pytest.raises(Unreachable):
        list(chat(respond).stream(system=SYSTEM, messages=ASKED, tools=[], answer_now=False))
