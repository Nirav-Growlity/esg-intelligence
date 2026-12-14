"""Sign-in events written to the audit log (accounts.md, "Audit"). An audit failure never
blocks signing in or out (audit.writer.record_auth_event)."""

from typing import Any

from django.http import HttpRequest

from accounts.adapter import INVALID_CREDENTIALS
from accounts.links import revoke_all
from accounts.models import AccountStatus, User
from audit.writer import record_auth_event


def login_failed(
    sender: Any, credentials: dict[str, Any], request: HttpRequest | None = None, **kwargs: Any
) -> None:
    email = str(credentials.get("email") or credentials.get("username") or "").strip()
    user = User.objects.filter(email__iexact=email).first() if email else None
    record_auth_event(
        user,
        email=email,
        action="login_failed",
        summary=f"Failed sign-in for {email}",
        after={"reason": INVALID_CREDENTIALS},
    )


def logged_out(sender: Any, request: HttpRequest, user: Any, **kwargs: Any) -> None:
    # Sent before the session is flushed, so the impersonator is still known.
    if isinstance(user, User):
        record_auth_event(user, action="logout", summary="Signed out")


def password_reset(sender: Any, request: HttpRequest, user: Any, **kwargs: Any) -> None:
    """A password set from an emailed link: the account is active and every link is spent."""
    if not isinstance(user, User):
        return
    User.objects.filter(pk=user.pk).update(status=AccountStatus.ACTIVE)
    revoke_all(user)
    record_auth_event(user, action="password_reset", summary="Reset password from the emailed link")
