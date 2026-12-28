"""Asking the assistant and reading its answer as it is written (ADR 0038). The model is a script;
everything else is the app: routes, tools, tables and the person's own access."""

import json
from collections.abc import Callable, Iterator
from datetime import timedelta
from typing import Any

import pytest
from django.db import connection
from django.test import Client
from django.utils import timezone

from accounts.models import User
from agents.models import AgentAccess
from assistant import answering, model, operations, tools
from assistant.figures import Figures
from assistant.model import Interrupted, Reply, Text, ToolCall, Unreachable, Working
from assistant.models import Conversation, DailyUse, Message
from audit.models import AuditLog
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import current, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_site, make_user, org_scope
from tests.test_assistant_tools import turn_off
from tests.totals_factories import q_row

pytestmark = pytest.mark.django_db
SignIn = Callable[..., Client]
YEAR = {"start": "2025-01", "end": "2025-12"}


def says(*texts: str, stop: str = "end_turn", tokens: int = 1_000) -> list[Any]:
    content = [{"type": "text", "text": "".join(texts)}]
    return [Working(), *map(Text, texts), Reply(stop, content, [], tokens, 100)]


def looks_up(*calls: tuple[str, dict[str, Any]], before: str = "") -> list[Any]:
    made = [ToolCall(f"call_{n}", name, args) for n, (name, args) in enumerate(calls)]
    content = [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in made]
    texts = [Text(before)] if before else []
    return [Working(), *texts, Reply("tool_use", content, made, 1_000, 50)]


class Script:
    """Gives the prepared replies in order and keeps what it was asked."""

    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.asked: list[dict[str, Any]] = []
        self.scopes: list[tuple[str, int]] = []
        self.size = 10

    def stream(self, *, messages: list[dict[str, Any]], **request: Any) -> Iterator[Any]:
        self.asked.append({**request, "messages": list(messages)})
        for piece in self.replies.pop(0):
            self.scopes.append((current().kind, len(connection.savepoint_ids)))
            if callable(piece):
                piece = piece()
            if isinstance(piece, Exception):
                raise piece
            yield piece

    def count(self, **request: Any) -> int:
        return self.size

    def heard(self, n: int = -1) -> str:
        """Everything the model was sent in its n-th request, as one text."""
        return json.dumps(self.asked[n]["messages"], default=str, ensure_ascii=False)


@pytest.fixture(autouse=True)
def script() -> Iterator[Callable[..., Script]]:
    def use(*replies: Any) -> Script:
        prepared = Script(*replies)
        model.use(prepared)
        return prepared

    use()
    yield use
    model.use(None)


@pytest.fixture
def org() -> Organization:
    return make_org()


@pytest.fixture
def pune(org: Organization) -> Site:
    return make_site(org, name="Pune Plant")


@pytest.fixture
def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


@pytest.fixture
def client(signed_in: SignIn, admin: User) -> Client:
    return signed_in(admin)


def post(client: Client, text: str = "How much?", **more: Any) -> Any:
    return post_json(client, "/api/v1/assistant/ask", {"text": text, **more})


def ask(client: Client, text: str = "How much?", **more: Any) -> dict[str, Any]:
    response = post(client, text, **more)
    assert response.status_code == 200, response.content
    return response.json()["result"]  # type: ignore[no-any-return]


def open_stream(client: Client, answer_id: str) -> Any:
    return post_json(client, f"/api/v1/assistant/answers/{answer_id}/stream", {})


def events(response: Any) -> list[dict[str, Any]]:
    assert response.status_code == 200, response.content
    body = b"".join(response.streaming_content).decode()
    blocks = [block for block in body.split("\n\n") if block.startswith("data: ")]
    return [json.loads(block.removeprefix("data: ")) for block in blocks]


def answer(client: Client, text: str = "How much?", **more: Any) -> list[dict[str, Any]]:
    return events(open_stream(client, ask(client, text, **more)["answerId"]))


def conversation(client: Client, conversation_id: str) -> list[dict[str, Any]]:
    response = client.get(f"/api/v1/assistant/conversations/{conversation_id}")
    assert response.status_code == 200, response.content
    return response.json()["messages"]  # type: ignore[no-any-return]


