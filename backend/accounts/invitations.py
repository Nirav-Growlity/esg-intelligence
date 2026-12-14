"""Invitations (ADR 0010): a new account sets its own password through a single-use link."""

from django.conf import settings

from accounts import mail
from accounts.links import issue
from accounts.models import OneTimeLink, OneTimeLinkPurpose, User


def invite(user: User) -> None:
    """Mails a fresh 72-hour link after commit; any earlier invite link stops working."""
    OneTimeLink.objects.filter(user=user, purpose=OneTimeLinkPurpose.INVITE).delete()
    token = issue(user, OneTimeLinkPurpose.INVITE)
    mail.send("invite", user.email, name=user.name, url=f"{settings.APP_URL}/invitation/{token}")
