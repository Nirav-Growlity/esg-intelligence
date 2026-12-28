"""Bills read into proposals (ADR 0037): the person uploads, the worker reads with a model that
only returns values, and nothing is saved until the person confirms. The model here is a script."""

import time
from collections.abc import Callable, Iterator
from datetime import timedelta
from typing import Any
from urllib.parse import unquote
from uuid import UUID, uuid7

import httpx2 as httpx
import pytest
from anthropic import APIConnectionError
from django.db import connection
from django.test import Client
from django.utils import timezone

from accounts.models import User
from agents.models import AgentAccess, PendingAction
from audit.models import AuditLog
from documents import model as model_module
from documents import operations, reading
from documents.model import Answer, TooLong, Unreadable
from documents.models import Document, DocumentLine
from documents.tasks import discard_old_documents, recover_stalled
from files.storage import MemoryStorage
from ghg.models import Entry
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.conftest import post_json
from tests.factories import assign_sites, make_org, make_site, make_user, org_scope
from tests.test_assistant_tools import turn_off
from tests.test_entries_operations import Q2_FACTORS, YEAR, q2
from tests.test_forms_api import publish

pytestmark = pytest.mark.django_db
SignIn = Callable[..., Client]
PDF = b"%PDF-1.7\n%fuel bill\n"
REQUEST = httpx.Request("POST", "https://api.example/v1/messages")


def line(**over: Any) -> dict[str, Any]:
    return {
        "description": "Petrol",
        "site": "1",
        "question": "Q2",
        "period_start": f"{YEAR}-03-01",
        "period_end": f"{YEAR}-03-31",
        "quantity": "40",
        "unit": "litres",
        "amount": "4200.50",
        "currency": "INR",
        "facts": [],
        **over,
    }


def fact(name: str, value: str, unit: str) -> dict[str, str]:
    return {"name": name, "value": value, "unit": unit}


def bill(*lines: dict[str, Any], **over: Any) -> dict[str, Any]:
    return {"supplier": "City Fuels", "invoice_number": "INV-7", "lines": list(lines), **over}


def answers(finished: bool = True, search: Any = (), **values: str) -> dict[str, Any]:
    return {
        "values": [{"id": k, "value": v} for k, v in values.items()],
        "search": list(search),
        "finished": finished,
    }


PETROL = answers(type="petrol", unit="litres", consumption="40")


class Scripted:
    """Gives the prepared replies in order and keeps what it was asked."""

    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.asked: list[dict[str, Any]] = []

    def ask(self, **request: Any) -> Answer:
        self.asked.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if callable(reply):
            reply = reply()
        return Answer(reply, 1000, 100)


@pytest.fixture(autouse=True)
def no_model() -> Iterator[None]:
    model_module.use(Scripted())
    yield
    model_module.use(None)


@pytest.fixture
def org() -> Organization:
    org = make_org(org_code="ACME")
    publish("Q2", YEAR, Q2_FACTORS)
    return org


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org)


@pytest.fixture
def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


def switch_off(org: Organization) -> None:
    with scoped(org_scope(org)):
        AgentAccess.objects.update_or_create(org=org, defaults={"documents_enabled": False})


def post(client: Client, name: str, body: dict[str, Any]) -> Any:
    return post_json(client, f"/api/v1/documents/{name}", body)


def upload(client: Client, storage: MemoryStorage, body: bytes = PDF, name: str = "a.pdf") -> str:
    started = post(client, "start_upload", {"fileName": name, "size": len(body)})
    assert started.status_code == 200, started.content
    out = started.json()["result"]
    key = unquote(out["url"].removeprefix("https://memory.invalid/put/").split("?")[0])
    storage.put(key, body, out["headers"]["Content-Type"])
    return str(out["uploadId"])


def start(client: Client, storage: MemoryStorage, body: bytes = PDF, **more: Any) -> UUID:
    response = post(client, "read", {"uploadId": upload(client, storage, body), **more})
    assert response.status_code == 200, response.content
    return UUID(response.json()["result"]["id"])


def run(org: Organization, user: User, document_id: UUID, *replies: Any) -> Scripted:
    script = Scripted(*replies)
    model_module.use(script)
    reading.run(document_id, org.pk, user.pk)
    return script


def detail(client: Client, document_id: UUID) -> Any:
    response = client.get(f"/api/v1/documents/document/{document_id}")
    assert response.status_code == 200, response.content
    return response.json()


