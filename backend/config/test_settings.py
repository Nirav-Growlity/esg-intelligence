import os

# The real database comes from Testcontainers (tests/conftest.py); these only let settings import.
os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-key")
os.environ.setdefault("DJANGO_DEBUG", "true")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "testserver")
os.environ.setdefault("DATABASE_URL", "postgresql://placeholder@localhost:5432/placeholder")
os.environ.setdefault("LOG_FORMAT", "console")

from config.settings import *  # noqa: F403

# Tests never run collectstatic, so there is no manifest to look names up in.
STORAGES = {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
# Hashing cost is not under test; this keeps sign-in tests fast.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
