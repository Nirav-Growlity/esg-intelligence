"""The Haiku client's limits, against a fake Anthropic API, and filling the real 2026 forms with
a scripted model. No database and no network."""

import json
from collections.abc import Callable
from typing import Any

import httpx2 as httpx
import pytest
from anthropic import Anthropic

from documents.filling import NOT_ON_DOCUMENT, fill, number
from documents.model import MODEL, Answer, HaikuModel, NoAnswer, TooLong, Unreadable
from tests.test_form_brief import YEAR, config

PDF_BLOCK = {
    "type": "document",
    "source": {"type": "base64", "media_type": "application/pdf", "data": "JVBERi0="},
}
TEXT_BLOCK = {"type": "text", "text": "Sites: 1. Pune"}
SCHEMA: dict[str, Any] = {"type": "object", "properties": {}, "additionalProperties": False}


class Api:
    def __init__(self, *, tokens: int = 10, reply: dict[str, Any] | None = None) -> None:
        self.tokens = tokens
        self.reply = reply or message('{"lines": []}')
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/v1/messages")
        self.calls.append((path, json.loads(request.content)))
        if path == "/count_tokens":
            return httpx.Response(200, json={"input_tokens": self.tokens})
        if self.reply.get("type") == "error":
            return httpx.Response(400, json=self.reply)
        return httpx.Response(200, json=self.reply)


def message(text: str, stop: str = "end_turn") -> dict[str, Any]:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": MODEL,
        "content": [
            {"type": "thinking", "thinking": "", "signature": "s"},
            {"type": "text", "text": text},
        ],
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {"input_tokens": 1200, "output_tokens": 30},
    }


def ask(api: Callable[[httpx.Request], httpx.Response], *content: dict[str, Any]) -> Answer:
    model = HaikuModel("test")
    model.client = Anthropic(
        api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(api))
    )
    return model.ask(system="Read.", content=list(content), schema=SCHEMA, effort="medium")


def test_a_document_is_counted_then_sent() -> None:
    api = Api()

    answer = ask(api, PDF_BLOCK, TEXT_BLOCK)

    assert answer == Answer({"lines": []}, 1200, 30)
    assert [path for path, _ in api.calls] == ["/count_tokens", ""]
    sent = api.calls[1][1]
    assert sent["model"] == "claude-haiku-5-5"
    assert "tools" not in sent
    assert sent["output_config"]["effort"] == "medium"


def test_a_request_over_the_limit_is_never_sent() -> None:
    api = Api(tokens=90_001)

    with pytest.raises(TooLong):
        ask(api, PDF_BLOCK)

    assert [path for path, _ in api.calls] == ["/count_tokens"]


def test_short_text_needs_no_count_and_long_text_does() -> None:
    short, long = Api(), Api()
    ask(short, TEXT_BLOCK)
    ask(long, {"type": "text", "text": "x" * 90_001})

    assert [path for path, _ in short.calls] == [""]
    assert [path for path, _ in long.calls] == ["/count_tokens", ""]


BAD = {"type": "error", "error": {"type": "invalid_request_error", "message": "Bad PDF"}}


@pytest.mark.parametrize(
    ("reply", "raised"),
    [
        (message("", "refusal"), Unreadable),
        (message('{"lines": [', "max_tokens"), TooLong),
        (BAD, Unreadable),
    ],
)
def test_an_unusable_reply_says_why(reply: dict[str, Any], raised: type[NoAnswer]) -> None:
    with pytest.raises(raised) as failure:
        ask(Api(reply=reply), PDF_BLOCK)
    # A reply that came was paid for.
    assert failure.value.tokens == (0 if reply is BAD else 1230)


# Filling


class Steps:
    def __init__(self, *steps: dict[str, Any]) -> None:
        self.steps = list(steps)
        self.asked: list[dict[str, Any]] = []

    def ask(self, *, content: list[dict[str, Any]], **_: Any) -> Answer:
        self.asked.append(json.loads(content[0]["text"]))
        return Answer(self.steps.pop(0), 10, 1)


