"""Account mails (ADR 0010). Sent only after the transaction commits, so a refused or
previewed change never mails anyone. Bodies are never logged (security finding S21)."""

from typing import Any, Literal

from django.core.mail import send_mail
from django.db import transaction

from core.messages import message

MailKind = Literal["invite", "reset", "code", "admin_access"]


def send(kind: MailKind, to: str, **values: Any) -> None:
    subject = message(f"mail.{kind}.subject", values)
    body = message(f"mail.{kind}.body", values)
    transaction.on_commit(lambda: send_mail(subject, body, None, [to]))