def texts(happened: list[dict[str, Any]]) -> str:
    return "".join(e["text"] for e in happened if e["type"] == "text")


def end(happened: list[dict[str, Any]]) -> dict[str, Any]:
    assert happened[-1]["type"] == "end"
    return happened[-1]


# Answers


def test_an_answer_streams_and_is_kept(client: Client, pune: Site, script: Any) -> None:
    script(says("Scope 1 is ", "direct emissions."))

    asked = ask(client, "  What is   scope 1? ")
    happened = events(open_stream(client, asked["answerId"]))

    assert texts(happened) == "Scope 1 is direct emissions."
    assert end(happened) == {"type": "end", "status": "done", "error": "", "unverified": []}
    question, said = conversation(client, asked["conversationId"])
    assert question["parts"] == [{"type": "text", "text": "What is   scope 1?"}]
    assert (said["role"], said["status"]) == ("assistant", "done")
    assert said["parts"] == [{"type": "text", "text": "Scope 1 is direct emissions."}]
    listed = client.get("/api/v1/assistant/conversations").json()["items"]
    assert [(c["id"], c["title"]) for c in listed] == [
        (asked["conversationId"], "What is scope 1?")
    ]


def test_a_looked_up_table_comes_from_the_server(
    client: Client, org: Organization, pune: Site, script: Any
) -> None:
    q_row(org, pune, "Q4", "1234.5")
    used = script(
        looks_up(("get_emissions", {**YEAR, "group_by": "site"})),
        says("Pune Plant emitted 1,234.50 tCO2e.\n\n[[tab", "le:r1]]", "\n"),
    )

    asked = ask(client)
    happened = events(open_stream(client, asked["answerId"]))

    steps = [(e["tool"], e["state"]) for e in happened if e["type"] == "step"]
    assert steps == [("get_emissions", "running"), ("get_emissions", "done")]
    assert "[[" not in texts(happened)
    [placed] = [e["part"] for e in happened if e["type"] == "part"]
    assert (placed["type"], placed["view"]) == ("result", "table")
    assert placed["result"]["rows"][0]["label"] == "Pune Plant"
    assert float(placed["result"]["rows"][0]["values"]["scope2"]) == 1234.5
    assert end(happened)["unverified"] == []
    result = used.asked[1]["messages"][-1]["content"][0]
    assert (result["type"], result["tool_use_id"]) == ("tool_result", "call_0")
    assert result["content"].startswith("Result r1\n")
    said = conversation(client, asked["conversationId"])[1]
    kept = said["parts"][1]
    # The API writes a time to the millisecond.
    assert kept["result"].pop("at")[:23] == placed["result"].pop("at")[:23]
    assert kept == placed
    assert said["steps"] == [{"tool": "get_emissions", "ok": True}]


def test_a_mark_for_a_result_that_does_not_exist_places_nothing(
    client: Client, pune: Site, script: Any
) -> None:
    script(says("Here. [[table:r9]] [[page:payroll]] Done."))

    happened = answer(client)

    assert [e for e in happened if e["type"] == "part"] == []
    assert "[[" not in texts(happened)


def test_a_page_link_only_for_a_page_the_person_can_open(
    signed_in: SignIn, org: Organization, admin: User, pune: Site, script: Any
) -> None:
    client = signed_in(admin)
    used = script(says("[[page:intensity]]"), says("[[page:intensity]]"))
    [link] = [e["part"] for e in answer(client) if e["type"] == "part"]
    assert (link["type"], link["page"]) == ("link", "intensity")

    turn_off(org, "ghg.intensity")
    assert [e for e in answer(client) if e["type"] == "part"] == []
    assert "intensity:" not in used.asked[1]["system"][1]["text"]


