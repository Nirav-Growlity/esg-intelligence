"""The MCP endpoint, and the milestone's done criterion: an agent fills a month of entries for a
site, nothing is saved until the person confirms, and the audit log names both."""

from collections.abc import Callable
from typing import Any
from uuid import uuid7

import pytest
from django.conf import settings
from django.test import Client

from accounts.models import User
from agents.models import PendingAction
from audit.models import AuditLog
from ghg.models import Entry
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.agent_factories import API, CLIENT_ID, agent_token, allow_agents, bearer
from tests.conftest import post_json
from tests.factories import make_org, make_site, make_user, org_scope
from tests.test_entries_operations import YEAR, q2, q4
from tests.test_forms_api import publish

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]


@pytest.fixture
def org() -> Organization:
    org = make_org()
    allow_agents(org)
    return org


@pytest.fixture
def site(org: Organization) -> Site:
    return make_site(org)


@pytest.fixture
def admin(org: Organization) -> User:
    return make_user(org, role="org_admin")


def rpc(token: str | None, method: str, params: dict[str, Any] | None = None) -> Any:
    headers = bearer(token) if token else {}
    return Client(enforce_csrf_checks=True).post(
        "/mcp",
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
        content_type="application/json",
        HTTP_ACCEPT="application/json, text/event-stream",
        **headers,
    )


def call(token: str, tool: str, **arguments: Any) -> dict[str, Any]:
    response = rpc(token, "tools/call", {"name": tool, "arguments": arguments})
    assert response.status_code == 200, response.content
    result: dict[str, Any] = response.json()["result"]
    return result


def test_no_token_points_to_the_resource_metadata() -> None:
    response = rpc(None, "initialize")

    assert response.status_code == 401
    assert "resource_metadata=" in response["WWW-Authenticate"]


def test_the_resource_metadata_names_the_server() -> None:
    body = Client().get("/.well-known/oauth-protected-resource/mcp").json()

    assert body["resource"] == f"{settings.APP_URL}/mcp"
    assert body["authorization_servers"] == [settings.APP_URL]


def test_the_authorization_server_metadata_is_found() -> None:
    body = Client().get("/.well-known/oauth-authorization-server").json()

    assert body["issuer"] == settings.APP_URL
    assert body["client_id_metadata_document_supported"] is True
    assert "registration_endpoint" not in body


def test_a_token_for_the_api_does_not_open_mcp(org: Organization, admin: User) -> None:
    assert rpc(agent_token(admin, resources=[API]), "initialize").status_code == 401


def test_get_is_not_offered() -> None:
    assert Client().get("/mcp").status_code == 405


def test_initialize_and_list_tools(org: Organization, admin: User) -> None:
    token = agent_token(admin)

    init = rpc(token, "initialize", {"protocolVersion": "2025-06-18"}).json()["result"]
    names = {t["name"] for t in rpc(token, "tools/list").json()["result"]["tools"]}

    assert init["protocolVersion"] == "2025-06-18"
    assert {"list_sites", "get_form", "propose_create_entry", "preview_create_entry"} <= names


def test_a_read_only_token_sees_no_propose_tools(org: Organization, admin: User) -> None:
    token = agent_token(admin, scopes=["ghg:read"])

    names = {t["name"] for t in rpc(token, "tools/list").json()["result"]["tools"]}
    refused = call(token, "propose_create_entry", idempotencyKey="k")

    assert not any(n.startswith("propose_") for n in names)
    assert refused["isError"]


def test_a_refused_proposal_comes_back_as_a_tool_error(
    org: Organization, site: Site, admin: User
) -> None:
    publish("Q2", YEAR, {"petrol": {"litres": ("litres", {"defra": ("DEFRA", "2.1")})}})

    result = call(
        agent_token(admin),
        "propose_create_entry",
        idempotencyKey="k",
        siteId=str(site.pk),
        month=1,
        year=YEAR,
        questionCode="Q2",
        formPayload=q2(consumption="lots"),
    )

    assert result["isError"]
    with scoped(org_scope(org)):
        assert not PendingAction.objects.exists()


