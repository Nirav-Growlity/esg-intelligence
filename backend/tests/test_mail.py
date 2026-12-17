"""Mails (notifications.md, "Email catalog"; ADR 0010): today's card layout beside the plain
text, and a mail that fails to send after the change was saved says so instead of a 500."""

from collections.abc import Callable
from smtplib import SMTPException
from typing import Any

import pytest
from django.conf import settings
from django.core import mail
from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.test import Client
from django.utils import timezone

from accounts import mail as mails
from accounts.models import OneTimeLink, User
from audit.models import AuditLog
from core.messages import message as icu
from orgs.models import Organization
from tenancy.scope import Scope, scoped
from tests.approvals_requests_factories import client_for, decide_change, staff
from tests.conftest import post_form, post_json, post_op
from tests.factories import make_org, make_site, make_user
from tests.test_orgs_operations import create_body, update_body
from tests.test_orgs_operations import make_org as make_full_org

pytestmark = pytest.mark.django_db

SignIn = Callable[..., Client]
LOGO = f'<img src="{settings.APP_URL}/images/email-logo.png" alt="Growlity Logo"'


def html_of(message: EmailMessage) -> str:
    assert isinstance(message, EmailMultiAlternatives)
    [(html, kind)] = message.alternatives
    assert kind == "text/html"
    return str(html)


def platform(model: Any, **filters: Any) -> list[Any]:
    with scoped(Scope(kind="platform")):
        return list(model.objects.filter(**filters))


@pytest.fixture
def mail_down(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(self: EmailMessage, fail_silently: bool = False) -> int:
        raise SMTPException("421 Service not available")

    monkeypatch.setattr(EmailMessage, "send", refuse)


@pytest.fixture
def super_admin(signed_in: SignIn) -> Client:
    return signed_in(make_user(None, role="", platform_role="super_admin", name="Sam Super"))


# The card layout


def test_every_mail_carries_the_card_layout_beside_the_plain_text() -> None:
    year = timezone.now().year
    for kind, values in (
        (
            "invite",
            {"name": "Asha", "url": "https://app.example/invitation/t", "role": "org_admin"},
        ),
        ("reset", {"url": "https://app.example/reset/t"}),
        ("code", {"code": "482913"}),
        ("admin_access", {"url": "https://app.example/login"}),
    ):
        message = mails.compose(kind, "asha@green.example", **values)  # type: ignore[arg-type]
        html = html_of(message)

        assert message.to == ["asha@green.example"]
        assert message.body == icu(f"mail.{kind}.body", values)
        assert LOGO in html
        assert f"© Copyright {year} Growlity | ESG Intelligence | All rights reserved" in html


def test_the_invitation_reads_like_todays_welcome_with_a_set_password_button() -> None:
    url = "https://app.example/invitation/t"
    admin = html_of(mails.compose("invite", "a@x.example", name="A", url=url, role="org_admin"))
    user = html_of(mails.compose("invite", "b@x.example", name="B", url=url, role="manager"))

    assert "Welcome to Growlity | ESG Intelligence" in admin
    assert "Your admin account has been successfully created." in admin
    assert "Your user account has been successfully created." in user
    assert f'href="{url}"' in admin
    assert "Set your password" in admin


def test_reset_and_admin_access_keep_todays_wording() -> None:
    reset = html_of(mails.compose("reset", "a@x.example", url="https://app.example/r"))
    access = html_of(mails.compose("admin_access", "a@x.example", url="https://app.example/login"))
    code = html_of(mails.compose("code", "a@x.example", code="482913"))

    assert "Reset Your Password" in reset
    assert "If you didn&#x27;t make this request, you can safely ignore this email." in reset
    assert 'href="https://app.example/r"' in reset
    assert "You now have Growlity admin access" in access
    assert 'href="https://app.example/login"' in access
    assert "482913" in code


def test_values_are_escaped_in_the_html() -> None:
    html = html_of(mails.compose("reset", "a@x.example", url='https://app.example/"><script>'))

    assert "<script>" not in html
    assert 'href="https://app.example/&quot;&gt;&lt;script&gt;"' in html


# A mail that fails after the change was saved


def test_an_organization_is_created_when_its_invitation_fails(
    super_admin: Client, mail_down: None
) -> None:
    response = post_form(super_admin, "/api/v1/orgs/create", create_body())

    assert response.status_code == 200, response.json().get("errors")
    assert response.json()["result"]["mailSent"] is False
    assert platform(Organization, org_code="GRW001")
    assert platform(User, email="asha@green.example")
    assert platform(AuditLog, action="insert", module="organization")


def test_an_admin_added_on_update_is_invited_and_a_failed_send_keeps_the_reply(
    super_admin: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    org = make_full_org()
    body = update_body(
        org,
        adminName="Asha Rao",
        adminEmail="asha@green.example",
        adminMobile="9876543210",
        adminDesignation="CFO",
        subscription="enterprise",
    )

    response = post_form(super_admin, "/api/v1/orgs/update", body)

    assert response.status_code == 200, response.json().get("errors")
    [sent] = mail.outbox
    assert "Your admin account has been successfully created." in html_of(sent)

    def refuse(self: EmailMessage, fail_silently: bool = False) -> int:
        raise SMTPException("421 Service not available")

    monkeypatch.setattr(EmailMessage, "send", refuse)
    other = make_full_org(org_code="OTH001", company_name="Other Works")
    again = post_form(
        super_admin,
        "/api/v1/orgs/update",
        update_body(
            other,
            adminName="Ravi Kumar",
            adminEmail="ravi@other.example",
            adminMobile="9876543211",
            adminDesignation="CFO",
            subscription="enterprise",
        ),
    )

    assert again.status_code == 200, again.json()["errors"]
    assert platform(User, email="ravi@other.example")


def test_a_sent_invitation_says_so(super_admin: Client) -> None:
    response = post_form(super_admin, "/api/v1/orgs/create", create_body())

    assert response.json()["result"]["mailSent"] is True
    [sent] = mail.outbox
    assert LOGO in html_of(sent)


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/v1/users/create", "client_user"),
        ("/api/v1/org_users/create", "org_user"),
        ("/api/v1/roles/create_user", "admin_user"),
    ],
)
def test_a_user_is_created_when_their_invitation_fails(
    signed_in: SignIn, mail_down: None, path: str, body: str
) -> None:
    org = make_org()
    bodies: dict[str, dict[str, Any]] = {
        "client_user": {
            "orgId": str(org.id),
            "name": "Nina New",
            "email": "nina@acme.example",
            "mobile": "9876543210",
            "designation": "Analyst",
            "role": "manager",
        },
        "org_user": {
            "name": "Nina New",
            "email": "nina@acme.example",
            "mobile": "9876543210",
            "designation": "Analyst",
            "role": "manager",
            "siteIds": [str(make_site(org).id)],
        },
        "admin_user": {"name": "Nina New", "email": "nina@acme.example", "roleKey": "admin_user"},
    }
    actor = (
        make_user(org, role="org_admin")
        if body == "org_user"
        else make_user(None, role="", platform_role="super_admin")
    )

    response = post_json(signed_in(actor), path, bodies[body])

    assert response.status_code == 200, response.json().get("errors")
    assert response.json()["result"]["mailSent"] is False
    [user] = platform(User, email="nina@acme.example")
    assert platform(OneTimeLink, user_id=user.pk)


