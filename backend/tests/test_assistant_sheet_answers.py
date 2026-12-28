"""What an organization's spreadsheet words were entered as, remembered for its next file
(ADR 0041)."""

from collections.abc import Callable, Iterator
from typing import Any, cast
from uuid import uuid4

import pytest
from django.test import Client

from accounts.models import User
from agents.models import AgentAccess
from assistant import model as chat_model
from assistant import operations
from assistant.models import SheetAnswer
from audit.models import AuditLog
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.conftest import post_json
from tests.factories import assign_sites, make_org, make_site, make_user, org_scope
from tests.test_assistant_tools import turn_off

pytestmark = pytest.mark.django_db
SignIn = Callable[..., Client]
SAVE = "/api/v1/assistant/remember_sheet_answers"
READ = "/api/v1/assistant/sheets/answers"


@pytest.fixture(autouse=True)
def assistant_on() -> Iterator[None]:
    chat_model.use(cast(Any, object()))
    yield
    chat_model.use(None)


@pytest.fixture
def org() -> Organization:
    return make_org()


@pytest.fixture
def pune(org: Organization) -> Site:
    with scoped(org_scope(org)):
        return make_site(org)


@pytest.fixture
def person(org: Organization, pune: Site) -> User:
    user = make_user(org, role="user")
    assign_sites(user, pune)
    return user


@pytest.fixture
def client(signed_in: SignIn, person: User) -> Client:
    return signed_in(person)


def fuel(text: str, value: str = "Diesel", **over: str) -> dict[str, str]:
    return {"question": "Q1", "field": "type", "text": text, "value": value, **over}


def place(text: str, value: object) -> dict[str, str]:
    return {"question": "", "field": "site", "text": text, "value": str(value)}


def save(client: Client, *answers: dict[str, str], status: int = 200, query: str = "") -> Any:
    response = post_json(client, SAVE + query, {"answers": list(answers)})
    assert response.status_code == status, response.content
    return response.json()


def read(client: Client) -> list[dict[str, str]]:
    response = client.get(READ)
    assert response.status_code == 200, response.content
    return list(response.json()["items"])


def test_an_answer_is_there_for_the_next_file(client: Client, pune: Site) -> None:
    save(client, fuel("  HSD \n Bulk"), place("Pune Plant", pune.pk))

    # The same words for another entry type are a question of their own.
    save(client, fuel("hsd bulk", "Petrol", question="Q2"))

    found = {(a["question"], a["field"], a["text"]): a["value"] for a in read(client)}
    assert found == {
        ("Q1", "type", "hsd bulk"): "Diesel",
        ("", "site", "pune plant"): str(pune.pk),
        ("Q2", "type", "hsd bulk"): "Petrol",
    }
    assert client.get(READ)["Cache-Control"] == "private, no-store"


def test_a_colleague_gets_the_answers_too(
    client: Client, signed_in: SignIn, org: Organization
) -> None:
    save(client, fuel("HSD"))
    assert read(signed_in(make_user(org, role="user"))) == [fuel("hsd")]


def test_the_latest_answer_wins(client: Client) -> None:
    save(client, fuel("HSD"), fuel("LPG", "LPG"))
    save(client, fuel("hsd", "Diesel (100% mineral)"), fuel("LPG", "LPG"))

    assert {a["text"]: a["value"] for a in read(client)} == {
        "hsd": "Diesel (100% mineral)",
        "lpg": "LPG",
    }


def test_what_changed_is_audited(client: Client, org: Organization, person: User) -> None:
    save(client, fuel("HSD"))
    save(client, fuel("HSD", "Petrol"), fuel("LPG", "LPG"))
    # Nothing new, so no row.
    save(client, fuel("LPG", "LPG"))

    with scoped(org_scope(org)):
        rows = list(AuditLog.objects.filter(object_type="sheet_answers").order_by("pk"))
    assert {(row.action, row.module, row.actor_id) for row in rows} == {
        ("update", "assistant", person.pk)
    }
    assert [(row.old_data, row.new_data) for row in rows] == [
        ({"Q1 type: hsd": None}, {"Q1 type: hsd": "Diesel"}),
        (
            {"Q1 type: hsd": "Diesel", "Q1 type: lpg": None},
            {"Q1 type: hsd": "Petrol", "Q1 type: lpg": "LPG"},
        ),
    ]


