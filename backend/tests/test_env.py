import pytest

from config.env import Env


def test_blank_optional_values_fall_back_to_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    # A host that copies .env.example leaves optional names blank.
    monkeypatch.setenv("DJANGO_SECRET_KEY", "x")
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db:5432/esg")
    monkeypatch.setenv("DJANGO_DEBUG", "")
    monkeypatch.setenv("LOG_FORMAT", "")

    env = Env(_env_file=None)

    assert env.django_debug is False
    assert env.log_format == "json"
