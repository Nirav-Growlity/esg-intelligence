from datetime import datetime
from uuid import UUID

from django.conf import settings
from django.core.exceptions import PermissionDenied
from pydantic import Field

from core.schema import Schema
from operations.core import Context, Operation
from operations.registry import register
from sandbox.models import Note


class CreateNoteInput(Schema):
    text: str = Field(min_length=1, max_length=200)


class CreateNoteOutput(Schema):
    # Null on a dry run: the id generated inside a rolled-back transaction never exists.
    id: UUID | None
    text: str
    created_at: datetime
    note_count: int


@register
class CreateNote(Operation[CreateNoteInput, CreateNoteOutput]):
    name = "sandbox.create_note"
    input = CreateNoteInput
    output = CreateNoteOutput

    def authorize(self, ctx: Context, data: CreateNoteInput) -> None:
        # M0 has no users, so nothing to check against; M1 replaces the sandbox with real,
        # permission-checked operations. Until then it stays out of deployments.
        if not settings.DEV_ENDPOINTS:
            raise PermissionDenied("The sandbox is only available in development.")

    def execute(self, ctx: Context, data: CreateNoteInput) -> CreateNoteOutput:
        note = Note.objects.create(text=data.text)
        return CreateNoteOutput(
            id=None if ctx.dry_run else note.id,
            text=note.text,
            created_at=note.created_at,
            note_count=Note.objects.count(),
        )