def test_adding_data_is_offered_only_while_documents_may_be_sent(
    client: Client, org: Organization, pune: Site, script: Any
) -> None:
    used = script(says("[[page:add-data]]"), says("[[page:add-data]]"))
    [link] = [e["part"] for e in answer(client) if e["type"] == "part"]
    assert (link["type"], link["page"]) == ("link", "add-data")

    with scoped(org_scope(org)):
        AgentAccess.objects.create(org=org, documents_enabled=False)
    assert [e for e in answer(client) if e["type"] == "part"] == []
    assert "add-data:" not in used.asked[1]["system"][1]["text"]


def test_a_figure_no_source_holds_is_marked(client: Client, pune: Site, script: Any) -> None:
    script(says("You emitted 4,321.99 tCO2e."))

    assert end(answer(client))["unverified"] == ["4,321.99"]


def test_a_refused_lookup_goes_back_to_the_model(client: Client, pune: Site, script: Any) -> None:
    used = script(
        looks_up(("get_emissions", {"start": "2025-12", "end": "2025-01"})), says("Sorry.")
    )

    happened = answer(client)

    assert [e["state"] for e in happened if e["type"] == "step"] == ["running", "refused"]
    result = used.asked[1]["messages"][-1]["content"][0]
    assert result["is_error"] is True
    assert "ends before it starts" in result["content"]


def test_a_lookup_that_breaks_does_not_end_the_answer(
    client: Client, pune: Site, script: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: Any) -> Any:
        raise RuntimeError("bug")

    monkeypatch.setattr(tools, "run", broken)
    used = script(looks_up(("get_emissions", YEAR)), says("I could not look that up."))

    assert end(answer(client))["status"] == "done"
    assert "bug" not in used.heard()


def test_the_last_request_must_answer(client: Client, pune: Site, script: Any) -> None:
    more = [looks_up(("get_emissions", YEAR)) for _ in range(answering.MAX_CALLS - 1)]
    used = script(*more, says("Done."))

    assert texts(answer(client)) == "Done."
    assert [a["answer_now"] for a in used.asked] == [False] * (answering.MAX_CALLS - 1) + [True]


def test_nothing_is_held_while_the_model_writes(client: Client, pune: Site, script: Any) -> None:
    outside = len(connection.savepoint_ids)
    used = script(looks_up(("get_emissions", YEAR)), says("Done."))

    answer(client)

    assert set(used.scopes) == {("none", outside)}


# The conversation


def test_the_next_question_carries_the_earlier_ones(
    client: Client, org: Organization, pune: Site, script: Any
) -> None:
    q_row(org, pune, "Q4", "12")
    used = script(
        looks_up(("get_emissions", {**YEAR, "group_by": "month"})),
        says("See below.\n[[chart:r1]]"),
        says("Yes."),
    )
    opened = {"page": "dashboard", "siteId": str(pune.pk), "start": "2025-04", "end": "2026-03"}
    asked = ask(client, "Per month?", context=opened)
    events(open_stream(client, asked["answerId"]))

    answer(client, "Sure?", conversationId=asked["conversationId"])

    sent = used.asked[2]["messages"]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"]
    assert "Per month?" in sent[0]["content"]
    assert "Open site: Pune Plant" in sent[0]["content"]
    assert "Open period: 2025-04 to 2026-03" in sent[0]["content"]
    assert "See below." in sent[1]["content"]
    assert "<shown>chart: emissions by month, 2025-01 to 2025-12" in sent[1]["content"]
    assert "Sure?" in sent[2]["content"]
    # The first question reads the same in both requests, or its cached prefix is lost.
    assert sent[0] == used.asked[0]["messages"][0]


def test_a_changed_question_replaces_the_last_one(client: Client, pune: Site, script: Any) -> None:
    used = script(says("One."), says("Two."), says("Three."))
    first = ask(client, "First")
    events(open_stream(client, first["answerId"]))
    second = ask(client, "Secnod", conversationId=first["conversationId"])
    events(open_stream(client, second["answerId"]))

    answer(client, "Second", conversationId=first["conversationId"], replaces=second["questionId"])

    shown = conversation(client, first["conversationId"])
    assert [m["parts"][0]["text"] for m in shown] == ["First", "One.", "Second", "Three."]
    assert "Secnod" not in used.heard()
    old = post(client, "x", conversationId=first["conversationId"], replaces=first["questionId"])
    assert old.status_code == 409


