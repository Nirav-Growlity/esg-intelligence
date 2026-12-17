"""Account mails (ADR 0010) in today's card layout, with the plain text beside it
(src/utils/send-mail.tsx). Bodies are never logged (security finding S21)."""

from typing import Any, Literal

import structlog
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from core.messages import message
from operations.core import Context

MailKind = Literal["invite", "reset", "code", "admin_access"]

log = structlog.get_logger(__name__)


def compose(kind: MailKind, to: str, **values: Any) -> EmailMultiAlternatives:
    def text(part: str) -> str:
        return message(f"mail.{kind}.{part}", values)

    card = {
        "logo": f"{settings.APP_URL}/images/email-logo.png",
        "heading": text("heading"),
        "intro": text("intro"),
        "button": text("button") if "url" in values else "",
        "url": values.get("url", ""),
        "code": values.get("code", ""),
        "note": text("note") if kind in ("invite", "reset", "code") else "",
        "footer": message("mail.footer", {"year": str(timezone.now().year)}),
    }
    mail = EmailMultiAlternatives(text("subject"), text("body"), None, [to])
    mail.attach_alternative(render_to_string("mail/card.html", card), "text/html")
    return mail


def send_now(ctx: Context, mail: EmailMultiAlternatives) -> bool | None:
    """The last step of an operation, so a failure can still change its reply. False when the
    mail could not be sent; the change stays saved, as today. A dry run sends nothing: None."""
    if ctx.dry_run:
        return None
    try:
        mail.send()
    except Exception as error:  # Any transport error reads the same to the caller.
        log.warning("mail_failed", error=type(error).__name__)
        return False
    return True


def send_after_commit(kind: MailKind, to: str, **values: Any) -> None:
    """For sign-in mails outside the operation layer: a refused change never mails anyone. A
    failed send is logged, not raised: an error only for known addresses would tell who has an
    account, which ADR 0010 says a reply never reveals."""
    mail = compose(kind, to, **values)
    transaction.on_commit(mail.send, robust=True)
