"""Operations that exist only for tests of the operation layer, over a real org table."""

from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import transaction

from audit.writer import record
from core.schema import Schema
from operations.core import Context, Held, Operation, OperationError
from orgs.models import FeatureAccess
from tenancy.scope import current, scoped

AFTER_COMMIT: list[str] = []


def _org() -> UUID:
    org_id = current().org_id
    if org_id is None:
        raise PermissionDenied("No org in scope.")
    return org_id


class FeatureIn(Schema):
    feature_key: str
    state: str = "enabled"


class FeatureOut(Schema):
    feature_key: str
    state: str


class SetFeature(Operation[FeatureIn, FeatureOut]):
    name = "tests.set_feature"
    input = FeatureIn
    output = FeatureOut

    def authorize(self, ctx: Context, data: FeatureIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: FeatureIn) -> FeatureOut:
        row = FeatureAccess.objects.create(
            org_id=_org(), feature_key=data.feature_key, state=data.state
        )
        record(
            action="create",
            module="tests",
            object_type="feature_access",
            object_id=row.pk,
            after={"feature_key": row.feature_key, "state": row.state},
        )
        transaction.on_commit(lambda: AFTER_COMMIT.append(data.feature_key))
        if data.feature_key == "refuse_after_write":
            raise OperationError(409, "refused", "Refused after writing.")
        if data.feature_key == "keep_after_write":
            raise OperationError(409, "kept", "Refused, keeping the write.", keep_writes=True)
        if data.feature_key == "held":
            raise Held(None)
        return FeatureOut(feature_key=row.feature_key, state=row.state)


class Unaudited(SetFeature):
    name = "tests.unaudited"

    def execute(self, ctx: Context, data: FeatureIn) -> FeatureOut:
        FeatureAccess.objects.create(org_id=_org(), feature_key=data.feature_key)
        return FeatureOut(feature_key=data.feature_key, state="enabled")


class NoRule(Operation[FeatureIn, FeatureOut]):
    name = "tests.no_rule"
    input = FeatureIn
    output = FeatureOut


class Crashing(SetFeature):
    name = "tests.crashing"

    def execute(self, ctx: Context, data: FeatureIn) -> FeatureOut:
        raise ValueError("boom")


class StopSomething(SetFeature):
    name = "tests.stop_something"
    allowed_while_impersonating = True


class SwitchesSession(SetFeature):
    name = "tests.switches_session"

    def after_save(self, ctx: Context, data: FeatureIn, result: FeatureOut) -> None:
        ctx.http_request().session["switched"] = True


class AgentSaves(SetFeature):
    """Stands in for agents.propose: the one kind of save an agent may make."""

    name = "tests.agent_saves"
    agent_may_save = True


class PublicEcho(Operation[FeatureIn, FeatureOut]):
    name = "tests.public_echo"
    input = FeatureIn
    output = FeatureOut
    auth = "public"

    def authorize(self, ctx: Context, data: FeatureIn) -> None:
        pass

    def execute(self, ctx: Context, data: FeatureIn) -> FeatureOut:
        with scoped(current().for_auth()):
            record(action="view", module="tests", object_type="echo", summary=data.feature_key)
        return FeatureOut(feature_key=data.feature_key, state=data.state)


TEST_OPERATIONS = [SetFeature, Unaudited, NoRule, Crashing, StopSomething, PublicEcho]
