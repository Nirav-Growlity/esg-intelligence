from typing import Any

from django.db import models
from psycopg.types.json import Json


class OrderedJSONField(models.JSONField):
    """JSON stored as Postgres `json`, not `jsonb`: `jsonb` re-sorts object keys, and today's
    option and resolver objects must come back in the order the old app wrote them (a resolver
    bucket's first source key is its default). Nothing queries inside these values."""

    def db_type(self, connection: Any) -> str:
        return "json"

    def get_db_prep_value(self, value: Any, connection: Any, prepared: bool = False) -> Any:
        if not prepared:
            value = self.get_prep_value(value)
        # Sent typed as json; Django's default sends jsonb, whose cast would re-sort the keys.
        return Json(value)

    def from_db_value(self, value: Any, expression: Any, connection: Any) -> Any:
        # psycopg already parsed the json column (Django only registers a text loader for jsonb).
        return value
