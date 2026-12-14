import pytest
from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from pytest_django import Settings

from core.schema import Schema
from operations.core import (
    ANONYMOUS,
    Actor,
    Context,
    Operation,
    OperationError,
    run_operation,
)
from sandbox.models import Note
from sandbox.operations import CreateNote, CreateNoteInput

SAVE = Context(actor=ANONYMOUS, dry_run=False)
PREVIEW = Context(actor=ANONYMOUS, dry_run=True)
AGENT = Actor(kind="agent")


class Empty(Schema):
    pass


class NoRuleDeclared(Operation[Empty, Empty]):
    name = "tests.no_rule"
    input = Empty
    output = Empty

    def execute(self, ctx: Context, data: Empty) -> Empty:
        Note.objects.create(text="should never be kept")
        return Empty()


class WritesThenRefuses(Operation[Empty, Empty]):
    """Models an M1 rule that can only be checked after rows are loaded (a locked site)."""

    name = "tests.writes_then_refuses"
    input = Empty
    output = Empty
    error: Exception = PermissionDenied("Site is locked.")

    def authorize(self, ctx: Context, data: Empty) -> None:
        pass

    def execute(self, ctx: Context, data: Empty) -> Empty:
        Note.objects.create(text="should be rolled back")
        raise self.error


class SendsAfterCommit(Operation[Empty, Empty]):
    name = "tests.sends_after_commit"
    input = Empty
    output = Empty

    def __init__(self) -> None:
        self.sent: list[str] = []

    def authorize(self, ctx: Context, data: Empty) -> None:
        pass

    def execute(self, ctx: Context, data: Empty) -> Empty:
        transaction.on_commit(lambda: self.sent.append("email"))
        return Empty()


@pytest.mark.django_db(transaction=True)
def test_save_persists_and_returns_the_saved_note() -> None:
    result = run_operation(CreateNote(), SAVE, CreateNoteInput(text="Boiler serviced"))

    note = Note.objects.get()
    assert result.id == note.id
    assert result.text == "Boiler serviced"
    assert result.note_count == 1


@pytest.mark.django_db(transaction=True)
def test_preview_returns_the_would_be_result_and_persists_nothing() -> None:
    Note.objects.create(text="existing")

    result = run_operation(CreateNote(), PREVIEW, CreateNoteInput(text="Boiler serviced"))

    assert result.id is None
    assert result.text == "Boiler serviced"
    assert result.note_count == 2
    assert list(Note.objects.values_list("text", flat=True)) == ["existing"]


@pytest.mark.django_db(transaction=True)
def test_an_operation_without_a_permission_rule_is_refused() -> None:
    with pytest.raises(PermissionDenied):
        run_operation(NoRuleDeclared(), SAVE, Empty())

    assert Note.objects.count() == 0


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "error",
    [PermissionDenied("Site is locked."), OperationError(409, "site-locked", "Site is locked.")],
)
def test_a_refusal_during_execute_rolls_back_its_writes(error: Exception) -> None:
    op = WritesThenRefuses()
    op.error = error

    with pytest.raises(type(error)):
        run_operation(op, SAVE, Empty())

    assert Note.objects.count() == 0


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(("ctx", "expected"), [(SAVE, ["email"]), (PREVIEW, [])])
def test_after_commit_side_effects_only_run_on_save(ctx: Context, expected: list[str]) -> None:
    op = SendsAfterCommit()

    run_operation(op, ctx, Empty())

    assert op.sent == expected


@pytest.mark.django_db(transaction=True)
def test_an_agent_cannot_save() -> None:
    with pytest.raises(PermissionDenied):
        run_operation(CreateNote(), Context(actor=AGENT, dry_run=False), CreateNoteInput(text="x"))

    assert Note.objects.count() == 0


@pytest.mark.django_db(transaction=True)
def test_an_agent_can_preview() -> None:
    ctx = Context(actor=AGENT, dry_run=True)

    result = run_operation(CreateNote(), ctx, CreateNoteInput(text="x"))

    assert result.id is None


class ReadsLockTimeout(Operation[Empty, Empty]):
    name = "tests.reads_lock_timeout"
    input = Empty
    output = Empty

    def __init__(self) -> None:
        self.seen = ""

    def authorize(self, ctx: Context, data: Empty) -> None:
        pass

    def execute(self, ctx: Context, data: Empty) -> Empty:
        with connection.cursor() as cursor:
            cursor.execute("SHOW lock_timeout")
            self.seen = cursor.fetchone()[0]
        return Empty()


@pytest.mark.django_db(transaction=True)
def test_a_preview_waits_at_most_two_seconds_for_locks() -> None:
    op = ReadsLockTimeout()

    run_operation(op, PREVIEW, Empty())

    assert op.seen == "2s"


@pytest.mark.django_db(transaction=True)
def test_the_sandbox_operation_is_refused_outside_development(settings: Settings) -> None:
    settings.DEV_ENDPOINTS = False

    with pytest.raises(PermissionDenied):
        run_operation(CreateNote(), SAVE, CreateNoteInput(text="x"))
