"""Reading a spreadsheet's layout for the Add data window (ADR 0040). The browser keeps the file
and makes the entries; the server only says which question, field and option its words mean."""

import json
from collections.abc import Callable, Iterator
from typing import Any, cast

import httpx2 as httpx
import pytest
from anthropic import APIConnectionError
from django.test import Client
from django.utils import timezone

from accounts.models import User
from agents.models import AgentAccess
from assistant import answering, sheets
from assistant import model as chat_model
from assistant.models import DailyUse
from audit.models import AuditLog
from documents import model
from documents.model import Answer, TooLong, Unreadable
from ghg.models import Entry
from orgs.models import Organization
from tenancy.scope import current, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_user, org_scope
from tests.test_assistant_tools import turn_off

pytestmark = pytest.mark.django_db
SignIn = Callable[..., Client]
REQUEST = httpx.Request("POST", "https://api.example/v1/messages")

ROWS = [
    ["Fuel register 2025"],
    ["Plant", "Fuel", "Apr-25", "May-25", "Rs"],
    ["Pune", "HSD", "1200", "1310", "118000"],
]
FIELDS = [
    {"id": "type", "label": "Fuel Type", "kind": "select", "options": ["Diesel", "LPG"]},
    {"id": "unit", "label": "Unit", "kind": "select", "options": ["litres", "kg"]},
    {"id": "consumption", "label": "Consumption", "kind": "number", "options": []},
]


class Scripted:
    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.asked: list[dict[str, Any]] = []
        self.scopes: list[str] = []

    def ask(self, **request: Any) -> Answer:
        self.asked.append(request)
        self.scopes.append(current().kind)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return Answer(reply, 900, 100)

    def heard(self) -> str:
        return json.dumps(self.asked[-1]["content"], ensure_ascii=False)

    def offered(self, *path: str) -> Any:
        """A place in the last answer's schema."""
        at = self.asked[-1]["schema"]
        for key in path:
            at = at["items"] if key == "items" else at["properties"][key]
        return at["enum"]


@pytest.fixture(autouse=True)
def script() -> Iterator[Callable[..., Scripted]]:
    def use(*replies: Any) -> Scripted:
        prepared = Scripted(*replies)
        model.use(prepared)
        return prepared

    use()
    # Its key turns the assistant on; nothing here talks to it.
    chat_model.use(cast(Any, object()))
    yield use
    model.use(None)
    chat_model.use(None)


@pytest.fixture
def org() -> Organization:
    return make_org()


@pytest.fixture
def person(org: Organization) -> User:
    return make_user(org, role="user")


@pytest.fixture
def client(signed_in: SignIn, person: User) -> Client:
    return signed_in(person)


def sample(**over: Any) -> dict[str, Any]:
    return {"fileName": "Fuel.xlsx", "sheetName": "Sheet1", "rows": ROWS, **over}


def send(client: Client, step: str, body: dict[str, Any], status: int = 200) -> dict[str, Any]:
    response = post_json(client, f"/api/v1/assistant/sheets/{step}", body)
    assert response.status_code == status, response.content
    return dict(json.loads(response.getvalue()))


# Which question


def test_the_question_is_one_the_organization_has_on(
    client: Client, org: Organization, script: Callable[..., Scripted]
) -> None:
    turn_off(org, "ghg.scope2")
    used = script({"choice": "Q1"})

    found = send(client, "question", sample())

    assert found == {"questionCode": "Q1", "methodology": "", "error": ""}
    offered = used.offered("choice")
    assert "" in offered
    assert "Q12" in offered
    assert "Q4" not in offered
    # Made from its electricity entry, never by hand.
    assert "Q17" not in offered
    # With both Scope 3 methods on, a sheet must not be offered under each.
    assert not [code for code in offered if code.startswith("C")]
    assert "HSD" in used.heard()


def test_a_category_comes_with_its_method(
    client: Client, org: Organization, script: Callable[..., Scripted]
) -> None:
    turn_off(org, "ghg.scope3.defra")
    used = script({"choice": "C6/spend_based_method"})

    found = send(client, "question", sample())

    assert (found["questionCode"], found["methodology"]) == ("C6", "spend_based_method")
    assert "C6/distance_based_method" in used.offered("choice")
    assert "C6" not in used.offered("choice")


def test_a_sheet_that_fits_no_question_is_said_so(
    client: Client, script: Callable[..., Scripted]
) -> None:
    script({"choice": ""})
    assert send(client, "question", sample()) == {
        "questionCode": "",
        "methodology": "",
        "error": "",
    }


def test_opening_a_sheet_is_audited_without_its_contents(
    client: Client, org: Organization, script: Callable[..., Scripted]
) -> None:
    script({"choice": "Q1"})
    send(client, "question", sample())

    with scoped(org_scope(org)):
        row = AuditLog.objects.get(module="assistant")
        assert not Entry.objects.exists()
    assert (row.action, row.object_type, row.summary) == ("send", "sheets", "Fuel.xlsx")
    assert row.new_data == {"rows": 3}