def test_old_turns_leave_a_request_that_grows_too_long(
    client: Client, pune: Site, script: Any
) -> None:
    long = "x " * 1_900
    used = script(*[says("word " * 6_000) for _ in range(4)], says("Fine."))
    first = ask(client, f"0 {long}")
    events(open_stream(client, first["answerId"]))
    for n in range(1, 4):
        answer(client, f"{n} {long}", conversationId=first["conversationId"])

    used.size = answering.FIRST_REQUEST_TOKENS + 1
    counted: list[int] = []

    def count(*, messages: list[dict[str, Any]], **_: Any) -> int:
        counted.append(len(messages))
        return used.size if len(messages) > 3 else 100

    used.count = count
    answer(client, "Last", conversationId=first["conversationId"])

    assert counted[0] == 9
    assert len(used.asked[-1]["messages"]) <= 3
    assert "Last" in used.heard()


def test_deleting_a_conversation(client: Client, pune: Site, script: Any, admin: User) -> None:
    script(says("Hi."))
    asked = ask(client, "Secret plans")
    events(open_stream(client, asked["answerId"]))

    gone = post_json(
        client, "/api/v1/assistant/delete_conversation", {"id": asked["conversationId"]}
    )

    assert gone.status_code == 200, gone.content
    url = f"/api/v1/assistant/conversations/{asked['conversationId']}"
    assert client.get(url).status_code == 404
    assert admin.org is not None
    with scoped(org_scope(admin.org, admin)):
        assert not Message.objects.exists()
        logged = list(AuditLog.objects.filter(module="assistant").values())
    assert {row["action"] for row in logged} == {"insert", "update", "delete"}
    assert "Secret" not in json.dumps(logged, default=str)


# Stopping and failing


def test_closing_the_stream_keeps_what_was_written(client: Client, pune: Site, script: Any) -> None:
    script(says("First half", " and second half."))
    asked = ask(client)
    response = open_stream(client, asked["answerId"])
    stream = iter(response.streaming_content)
    while b"First half" not in next(stream):
        pass
    # What `response.close()` does first when the connection drops. The rest of it closes the
    # database connection, which the test still needs.
    response._resource_closers[0]()

    said = conversation(client, asked["conversationId"])[1]
    assert (said["status"], said["error"]) == ("stopped", "")
    assert said["parts"] == [{"type": "text", "text": "First half"}]


def test_a_new_question_stops_the_running_answer(
    client: Client, pune: Site, script: Any, admin: User
) -> None:
    newer: list[dict[str, Any]] = []

    def ask_again() -> Any:
        newer.append(ask(client, "Never mind"))
        return Text(" more")

    first_reply = looks_up(("get_emissions", YEAR))
    script([Text("Let me see"), ask_again, *first_reply])
    asked = ask(client)

    happened = events(open_stream(client, asked["answerId"]))

    assert end(happened)["status"] == "stopped"
    assert not [e for e in happened if e["type"] == "step" and e["state"] == "done"]
    assert conversation(client, asked["conversationId"])[1]["status"] == "stopped"
    assert conversation(client, newer[0]["conversationId"])[1]["status"] == "waiting"


def test_an_answer_cut_short_still_counts_its_request(
    client: Client, org: Organization, admin: User, pune: Site, script: Any
) -> None:
    """The first request was counted by Claude at 1,000 tokens, so closing the second one early
    costs no less than that."""
    script(looks_up(("get_emissions", YEAR)), says("Half", " and half."))
    response = open_stream(client, ask(client)["answerId"])
    stream = iter(response.streaming_content)
    while b"Half" not in next(stream):
        pass
    response._resource_closers[0]()

    with scoped(org_scope(org, admin)):
        assert DailyUse.objects.get().tokens > 1_050 + 1_050


