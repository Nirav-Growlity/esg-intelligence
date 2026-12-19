"""Inserting imported rows as they are.

The ORM can't: `auto_now` and `auto_now_add` would stamp every row with the import's time, and
the rows must keep today's. So rows go in with plain `INSERT … ON CONFLICT (id) DO NOTHING`,
each value prepared by its own field, and no RETURNING (an org-less audit row is not readable
back in the scope that writes it). A row already there is left alone, so a re-run adds only
what is missing.
"""

from collections.abc import Callable, Iterable
from decimal import Decimal
from typing import Any

from django.db import connection, models
from psycopg import sql

from ghg.fields import ExactJSONField

BATCH = 1000


def insert(
    model: type[models.Model],
    rows: Iterable[dict[str, Any]],
    existing: Callable[[list[Any]], set[Any]] | None = None,
) -> int:
    """Each row maps field names (or attnames, `org_id`) to values; a field left out takes its
    Python default, or its database default when it has one.

    `ON CONFLICT` needs the writing scope to read the row back. Where it can't (an audit row with
    no org, written in the import scope), `existing` names the ids already there, looked up in a
    scope that can, and the rest go in with a plain INSERT."""
    fields = {f.attname: f for f in model._meta.concrete_fields}
    by_name = {f.name: f.attname for f in model._meta.concrete_fields}
    written = 0
    batch: list[dict[str, Any]] = []
    for row in rows:
        batch.append({by_name.get(k, k): v for k, v in row.items()})
        if len(batch) == BATCH:
            written += _flush(model, fields, batch, existing)
            batch = []
    if batch:
        written += _flush(model, fields, batch, existing)
    return written


def _flush(
    model: type[models.Model],
    fields: dict[str, Any],
    rows: list[dict[str, Any]],
    existing: Callable[[list[Any]], set[Any]] | None,
) -> int:
    if existing is not None:
        there = existing([row["id"] for row in rows])
        rows = [row for row in rows if row["id"] not in there]
        if not rows:
            return 0
    unknown = {k for row in rows for k in row} - fields.keys()
    if unknown:
        raise KeyError(f"{model.__name__} has no field {sorted(unknown)}")
    columns = [
        name
        for name, field in fields.items()
        if any(name in row for row in rows) or not _db_default(field)
    ]
    values = [[_value(fields[name], row) for name in columns] for row in rows]
    conflict = sql.SQL("" if existing else " ON CONFLICT (id) DO NOTHING")
    statement = sql.SQL("INSERT INTO {} ({}) VALUES {}{}").format(
        sql.Identifier(model._meta.db_table),
        sql.SQL(", ").join(sql.Identifier(fields[c].column) for c in columns),
        sql.SQL(", ").join(
            sql.SQL("({})").format(sql.SQL(", ").join(sql.Placeholder() * len(columns)))
            for _ in rows
        ),
        conflict,
    )
    with connection.cursor() as cursor:
        cursor.execute(
            statement.as_string(connection.connection), [v for row in values for v in row]
        )
        return int(cursor.rowcount)


def _db_default(field: Any) -> bool:
    return field.db_default is not models.NOT_PROVIDED


def _value(field: Any, row: dict[str, Any]) -> Any:
    value = row[field.attname] if field.attname in row else field.get_default()
    if isinstance(field, models.JSONField) and not isinstance(field, ExactJSONField):
        # A plain JSON column stores numbers as Python writes them everywhere else.
        value = _floats(value)
    return field.get_db_prep_save(value, connection)


def _floats(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {k: _floats(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_floats(v) for v in value]
    return value
