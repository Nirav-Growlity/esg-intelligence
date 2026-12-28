"""Reading a spreadsheet's layout for the Add data window (ADRs 0040 and 0041). The browser keeps
the file and makes the entries; the server only says which questions its rows answer, and which
field and option its words mean."""

import json
from collections.abc import Callable, Iterator, Sequence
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
FIELDS: list[dict[str, Any]] = [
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


COLUMNS: dict[str, Any] = {
    "sample": sample(),
    "question": "Q1",
    "fields": FIELDS,
    "amounts": [2, 3],
    "name": "",
    "others": [],
}


def send(client: Client, step: str, body: dict[str, Any], status: int = 200) -> dict[str, Any]:
    response = post_json(client, f"/api/v1/assistant/sheets/{step}", body)
    assert response.status_code == status, response.content
    return dict(json.loads(response.getvalue()))


# Which questions


def entries(
    *reads: tuple[str, str, str], kind: str = "entries", rows: Sequence[list[int]] = ()
) -> dict[str, Any]:
    """Claude's answer: a question, the letters of its columns and a name for each read, and the
    numbers of its rows."""
    return {
        "kind": kind,
        "reads": [
            {
                "question": question,
                "columns": list(letters),
                "name": name,
                "rows": rows[n] if n < len(rows) else [],
            }
            for n, (question, letters, name) in enumerate(reads)
        ],
    }


def test_the_question_is_one_the_organization_has_on(
    client: Client, org: Organization, script: Callable[..., Scripted]
) -> None:
    turn_off(org, "ghg.scope2")
    used = script(entries(("Q1", "CD", "")))

    found = send(client, "question", sample())

    assert found == {
        "kind": "entries",
        "reads": [
            {"questionCode": "Q1", "methodology": "", "name": "", "columns": [2, 3], "rows": []}
        ],
        "error": "",
    }
    offered = used.offered("reads", "items", "question")
    assert "Q12" in offered
    assert "Q4" not in offered
    # Made from its electricity entry, never by hand.
    assert "Q17" not in offered
    # With both Scope 3 methods on, a sheet must not be offered under each.
    assert not [code for code in offered if code.startswith("C")]
    assert used.offered("reads", "items", "columns", "items") == ["A", "B", "C", "D", "E"]
    assert "HSD" in used.heard()


def test_a_category_comes_with_its_method(
    client: Client, org: Organization, script: Callable[..., Scripted]
) -> None:
    turn_off(org, "ghg.scope3.defra")
    used = script(entries(("C6/spend_based_method", "E", "")))

    [found] = send(client, "question", sample())["reads"]

    assert (found["questionCode"], found["methodology"]) == ("C6", "spend_based_method")
    offered = used.offered("reads", "items", "question")
    assert "C6/distance_based_method" in offered
    assert "C6" not in offered


def test_a_sheet_can_hold_several_kinds_of_entry(
    client: Client, script: Callable[..., Scripted]
) -> None:
    script(entries(("Q1", "C", "HSD Litres"), ("Q4", "D", "Grid"), ("Q1", "F", "LPG")))
    rows = [["Month", "Site", "HSD Litres", "Grid kWh", "Total", "LPG kg"], ["Apr", "Pune"]]

    found = send(client, "question", sample(rows=rows))["reads"]

    assert [(read["questionCode"], read["name"], read["columns"]) for read in found] == [
        ("Q1", "HSD Litres", [2]),
        ("Q4", "Grid", [3]),
        ("Q1", "LPG", [5]),
    ]


def test_no_amount_is_read_twice(client: Client, script: Callable[..., Scripted]) -> None:
    script(entries(("Q1", "CD", ""), ("Q4", "DE", ""), ("Q8", "C", "")))

    found = send(client, "question", sample())["reads"]

    assert [(read["questionCode"], read["columns"]) for read in found] == [
        ("Q1", [2, 3]),
        ("Q4", [4]),
    ]


def test_rows_of_different_questions_make_reads_of_their_own(
    client: Client, script: Callable[..., Scripted]
) -> None:
    script(
        entries(
            ("Q1", "C", ""),
            ("Q4", "C", ""),
            # Its rows are taken, and so is its column.
            ("Q1", "C", ""),
            ("Q8", "CD", ""),
            rows=([2, 99, 0], [3, 2], [2, 3]),
        )
    )

    found = send(client, "question", sample())["reads"]

    assert [(read["questionCode"], read["columns"], read["rows"]) for read in found] == [
        ("Q1", [2], [1]),
        ("Q4", [2], [2]),
        ("Q8", [3], []),
    ]


def test_an_amount_for_every_row_is_not_read_again_by_its_rows(
    client: Client, script: Callable[..., Scripted]
) -> None:
    script(entries(("Q1", "C", ""), ("Q4", "C", ""), rows=([], [2])))
    assert [read["rows"] for read in send(client, "question", sample())["reads"]] == [[]]


def test_a_read_that_was_not_offered_is_dropped(
    client: Client, script: Callable[..., Scripted]
) -> None:
    script(
        entries(("Q17", "C", ""), ("Q1", "Z", ""), ("Q1", "", "")),
        entries(("Q17", "C", ""), ("Q1", "CZ", "")),
    )
    assert send(client, "question", sample()) == {"kind": "other", "reads": [], "error": ""}
    [found] = send(client, "question", sample())["reads"]
    assert (found["questionCode"], found["columns"]) == ("Q1", [2])


def test_a_sheet_gives_no_more_reads_than_the_window_shows(
    client: Client, script: Callable[..., Scripted]
) -> None:
    script(entries(*(("Q1", chr(65 + n), "") for n in range(20))))
    found = send(client, "question", sample(rows=[["x"] * 20]))["reads"]
    assert len(found) == sheets.MAX_READS


@pytest.mark.parametrize("kind", ["totals", "other"])
def test_a_sheet_without_entries_gives_no_reads(
    client: Client, script: Callable[..., Scripted], kind: str
) -> None:
    script(entries(("Q1", "C", ""), kind=kind))
    assert send(client, "question", sample()) == {"kind": kind, "reads": [], "error": ""}


@pytest.mark.parametrize(
    ("name", "kept"),
    [
        ("fuel  register", "fuel register"),
        # From two cells.
        ("Fuel Rs", "Fuel Rs"),
        ("Diesel", ""),
        ("Fuel litres", ""),
        # Only inside another word.
        ("Reg", ""),
    ],
)
def test_a_read_is_named_in_the_sheets_own_words(
    client: Client, script: Callable[..., Scripted], name: str, kept: str
) -> None:
    script(entries(("Q1", "C", name)))
    assert send(client, "question", sample())["reads"][0]["name"] == kept


def test_opening_a_sheet_is_audited_without_its_contents(
    client: Client, org: Organization, script: Callable[..., Scripted]
) -> None:
    script(entries(("Q1", "C", "")))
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
    return send(client, "columns", {**COLUMNS, **over})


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


def test_the_amounts_of_another_read_are_left_alone(
    client: Client, script: Callable[..., Scripted]
) -> None:
    used = script(reading(("C", "consumption"), ("D", "unit"), ("E", "type")))

    # A column can't be both; it is this read's then.
    found = columns(client, amounts=[2], name="Apr-25", others=[2, 3, 4])

    assert found["columns"] == ["", "", "consumption", "", ""]
    assert used.offered("columns", "items", "column") == ["A", "B", "C"]
    assert "This form's amounts: C (Apr-25)" in used.heard()
    assert "Amounts of other forms: D, E" in used.heard()


def test_one_field_takes_one_column(client: Client, script: Callable[..., Scripted]) -> None:
    script(reading(("B", "type"), ("E", "type"), ("E", "consumption"), ("Z", "unit")))

    # The second column for a field, the second field for a column and a column that isn't there.
    assert columns(client)["columns"] == ["", "type", "", "", "consumption"]


@pytest.mark.parametrize(
    ("word", "kept"),
    [
        # In a title or a heading.
        ("FUEL register", True),
        # In one row alone.
        ("hsd", False),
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


def test_a_word_of_one_row_is_not_every_rows(
    client: Client, script: Callable[..., Scripted]
) -> None:
    said = [{"field": "type", "word": "Diesel"}]
    script(reading(printed=said), reading(printed=said, header_row=0))
    rows = [*ROWS[:2], ["Pune Plant", "Diesel Consumption", "5"]]

    assert columns(client, sample=sample(rows=rows))["printed"] == {}
    # Nothing tells its headings from its rows.
    assert columns(client, sample=sample(rows=rows))["printed"] == {"type": "Diesel"}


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


def words(client: Client, *groups: tuple[list[str], list[str]], about: str = "") -> dict[str, Any]:
    body = {
        "field": "Fuel Type",
        "about": about,
        "groups": [{"words": w, "options": o} for w, o in groups],
    }
    return send(client, "words", body)


def match(group: int, word: int, option: int, how: str = "same") -> dict[str, Any]:
    return {"group": group, "word": word, "option": option, "how": how}


def sure(option: int) -> dict[str, Any]:
    return {"option": option, "sure": True, "leaveOut": False}


def best(option: int) -> dict[str, Any]:
    return {"option": option, "sure": False, "leaveOut": False}


NONE = {"option": None, "sure": False, "leaveOut": False}
LEFT_OUT = {"option": None, "sure": False, "leaveOut": True}


def test_words_are_matched_to_the_options_of_their_own_group(
    client: Client, script: Callable[..., Scripted]
) -> None:
    script(
        {
            "matches": [
                match(1, 1, 2),
                match(2, 1, 1),
                # Nothing it was given: another group, word or option, and "none".
                match(3, 1, 1),
                match(1, 9, 1),
                match(1, 0, 1, "leave_out"),
                match(2, 2, 7),
                match(1, 2, 0),
            ]
        }
    )

    found = words(client, (["HSD", "Wood"], ["LPG", "Diesel"]), (["Ltr", "Drum"], ["litres"]))

    assert found == {"matches": [[sure(1), NONE], [sure(0), NONE]], "error": ""}


def test_a_best_choice_waits_for_the_person(
    client: Client, script: Callable[..., Scripted]
) -> None:
    used = script(
        {"matches": [match(1, 1, 1, "best"), match(1, 2, 2), match(1, 3, 0, "leave_out")]}
    )

    found = words(
        client,
        (["Diesel", "HSD", "Walking"], ["Diesel (average blend)", "Diesel"]),
        about="Fuel, Fuel.xlsx, Sheet1",
    )

    assert found["matches"] == [[best(0), sure(1), LEFT_OUT]]
    assert "From: Fuel, Fuel.xlsx, Sheet1" in used.heard()


def test_a_blank_is_never_sure_nor_left_out(
    client: Client, script: Callable[..., Scripted]
) -> None:
    script({"matches": [match(1, 1, 1), match(1, 2, 1, "best"), match(1, 3, 1, "leave_out")]})
    blanks = ["(not stated)", "(not stated) DG set 2", "(not stated) security round"]
    assert words(client, (blanks, ["Diesel"]))["matches"] == [[best(0), best(0), NONE]]


@pytest.mark.parametrize("how", ["same", "best"])
def test_a_blank_unit_is_the_customers_to_say(
    client: Client, script: Callable[..., Scripted], how: str
) -> None:
    script({"matches": [match(1, 1, 1, how)]})
    assert words(client, (["(not stated) diesel"], ["litres"]))["matches"] == [[NONE]]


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
    script({"matches": [match(1, 1, 1), match(1, 2, 1, "best")]})
    [[as_same, as_best]] = words(client, ([word, word], [option]))["matches"]
    assert (as_same, as_best) == ((sure(0), best(0)) if fits else (NONE, NONE))


# Who, how much and what goes wrong


@pytest.mark.parametrize(
    ("step", "body"),
    [
        ("question", sample()),
        ("columns", COLUMNS),
        (
            "words",
            {
                "field": "Unit",
                "about": "",
                "groups": [{"words": ["Ltr"], "options": ["litres"]}],
            },
        ),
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
    script(entries(("Q1", "C", "")), entries(("Q1", "C", "")))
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
    used = script(entries(("Q1", "C", "")))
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
    send(client, "words", {"field": "Unit", "about": "", "groups": [group] * 3}, 422)