def test_an_answer_is_kept_when_its_check_fails(
    client: Client, pune: Site, script: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: Any) -> Any:
        raise ArithmeticError

    monkeypatch.setattr(Figures, "unknown", broken)
    script(says("Kept."))
    asked = ask(client)

    assert end(events(open_stream(client, asked["answerId"])))["status"] == "done"
    assert conversation(client, asked["conversationId"])[1]["parts"][0]["text"] == "Kept."


def test_characters_the_database_refuses_are_dropped(
    client: Client, pune: Site, script: Any
) -> None:
    script(says("Fi\0ne\ud800."))
    asked = ask(client, "How\0 much?")

    assert texts(events(open_stream(client, asked["answerId"]))) == "Fine."
    question, said = conversation(client, asked["conversationId"])
    assert question["parts"][0]["text"] == "How much?"
    assert said["parts"][0]["text"] == "Fine."


def test_an_answer_streams_only_once(client: Client, pune: Site, script: Any) -> None:
    script(says("Hi."))
    asked = ask(client)
    events(open_stream(client, asked["answerId"]))

    assert open_stream(client, asked["answerId"]).status_code == 409


def test_a_reply_that_breaks_off_is_asked_for_again(
    client: Client, pune: Site, script: Any
) -> None:
    script([Text("Hal"), Interrupted()], says("Whole."))

    asked = ask(client)
    happened = events(open_stream(client, asked["answerId"]))

    assert [e["type"] for e in happened] == ["text", "rewind", "text", "end"]
    assert happened[1] == {"type": "rewind", "parts": 0, "length": 0}
    assert conversation(client, asked["conversationId"])[1]["parts"][0]["text"] == "Whole."


@pytest.mark.parametrize(
    ("replies", "error"),
    [
        ([[Interrupted()], [Interrupted()]], "unavailable"),
        ([[Unreachable()]], "unavailable"),
        ([says("Part of it", stop="max_tokens")], "too_long"),
        ([[RuntimeError("bug")]], "failed"),
    ],
)
def test_a_failed_answer_says_why(
    client: Client, pune: Site, script: Any, replies: Any, error: str
) -> None:
    script(*replies)

    ended = end(answer(client))

    assert (ended["status"], ended["error"]) == ("failed", error)


def test_a_declined_answer_leaves_nothing_behind(client: Client, pune: Site, script: Any) -> None:
    used = script(says("I will", stop="refusal"), says("Hello."))
    asked = ask(client, "Something bad")

    happened = events(open_stream(client, asked["answerId"]))

    assert (end(happened)["status"], end(happened)["error"]) == ("failed", "declined")
    assert conversation(client, asked["conversationId"])[1]["parts"] == []
    answer(client, "Hi", conversationId=asked["conversationId"])
    assert "Something bad" not in used.heard()


def test_access_lost_while_answering_ends_it(
    client: Client, org: Organization, pune: Site, script: Any
) -> None:
    def switch_off() -> Any:
        turn_off(org, "ai_assistant")
        return Working()

    script([switch_off, *looks_up(("get_emissions", YEAR))])

    ended = end(answer(client))

    assert (ended["status"], ended["error"]) == ("failed", "no_access")


@pytest.mark.parametrize(
    ("status", "age", "shown"),
    [
        ("running", timedelta(minutes=10), "stopped"),
        ("running", timedelta(minutes=1), "running"),
        # The panel opens the stream at once, or never.
        ("waiting", timedelta(minutes=1), "stopped"),
        ("waiting", timedelta(seconds=5), "waiting"),
    ],
)
def test_an_answer_nobody_finished_shows_as_stopped(
    client: Client,
    org: Organization,
    admin: User,
    pune: Site,
    status: str,
    age: timedelta,
    shown: str,
) -> None:
    asked = ask(client)
    with scoped(org_scope(org, admin)):
        Message.objects.filter(pk=asked["answerId"]).update(
            status=status, created_at=timezone.now() - age
        )

    assert conversation(client, asked["conversationId"])[1]["status"] == shown


# Limits


