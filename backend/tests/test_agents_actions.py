"""Pending actions: an agent proposes, nothing is saved, the person it acts for confirms."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid7

import pytest
from django.core.exceptions import PermissionDenied
from django.test import Client
from django.utils import timezone

from accounts.models import User
from accounts.principal import Principal
from agents.models import ActionStatus, PendingAction
from agents.operations import ProposeIn, submit
from audit.models import AuditLog
from factors.models import FactorYearSet
from ghg.models import Entry
from operations.core import Actor, Context, OperationError, run_operation
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import Scope, scoped
from tests.agent_factories import CLIENT_ID, agent_client, allow_agents
from tests.conftest import post_json
from tests.factories import assign_sites, make_entry, make_org, make_site, make_user, org_scope
from tests.test_entries_operations import YEAR, create_body, q2
from tests.test_forms_api import publish

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
Q2_FACTORS = {"petrol": {"litres": ("litres", {"defra": ("DEFRA 2025", "2.1")})}}


@pytest.fixture
def q2_set() -> FactorYearSet:
    return publish("Q2", YEAR, Q2_FACTORS)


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


def agent_scope(user: User) -> Scope:
    return Scope(
        kind="org",
        org_id=user.org_id,
        user_id=user.pk,
        actor_kind="agent",
        agent_client_id=CLIENT_ID,
    )


def propose(
    user: User,
    operation: str,
    body: dict[str, Any],
    *,
    key: str | None = None,
    batch: UUID | None = None,
    scopes: frozenset[str] = frozenset({"ghg:read", "ghg:propose"}),
) -> Any:
    agent_client()
    principal = Principal(user=user, staff=None, agent_client_id=CLIENT_ID, agent_scopes=scopes)
    ctx = Context(actor=Actor(kind="agent", user_id=user.pk), dry_run=False, principal=principal)
    data = ProposeIn(
        operation=operation, input=body, idempotency_key=key or uuid7().hex, batch_id=batch
    )
    with scoped(agent_scope(user)):
        return submit(ctx, data)


def actions(org: Organization) -> list[PendingAction]:
    with scoped(org_scope(org)):
        return list(PendingAction.objects.order_by("created_at", "pk"))


def entries(org: Organization) -> list[Entry]:
    with scoped(org_scope(org)):
        return list(Entry.objects.filter(org_id=org.pk))


def audit_rows(org: Organization, **filters: Any) -> list[AuditLog]:
    with scoped(org_scope(org)):
        return list(AuditLog.objects.filter(**filters).order_by("action_at", "id"))


def confirm(client: Client, *ids: Any) -> Any:
    return post_json(client, "/api/v1/agents/confirm", {"ids": [str(i) for i in ids]})


# Proposing


def test_a_proposal_saves_nothing_but_the_proposal(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User
) -> None:
    out = propose(admin, "ghg.create_entry", create_body(site, q2()))

    assert out.status == "pending"
    assert out.preview["entries"]
    assert entries(org) == []
    [action] = actions(org)
    assert action.on_behalf_of_id == admin.pk
    assert (action.question_code, action.site_id, action.month, action.year) == (
        "Q2",
        site.pk,
        1,
        YEAR,
    )
    [row] = audit_rows(org, module="agents")
    assert (row.actor_kind, row.actor_id, row.agent_client_id) == ("agent", admin.pk, CLIENT_ID)


def test_the_same_key_and_input_returns_the_stored_action(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User
) -> None:
    first = propose(admin, "ghg.create_entry", create_body(site, q2()), key="k1")
    again = propose(admin, "ghg.create_entry", create_body(site, q2()), key="k1")

    assert again.id == first.id
    assert len(actions(org)) == 1


def test_the_same_key_with_other_input_is_refused(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User
) -> None:
    propose(admin, "ghg.create_entry", create_body(site, q2()), key="k1")

    with pytest.raises(OperationError) as refused:
        propose(admin, "ghg.create_entry", create_body(site, q2(consumption=41)), key="k1")

    assert refused.value.type_ == "idempotency_conflict"


def test_a_proposal_the_operation_refuses_is_not_stored(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User
) -> None:
    with pytest.raises(OperationError):
        propose(admin, "ghg.create_entry", create_body(site, q2(consumption="lots")))

    assert actions(org) == []


@pytest.mark.parametrize("operation", ["orgs.update", "agents.confirm", "ghg.bulk_create_entries"])
def test_only_proposable_operations_can_be_proposed(
    org: Organization, admin: User, operation: str
) -> None:
    with pytest.raises(OperationError) as refused:
        propose(admin, operation, {})

    assert refused.value.type_ == "not_proposable"


def test_a_token_without_the_propose_scope_cannot_propose(
    q2_set: FactorYearSet, site: Site, admin: User
) -> None:
    with pytest.raises(PermissionDenied):
        propose(admin, "ghg.create_entry", create_body(site, q2()), scopes=frozenset({"ghg:read"}))


# Confirming


def test_confirm_saves_as_the_person_and_names_the_agent(
    q2_set: FactorYearSet,
    org: Organization,
    site: Site,
    admin: User,
    signed_in: SignIn,
) -> None:
    out = propose(admin, "ghg.create_entry", create_body(site, q2()))

    response = confirm(signed_in(admin), out.id)

    assert response.status_code == 200, response.content
    [outcome] = response.json()["result"]["outcomes"]
    assert outcome["status"] == "confirmed"
    [entry] = entries(org)
    [created] = audit_rows(org, module="ghg", object_id=entry.pk)
    assert (created.actor_kind, created.actor_id) == ("user", admin.pk)
    assert created.agent_client_id == CLIENT_ID
    assert created.request_id == str(out.id)
    [action] = actions(org)
    assert (action.status, action.decided_by) == (ActionStatus.CONFIRMED, admin.pk)


def test_confirming_twice_saves_once(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    out = propose(admin, "ghg.create_entry", create_body(site, q2()))
    client = signed_in(admin)

    assert confirm(client, out.id).status_code == 200
    again = confirm(client, out.id)

    assert again.status_code == 409
    assert again.json()["type"] == "already_decided"
    assert len(entries(org)) == 1


def test_a_dry_run_confirm_saves_nothing(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    out = propose(admin, "ghg.create_entry", create_body(site, q2()))

    response = post_json(
        signed_in(admin), "/api/v1/agents/confirm?dryRun=true", {"ids": [str(out.id)]}
    )

    assert response.status_code == 200
    assert entries(org) == []
    assert actions(org)[0].status == ActionStatus.PENDING


def test_only_the_person_the_agent_acted_for_confirms(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    owner = make_user(org, role="owner")
    assign_sites(owner, site)
    out = propose(owner, "ghg.create_entry", create_body(site, q2()))

    response = confirm(signed_in(admin), out.id)

    assert response.status_code == 403
    assert entries(org) == []


def test_an_org_admin_can_reject_someone_elses_proposal(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    owner = make_user(org, role="owner")
    assign_sites(owner, site)
    out = propose(owner, "ghg.create_entry", create_body(site, q2()))

    response = post_json(signed_in(admin), "/api/v1/agents/reject", {"ids": [str(out.id)]})

    assert response.status_code == 200, response.content
    assert actions(org)[0].status == ActionStatus.REJECTED


def test_an_expired_action_is_not_saved(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    out = propose(admin, "ghg.create_entry", create_body(site, q2()))
    with scoped(org_scope(org)):
        PendingAction.objects.filter(pk=out.id).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

    response = confirm(signed_in(admin), out.id)

    [outcome] = response.json()["result"]["outcomes"]
    assert outcome["status"] == "expired"
    assert entries(org) == []


@pytest.mark.parametrize("entry_key", ["entryId", "entry_id"])
def test_confirm_refuses_an_entry_changed_since_the_proposal(
    q2_set: FactorYearSet,
    org: Organization,
    site: Site,
    admin: User,
    signed_in: SignIn,
    entry_key: str,
) -> None:
    entry = make_entry(org, site, question_code="Q2", month=1, year=YEAR)
    # Inputs take snake_case too; the proposal is stored camelCase either way.
    out = propose(
        admin,
        "ghg.update_entry",
        {
            entry_key: str(entry.pk),
            "formPayload": q2(consumption=50),
            "questionCode": "Q2",
            "year": YEAR,
        },
    )
    [action] = actions(org)
    assert (action.input["entryId"], action.target_id) == (str(entry.pk), entry.pk)
    with scoped(org_scope(org)):
        Entry.objects.filter(pk=entry.pk).update(updated_at=timezone.now())

    response = confirm(signed_in(admin), out.id)

    [outcome] = response.json()["result"]["outcomes"]
    assert (outcome["status"], outcome["error"]["type"]) == ("failed", "changed")


def test_confirm_is_refused_when_agents_are_switched_off(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    out = propose(admin, "ghg.create_entry", create_body(site, q2()))
    allow_agents(org, enabled=False)

    response = confirm(signed_in(admin), out.id)

    assert response.status_code == 409
    assert entries(org) == []


def test_bulk_confirm_goes_on_after_a_refusal(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    batch = uuid7()
    ids = [
        propose(admin, "ghg.create_entry", create_body(site, q2(), month=m), batch=batch).id
        for m in (1, 2, 3)
    ]
    # The second one now fails: the factor set no longer prices it.
    with scoped(org_scope(org)):
        PendingAction.objects.filter(pk=ids[1]).update(
            input=create_body(site, q2(consumption="lots"), month=2)
        )

    response = confirm(signed_in(admin), *ids)

    statuses = [o["status"] for o in response.json()["result"]["outcomes"]]
    assert statuses == ["confirmed", "failed", "confirmed"]
    assert sorted(e.month for e in entries(org)) == [1, 3]


def test_an_agent_cannot_confirm(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User
) -> None:
    from agents.operations import Confirm, ConfirmIn

    out = propose(admin, "ghg.create_entry", create_body(site, q2()))
    principal = Principal(
        user=admin, staff=None, agent_client_id=CLIENT_ID, agent_scopes=frozenset({"ghg:propose"})
    )
    ctx = Context(actor=Actor(kind="agent", user_id=admin.pk), dry_run=False, principal=principal)

    with scoped(agent_scope(admin)), pytest.raises(PermissionDenied):
        run_operation(Confirm(), ctx, ConfirmIn(ids=[out.id]))

    assert entries(org) == []


def test_edit_previews_again_as_the_person(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    out = propose(admin, "ghg.create_entry", create_body(site, q2()))

    response = post_json(
        signed_in(admin),
        "/api/v1/agents/edit",
        {"id": str(out.id), "input": create_body(site, q2(consumption=80))},
    )

    assert response.status_code == 200, response.content
    [action] = actions(org)
    assert action.input["formPayload"]["consumption"] == 80
    assert entries(org) == []


def test_an_agent_cannot_hand_on_an_upload(
    q2_set: FactorYearSet,
    org: Organization,
    site: Site,
    admin: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ghg import attachments

    monkeypatch.setattr(attachments, "file_field", lambda config: {"id": "doc"})

    with pytest.raises(OperationError) as refused:
        propose(admin, "ghg.create_entry", create_body(site, q2(doc=str(uuid7()))))

    assert refused.value.type_ == "agent_file"


# The switch


def test_staff_switch_agents_on_and_it_is_audited(org: Organization, signed_in: SignIn) -> None:
    other = make_org()
    staff = make_user(None, role="", platform_role="super_admin")

    response = post_json(
        signed_in(staff), "/api/v1/agents/set_access", {"orgId": str(other.pk), "enabled": True}
    )

    assert response.status_code == 200, response.content
    [row] = audit_rows(other, module="agents", object_type="agent_access")
    assert row.new_data == {"enabled": True}


def test_an_org_admin_cannot_switch_agents_on(org: Organization, signed_in: SignIn) -> None:
    admin = make_user(org, role="org_admin")

    response = post_json(
        signed_in(admin), "/api/v1/agents/set_access", {"orgId": str(org.pk), "enabled": True}
    )

    assert response.status_code == 403


def test_edit_is_refused_when_agents_are_switched_off(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    out = propose(admin, "ghg.create_entry", create_body(site, q2()))
    allow_agents(org, enabled=False)

    response = post_json(
        signed_in(admin),
        "/api/v1/agents/edit",
        {"id": str(out.id), "input": create_body(site, q2(consumption=7))},
    )

    assert response.status_code == 409


def test_editing_a_no_longer_proposable_operation_is_a_problem_not_a_crash(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User, signed_in: SignIn
) -> None:
    out = propose(admin, "ghg.create_entry", create_body(site, q2()))
    with scoped(org_scope(org)):
        PendingAction.objects.filter(pk=out.id).update(operation="ghg.retired")

    response = post_json(
        signed_in(admin),
        "/api/v1/agents/edit",
        {"id": str(out.id), "input": create_body(site, q2(consumption=7))},
    )

    assert (response.status_code, response.json()["type"]) == (422, "not_proposable")


def test_the_expiry_job_records_each_expired_proposal(
    q2_set: FactorYearSet, org: Organization, site: Site, admin: User
) -> None:
    from agents.tasks import expire_actions

    out = propose(admin, "ghg.create_entry", create_body(site, q2()))
    with scoped(org_scope(org)):
        PendingAction.objects.filter(pk=out.id).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

    assert expire_actions() == 1

    [action] = actions(org)
    assert action.status == ActionStatus.EXPIRED
    [row] = audit_rows(org, module="agents", action="update")
    assert (row.object_id, row.actor_kind, row.new_data) == (
        out.id,
        "system",
        {"status": "expired"},
    )


def test_confirm_waits_for_the_entry_lock_before_checking_it(
    q2_set: FactorYearSet,
    org: Organization,
    site: Site,
    admin: User,
    signed_in: SignIn,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import agents.operations as agent_ops
    import ghg.operations as ghg_ops

    entry = make_entry(org, site, question_code="Q2", month=1, year=YEAR)
    out = propose(
        admin,
        "ghg.update_entry",
        {
            "entryId": str(entry.pk),
            "formPayload": q2(consumption=50),
            "questionCode": "Q2",
            "year": YEAR,
        },
    )
    locked: list[Any] = []
    real = ghg_ops._lock_with_partner

    def spy(org_id: Any, pk: UUID) -> Any:
        locked.append(pk)
        return real(org_id, pk)

    monkeypatch.setattr(agent_ops, "_lock_with_partner", spy)

    confirm(signed_in(admin), out.id)

    assert locked[0] == entry.pk