def step(finished: bool = False, search: Any = None, **values: str) -> dict[str, Any]:
    return {
        "values": [{"id": k, "value": v} for k, v in values.items()],
        "search": [{"id": k, "words": v} for k, v in (search or {}).items()],
        "finished": finished,
    }


def line(quantity: str, *facts: str) -> dict[str, Any]:
    return {
        "description": "",
        "quantity": quantity,
        "unit": "",
        "amount": "",
        "facts": [{"name": "", "value": value, "unit": ""} for value in facts],
    }


def test_a_long_list_is_searched_then_answered() -> None:
    """Q8 lists 415 materials."""
    model = Steps(step(search={"type": "copper"}), step(finished=True), step(finished=True))

    fill(model, config("Q8"), line("5"), year=YEAR)

    offered = next(f for f in model.asked[1]["fields"] if f["id"] == "type")
    assert offered["optionCount"] < 415
    assert all("copper" in json.dumps(o).lower() for o in offered["options"])


@pytest.mark.parametrize("code", ["Q10", "C6"])
def test_a_flight_is_left_to_the_person(code: str) -> None:
    model = Steps(step(methodology="distance_based_method"), step(travel_category="air"))

    filled = fill(model, config(code), line("1"), year=YEAR)

    assert filled.problem == "flight"


def test_a_number_from_the_line_is_kept_and_another_is_not() -> None:
    model = Steps(step(finished=True, consumption="5"), step(finished=True, consumption="5.5"))

    filled = fill(model, config("Q8"), line("5"), year=YEAR)

    assert model.asked[1]["answers"] == {"consumption": 5}
    assert "consumption" not in filled.payload
    assert filled.errors["consumption"] == NOT_ON_DOCUMENT


def test_a_form_that_never_finishes_stops() -> None:
    model = Steps(*[step() for _ in range(50)])

    filled = fill(model, config("Q8"), line("5"), year=YEAR)

    assert filled.problem == "values"
    assert len(model.asked) == 10


def test_a_worked_out_total_is_left_to_the_person() -> None:
    """C14's total is a calculated field: nothing on the server checks its sum."""
    model = Steps(
        step(methodology="frenchises_specific_method"),
        step(finished=True, fsm_total_emissions="900"),
        step(finished=True, fsm_total_emissions="5"),
    )

    filled = fill(model, config("C14"), line("5"), year=YEAR)

    assert model.asked[2]["stillWrong"]["fsm_total_emissions"] == NOT_ON_DOCUMENT
    assert filled.payload["fsm_total_emissions"] == 5


def test_a_floor_area_is_a_number_though_its_field_is_text() -> None:
    """C14 multiplies it into the emission."""
    model = Steps(
        step(methodology="average_data_method"),
        step(ad_method="Floor Area Method"),
        step(finished=True, ad_floor_area="700"),
        step(finished=True, ad_floor_area="5"),
    )

    filled = fill(model, config("C14"), line("5"), year=YEAR)

    assert model.asked[3]["stillWrong"]["ad_floor_area"] == NOT_ON_DOCUMENT
    assert filled.payload["ad_floor_area"] == "5"


def test_null_characters_are_dropped_from_a_reply() -> None:
    """Postgres stores none, and its error would quote the bill's text into the log."""
    api = Api(
        reply=message('{"supplier": "City\\u0000 Fuels\\ud800", "lines": [{"unit": "l\\u0000"}]}')
    )

    assert ask(api, TEXT_BLOCK).data == {"supplier": "City Fuels", "lines": [{"unit": "l"}]}


def test_a_reply_that_is_not_json_is_unreadable() -> None:
    with pytest.raises(Unreadable):
        ask(Api(reply=message("Here is the bill")), TEXT_BLOCK)


@pytest.mark.parametrize("printed", ["1e1000000", "1e5000", "-1e400", "1e-400"])
def test_an_absurd_number_is_no_number(printed: str) -> None:
    """Writing one out in full would hold the worker for minutes."""
    assert number(printed) is None
