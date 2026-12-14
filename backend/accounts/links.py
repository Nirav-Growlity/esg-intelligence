"""Single-use invite and reset links (ADR 0010). The link carries a random token; only its
SHA-256 is stored. Setting a password deletes every link of that user, so each works once."""

import hashlib
import secrets
from datetime import timedelta
from typing import Any

from django.utils import timezone

from accounts.models import OneTimeLink, OneTimeLinkPurpose, User

INVITE_LIFETIME = timedelta(hours=72)
RESET_LIFETIME = timedelta(hours=1)
# A second reset request within this window sends no new mail (accounts.md).
RESET_COOLDOWN = timedelta(minutes=3)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue(user: User, purpose: OneTimeLinkPurpose) -> str:
    token = secrets.token_urlsafe(32)
    now = timezone.now()
    lifetime = INVITE_LIFETIME if purpose == OneTimeLinkPurpose.INVITE else RESET_LIFETIME
    OneTimeLink.objects.create(
        user=user,
        purpose=purpose,
        token_hash=token_hash(token),
        created_at=now,
        expires_at=now + lifetime,
    )
    return token


def find(token: str, purpose: OneTimeLinkPurpose) -> OneTimeLink | None:
    return (
        OneTimeLink.objects.select_related("user")
        .filter(token_hash=token_hash(token), purpose=purpose, expires_at__gt=timezone.now())
        .first()
    )


def revoke_all(user: User) -> None:
    OneTimeLink.objects.filter(user=user).delete()


class ResetTokenGenerator:
    """allauth's PASSWORD_RESET_TOKEN_GENERATOR, backed by stored hashes instead of an HMAC."""

    def make_token(self, user: Any) -> str:
        return issue(user, OneTimeLinkPurpose.RESET)

    def check_token(self, user: Any, token: str | None) -> bool:
        if not token:
            return False
        link = find(token, OneTimeLinkPurpose.RESET)
        return link is not None and link.user_id == user.pk
