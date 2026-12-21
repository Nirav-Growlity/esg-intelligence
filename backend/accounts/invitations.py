"""Invitations (ADR 0010): a new account sets its own password through a single-use link."""

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from accounts import mail
from accounts.links import issue
from accounts.models import ClientRole, OneTimeLink, OneTimeLinkPurpose, User


def invite(user: User) -> EmailMultiAlternatives:
    """A fresh 72-hour link, any earlier one stopping; the caller sends the mail last
    (`mail.send_now`) so a failed send can still change its reply."""
    OneTimeLink.objects.filter(user=user, purpose=OneTimeLinkPurpose.INVITE).delete()
    token = issue(user, OneTimeLinkPurpose.INVITE)
    # Today's "Login Credentials" wording: admin for an org admin, user for everyone else.
    role = "org_admin" if user.role == ClientRole.ORG_ADMIN else "other"
    return mail.compose(
        "invite",
        user.email,
        name=user.name,
        url=f"{settings.APP_URL}/invitation/{token}",
        role=role,
    )