def test_admin_access_is_given_when_its_mail_fails(super_admin: Client, mail_down: None) -> None:
    person = make_user(make_org(), email="gita@growlity.example", name="Gita Staff")

    response = post_json(
        super_admin,
        "/api/v1/roles/add_staff",
        {"userId": str(person.id), "roleKey": "admin_user", "permissions": []},
    )

    assert response.status_code == 200, response.json().get("errors")
    assert response.json()["result"]["mailSent"] is False
    [saved] = platform(User, pk=person.pk)
    assert saved.platform_role == "admin_user"


def test_a_resend_that_fails_keeps_the_earlier_link(
    super_admin: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    org = make_org()
    post_json(
        super_admin,
        "/api/v1/users/create",
        {
            "orgId": str(org.id),
            "name": "Nina New",
            "email": "nina@acme.example",
            "mobile": "9876543210",
            "designation": "Analyst",
            "role": "manager",
        },
    )
    [user] = platform(User, email="nina@acme.example")
    [first] = platform(OneTimeLink, user_id=user.pk)

    def refuse(self: EmailMessage, fail_silently: bool = False) -> int:
        raise SMTPException("421 Service not available")

    monkeypatch.setattr(EmailMessage, "send", refuse)
    response = post_json(super_admin, "/api/v1/accounts/resend_invite", {"id": str(user.id)})

    assert response.status_code == 502
    assert response.json()["detail"] == "Failed to send the invitation email."
    assert [link.token_hash for link in platform(OneTimeLink, user_id=user.pk)] == [
        first.token_hash
    ]
    assert not platform(AuditLog, action="invite_resent")


def test_a_dry_run_sends_nothing_and_reports_no_failure(super_admin: Client) -> None:
    response = post_form(super_admin, "/api/v1/orgs/create?dryRun=true", create_body())

    assert response.json()["result"] == {"id": None, "mailSent": None}
    assert mail.outbox == []


def test_approving_a_held_user_says_when_the_invitation_failed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    org = make_org()
    held = post_op(
        client_for(staff("admin", "users.create")),
        "/api/v1/users/create",
        {
            "orgId": str(org.id),
            "name": "Nina New",
            "email": "nina@acme.example",
            "mobile": "9876543210",
            "designation": "Analyst",
            "role": "manager",
        },
    ).json()

    def refuse(self: EmailMessage, fail_silently: bool = False) -> int:
        raise SMTPException("421 Service not available")

    monkeypatch.setattr(EmailMessage, "send", refuse)
    response = decide_change(client_for(staff("super_admin")), held["changeRequestId"])

    assert response.status_code == 200, response.json()
    assert response.json()["result"]["status"] == "approved"
    assert response.json()["result"]["mailSent"] is False
    assert platform(User, email="nina@acme.example")


def test_a_resend_preview_sends_nothing_and_keeps_the_link(super_admin: Client) -> None:
    org = make_org()
    post_json(
        super_admin,
        "/api/v1/users/create",
        {
            "orgId": str(org.id),
            "name": "Nina New",
            "email": "nina@acme.example",
            "mobile": "9876543210",
            "designation": "Analyst",
            "role": "manager",
        },
    )
    [user] = platform(User, email="nina@acme.example")
    [first] = platform(OneTimeLink, user_id=user.pk)
    mail.outbox.clear()

    response = post_json(
        super_admin, "/api/v1/accounts/resend_invite?dryRun=true", {"id": str(user.id)}
    )

    assert response.status_code == 200, response.json()
    assert mail.outbox == []
    assert [link.token_hash for link in platform(OneTimeLink, user_id=user.pk)] == [
        first.token_hash
    ]
