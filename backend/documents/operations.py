"""What a person does with a document: send it, settle a line the reader could not, or drop one.
Confirming is the review queue's own operation (`agents.confirm`)."""

from datetime import timedelta
from typing import Any, Final
from uuid import UUID, uuid7

from django.core.exceptions import PermissionDenied
from django.utils import timezone

from accounts.principal import Principal
from agents.auth import agents_enabled
from agents.builtin import DOCUMENTS_CLIENT, DOCUMENTS_FOLDER
from agents.models import PendingAction
from agents.operations import DOCUMENTS_OFF, store_proposal
from audit.writer import record
from core.schema import Schema
from documents import model
from documents.lines import OPEN, state_of
from documents.models import Document, DocumentLine, DocumentStatus
from documents.reading import proposal
from files import uploads
from files.uploads import Limits, UploadRefused
from ghg.operations import StartedUpload
from operations.core import Context, Operation, OperationError
from operations.registry import register
from orgs.models import Organization
from sites.access import reachable_sites

# What the model opens and an entry's Supporting Document takes; the size is the entry form's.
LIMITS: Final = Limits(
    accept=(".pdf", ".png", ".jpg", ".jpeg"),
    max_size=uploads.DEFAULT_MAX_SIZE,
    max_size_message="File size must not exceed 5MB",
)
UNAVAILABLE = OperationError(409, "unavailable", "Document reading is not available.")
SITE_NOT_FOUND = OperationError(404, "not_found", "Site not found.")
# A person sends tens of bills a day. This keeps one account from running up Claude's costs.
DOCUMENTS_PER_DAY: Final = 500
DAILY_LIMIT = OperationError(
    429, "daily_limit", "Your organization has reached today's limit for documents."
)
LINE_NOT_FOUND = OperationError(404, "not_found", "Line not found.")
LINE_DONE = OperationError(409, "already_decided", "This line was already decided.")


def _person(ctx: Context) -> tuple[Principal, Organization]:
    principal = ctx.signed_in()
    user = principal.user
    if principal.is_agent or principal.staff is not None or user.org_id is None:
        raise PermissionDenied("Only people of an organization can send documents.")
    return principal, Organization.objects.get(pk=user.org_id)


def _sender(ctx: Context) -> tuple[Principal, Organization]:
    """Sending a customer's document to Anthropic is the customer's act, never staff's."""
    principal, org = _person(ctx)
    if principal.is_impersonating:
        raise PermissionDenied("Documents can't be sent while logged in as a client.")
    if not agents_enabled(org.pk, DOCUMENTS_CLIENT):
        raise DOCUMENTS_OFF
    if not model.available():
        raise UNAVAILABLE
    return principal, org


def _folder(org: Organization) -> str:
    return f"{DOCUMENTS_FOLDER}/{org.org_code}"


def _refused(err: UploadRefused) -> OperationError:
    return OperationError(422, "file_refused", str(err))


class DocumentUploadIn(Schema):
    file_name: str
    size: int


@register
class StartDocumentUpload(Operation[DocumentUploadIn, StartedUpload]):
    """A one-time link for the browser to put the file at (files.uploads)."""

    name = "documents.start_upload"
    input = DocumentUploadIn
    output = StartedUpload

    def authorize(self, ctx: Context, data: DocumentUploadIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: DocumentUploadIn) -> StartedUpload:
        principal, org = _sender(ctx)
        try:
            started = uploads.start(
                org_id=org.pk,
                user_id=principal.user.pk,
                folder=_folder(org),
                file_name=data.file_name,
                size=data.size,
                limits=LIMITS,
            )
        except UploadRefused as err:
            raise _refused(err) from err
        record(
            action="insert",
            module="files",
            object_type="uploads",
            object_id=started.upload.pk,
            summary=f"Started upload {data.file_name}",
            after={"key": started.upload.key, "fileName": data.file_name, "size": data.size},
        )
        return StartedUpload(
            upload_id=None if ctx.dry_run else started.upload.pk,
            url=None if ctx.dry_run else started.link.url,
            headers=started.link.headers,
        )


class DocumentReadIn(Schema):
    upload_id: UUID
    # Every line's site, when the person knows it.
    site_id: UUID | None = None


class DocumentReadOut(Schema):
    # None in a dry run.
    id: UUID | None


