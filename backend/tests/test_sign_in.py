"""ADR 0010 sign-in flows through allauth's headless endpoints, as the browser calls them."""

import re
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from smtplib import SMTPException
from typing import Any

import pytest
from django.contrib.sessions.models import Session
from django.core import mail
from django.core.mail import EmailMessage
from django.test import Client, override_settings
from django.utils import timezone
from pytest_django import DjangoCaptureOnCommitCallbacks

from accounts.models import AccountStatus, OneTimeLink, User
from accounts.principal import IMPERSONATOR_ID
from audit.models import AuditLog, LoginLog
from audit.visibility import Screen, visible
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import PASSWORD, make_org, make_user, org_scope

pytestmark = pytest.mark.django_db

AUTH = "/api/auth/browser/v1/auth"
NEW_PASSWORD = "Fresh-Start9"


@pytest.fixture
def browser() -> Client:
    client = Client(enforce_csrf_checks=True)
    client.get("/api/v1/csrf")
    return client


@pytest.fixture
def sent(django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks) -> Callable[[], Any]:
    """Runs a block with after-commit callbacks executed, so its mails reach the outbox."""

    @contextmanager
    def sending() -> Iterator[None]:
        with django_capture_on_commit_callbacks(execute=True):
            yield

    return sending


def signed_in(client: Client) -> bool:
    return client.get(f"{AUTH}/session").status_code == 200


def log_in(
    client: Client, email: str, password: str = PASSWORD, *, forwarded_for: str = "", **extra: Any
) -> Any:
    headers = {"HTTP_X_FORWARDED_FOR": forwarded_for} if forwarded_for else {}
    return post_json(
        client, f"{AUTH}/login", {"email": email, "password": password, **extra}, **headers
    )


def refusal(response: Any) -> str:
    assert response.status_code == 400
    return str(response.json()["errors"][0]["code"])


def platform_audit(**filters: Any) -> list[AuditLog]:
    with scoped(Scope(kind="platform")):
        return list(AuditLog.objects.filter(**filters))


def session_row(client: Client) -> Session:
    return Session.objects.get(session_key=client.cookies["sessionid"].value)


# --- Password ---


def test_password_sign_in_starts_a_session_and_logs_it(browser: Client) -> None:
    user = make_user(make_org())

    response = log_in(browser, user.email)

    assert response.status_code == 200
    assert signed_in(browser)
    with scoped(Scope(kind="auth")):
        assert LoginLog.objects.filter(user=user).count() == 1


def test_wrong_password_reads_the_same_as_an_unknown_email(browser: Client) -> None:
    user = make_user(make_org())

    wrong = log_in(browser, user.email, "Not-it-123!")
    unknown = log_in(browser, "nobody@example.com")

    assert wrong.status_code == unknown.status_code == 400
    assert wrong.json()["errors"][0]["message"] == "Invalid email or password"
    assert unknown.json()["errors"][0]["message"] == "Invalid email or password"
    assert not signed_in(browser)


def test_failed_sign_in_is_audited_for_the_account_or_the_typed_email(browser: Client) -> None:
    org = make_org()
    user = make_user(org)

    log_in(browser, user.email, "Not-it-123!")
    log_in(browser, "nobody@example.com")

    with scoped(org_scope(org)):
        known = AuditLog.objects.get(action="login_failed")
    assert known.actor_id == user.pk
    assert known.summary == f"Failed sign-in for {user.email}"
    assert known.new_data == {"reason": "Invalid email or password"}
    with scoped(Scope(kind="platform")):
        stranger = AuditLog.objects.get(action="login_failed", org_id__isnull=True)
    assert stranger.actor_email == "nobody@example.com"


