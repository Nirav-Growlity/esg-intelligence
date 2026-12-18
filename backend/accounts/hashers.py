"""Password hashes migrated from today's app (ADR 0025).

Today's verify (`src/lib/auth.ts:114-149`): a stored value of 64 hex characters is SHA-256 of
the password, compared as lower-case hex; anything else is bcryptjs, which reads the first 72
bytes. Both wrappers verify exactly that, and Django re-hashes with the preferred hasher
(Argon2id) on the first successful sign-in, because neither is first in `PASSWORD_HASHERS`.

An unsalted SHA-256 value is never stored as it was: the import wraps it in PBKDF2, so the
stored text is PBKDF2 of the SHA-256 hex (Django's wrapped-hasher pattern).
"""

import hashlib
import re
from typing import Any

import bcrypt
from django.contrib.auth.hashers import (
    BasePasswordHasher,
    PBKDF2PasswordHasher,
    make_password,
    mask_hash,
)
from django.utils.crypto import constant_time_compare

_SHA256 = re.compile(r"[a-fA-F0-9]{64}")
_BCRYPT = re.compile(r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}")


def _bcrypt_input(password: str) -> bytes:
    # bcryptjs truncates at 72 bytes; pyca bcrypt 5 refuses longer input instead.
    return password.encode()[:72]


class LegacyBcryptHasher(BasePasswordHasher):
    algorithm = "legacy_bcrypt"

    def encode(self, password: str, salt: str) -> str:
        raise NotImplementedError("Legacy hashes are imported, never made.")

    def decode(self, encoded: str) -> dict[str, Any]:
        _, hashed = encoded.split("$", 1)
        return {"algorithm": self.algorithm, "hash": hashed, "salt": None}

    def verify(self, password: str, encoded: str) -> bool:
        hashed = self.decode(encoded)["hash"]
        return bcrypt.checkpw(_bcrypt_input(password), hashed.encode())

    def safe_summary(self, encoded: str) -> dict[Any, Any]:
        return {"algorithm": self.algorithm, "hash": mask_hash(self.decode(encoded)["hash"])}

    def harden_runtime(self, password: str, encoded: str) -> None:
        pass


class LegacySha256Hasher(PBKDF2PasswordHasher):
    """PBKDF2 over today's SHA-256 hex of the password."""

    algorithm = "legacy_sha256"

    def encode_sha256(self, hex_digest: str, salt: str, iterations: int | None = None) -> str:
        return super().encode(hex_digest, salt, iterations)

    def encode(self, password: str, salt: str, iterations: int | None = None) -> str:
        return self.encode_sha256(_sha256(password), salt, iterations)

    def verify(self, password: str, encoded: str) -> bool:
        decoded = self.decode(encoded)
        expected = self.encode(password, str(decoded["salt"]), int(decoded["iterations"]))
        return constant_time_compare(encoded, expected)


def _sha256(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def legacy_password(stored: str | None) -> str:
    """The value to store for today's hash: a wrapped hash today's verify would accept, or an
    unusable password when it never could."""
    value = stored or ""
    if _SHA256.fullmatch(value):
        hasher = LegacySha256Hasher()
        # Upper-case hex never equalled today's lower-case digest; kept, so it never verifies.
        return hasher.encode_sha256(value, hasher.salt())
    if _BCRYPT.fullmatch(value):
        return f"{LegacyBcryptHasher.algorithm}${value}"
    return make_password(None)
