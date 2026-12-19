"""The operation runner against real Postgres, as the app role."""

import pytest
from django.core.exceptions import PermissionDenied
from django.db import connection
from pytest_django import DjangoCaptureOnCommitCallbacks

from accounts.principal import Principal
from audit.models import AuditLog
from operations.core import Actor, Context, Held, OperationError, run_operation
from orgs.models import FeatureAccess
from tenancy.scope import Scope, scoped
from tests.factories import make_org, make_user, org_scope
from tests.ops import (
    AFTER_COMMIT,
    AgentSaves,
    FeatureIn,
    NoRule,
    SetFeature,
    StopSomething,
    SwitchesSession,
    Unaudited,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def member() -> Principal:
    user = make_user(make_org(), role="org_admin")
    return Principal(user=user, staff=None)


def ctx_for(principal: Principal, *, dry_run: bool = False, kind: str = "user") -> Context:
    return Context(
        actor=Actor(kind=kind, user_id=principal.user.pk),  # type: ignore[arg-type]
        dry_run=dry_run,
        principal=principal,
    )


def run(op: object, principal: Principal, key: str = "ghg", **ctx: object) -> object:
    assert principal.user.org is not None
    with scoped(org_scope(principal.user.org, principal.user)):
        return run_operation(op, ctx_for(principal, **ctx), FeatureIn(feature_key=key))  # type: ignore[arg-type]


def saved(key: str) -> bool:
    return FeatureAccess._base_manager.filter(feature_key=key).exists()


def test_save_persists_and_audits(member: Principal) -> None:
    run(SetFeature(), member)

    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert saved("ghg")
        entry = AuditLog.objects.get(module="tests")
    assert entry.actor_id == member.user.pk
    assert entry.org_id == member.user.org_id


def test_preview_returns_the_result_and_persists_nothing(member: Principal) -> None:
    result = run(SetFeature(), member, dry_run=True)

    assert result.feature_key == "ghg"  # type: ignore[attr-defined]
    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert not saved("ghg")
        assert not AuditLog.objects.exists()


def test_preview_holds_locks_briefly(member: Principal) -> None:
    class ReadsTimeout(SetFeature):
        seen: str | None = None

        def execute(self, ctx: Context, data: FeatureIn) -> object:  # type: ignore[override]
            with connection.cursor() as cursor:
                cursor.execute("SHOW lock_timeout")
                ReadsTimeout.seen = cursor.fetchone()[0]
            return super().execute(ctx, data)

    run(ReadsTimeout(), member, dry_run=True)

    assert ReadsTimeout.seen == "2s"


def test_operation_without_a_permission_rule_is_refused(member: Principal) -> None:
    with pytest.raises(PermissionDenied):
        run(NoRule(), member)


def test_refusal_after_a_write_rolls_the_write_back(member: Principal) -> None:
    with pytest.raises(OperationError):
        run(SetFeature(), member, key="refuse_after_write")

    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert not saved("refuse_after_write")


@pytest.mark.parametrize(("key", "stop"), [("keep_after_write", OperationError), ("held", Held)])
def test_a_refusal_that_keeps_writes_commits_them(
    member: Principal, key: str, stop: type[Exception]
) -> None:
    with pytest.raises(stop):
        run(SetFeature(), member, key=key)

    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert saved(key)


@pytest.mark.parametrize(("key", "stop"), [("keep_after_write", OperationError), ("held", Held)])
def test_a_preview_keeps_nothing_even_from_a_refusal_that_keeps_writes(
    member: Principal, key: str, stop: type[Exception]
) -> None:
    with pytest.raises(stop):
        run(SetFeature(), member, key=key, dry_run=True)

    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert not saved(key)


def test_an_agent_save_is_refused_before_it_could_be_held(member: Principal) -> None:
    with pytest.raises(PermissionDenied, match="Agents can only preview"):
        run(SetFeature(), member, key="held", kind="agent")

    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert not saved("held")


def test_a_save_that_writes_no_audit_record_is_refused(member: Principal) -> None:
    with pytest.raises(RuntimeError, match="without an audit record"):
        run(Unaudited(), member)

    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert not saved("ghg")


def test_a_session_changing_save_outside_http_is_refused_before_it_writes(
    member: Principal,
) -> None:
    with pytest.raises(PermissionDenied, match="browser session"):
        run(SwitchesSession(), member)

    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert not saved("ghg")
        assert not AuditLog.objects.exists()


def test_a_session_changing_operation_can_still_be_previewed_outside_http(
    member: Principal,
) -> None:
    assert run(SwitchesSession(), member, dry_run=True).feature_key == "ghg"  # type: ignore[attr-defined]


def test_after_commit_effects_run_only_for_a_save(
    member: Principal, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    AFTER_COMMIT.clear()
    with django_capture_on_commit_callbacks(execute=True):
        run(SetFeature(), member, key="previewed", dry_run=True)
        run(SetFeature(), member, key="saved")

    assert AFTER_COMMIT == ["saved"]


def test_agent_cannot_save(member: Principal) -> None:
    with pytest.raises(PermissionDenied, match="Agents can only preview"):
        run(SetFeature(), member, kind="agent")


def agent_scope(principal: Principal) -> Scope:
    return Scope(
        kind="org",
        org_id=principal.user.org_id,
        user_id=principal.user.pk,
        actor_kind="agent",
        agent_client_id="https://agent.example/client.json",
    )


def test_an_agent_scope_cannot_save_even_if_the_context_says_user(member: Principal) -> None:
    # The scope is what Postgres and the audit trigger see; a caller that built a user actor
    # by mistake must still be refused.
    with scoped(agent_scope(member)), pytest.raises(PermissionDenied, match="only preview"):
        run_operation(SetFeature(), ctx_for(member), FeatureIn(feature_key="ghg"))

    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert not saved("ghg")


def test_an_operation_that_allows_agent_saves_saves_for_an_agent(member: Principal) -> None:
    with scoped(agent_scope(member)):
        run_operation(AgentSaves(), ctx_for(member, kind="agent"), FeatureIn(feature_key="ghg"))

    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert saved("ghg")
        entry = AuditLog.objects.get(module="tests")
    assert entry.actor_kind == "agent"
    assert entry.agent_client_id == "https://agent.example/client.json"


def test_the_agent_client_reaches_postgres(member: Principal) -> None:
    with scoped(agent_scope(member)), connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('app.agent_client_id', true)")
        assert cursor.fetchone() == ("https://agent.example/client.json",)


def test_agent_can_preview(member: Principal) -> None:
    result = run(SetFeature(), member, kind="agent", dry_run=True)

    assert result.feature_key == "ghg"  # type: ignore[attr-defined]


def test_login_as_is_read_only(member: Principal) -> None:
    staff = make_user(None, role="", platform_role="admin")
    impersonated = Principal(user=member.user, staff=None, impersonator_id=staff.pk)

    with pytest.raises(OperationError) as refused:
        run(SetFeature(), impersonated)

    assert refused.value.type_ == "impersonation_read_only"
    assert refused.value.detail == "Read-only mode. Request edit access to make changes."


def test_login_as_can_still_preview_and_run_exempt_operations(member: Principal) -> None:
    staff = make_user(None, role="", platform_role="admin")
    impersonated = Principal(user=member.user, staff=None, impersonator_id=staff.pk)

    run(SetFeature(), impersonated, dry_run=True)
    run(StopSomething(), impersonated, key="exempt")


def test_super_admin_may_edit_while_logged_in_as_a_client(member: Principal) -> None:
    staff = make_user(None, role="", platform_role="super_admin")
    impersonated = Principal(
        user=member.user, staff=None, impersonator_id=staff.pk, impersonator_is_super_admin=True
    )

    run(SetFeature(), impersonated)

    with scoped(org_scope(member.user.org)):  # type: ignore[arg-type]
        assert saved("ghg")