@override_settings(TRUSTED_PROXY_HOPS=1)
def test_failed_sign_ins_are_limited_per_client_ip_behind_the_proxy(browser: Client) -> None:
    def fail_from(ip: str, n: int) -> Any:
        # A different email each time, so only the per-IP limit can trip.
        return log_in(browser, f"stranger{n}@example.com", forwarded_for=ip)

    for n in range(10):
        assert refusal(fail_from("203.0.113.1", n)) == "email_password_mismatch"

    assert refusal(fail_from("203.0.113.1", 10)) == "too_many_login_attempts"
    assert refusal(fail_from("203.0.113.2", 11)) == "email_password_mismatch"


def test_failed_sign_ins_are_limited_per_email(browser: Client) -> None:
    user = make_user(make_org())

    for _ in range(5):
        assert refusal(log_in(browser, user.email, "Not-it-123!")) == "email_password_mismatch"

    assert refusal(log_in(browser, user.email, PASSWORD)) == "too_many_login_attempts"
    assert not signed_in(browser)


def test_expired_subscription_is_refused_after_the_password(browser: Client) -> None:
    user = make_user(make_org(expiry_date=timezone.now() - timedelta(minutes=1)))

    response = log_in(browser, user.email)

    assert response.status_code == 400
    assert response.json()["errors"][0]["message"] == "Your subscription has expired."
    assert not signed_in(browser)


@pytest.mark.parametrize(
    "account",
    [{"status": AccountStatus.INVITED}, {"is_active": False}, {"is_deleted": True}],
)
def test_invited_inactive_and_deleted_accounts_cannot_sign_in(
    browser: Client, account: dict[str, Any]
) -> None:
    user = make_user(make_org(), **account)

    log_in(browser, user.email)

    assert not signed_in(browser)


# --- Keep me signed in ---