def test_an_agent_fills_a_month_and_the_person_confirms(
    org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    publish("Q2", YEAR, {"petrol": {"litres": ("litres", {"defra": ("DEFRA", "2.1")})}})
    publish("Q4", YEAR, {"country_uk": {"kwh": ("kWh", {"defra": ("DEFRA UK", "0.2")})}})
    publish("Q17", YEAR, {"country_uk": {"kwh": ("kWh", {"td": ("T&D UK", "0.02")})}})
    token = agent_token(admin)
    batch = str(uuid7())

    # The agent reads what it needs, then proposes the month.
    [listed] = call(token, "list_sites", month=3, year=YEAR)["structuredContent"]["items"]
    assert listed["id"] == str(site.pk)
    form = call(token, "get_form", method="defra", code="Q2", year=YEAR)
    assert not form["isError"]
    for code, payload in (("Q2", q2()), ("Q4", q4())):
        proposed = call(
            token,
            "propose_create_entry",
            idempotencyKey=f"{code}-2025-03",
            batchId=batch,
            siteId=str(site.pk),
            month=3,
            year=YEAR,
            questionCode=code,
            formPayload=payload,
        )
        assert not proposed["isError"], proposed
    skipped = call(
        token,
        "propose_skip_entry",
        idempotencyKey="Q3-2025-03",
        batchId=batch,
        siteId=str(site.pk),
        month=3,
        year=YEAR,
        questionCode="Q3",
        remark="No refrigerant top-ups",
    )
    assert not skipped["isError"], skipped

    # Nothing is saved yet.
    with scoped(org_scope(org)):
        assert not Entry.objects.exists()
        assert not AuditLog.objects.filter(module="ghg").exists()
        ids = [str(a.pk) for a in PendingAction.objects.filter(batch_id=batch)]
    assert len(ids) == 3

    # The person confirms the batch from the queue.
    person = signed_in(admin)
    queue = person.get("/api/v1/agents/actions").json()["items"]
    assert {row["id"] for row in queue} == set(ids)
    response = post_json(person, "/api/v1/agents/confirm", {"ids": ids})
    assert response.status_code == 200, response.content
    assert {o["status"] for o in response.json()["result"]["outcomes"]} == {"confirmed"}

    with scoped(org_scope(org)):
        saved = list(Entry.objects.filter(org_id=org.pk, month=3))
        rows = list(AuditLog.objects.filter(module="ghg"))
        proposals = list(AuditLog.objects.filter(module="agents", action="create"))
    # Q2, Q4 with its linked Q17, and the Q3 skip.
    assert sorted(e.question_code for e in saved) == ["Q17", "Q2", "Q3", "Q4"]
    assert rows
    for row in rows:
        assert (row.actor_kind, row.actor_id, row.agent_client_id) == ("user", admin.pk, CLIENT_ID)
        assert row.request_id in ids
    assert len(proposals) == 3
    for row in proposals:
        assert (row.actor_kind, row.actor_id, row.agent_client_id) == ("agent", admin.pk, CLIENT_ID)

    # The org's Audit Logs screen names both the person and the agent.
    logged = person.get("/api/v1/audit/org/logs").json()["rows"]
    ghg_rows = [r for r in logged if r["module"] == "ghg"]
    assert ghg_rows
    assert {(r["actorId"], r["agentName"]) for r in ghg_rows} == {(str(admin.pk), "Test agent")}


def test_an_agent_fills_a_form_step_by_step(org: Organization, admin: User) -> None:
    publish("Q2", YEAR, {"petrol": {"litres": ("litres", {"defra": ("DEFRA", "2.1")})}})
    token = agent_token(admin)

    def step(**values: Any) -> dict[str, Any]:
        result = call(token, "get_form_fields", method="defra", code="Q2", year=YEAR, values=values)
        assert not result["isError"], result
        body: dict[str, Any] = result["structuredContent"]
        return body

    first = {f["id"]: f for f in step()["fields"]}
    then = {f["id"]: f for f in step(type="petrol")["fields"]}

    assert first["unit"]["waitingFor"] == ["type"]
    assert [o["value"] for o in then["unit"]["options"]] == ["litres"]
    assert step(**q2())["errors"] == {}


@pytest.mark.parametrize(
    "arguments",
    [
        {"method": "defra", "code": "Q2", "year": 5},
        {"method": "defra", "code": "Q2", "year": YEAR, "values": ["petrol"]},
        {"method": "defra", "code": "Q2", "year": YEAR, "values": {"type": {"a": 1}}},
        {"method": "defra", "code": "Q2", "year": YEAR, "search": {"type": 7}},
    ],
)
def test_bad_form_field_arguments_are_tool_errors(
    org: Organization, admin: User, arguments: dict[str, Any]
) -> None:
    publish("Q2", YEAR, {"petrol": {"litres": ("litres", {"defra": ("DEFRA", "2.1")})}})

    result = call(agent_token(admin), "get_form_fields", **arguments)

    assert result["isError"] is True
    assert result["structuredContent"]["type"] == "invalid_arguments"


def test_the_agent_sees_its_proposals(org: Organization, site: Site, admin: User) -> None:
    publish("Q2", YEAR, {"petrol": {"litres": ("litres", {"defra": ("DEFRA", "2.1")})}})
    token = agent_token(admin)
    args = {
        "idempotencyKey": "k",
        "siteId": str(site.pk),
        "month": 1,
        "year": YEAR,
        "questionCode": "Q2",
        "formPayload": q2(),
    }
    first = call(token, "propose_create_entry", **args)
    again = call(token, "propose_create_entry", **args)

    items = call(token, "list_proposals")["structuredContent"]["items"]

    assert first["structuredContent"]["id"] == again["structuredContent"]["id"]
    assert [i["status"] for i in items] == ["pending"]


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("list_proposals", {"batchId": "not-a-uuid"}),
        ("list_sites", {"month": 13}),
        ("get_form", {"method": "defra", "code": "Q2", "year": 5}),
        ("get_form", {"method": "defra", "code": "Q2"}),
    ],
)
def test_bad_arguments_are_tool_errors_not_crashes(
    org: Organization, admin: User, tool: str, arguments: dict[str, Any]
) -> None:
    result = call(agent_token(admin), tool, **arguments)

    assert result["isError"] is True
    assert result["structuredContent"]["type"] == "invalid_arguments"