def test_a_dry_run_remembers_nothing(client: Client) -> None:
    assert save(client, fuel("HSD"), query="?dryRun=true")
    assert read(client) == []


@pytest.mark.parametrize(
    "answer",
    [
        fuel("HSD", question="Q99"),
        # Only a site has no question.
        fuel("HSD", question=""),
        # Rows are left out for this file only.
        fuel("Walking", "@leave_out"),
        fuel("Walking", "\x00@leave_out"),
        fuel("HSD", " "),
        fuel(" \x00 "),
        fuel("x" * 201),
        # Longer in lower case.
        fuel("İ" * 200),
        fuel("HSD", "x" * 301),
        fuel("HSD", field="type; drop"),
    ],
)
def test_what_can_never_be_used_is_refused(client: Client, answer: dict[str, str]) -> None:
    save(client, answer, status=422)
    assert read(client) == []


def test_no_more_answers_are_taken_than_a_file_gives(client: Client) -> None:
    save(client, status=422)
    save(client, *(fuel(f"w{n}") for n in range(501)), status=422)


def test_a_site_must_be_one_the_person_works_on(client: Client, org: Organization) -> None:
    with scoped(org_scope(org)):
        not_theirs = make_site(org, name="Jaipur")
    elsewhere = make_org()
    with scoped(org_scope(elsewhere)):
        foreign = make_site(elsewhere)

    for value in (not_theirs.pk, foreign.pk, uuid4(), "Pune"):
        refused = save(client, fuel("HSD"), place("Jaipur", value), status=404)
        assert refused["type"].endswith("not_found")
    assert read(client) == []


def test_a_site_is_given_only_to_people_who_reach_it(
    client: Client, signed_in: SignIn, org: Organization, pune: Site
) -> None:
    save(client, fuel("HSD"), place("Pune Plant", pune.pk))
    assert read(signed_in(make_user(org, role="user"))) == [fuel("hsd")]


def test_another_organization_gets_nothing(signed_in: SignIn, person: User) -> None:
    save(signed_in(person), fuel("HSD"))
    other = signed_in(make_user(make_org(), role="user"))
    assert read(other) == []

    save(other, fuel("HSD", "Petrol"))
    assert read(signed_in(person)) == [fuel("hsd")]


def test_the_answers_used_least_lately_make_room(
    client: Client, monkeypatch: pytest.MonkeyPatch, org: Organization
) -> None:
    monkeypatch.setattr(operations, "MOST_REMEMBERED", 2)
    elsewhere = make_org()
    with scoped(org_scope(elsewhere)):
        SheetAnswer.objects.create(
            org=elsewhere, question="Q1", field="type", text="hsd", value="Diesel"
        )
    save(client, fuel("HSD"))
    save(client, fuel("LPG", "LPG"))
    save(client, fuel("HSD"))
    save(client, fuel("Petrol", "Petrol"))

    assert {a["text"] for a in read(client)} == {"hsd", "petrol"}
    with scoped(org_scope(org)):
        assert SheetAnswer.objects.count() == 2
    with scoped(org_scope(elsewhere)):
        assert SheetAnswer.objects.count() == 1


def test_it_needs_what_adding_a_sheet_needs(
    client: Client, signed_in: SignIn, org: Organization
) -> None:
    def refused(who: Client, status: int) -> None:
        save(who, fuel("HSD"), status=status)
        assert who.get(READ).status_code == status

    with scoped(org_scope(org)):
        access = AgentAccess.objects.create(org=org, documents_enabled=False)
    refused(client, 409)
    with scoped(org_scope(org)):
        access.delete()
    turn_off(org, "ghg.bulk_import")
    refused(client, 403)
    turn_off(org, "ai_assistant")
    refused(client, 403)
    refused(signed_in(make_user(None, platform_role="super_admin")), 403)
    refused(Client(), 401)


def test_remembering_asks_claude_nothing_and_has_no_limit_of_its_own(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    def limited(*_: Any) -> None:
        raise AssertionError("counted as a question")

    monkeypatch.setattr(operations, "within_limits", limited)
    save(client, fuel("HSD"))