def entries(org: Organization) -> list[Entry]:
    with scoped(org_scope(org)):
        return list(Entry.objects.filter(org_id=org.pk))


# The whole way


def test_a_bill_becomes_an_entry_only_when_the_person_confirms(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    run(org, admin, document_id, bill(line()), PETROL)

    shown = detail(client, document_id)
    assert (shown["status"], shown["supplier"], shown["invoiceNumber"]) == (
        "ready",
        "City Fuels",
        "INV-7",
    )
    [row] = shown["lines"]
    assert (row["state"], row["problem"], row["siteId"], row["month"]) == (
        "ready",
        "",
        str(site.pk),
        3,
    )
    assert [v["value"] for v in row["values"]][-1] == "40"
    assert shown["fileUrl"].startswith("https://memory.invalid/get/documents/ACME/")
    assert entries(org) == []

    post_json(client, "/api/v1/agents/confirm", {"ids": [row["actionId"]]})

    [entry] = entries(org)
    assert (entry.question_code, entry.year, entry.month, str(entry.emission)) == (
        "Q2",
        YEAR,
        3,
        "0.084",
    )
    assert entry.file_key is not None
    assert entry.file_key.startswith("documents/ACME/")
    assert detail(client, document_id)["lines"][0]["state"] == "confirmed"


def test_the_audit_names_the_reader_and_the_person(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    run(org, admin, document_id, bill(line()), PETROL)

    with scoped(org_scope(org)):
        proposal = AuditLog.objects.get(module="agents", object_type="pending_action")
        kinds = list(
            AuditLog.objects.filter(module="documents")
            .order_by("action_at", "id")
            .values_list("action", "actor_kind")
        )
    assert (proposal.actor_kind, proposal.actor_id) == ("agent", admin.pk)
    # Taken up, then finished.
    assert kinds == [("create", "user"), ("update", "system"), ("update", "system")]


# What the server never lets the model decide


@pytest.mark.parametrize(
    ("over", "problem"),
    [
        ({"period_start": f"{YEAR}-02-15", "period_end": f"{YEAR}-03-14"}, "period"),
        ({"period_start": "", "period_end": ""}, "period"),
        ({"site": ""}, "site"),
        ({"site": "99"}, "site"),
        ({"question": ""}, "question"),
    ],
)
def test_an_unclear_line_waits_for_the_person(
    signed_in: SignIn,
    memory_storage: MemoryStorage,
    org: Organization,
    site: Site,
    admin: User,
    over: dict[str, Any],
    problem: str,
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    run(org, admin, document_id, bill(line(**over)), PETROL)

    [row] = detail(client, document_id)["lines"]
    assert (row["state"], row["problem"], row["actionId"]) == ("open", problem, None)


def test_a_number_that_is_not_on_the_bill_is_refused(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    """No converting or prorating: 40 litres can't become 10.57 gallons."""
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    wrong = answers(type="petrol", unit="litres", consumption="10.57")
    script = run(org, admin, document_id, bill(line()), wrong, wrong, wrong)

    [row] = detail(client, document_id)["lines"]
    assert (row["state"], row["problem"]) == ("open", "values")
    assert "consumption" not in row["formPayload"]
    assert "consumption" in str(script.asked[2]["content"])


def test_an_amount_keeps_its_unit(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    """40 kilolitres entered as litres would be a thousand times too little."""
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    thousands = line(quantity="40", unit="KL")
    both = line(quantity="0.04", unit="KL", facts=[fact("Volume", "40", "Ltrs.")])
    run(org, admin, document_id, bill(thousands), PETROL, PETROL, PETROL)

    [row] = detail(client, document_id)["lines"]
    assert (row["state"], row["problem"]) == ("open", "values")
    assert "unit" not in row["formPayload"]

    other_id = start(client, memory_storage)
    run(org, admin, other_id, bill(both, invoice_number="INV-8"), PETROL)
    assert detail(client, other_id)["lines"][0]["state"] == "ready"


def test_a_corrected_answer_is_accepted(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    first = answers(type="petrol", unit="nope", consumption="40")
    run(org, admin, document_id, bill(line()), first, answers(unit="litres"))

    assert detail(client, document_id)["lines"][0]["state"] == "ready"


def test_the_model_sees_only_the_persons_sites(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site
) -> None:
    make_site(org, name="Secret Plant")
    manager = make_user(org, role="manager")
    assign_sites(manager, site)
    document_id = start(signed_in(manager), memory_storage)
    script = run(org, manager, document_id, bill())

    sent = str(script.asked[0]["content"])
    assert "Pune Plant" in sent
    assert "Secret Plant" not in sent


def test_a_question_in_another_case_is_the_same_question(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    run(org, admin, document_id, bill(line(question="q2")), PETROL)

    [row] = detail(client, document_id)["lines"]
    assert (row["state"], row["questionCode"]) == ("ready", "Q2")


def test_a_chosen_site_wins(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    other = make_site(org, name="Nashik Plant")
    client = signed_in(admin)
    document_id = start(client, memory_storage, siteId=str(other.pk))
    run(org, admin, document_id, bill(line(site="")), PETROL)

    assert detail(client, document_id)["lines"][0]["siteId"] == str(other.pk)


# Completing and dropping a flagged line


def test_the_person_completes_a_two_month_bill(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    two = line(period_start=f"{YEAR}-02-15", period_end=f"{YEAR}-03-14")
    run(org, admin, document_id, bill(two), PETROL)
    [row] = detail(client, document_id)["lines"]

    done = post(client, "complete_line", {"lineId": row["id"], "year": YEAR, "month": 3})

    assert done.status_code == 200, done.content
    [row] = detail(client, document_id)["lines"]
    assert (row["state"], row["month"]) == ("ready", 3)
    post_json(client, "/api/v1/agents/confirm", {"ids": [row["actionId"]]})
    [entry] = entries(org)
    assert entry.month == 3
    assert entry.file_key is not None


def test_only_its_person_completes_a_line(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    document_id = start(signed_in(admin), memory_storage)
    run(org, admin, document_id, bill(line(site="")), PETROL)
    with scoped(org_scope(org)):
        line_id = DocumentLine.objects.get().pk
    other = signed_in(make_user(org, role="org_admin"))

    completed = post(other, "complete_line", {"lineId": str(line_id), "siteId": str(site.pk)})
    dismissed = post(other, "dismiss_line", {"lineId": str(line_id)})

    assert (completed.status_code, dismissed.status_code) == (404, 404)


def test_a_dismissed_line_is_done(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    run(org, admin, document_id, bill(line(site="")), PETROL)
    [row] = detail(client, document_id)["lines"]

    post(client, "dismiss_line", {"lineId": row["id"]})
    again = post(client, "complete_line", {"lineId": row["id"], "siteId": str(site.pk)})

    assert detail(client, document_id)["lines"][0]["state"] == "dismissed"
    assert again.status_code == 409


# Who may read documents


def documents_enabled(client: Client) -> Any:
    return client.get("/api/v1/accounts/session").json()["org"]["documentsEnabled"]


def test_every_organization_with_the_assistant_can_send_documents(
    signed_in: SignIn, org: Organization, admin: User
) -> None:
    client = signed_in(admin)
    assert documents_enabled(client) is True

    turn_off(org, "ai_assistant")
    assert documents_enabled(client) is False


def test_staff_can_switch_documents_off_for_one_organization(
    signed_in: SignIn, org: Organization, admin: User
) -> None:
    client = signed_in(admin)
    switch_off(org)

    assert documents_enabled(client) is False
    assert documents_enabled(signed_in(make_user(make_org(), role="user"))) is True


@pytest.mark.parametrize("off", ["switch", "assistant"])
def test_nothing_starts_while_reading_is_off(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, admin: User, off: str
) -> None:
    client = signed_in(admin)
    upload_id = upload(client, memory_storage)
    if off == "switch":
        switch_off(org)
    else:
        turn_off(org, "ai_assistant")

    refused = [
        post(client, "start_upload", {"fileName": "b.pdf", "size": 5}),
        post(client, "read", {"uploadId": upload_id}),
    ]

    assert [(r.status_code, r.json()["type"]) for r in refused] == [(409, "agents_off")] * 2


def test_a_staff_member_logged_in_as_a_client_cannot_send_documents(
    signed_in: SignIn, org: Organization, admin: User
) -> None:
    staff = make_user(None, role="", platform_role="super_admin")
    client = signed_in(admin, as_staff=staff)

    response = post(client, "start_upload", {"fileName": "b.pdf", "size": 5})

    assert response.status_code == 403


@pytest.mark.parametrize("change", ["switch", "assistant", "person"])
def test_the_run_stops_before_sending_when_access_ended(
    signed_in: SignIn,
    memory_storage: MemoryStorage,
    org: Organization,
    site: Site,
    admin: User,
    change: str,
) -> None:
    document_id = start(signed_in(admin), memory_storage)
    if change == "switch":
        switch_off(org)
    elif change == "assistant":
        turn_off(org, "ai_assistant")
    else:
        with scoped(org_scope(org)):
            User.objects.filter(pk=admin.pk).update(is_active=False)
    script = run(org, admin, document_id)

    assert script.asked == []
    with scoped(org_scope(org)):
        document = Document.objects.get(pk=document_id)
    assert (document.status, document.error) == ("failed", "stopped")


def test_the_run_stops_between_steps_when_the_switch_goes_off(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    document_id = start(signed_in(admin), memory_storage)

    def off() -> Any:
        switch_off(org)
        return bill(line())

    script = run(org, admin, document_id, off)

    assert len(script.asked) == 1
    with scoped(org_scope(org)):
        assert Document.objects.get(pk=document_id).status == "failed"
        assert not PendingAction.objects.exists()


def test_no_request_starts_once_the_switch_is_off(
    signed_in: SignIn,
    memory_storage: MemoryStorage,
    org: Organization,
    site: Site,
    admin: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Off while a line is being filled: the request under way finishes, no other is sent."""
    document_id = start(signed_in(admin), memory_storage)
    checks = iter([None, None])
    real = reading._principal

    def check(*ids: Any) -> Any:
        try:
            next(checks)
        except StopIteration:
            raise reading.Stopped from None
        return real(*ids)

    def slow() -> Any:
        time.sleep(0.3)
        return answers(finished=False)

    monkeypatch.setattr(reading, "CHECK_SECONDS", 0.02)
    monkeypatch.setattr(reading, "_principal", check)

    script = run(org, admin, document_id, bill(line()), slow, PETROL)

    assert len(script.asked) == 2
    with scoped(org_scope(org)):
        assert Document.objects.get(pk=document_id).error == "stopped"
        assert not PendingAction.objects.exists()


def test_a_chosen_site_keeps_the_others_to_ourselves(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    make_site(org, name="Secret Lab")
    client = signed_in(admin)
    chosen = start(client, memory_storage, siteId=str(site.pk))
    left_open = start(client, memory_storage)

    known = run(org, admin, chosen, bill(line(site="")), PETROL)
    asked = run(org, admin, left_open, bill(line(site="²")), PETROL)

    assert "Secret Lab" not in str(known.asked[0]["content"][1])
    assert "Secret Lab" in str(asked.asked[0]["content"][1])
    with scoped(org_scope(org)):
        assert DocumentLine.objects.get(document_id=chosen).site_id == site.pk
        assert DocumentLine.objects.get(document_id=left_open).problem == "site"


def test_an_organizations_documents_a_day_are_limited(
    signed_in: SignIn,
    memory_storage: MemoryStorage,
    org: Organization,
    admin: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(operations, "DOCUMENTS_PER_DAY", 1)
    client = signed_in(admin)
    start(client, memory_storage)

    refused = post(client, "read", {"uploadId": upload(client, memory_storage)})

    assert (refused.status_code, refused.json()["type"]) == (429, "daily_limit")


# Failure, repeats, rerun


@pytest.mark.parametrize(
    ("raised", "error"), [(TooLong(), "too_long"), (RuntimeError("boom"), "failed")]
)
def test_a_failed_run_says_why_and_leaves_no_proposals(
    signed_in: SignIn,
    memory_storage: MemoryStorage,
    org: Organization,
    site: Site,
    admin: User,
    raised: Exception,
    error: str,
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    run(org, admin, document_id, raised)

    shown = detail(client, document_id)
    assert (shown["status"], shown["error"], shown["lines"]) == ("failed", error, [])


def test_a_run_whose_worker_died_starts_over_without_doubling(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    with scoped(org_scope(org)):
        Document.objects.filter(pk=document_id).update(status="reading", started_at=timezone.now())
    run(org, admin, document_id, bill(line()), PETROL)
    second = run(org, admin, document_id, bill(line()), PETROL)

    assert second.asked == []  # a finished document is not read again
    assert len(detail(client, document_id)["lines"]) == 1


@pytest.mark.parametrize("same", ["file", "invoice"])
def test_a_bill_sent_twice_is_flagged(
    signed_in: SignIn,
    memory_storage: MemoryStorage,
    org: Organization,
    site: Site,
    admin: User,
    same: str,
) -> None:
    client = signed_in(admin)
    first = start(client, memory_storage)
    run(org, admin, first, bill(line()), PETROL)
    body = PDF if same == "file" else PDF + b"scan 2"
    supplier = "Other" if same == "file" else "CITY FUELS "
    second = start(client, memory_storage, body)
    run(org, admin, second, bill(line(), supplier=supplier), PETROL)

    assert (detail(client, first)["repeated"], detail(client, first)["repeatName"]) == (False, None)
    assert (detail(client, second)["repeated"], detail(client, second)["repeatName"]) == (
        True,
        "a.pdf",
    )


def test_a_repeat_of_someone_elses_bill_names_no_file(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    first = start(signed_in(admin), memory_storage)
    run(org, admin, first, bill(line()), PETROL)
    manager = make_user(org, role="manager")
    assign_sites(manager, site)
    client = signed_in(manager)
    second = start(client, memory_storage)
    run(org, manager, second, bill(line()), PETROL)

    shown = detail(client, second)

    assert (shown["repeated"], shown["repeatName"]) == (True, None)
    assert str(first) not in str(shown)


@pytest.mark.parametrize("raised", [TooLong(), Unreadable(), APIConnectionError(request=REQUEST)])
def test_a_line_the_model_fails_on_waits_and_the_others_are_kept(
    signed_in: SignIn,
    memory_storage: MemoryStorage,
    org: Organization,
    site: Site,
    admin: User,
    raised: Exception,
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)

    class SecondFails(Scripted):
        def ask(self, **request: Any) -> Answer:
            if "Diesel" in str(request["content"]):
                raise raised
            return super().ask(**request)

    model_module.use(SecondFails(bill(line(), line(description="Diesel")), PETROL))
    reading.run(document_id, org.pk, admin.pk)

    shown = detail(client, document_id)
    assert shown["status"] == "ready"
    assert [(row["state"], row["problem"]) for row in shown["lines"]] == [
        ("ready", ""),
        ("open", "values"),
    ]


def test_the_audit_names_the_lines_read(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    document_id = start(signed_in(admin), memory_storage)
    run(org, admin, document_id, bill(line(), line(site="")), PETROL, PETROL)

    with scoped(org_scope(org)):
        rows = AuditLog.objects.filter(object_id=document_id, action="update").order_by(
            "action_at", "id"
        )
        assert [(row.new_data or {})["status"] for row in rows] == ["reading", "ready"]
        lines = (rows[1].new_data or {})["lines"]
        assert [(x["questionCode"], x["problem"]) for x in lines] == [("Q2", ""), ("Q2", "site")]
        assert lines[0]["actionId"] == str(PendingAction.objects.get().pk)


# Reads and retention


def test_people_see_their_own_documents_and_an_admin_the_orgs(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    manager = make_user(org, role="manager")
    assign_sites(manager, site)
    document_id = start(signed_in(admin), memory_storage)

    other = signed_in(manager)
    assert other.get("/api/v1/documents/list").json()["items"] == []
    assert other.get(f"/api/v1/documents/document/{document_id}").status_code == 404
    second_admin = signed_in(make_user(org, role="org_admin"))
    assert len(second_admin.get("/api/v1/documents/list").json()["items"]) == 1


def test_the_file_opens_through_a_fresh_link(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, admin: User
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    path = f"/api/v1/documents/document/{document_id}/file"

    opened = client.get(path)

    assert opened.status_code == 302
    assert "documents/ACME/" in unquote(opened["Location"])
    assert signed_in(make_user(org, role="manager")).get(path).status_code == 404


def test_another_org_gets_not_found(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, admin: User
) -> None:
    document_id = start(signed_in(admin), memory_storage)
    stranger_org = make_org()
    stranger = signed_in(make_user(stranger_org, role="org_admin"))

    assert stranger.get(f"/api/v1/documents/document/{document_id}").status_code == 404
    assert stranger.get(f"/api/v1/documents/document/{uuid7()}").status_code == 404


def test_dropping_the_file_from_one_entry_keeps_the_bill_for_the_others(
    signed_in: SignIn,
    memory_storage: MemoryStorage,
    org: Organization,
    site: Site,
    admin: User,
    django_capture_on_commit_callbacks: Any,
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    run(org, admin, document_id, bill(line(), line()), PETROL, PETROL)
    first, second = detail(client, document_id)["lines"]
    post_json(client, "/api/v1/agents/confirm", {"ids": [first["actionId"]]})
    [entry] = entries(org)
    cleared = {
        "entryId": str(entry.pk),
        "questionCode": "Q2",
        "year": YEAR,
        "formPayload": q2(supporting_document=None),
    }

    with django_capture_on_commit_callbacks(execute=True):
        response = post_json(client, "/api/v1/ghg/update_entry", cleared)

    assert response.status_code == 200, response.content
    assert [e.file_key for e in entries(org)] == [None]
    assert entry.file_key in memory_storage.objects
    post_json(client, "/api/v1/agents/confirm", {"ids": [second["actionId"]]})
    assert entry.file_key in [e.file_key for e in entries(org)]


def test_after_thirty_days_only_confirmed_documents_stay(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    client = signed_in(admin)
    kept = start(client, memory_storage)
    run(org, admin, kept, bill(line()), PETROL)
    [row] = detail(client, kept)["lines"]
    post_json(client, "/api/v1/agents/confirm", {"ids": [row["actionId"]]})
    dropped = start(client, memory_storage, PDF + b"2")
    assert len(memory_storage.objects) == 2

    assert discard_old_documents(timezone.now() + timedelta(days=29)) == 0
    assert discard_old_documents(timezone.now() + timedelta(days=31)) == 1

    with scoped(org_scope(org)):
        assert set(Document.objects.values_list("pk", flat=True)) == {kept}
    [key] = memory_storage.objects
    assert key == entries(org)[0].file_key
    assert client.get(f"/api/v1/documents/document/{dropped}").status_code == 404


# A worker that died


def _stalled(document_id: UUID, attempts: int) -> int:
    """The document's job as a dead worker leaves it: doing, its worker's last heartbeat old."""
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO procrastinate_workers (last_heartbeat)"
            " VALUES (now() - interval '10 minutes') RETURNING id"
        )
        worker = cursor.fetchone()[0]
        cursor.execute(
            "UPDATE procrastinate_jobs SET status = 'doing', attempts = %s, worker_id = %s"
            " WHERE task_name = 'documents.read' AND args->>'document_id' = %s RETURNING id",
            [attempts, worker, str(document_id)],
        )
        return int(cursor.fetchone()[0])


def _job_status(job: int) -> str:
    with connection.cursor() as cursor:
        cursor.execute("SELECT status FROM procrastinate_jobs WHERE id = %s", [job])
        return str(cursor.fetchone()[0])


@pytest.mark.parametrize(
    ("attempts", "job_status", "document_status"),
    [(0, "todo", "queued"), (1, "failed", "failed")],
)
def test_a_job_whose_worker_died_is_let_go(
    signed_in: SignIn,
    memory_storage: MemoryStorage,
    org: Organization,
    admin: User,
    attempts: int,
    job_status: str,
    document_status: str,
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    job = _stalled(document_id, attempts)

    assert recover_stalled() == 1

    assert _job_status(job) == job_status
    assert detail(client, document_id)["status"] == document_status


def test_a_finished_document_stays_finished_when_its_worker_died_after(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, site: Site, admin: User
) -> None:
    client = signed_in(admin)
    document_id = start(client, memory_storage)
    run(org, admin, document_id, bill(line()), PETROL)
    _stalled(document_id, attempts=2)

    recover_stalled()

    assert detail(client, document_id)["status"] == "ready"


def test_one_orgs_documents_share_a_lane(
    signed_in: SignIn, memory_storage: MemoryStorage, org: Organization, admin: User
) -> None:
    client = signed_in(admin)
    start(client, memory_storage)
    start(client, memory_storage, PDF + b"2")

    with connection.cursor() as cursor:
        cursor.execute("SELECT DISTINCT lock FROM procrastinate_jobs WHERE queue_name='documents'")
        lanes = cursor.fetchall()
    assert len(lanes) == 1
    assert lanes[0][0] in {"documents-0", "documents-1"}