def test_tokens_are_counted_for_the_message_and_the_day(
    client: Client, org: Organization, admin: User, pune: Site, script: Any
) -> None:
    script(looks_up(("get_emissions", YEAR)), says("Done."))

    asked = ask(client)
    events(open_stream(client, asked["answerId"]))

    with scoped(org_scope(org, admin)):
        said = Message.objects.get(pk=asked["answerId"])
        assert (said.input_tokens, said.output_tokens) == (2_000, 150)
        assert DailyUse.objects.get().tokens == 2_150


def test_the_daily_limit(client: Client, org: Organization, pune: Site, script: Any) -> None:
    with scoped(org_scope(org)):
        DailyUse.objects.create(
            org=org, day=timezone.localdate(), tokens=answering.DAILY_TOKENS - 500
        )
    script(looks_up(("get_emissions", YEAR)))

    assert end(answer(client))["error"] == "daily_limit"
    refused = post(client)
    assert (refused.status_code, refused.json()["type"]) == (429, "daily_limit")


def test_thirty_questions_in_five_minutes(
    client: Client, pune: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    for _ in range(operations.QUESTIONS_PER_WINDOW):
        ask(client)

    refused = post(client)
    assert (refused.status_code, refused.json()["type"]) == (429, "too_many")

    later = timezone.now() + timedelta(minutes=5, seconds=1)
    monkeypatch.setattr(operations, "_now", lambda: later)
    ask(client)


@pytest.mark.parametrize("text", ["", "   ", "x" * 4_001])
def test_a_question_has_words_and_an_end(client: Client, pune: Site, text: str) -> None:
    assert post(client, text).status_code == 422


# Who


def test_a_conversation_is_its_owners(
    api: Client, signed_in: SignIn, org: Organization, admin: User, pune: Site, script: Any
) -> None:
    script(says("Hi."))
    asked = ask(signed_in(admin))
    colleague = signed_in(make_user(org, role="org_admin"))

    assert colleague.get("/api/v1/assistant/conversations").json()["items"] == []
    url = f"/api/v1/assistant/conversations/{asked['conversationId']}"
    assert colleague.get(url).status_code == 404
    assert open_stream(colleague, asked["answerId"]).status_code == 404
    assert post(colleague, conversationId=asked["conversationId"]).status_code == 404
    assert (
        post_json(
            colleague, "/api/v1/assistant/delete_conversation", {"id": asked["conversationId"]}
        ).status_code
        == 404
    )
    with scoped(org_scope(org, admin)):
        assert Conversation.objects.count() == 1


def test_nothing_keeps_a_copy_of_a_conversation(client: Client, pune: Site, script: Any) -> None:
    script(says("Hi."))
    asked = ask(client)
    base = "/api/v1/assistant/conversations"

    replies = [
        open_stream(client, asked["answerId"]),
        client.get(base),
        client.get(f"{base}/{asked['conversationId']}"),
    ]

    assert all("no-store" in reply["Cache-Control"] for reply in replies)


def test_a_stream_needs_the_csrf_token(client: Client, pune: Site) -> None:
    url = f"/api/v1/assistant/answers/{ask(client)['answerId']}/stream"

    assert client.post(url, {}, content_type="application/json").status_code == 403


def test_staff_logged_in_as_the_person_get_nothing(
    signed_in: SignIn, admin: User, pune: Site
) -> None:
    client = signed_in(admin, as_staff=make_user(None, platform_role="super_admin"))

    assert post(client).status_code == 403
    assert client.get("/api/v1/assistant/conversations").status_code == 403
    assert client.get("/api/v1/accounts/session").json()["org"]["assistantEnabled"] is False


def test_the_feature_and_the_key_decide(
    client: Client, org: Organization, pune: Site, settings: Any
) -> None:
    session = "/api/v1/accounts/session"
    assert client.get(session).json()["org"]["assistantEnabled"] is True

    model.use(None)
    settings.REPORT_AI = {**settings.REPORT_AI, "claude_api_key": ""}
    assert post(client).status_code == 409
    assert client.get(session).json()["org"]["assistantEnabled"] is False

    model.use(Script())
    turn_off(org, "ai_assistant")
    assert post(client).status_code == 403
    assert client.get(session).json()["org"]["assistantEnabled"] is False
