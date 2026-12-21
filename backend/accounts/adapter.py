"""allauth configured to ADR 0010 and today's sign-in rules (accounts.md, "Sign in")."""

import ipaddress
import re
from typing import Any, ClassVar, cast

from allauth.account.adapter import DefaultAccountAdapter
from allauth.account.internal.stagekit import clear_login
from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser
from django.http import HttpRequest, HttpResponse
from django.utils import timezone

from accounts import mail
from accounts.links import RESET_COOLDOWN, find, token_hash
from accounts.models import AccountStatus, OneTimeLink, OneTimeLinkPurpose, User
from accounts.sessions import KEEP_SIGNED_IN, apply_keep_signed_in
from audit.models import LoginLog
from audit.writer import record_auth_event
from orgs.models import Organization

SUBSCRIPTION_EXPIRED = "Your subscription has expired."
# Wrong password, unknown email and other failures read the same (accounts.md, "Messages").
INVALID_CREDENTIALS = "Invalid email or password"
_BROWSER = re.compile(r"^[\w .()-]{1,100}$")


def subscription_expired(user: User) -> bool:
    """Strict: now later than the stored expiry (accounts.md, "Calculations")."""
    if user.org_id is None:
        return False
    org = Organization.unscoped.filter(pk=user.org_id).first()
    return org is not None and timezone.now() > org.expiry_date


def client_ip(request: HttpRequest) -> str | None:
    """The address the outermost trusted proxy saw. Each of the TRUSTED_PROXY_HOPS proxies
    appends its peer to X-Forwarded-For, so entries left of those are the client's to forge;
    with no proxy the socket peer is the client."""
    raw = request.META.get("REMOTE_ADDR") or ""
    hops = settings.TRUSTED_PROXY_HOPS
    if hops:
        forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",")]
        forwarded = [part for part in forwarded if part]
        if len(forwarded) >= hops:
            raw = forwarded[-hops]
    try:
        ip = ipaddress.ip_address(raw.strip())
    except ValueError:
        return None
    return None if ip.is_unspecified else str(ip)


def _browser(request: HttpRequest) -> str:
    declared = request.headers.get("x-client-browser", "")
    if _BROWSER.match(declared):
        return declared
    agent = request.headers.get("user-agent", "")
    for marker, name in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox")):
        if marker in agent:
            return name
    if "Chrome/" in agent:
        return "Chrome"
    return "Safari" if "Safari/" in agent else ""


class AccountAdapter(DefaultAccountAdapter):
    error_messages: ClassVar[dict[str, str]] = {
        **DefaultAccountAdapter.error_messages,
        "subscription_expired": SUBSCRIPTION_EXPIRED,
        "email_password_mismatch": INVALID_CREDENTIALS,
    }

    def get_client_ip(self, request: HttpRequest) -> str:
        # Rate limits key on this; allauth's own reading ignores TRUSTED_PROXY_HOPS, so behind
        # the proxy every client would share one bucket.
        return client_ip(request) or cast(str, super().get_client_ip(request))

    def is_open_for_signup(self, request: HttpRequest) -> bool:
        # Accounts are created by an admin and invited (ADR 0010); there is no public sign-up.
        return False

    def authenticate(self, request: HttpRequest, **credentials: Any) -> AbstractBaseUser | None:
        user = super().authenticate(request, **credentials)
        # Checked after the password, so the reply never tells a stranger the account exists.
        if isinstance(user, User) and subscription_expired(user):
            record_auth_event(
                user,
                action="login_failed",
                summary=f"Failed sign-in for {user.email}",
                after={"reason": SUBSCRIPTION_EXPIRED},
            )
            raise self.validation_error("subscription_expired")
        return cast(AbstractBaseUser | None, user)

    def pre_login(
        self, request: HttpRequest, user: AbstractBaseUser, **kwargs: Any
    ) -> HttpResponse | None:
        if isinstance(user, User) and (
            user.status == AccountStatus.INVITED or user.is_deleted or subscription_expired(user)
        ):
            clear_login(request)
            return cast(HttpResponse, self.respond_user_inactive(request, user))
        return cast(HttpResponse | None, super().pre_login(request, user, **kwargs))

    def post_login(
        self, request: HttpRequest, user: AbstractBaseUser, **kwargs: Any
    ) -> HttpResponse:
        response = cast(HttpResponse, super().post_login(request, user, **kwargs))
        apply_keep_signed_in(request, bool(request.session.pop(KEEP_SIGNED_IN, False)))
        LoginLog.objects.create(
            user=cast(User, user), browser=_browser(request), ip_address=client_ip(request) or ""
        )
        return response

    def send_mail(self, template_prefix: str, email: str, context: dict[str, Any]) -> None:
        if template_prefix == "account/email/password_reset_key":
            mail.send_after_commit("reset", email, url=context["password_reset_url"])
        elif template_prefix == "account/email/login_code":
            user = User.objects.filter(email__iexact=email).first()
            # Codes are for active accounts only; the reply is the same either way.
            if user is None or user.status != AccountStatus.ACTIVE or not user.is_active:
                return
            if subscription_expired(user):
                return
            mail.send_after_commit("code", email, code=context["code"])
        # allauth's other notices are not part of the product.

    def send_password_reset_mail(self, user: Any, email: str, context: dict[str, Any]) -> None:
        link = find(context["key"], OneTimeLinkPurpose.RESET)
        others = OneTimeLink.objects.filter(user=user, purpose=OneTimeLinkPurpose.RESET).exclude(
            token_hash=token_hash(context["key"])
        )
        if others.filter(created_at__gte=timezone.now() - RESET_COOLDOWN).exists():
            # A request within 3 minutes of the last one sends nothing and says nothing.
            if link is not None:
                link.delete()
            return
        super().send_password_reset_mail(user, email, context)
        # A newer link cancels the older ones.
        others.delete()
