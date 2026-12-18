"""Passwords migrated from today's app keep working and move to Argon2id at the next sign-in
(ADR 0025). Today's verify: a 64-hex value is SHA-256 of the password, anything else bcrypt
(`src/lib/auth.ts:114-149`)."""

import hashlib

import bcrypt
import pytest
from django.contrib.auth.hashers import check_password
from django.test import Client, override_settings

from accounts.hashers import legacy_password
from accounts.models import User
from tenancy.scope import Scope, scoped
from tests.conftest import post_json
from tests.factories import make_org, make_user

pytestmark = pytest.mark.django_db

AUTH = "/api/auth/browser/v1/auth"
PASSWORD = "Old-Secret7"
HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "accounts.hashers.LegacyBcryptHasher",
    "accounts.hashers.LegacySha256Hasher",
]


def today_bcrypt(password: str) -> str:
    # bcryptjs, cost 10, as today's `hash` writes it.
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt(10, prefix=b"2a")).decode()


def today_sha256(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def stored(user: User) -> str:
    with scoped(Scope(kind="auth")):
        return User.objects.get(pk=user.pk).password


def log_in(email: str, password: str) -> int:
    client = Client(enforce_csrf_checks=True)
    client.get("/api/v1/csrf")
    response = post_json(client, f"{AUTH}/login", {"email": email, "password": password})
    return int(response.status_code)


def migrated_user(old_hash: str) -> User:
    user = make_user(make_org(), role="org_admin", password=None)
    with scoped(Scope(kind="auth")):
        User.objects.filter(pk=user.pk).update(password=legacy_password(old_hash))
    return user


@override_settings(PASSWORD_HASHERS=HASHERS)
@pytest.mark.parametrize("old", [today_bcrypt, today_sha256], ids=["bcrypt", "sha256"])
def test_a_migrated_password_signs_in_and_is_upgraded_to_argon2id(old: object) -> None:
    user = migrated_user(old(PASSWORD))  # type: ignore[operator]

    assert log_in(user.email, PASSWORD) == 200

    assert stored(user).startswith("argon2$argon2id$")
    assert check_password(PASSWORD, stored(user))


@override_settings(PASSWORD_HASHERS=HASHERS)
@pytest.mark.parametrize("old", [today_bcrypt, today_sha256], ids=["bcrypt", "sha256"])
def test_a_wrong_password_is_refused_and_the_hash_is_kept(old: object) -> None:
    user = migrated_user(old(PASSWORD))  # type: ignore[operator]
    before = stored(user)

    assert log_in(user.email, "Wrong-Secret7") == 400

    assert stored(user) == before


@override_settings(PASSWORD_HASHERS=HASHERS)
def test_an_unsalted_sha256_value_is_never_stored_as_it_was() -> None:
    old = today_sha256(PASSWORD)

    encoded = legacy_password(old)

    assert old not in encoded
    assert encoded.startswith("legacy_sha256$")


@override_settings(PASSWORD_HASHERS=HASHERS)
def test_bcrypt_reads_only_the_first_72_bytes_as_today() -> None:
    long = "x" * 72
    user = migrated_user(today_bcrypt(long))

    assert log_in(user.email, long + "anything after") == 200


@override_settings(PASSWORD_HASHERS=HASHERS)
def test_an_uppercase_sha256_value_never_matched_today_and_still_does_not() -> None:
    # Today's regex accepts upper case, but the comparison is with lower-case hex.
    user = migrated_user(today_sha256(PASSWORD).upper())

    assert log_in(user.email, PASSWORD) == 400


@pytest.mark.parametrize("value", ["", None, "not-a-hash", "$2b$10$short"])
def test_a_value_today_could_never_verify_gives_no_usable_password(value: str | None) -> None:
    assert legacy_password(value).startswith("!")
