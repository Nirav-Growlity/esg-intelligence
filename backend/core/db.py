from typing import Any

from django.db import models


class UUIDv7(models.Func):
    """PostgreSQL 18's uuidv7(), used as db_default for primary keys (ADR 0005 D1)."""

    function = "uuidv7"
    template = "%(function)s()"
    output_field = models.UUIDField()


def uuidv7_pk() -> models.UUIDField[Any, Any]:
    return models.UUIDField(primary_key=True, db_default=UUIDv7(), editable=False)