@register
class ReadDocument(Operation[DocumentReadIn, DocumentReadOut]):
    """Takes the uploaded file and queues the run that reads it."""

    name = "documents.read"
    input = DocumentReadIn
    output = DocumentReadOut

    def authorize(self, ctx: Context, data: DocumentReadIn) -> None:
        ctx.signed_in()

    def execute(self, ctx: Context, data: DocumentReadIn) -> DocumentReadOut:
        from documents.tasks import queue
        from files.models import Upload

        principal, org = _sender(ctx)
        user = principal.user
        if data.site_id and not reachable_sites(user).filter(pk=data.site_id).exists():
            raise SITE_NOT_FOUND
        since = timezone.now() - timedelta(days=1)
        if Document.objects.filter(org=org, created_at__gt=since).count() >= DOCUMENTS_PER_DAY:
            raise DAILY_LIMIT
        try:
            key = uploads.claim(data.upload_id, user_id=user.pk, folder=_folder(org), limits=LIMITS)
        except UploadRefused as err:
            raise _refused(err) from err
        upload = Upload.objects.get(pk=data.upload_id)
        document = Document.objects.create(
            org=org,
            user=user,
            site_id=data.site_id,
            key=key,
            file_name=upload.file_name,
            content_type=upload.content_type,
        )
        record(
            action="create",
            module="documents",
            object_type="document",
            object_id=document.pk,
            summary=document.file_name,
            after={"fileName": document.file_name, "status": DocumentStatus.QUEUED},
            site_id=data.site_id,
        )
        # In this transaction: a job exists only when its document does.
        queue(document)
        return DocumentReadOut(id=None if ctx.dry_run else document.pk)


def _open_line(ctx: Context, line_id: UUID) -> tuple[Document, DocumentLine]:
    """The person's own line, locked, while it still waits for them."""
    principal, org = _person(ctx)
    # The document first, as its daily removal locks it, so that can't pass this one by.
    document = (
        Document.objects.select_for_update(of=("self",))
        .filter(org_id=org.pk, user_id=principal.user.pk, lines__pk=line_id)
        .first()
    )
    line = DocumentLine.objects.select_for_update().filter(pk=line_id, document=document).first()
    if document is None or line is None:
        raise LINE_NOT_FOUND
    action = PendingAction.objects.filter(pk=line.action_id).first() if line.action_id else None
    if state_of(line, action) != OPEN:
        raise LINE_DONE
    return document, line


class CompleteDocumentLineIn(Schema):
    line_id: UUID
    # What the person settles; the rest stays as read.
    site_id: UUID | None = None
    year: int | None = None
    month: int | None = None
    question_code: str | None = None
    form_payload: dict[str, Any] | None = None


class DocumentLineOut(Schema):
    id: UUID
    action_id: UUID | None


@register
class CompleteLine(Operation[CompleteDocumentLineIn, DocumentLineOut]):
    """Puts a flagged line in the review queue with what the person settled, checked by the
    entry's own dry run."""

    name = "documents.complete_line"
    input = CompleteDocumentLineIn
    output = DocumentLineOut

    def authorize(self, ctx: Context, data: CompleteDocumentLineIn) -> None:
        _person(ctx)

    def execute(self, ctx: Context, data: CompleteDocumentLineIn) -> DocumentLineOut:
        _, org = _person(ctx)
        if not agents_enabled(org.pk, DOCUMENTS_CLIENT):
            raise DOCUMENTS_OFF
        document, line = _open_line(ctx, data.line_id)
        sent = data.model_dump(exclude={"line_id", "form_payload"}, exclude_none=True)
        before = {name: getattr(line, name) for name in sent}
        for name, value in sent.items():
            setattr(line, name, value)
        if data.form_payload is not None:
            line.payload = data.form_payload
        out = store_proposal(
            ctx,
            proposal(document, line, f"{line.position}:{uuid7()}"),
            client_id=DOCUMENTS_CLIENT,
            attachment_key=document.key,
        )
        line.action_id = out.id
        line.problem, line.errors = "", {}
        line.save()
        record(
            action="update",
            module="documents",
            object_type="document_line",
            object_id=line.pk,
            summary=document.file_name,
            before={**before, "actionId": None},
            after={**sent, "actionId": out.id},
            site_id=line.site_id,
            ques_code=line.question_code,
        )
        return DocumentLineOut(id=line.pk, action_id=out.id)


class DismissDocumentLineIn(Schema):
    line_id: UUID


@register
class DismissLine(Operation[DismissDocumentLineIn, DocumentLineOut]):
    """Drops a flagged line. One with a proposal is turned down in the queue (`agents.reject`)."""

    name = "documents.dismiss_line"
    input = DismissDocumentLineIn
    output = DocumentLineOut

    def authorize(self, ctx: Context, data: DismissDocumentLineIn) -> None:
        _person(ctx)

    def execute(self, ctx: Context, data: DismissDocumentLineIn) -> DocumentLineOut:
        document, line = _open_line(ctx, data.line_id)
        line.dismissed_at = timezone.now()
        line.save(update_fields=["dismissed_at"])
        record(
            action="update",
            module="documents",
            object_type="document_line",
            object_id=line.pk,
            summary=document.file_name,
            before={"dismissed": False},
            after={"dismissed": True},
            site_id=line.site_id,
            ques_code=line.question_code,
        )
        return DocumentLineOut(id=line.pk, action_id=line.action_id)
