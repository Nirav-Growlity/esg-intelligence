import json
from decimal import Decimal
from typing import Any

from django.db import models
from psycopg.types.json import Jsonb


def _encode(value: Any) -> str:
    """JSON text where a `Decimal` is written as a number with its exact digits.

    `json.dumps` would refuse a `Decimal`, and a float detour would change the digits."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("JSON has no NaN or Infinity")
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, dict):
        return "{" + ",".join(f"{_encode(str(k))}:{_encode(v)}" for k, v in value.items()) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(_encode(v) for v in value) + "]"
    raise TypeError(f"Not JSON: {type(value).__name__}")


def exact_dumps(value: Any) -> str:
    return _encode(value)


def exact_loads(text: str) -> Any:
    return json.loads(text, parse_float=Decimal)


class ExactJSONField(models.JSONField):
    """`jsonb` whose numbers keep their exact digits both ways: written from `Decimal` without a
    float, read back as `Decimal` (ints stay ints). Entry payloads hold factors and results whose
    digits are the stored values (ADR 0016)."""

    def get_db_prep_value(self, value: Any, connection: Any, prepared: bool = False) -> Any:
        if value is None:
            return None
        return Jsonb(value, dumps=exact_dumps)

    def from_db_value(self, value: Any, expression: Any, connection: Any) -> Any:
        if value is None or not isinstance(value, str):
            return value
        return exact_loads(value)