def test_every_request_that_takes_from_the_file_is_audited(
    client: Client, org: Organization, script: Callable[..., Scripted]
) -> None:
    script(reading(), {"matches": []})
    columns(client)
    words(client, (["HSD", "Ltr"], ["Diesel"]))

    with scoped(org_scope(org)):
        rows = AuditLog.objects.filter(module="assistant").order_by("pk")
        found = [(row.action, row.summary, row.new_data) for row in rows]
    assert found == [("send", "Fuel.xlsx", {"rows": 3}), ("send", "Fuel Type", {"words": 2})]


# Which column


def columns(client: Client, **over: Any) -> dict[str, Any]:
    body = {"sample": sample(), "question": "Q1", "fields": FIELDS, **over}
    return send(client, "columns", body)


def reading(*uses: tuple[str, str], **over: Any) -> dict[str, Any]:
    return {
        "header_row": 2,
        "columns": [{"column": column, "use": use} for column, use in uses],
        "month_amounts_fill": "",
        "printed": [],
        **over,
    }


def test_columns_go_to_the_forms_fields_and_the_place_and_time(
    client: Client, script: Callable[..., Scripted]
) -> None:
    used = script(
        reading(
            ("A", "@site"),
            ("B", "type"),
            ("C", "@month_amount"),
            ("D", "@month_amount"),
            month_amounts_fill="consumption",
        )
    )

    assert columns(client) == {
        "headerRow": 1,
        "columns": ["@site", "type", "@month_amount", "@month_amount", ""],
        "monthAmountsFill": "consumption",
        "printed": {},
        "error": "",
    }
    assert used.offered("month_amounts_fill") == ["", "consumption"]


def test_one_field_takes_one_column(client: Client, script: Callable[..., Scripted]) -> None:
    script(reading(("B", "type"), ("E", "type"), ("E", "consumption"), ("Z", "unit")))

    # The second column for a field, the second field for a column and a column that isn't there.
    assert columns(client)["columns"] == ["", "type", "", "", "consumption"]


@pytest.mark.parametrize(
    ("word", "kept"),
    [
        ("hsd", True),
        # In the sheet's name.
        ("Diesel", True),
        # Only inside another word, or nowhere.
        ("D", False),
        ("l", False),
        ("litres", False),
        (" ", False),
    ],
)
def test_a_word_for_every_row_must_be_printed_in_the_file(
    client: Client, script: Callable[..., Scripted], word: str, kept: bool
) -> None:
    script(reading(("C", "consumption"), printed=[{"field": "type", "word": word}]))

    found = columns(client, sample=sample(sheetName="Diesel 2025"))

    assert found["printed"] == ({"type": word} if kept else {})


def test_a_field_with_a_column_needs_no_word(
    client: Client, script: Callable[..., Scripted]
) -> None:
    script(reading(("B", "type"), printed=[{"field": "type", "word": "HSD"}]))
    assert columns(client)["printed"] == {}


@pytest.mark.parametrize("row", [0, 4, 99, -1])
def test_a_header_row_that_is_not_there_is_none(
    client: Client, script: Callable[..., Scripted], row: int
) -> None:
    script(reading(header_row=row))
    assert columns(client)["headerRow"] is None


# Which option


def words(client: Client, *groups: tuple[list[str], list[str]]) -> dict[str, Any]:
    body = {"field": "Fuel Type", "groups": [{"words": w, "options": o} for w, o in groups]}
    return send(client, "words", body)


def test_words_are_matched_to_the_options_of_their_own_group(
    client: Client, script: Callable[..., Scripted]
) -> None:
    script(
        {
            "matches": [
                {"group": 1, "word": 1, "option": 2},
                {"group": 2, "word": 1, "option": 1},
                # Nothing it was given: another group, word or option, and "none".
                {"group": 3, "word": 1, "option": 1},
                {"group": 1, "word": 9, "option": 1},
                {"group": 2, "word": 2, "option": 7},
                {"group": 1, "word": 2, "option": 0},
            ]
        }
    )

    found = words(client, (["HSD", "Wood"], ["LPG", "Diesel"]), (["Ltr", "Drum"], ["litres"]))

    assert found == {"matches": [[1, None], [0, None]], "error": ""}


