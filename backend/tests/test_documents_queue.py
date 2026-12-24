"""The built-in document reader's proposals in the review queue: its own switch, its name, and
the document kept as the entry's Supporting Document (ADR 0037)."""

from typing import Any

import pytest

from accounts.models import User
from accounts.principal import Principal
from agents.auth import PROPOSE
from agents.builtin import DOCUMENTS_CLIENT
from agents.models import AgentAccess, PendingAction
from agents.operations import ProposeIn, submit
from ghg.models import Entry
from operations.core import Actor, Context
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_site, make_user, org_scope
from tests.test_agents_actions import propose as propose_as_agent
from tests.test_entries_operations import Q2_FACTORS, YEAR, create_body, q2
from tests.test_forms_api import publish

pytestmark = pytest.mark.django_db
KEY = "documents/ACME/1766480000000_Fuel bill.pdf"


def allow(org: Organization, **switches: bool) -> None:
    with scoped(org_scope(org)):
        AgentAccess.objects.update_or_create(org=org, defaults=switches)


def propose(user: User, body: dict[str, Any], *, attachment: str = "") -> Any:
    principal = Principal(
        user=user, staff=None, agent_client_id=DOCUMENTS_CLIENT, agent_scopes=frozenset({PROPOSE})
    )
    ctx = Context(actor=Actor(kind="agent", user_id=user.pk), dry_run=False, principal=principal)
    scope = Scope(
        kind="org",
        org_id=user.org_id,
        user_id=user.pk,
        actor_kind="agent",
        agent_client_id=DOCUMENTS_CLIENT,
    )
    data = ProposeIn(operation="ghg.create_entry", input=body, idempotency_key="doc:0")
    with scoped(scope):
        return submit(ctx, data, attachment_key=attachment)


@pytest.fixture
def world() -> tuple[Organization, Any, User]:
    org = make_org()
    publish("Q2", YEAR, Q2_FACTORS)
    return org, make_site(org), make_user(org, role="org_admin")


def test_confirming_needs_the_switch_of_the_agent_that_proposed(signed_in: Any, world: Any) -> None:
    org, site, admin = world
    action = propose(admin, create_body(site, q2()))
    client = signed_in(admin)

    allow(org, enabled=True, documents_enabled=False)
    refused = post_json(client, "/api/v1/agents/confirm", {"ids": [str(action.id)]})
    allow(org, enabled=False, documents_enabled=True)
    taken = post_json(client, "/api/v1/agents/confirm", {"ids": [str(action.id)]})

    assert (refused.status_code, refused.json()["type"]) == (409, "agents_off")
    assert taken.status_code == 200, taken.content
    assert taken.json()["result"]["outcomes"][0]["status"] == "confirmed"


def test_a_switched_off_agent_does_not_hold_up_the_others(signed_in: Any, world: Any) -> None:
    org, site, admin = world
    allow(org, enabled=True, documents_enabled=True)
    read = propose(admin, create_body(site, q2()))
    outside = propose_as_agent(admin, "ghg.create_entry", create_body(site, q2(consumption=7)))
    allow(org, enabled=True, documents_enabled=False)

    response = post_json(
        signed_in(admin), "/api/v1/agents/confirm", {"ids": [str(read.id), str(outside.id)]}
    )

    assert response.status_code == 200, response.content
    held, taken = response.json()["result"]["outcomes"]
    assert (held["status"], held["error"]["type"]) == ("pending", "agents_off")
    assert taken["status"] == "confirmed"


def test_the_switch_needs_naming(signed_in: Any, world: Any) -> None:
    client = signed_in(make_user(None, role="", platform_role="super_admin"))

    response = post_json(client, "/api/v1/agents/set_access", {"orgId": str(world[0].pk)})

    assert response.status_code == 422


def test_the_document_becomes_the_supporting_document(signed_in: Any, world: Any) -> None:
    org, site, admin = world
    action = propose(admin, create_body(site, q2()), attachment=KEY)

    post_json(signed_in(admin), "/api/v1/agents/confirm", {"ids": [str(action.id)]})

    with scoped(org_scope(org)):
        entry = Entry.objects.get(org_id=org.pk)
    assert entry.file_key == KEY
    assert entry.info["supporting_doc"] == KEY


def test_a_client_cannot_name_an_attachment(signed_in: Any, world: Any) -> None:
    """The key comes only from the server's own run: neither input nor payload can set it."""
    org, site, admin = world
    body = {**create_body(site, q2(attachment_key=KEY)), "attachmentKey": KEY}

    post_json(signed_in(admin), "/api/v1/ghg/create_entry", body)

    with scoped(org_scope(org)):
        assert not Entry.objects.filter(file_key=KEY).exists()


def test_the_queue_names_the_reader_and_is_on_for_it(signed_in: Any, world: Any) -> None:
    _, site, admin = world
    propose(admin, create_body(site, q2()))

    body = signed_in(admin).get("/api/v1/agents/actions").json()

    assert body["enabled"] is True
    assert body["items"][0]["agentName"] == "Document reader"


def test_staff_switch_the_two_apart(signed_in: Any, world: Any) -> None:
    org, _, _ = world
    client = signed_in(make_user(None, role="", platform_role="super_admin"))

    def switches() -> tuple[bool, bool]:
        body = client.get(f"/api/v1/agents/access/{org.pk}").json()
        return body["enabled"], body["documentsEnabled"]

    # Outside agents wait for staff; reading documents comes with the assistant.
    assert switches() == (False, True)
    post_json(client, "/api/v1/agents/set_access", {"orgId": str(org.pk), "enabled": True})
    assert switches() == (True, True)
    out = post_json(
        client, "/api/v1/agents/set_access", {"orgId": str(org.pk), "documentsEnabled": False}
    )

    assert out.json()["result"] == {
        "orgId": str(org.pk),
        "enabled": True,
        "documentsEnabled": False,
    }
    assert switches() == (True, False)


def test_the_attachment_is_stored_on_the_proposal(world: Any) -> None:
    org, site, admin = world
    action = propose(admin, create_body(site, q2()), attachment=KEY)

    with scoped(org_scope(org)):
        assert PendingAction.objects.get(pk=action.id).attachment_key == KEY