def test_kept_session_ends_after_seven_idle_days_and_slides_with_use(
    browser: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    log_in(browser, make_user(make_org()).email, remember=True)
    first_end = session_row(browser).expire_date
    assert not browser.session.get_expire_at_browser_close()

    later = timezone.now() + timedelta(days=6)
    monkeypatch.setattr("django.contrib.sessions.backends.base.timezone.now", lambda: later)
    monkeypatch.setattr("django.contrib.sessions.backends.db.timezone.now", lambda: later)
    assert signed_in(browser)
    assert session_row(browser).expire_date >= first_end + timedelta(days=6) - timedelta(seconds=5)

    idle = later + timedelta(days=7, seconds=1)
    monkeypatch.setattr("django.contrib.sessions.backends.base.timezone.now", lambda: idle)
    monkeypatch.setattr("django.contrib.sessions.backends.db.timezone.now", lambda: idle)
    assert not signed_in(browser)


def test_session_not_kept_ends_with_the_browser_or_after_one_day(
    browser: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    log_in(browser, make_user(make_org()).email, remember=False)
    assert browser.session.get_expire_at_browser_close()
    assert signed_in(browser)

    one_day_on = time.time() + timedelta(days=1).total_seconds() + 1
    monkeypatch.setattr("accounts.sessions.time.time", lambda: one_day_on)

    assert not signed_in(browser)


# --- Email code ---


def _code_from_mail() -> str:
    match = re.search(r"\b(\d{6})\b", str(mail.outbox[-1].body))
    assert match is not None
    return match.group(1)


def test_code_sign_in_with_six_digits(browser: Client, sent: Callable[[], Any]) -> None:
    user = make_user(make_org())

    with sent():
        post_json(browser, f"{AUTH}/code/request", {"email": user.email, "remember": True})
    code = _code_from_mail()
    confirmed = post_json(browser, f"{AUTH}/code/confirm", {"code": code})

    assert len(code) == 6
    assert confirmed.status_code == 200
    assert signed_in(browser)
    assert not browser.session.get_expire_at_browser_close()


@pytest.mark.parametrize("who", ["unknown", "invited", "inactive"])
def test_code_is_mailed_only_to_active_accounts_and_the_reply_never_tells(
    browser: Client, sent: Callable[[], Any], who: str
) -> None:
    active = make_user(make_org())
    email = {
        "unknown": "nobody@example.com",
        "invited": make_user(make_org(), status=AccountStatus.INVITED).email,
        "inactive": make_user(make_org(), is_active=False).email,
    }[who]

    with sent():
        reply_for_active = post_json(browser, f"{AUTH}/code/request", {"email": active.email})
    outbox_after_active = len(mail.outbox)
    other = Client(enforce_csrf_checks=True)
    other.get("/api/v1/csrf")
    with sent():
        reply = post_json(other, f"{AUTH}/code/request", {"email": email})

    assert reply.status_code == reply_for_active.status_code
    assert len(mail.outbox) == outbox_after_active


def test_code_stops_working_after_five_wrong_tries(
    browser: Client, sent: Callable[[], Any]
) -> None:
    user = make_user(make_org())
    with sent():
        post_json(browser, f"{AUTH}/code/request", {"email": user.email})
    code = _code_from_mail()
    wrong = "000000" if code != "000000" else "111111"

    for _ in range(5):
        post_json(browser, f"{AUTH}/code/confirm", {"code": wrong})
    post_json(browser, f"{AUTH}/code/confirm", {"code": code})

    assert not signed_in(browser)


def test_code_expires_after_ten_minutes(
    browser: Client, sent: Callable[[], Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    user = make_user(make_org())
    with sent():
        post_json(browser, f"{AUTH}/code/request", {"email": user.email})
    code = _code_from_mail()

    ten_minutes_on = time.time() + 601
    monkeypatch.setattr(
        "allauth.account.internal.flows.code_verification.time.time", lambda: ten_minutes_on
    )
    post_json(browser, f"{AUTH}/code/confirm", {"code": code})

    assert not signed_in(browser)


# --- Forgotten password ---


def _reset_key_from_mail() -> str:
    match = re.search(r"/reset-password/(\S+)", str(mail.outbox[-1].body))
    assert match is not None
    return match.group(1)


def request_reset(client: Client, email: str) -> Any:
    return post_json(client, f"{AUTH}/password/request", {"email": email})


def test_reset_link_sets_a_new_password_once_and_ends_other_sessions(
    browser: Client, sent: Callable[[], Any]
) -> None:
    user = make_user(make_org())
    elsewhere = Client(enforce_csrf_checks=True)
    elsewhere.get("/api/v1/csrf")
    log_in(elsewhere, user.email, remember=True)
    with sent():
        request_reset(browser, user.email)
    key = _reset_key_from_mail()

    first = post_json(browser, f"{AUTH}/password/reset", {"key": key, "password": NEW_PASSWORD})
    again = post_json(browser, f"{AUTH}/password/reset", {"key": key, "password": "An0ther-one!"})

    assert first.status_code in (200, 401)  # 401: done, and the person is not signed in
    assert again.status_code == 400
    assert not signed_in(browser)
    assert not signed_in(elsewhere)
    assert log_in(browser, user.email, NEW_PASSWORD).status_code == 200
    assert [a.summary for a in platform_audit(action="password_reset")] == [
        "Reset password from the emailed link"
    ]


def test_a_failed_reset_mail_gives_the_usual_reply(
    browser: Client, sent: Callable[[], Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    user = make_user(make_org())

    def refuse(self: EmailMessage, fail_silently: bool = False) -> int:
        raise SMTPException("421 Service not available")

    monkeypatch.setattr(EmailMessage, "send", refuse)
    with sent():
        known = request_reset(browser, user.email)
    unknown = request_reset(browser, "nobody@acme.example")

    # Today an unsent mail errors only for a known address, telling who has an account.
    assert known.status_code == unknown.status_code == 200


def test_reset_link_lasts_one_hour(browser: Client, sent: Callable[[], Any]) -> None:
    user = make_user(make_org())
    with sent():
        request_reset(browser, user.email)
    key = _reset_key_from_mail()
    with scoped(Scope(kind="auth")):
        OneTimeLink.objects.filter(user=user).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

    response = post_json(browser, f"{AUTH}/password/reset", {"key": key, "password": NEW_PASSWORD})

    assert response.status_code == 400


def test_second_request_within_three_minutes_sends_nothing(
    browser: Client, sent: Callable[[], Any]
) -> None:
    user = make_user(make_org())
    with sent():
        first = request_reset(browser, user.email)
        second = request_reset(browser, user.email)

    assert first.status_code == second.status_code == 200
    assert len(mail.outbox) == 1
    assert len(platform_audit(action="password_reset_request")) == 2


def test_a_newer_link_cancels_the_older_one(browser: Client, sent: Callable[[], Any]) -> None:
    user = make_user(make_org())
    with sent():
        request_reset(browser, user.email)
    older = _reset_key_from_mail()
    with scoped(Scope(kind="auth")):
        OneTimeLink.objects.filter(user=user).update(
            created_at=timezone.now() - timedelta(minutes=4)
        )
    with sent():
        request_reset(browser, user.email)
    newer = _reset_key_from_mail()

    stale = post_json(browser, f"{AUTH}/password/reset", {"key": older, "password": NEW_PASSWORD})
    fresh = post_json(browser, f"{AUTH}/password/reset", {"key": newer, "password": NEW_PASSWORD})

    assert stale.status_code == 400
    assert fresh.status_code in (200, 401)


def test_unknown_email_gets_the_same_reply_and_is_audited(
    browser: Client, sent: Callable[[], Any]
) -> None:
    known = make_user(make_org())
    with sent():
        for_known = request_reset(browser, known.email)
        for_unknown = request_reset(browser, "nobody@example.com")

    assert for_known.status_code == for_unknown.status_code
    assert len(mail.outbox) == 1
    with scoped(Scope(kind="platform")):
        entry = AuditLog.objects.get(org_id__isnull=True, action="password_reset_request")
    assert entry.summary == "Password reset requested for unknown email nobody@example.com"


def test_forgot_password_activates_an_invited_account(
    browser: Client, sent: Callable[[], Any]
) -> None:
    user = make_user(make_org(), status=AccountStatus.INVITED, password=None)
    with sent():
        request_reset(browser, user.email)

    post_json(
        browser, f"{AUTH}/password/reset", {"key": _reset_key_from_mail(), "password": NEW_PASSWORD}
    )

    with scoped(Scope(kind="auth")):
        assert User.objects.get(pk=user.pk).status == AccountStatus.ACTIVE
    assert log_in(browser, user.email, NEW_PASSWORD).status_code == 200


def test_sign_out_is_audited(browser: Client) -> None:
    org = make_org()
    user = make_user(org)
    log_in(browser, user.email)

    browser.delete(f"{AUTH}/session", HTTP_X_CSRFTOKEN=browser.cookies["csrftoken"].value)

    assert not signed_in(browser)
    with scoped(org_scope(org)):
        assert AuditLog.objects.get(action="logout").summary == "Signed out"


def test_sign_out_during_login_as_is_recorded_as_the_staff_member(browser: Client) -> None:
    org = make_org()
    client_admin = make_user(org, role="org_admin")
    staff = make_user(None, role="", platform_role="super_admin")
    log_in(browser, client_admin.email)
    session = browser.session
    session[IMPERSONATOR_ID] = str(staff.pk)
    session.save()

    browser.delete(f"{AUTH}/session", HTTP_X_CSRFTOKEN=browser.cookies["csrftoken"].value)

    (row,) = platform_audit(action="logout")
    assert row.impersonated_by == staff.pk
    with scoped(org_scope(org)):
        assert (
            not visible(Screen("org", client_admin.pk, org_id=org.id))
            .filter(action="logout")
            .exists()
        )


def test_session_endpoint_ends_a_session_whose_org_was_deleted(browser: Client) -> None:
    org = make_org()
    log_in(browser, make_user(org).email)
    with scoped(org_scope(org)):
        Organization.objects.filter(pk=org.pk).update(is_deleted=True)

    assert not signed_in(browser)