@pytest.mark.parametrize(
    ("word", "option", "fits"),
    [
        ("MWh", "kWh", False),
        ("MWh", "Energy - kWh (Net CV)", False),
        ("Kgs", "tonnes", False),
        ("KL", "litres", False),
        ("Ltr", "kg", False),
        ("'000 kWh", "kWh", False),
        ("kWh (000's)", "kWh", False),
        ("1,000 kWh", "kWh", False),
        ("kWh (in lakhs)", "kWh", False),
        ("Units x 1000", "kWh", False),
        ("Lakh kWh", "kWh", False),
        ("MU", "kWh", False),
        ("MMBTU", "kWh (Gross CV)", False),
        ("Gallons", "litres", False),
        ("Units", "kWh", True),
        ("KWH", "kWh (Gross CV)", True),
        ("Ltrs.", "litres", True),
        ("M.T.", "tonnes", True),
        ("KL", "cubic metres", True),
        ("M³", "cubic metres", True),
        ("1000 kWh", "MWh", True),
        ("Mn litres", "million litres", True),
        ("2 wheeler", "Motorbike", True),
        ("MT (1000 kg)", "tonnes", True),
        ("kWh (100% renewable)", "kWh", True),
        ("Artic 33t", "Articulated (>3.5 - 33t)", True),
    ],
)
def test_a_unit_is_never_matched_to_another_one(
    client: Client, script: Callable[..., Scripted], word: str, option: str, fits: bool
) -> None:
    """Claude took MWh for kWh when the list had nothing else."""
    script({"matches": [{"group": 1, "word": 1, "option": 1}]})
    assert words(client, ([word], [option]))["matches"] == [[0 if fits else None]]


# Who, how much and what goes wrong


@pytest.mark.parametrize(
    ("step", "body"),
    [
        ("question", sample()),
        ("columns", {"sample": sample(), "question": "Q1", "fields": FIELDS}),
        ("words", {"field": "Unit", "groups": [{"words": ["Ltr"], "options": ["litres"]}]}),
    ],
)
def test_nothing_is_sent_without_every_switch(
    signed_in: SignIn,
    client: Client,
    org: Organization,
    script: Callable[..., Scripted],
    step: str,
    body: dict[str, Any],
) -> None:
    used = script()
    # The customer's documents may not leave the server.
    with scoped(org_scope(org)):
        access = AgentAccess.objects.create(org=org, documents_enabled=False)
    assert send(client, step, body, 409)["type"].endswith("agents_off")
    with scoped(org_scope(org)):
        access.delete()

    turn_off(org, "ghg.bulk_import")
    send(client, step, body, 403)
    turn_off(org, "ai_assistant")
    send(client, step, body, 403)

    assert post_json(Client(), f"/api/v1/assistant/sheets/{step}", body).status_code == 401
    staff = signed_in(make_user(None, platform_role="super_admin"))
    send(staff, step, body, 403)
    assert used.asked == []


def test_one_person_cannot_run_up_the_costs(
    client: Client,
    org: Organization,
    script: Callable[..., Scripted],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sheets, "REQUESTS_PER_WINDOW", 2)
    script({"choice": "Q1"}, {"choice": "Q1"})
    send(client, "question", sample())
    send(client, "question", sample())

    refused = send(client, "question", sample(), 429)

    assert refused["type"].endswith("too_many")
    with scoped(org_scope(org)):
        assert DailyUse.objects.get().tokens == 2_000


def test_an_answer_that_was_cut_short_still_counts(
    client: Client, org: Organization, script: Callable[..., Scripted]
) -> None:
    script(TooLong(17_000), Unreadable(300), TooLong())
    for _ in range(3):
        send(client, "question", sample())
    with scoped(org_scope(org)):
        assert DailyUse.objects.get().tokens == 17_300


def test_the_organizations_daily_limit_covers_sheets(
    client: Client, org: Organization, script: Callable[..., Scripted]
) -> None:
    used = script()
    with scoped(org_scope(org)):
        DailyUse.objects.create(org=org, day=timezone.localdate(), tokens=answering.DAILY_TOKENS)
    assert send(client, "question", sample(), 429)["type"].endswith("daily_limit")
    assert used.asked == []


@pytest.mark.parametrize(
    ("raised", "error"),
    [
        (TooLong(), "too_long"),
        (Unreadable(), "unreadable"),
        (APIConnectionError(request=REQUEST), "unavailable"),
    ],
)
def test_a_failed_request_is_named(
    client: Client, script: Callable[..., Scripted], raised: Exception, error: str
) -> None:
    script(raised, raised, raised)
    assert send(client, "question", sample())["error"] == error
    assert columns(client)["error"] == error
    assert words(client, (["Ltr"], ["litres"]))["error"] == error


def test_claude_is_asked_outside_the_request(
    client: Client, script: Callable[..., Scripted]
) -> None:
    """Its transaction and scope have ended by then, so none is held while Claude thinks."""
    used = script({"choice": "Q1"})
    response = post_json(client, "/api/v1/assistant/sheets/question", sample())
    assert used.asked == []
    list(response.streaming_content)
    assert used.scopes == ["none"]


@pytest.mark.parametrize(
    "rows",
    [[], [["x"]] * 21, [["x"] * 61], [["x" * 81]]],
)
def test_no_more_than_a_sample_is_taken(client: Client, rows: list[list[str]]) -> None:
    send(client, "question", sample(rows=rows), 422)


def test_no_more_words_are_taken_than_one_answer_holds(client: Client) -> None:
    group = {"words": ["x"] * 200, "options": ["y"]}
    send(client, "words", {"field": "Unit", "groups": [group] * 3}, 422)
