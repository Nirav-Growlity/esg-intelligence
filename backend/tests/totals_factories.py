"""Rows for the totals tests: saved entries (through `make_entry`) and bare detail rows."""

import uuid
from decimal import Decimal
from typing import Any
from uuid import UUID

from ghg.models import Entry
from ghg.questions import lookup
from ghg.totals.rows import DetailRow
from orgs.models import Organization
from sites.models import Site
from tests.factories import make_entry

SITE_A = uuid.UUID(int=1)
SITE_B = uuid.UUID(int=2)


def q_row(org: Organization, site: Site, code: str, emission: str | None, **fields: Any) -> Entry:
    """A DEFRA row with the question's scope, as a save copies it."""
    question = lookup(code)
    scope = question.scope if question else "1"
    value = None if emission is None else Decimal(emission)
    return make_entry(
        org,
        site,
        question_code=code,
        scope=fields.pop("scope", scope),
        emission=value,
        **({"info": {"status": "skipped"}} if emission is None else {}),
        **fields,
    )


def c_row(
    org: Organization,
    site: Site,
    code: str,
    method: Any,
    emission: str | None,
    **fields: Any,
) -> Entry:
    """A GHG Protocol row (ADR 0019: scope "3-ghg", `info.methodology`)."""
    info: dict[str, Any] = {"emissions": emission}
    if method is not ...:
        info["methodology"] = method
    if emission is None:
        info = {"status": "skipped", **({"methodology": method} if method is not ... else {})}
    return make_entry(
        org,
        site,
        question_code=code,
        scope=fields.pop("scope", "3-ghg"),
        info=info,
        emission=None if emission is None else Decimal(emission),
        **fields,
    )


def detail(
    code: str,
    emission: str,
    *,
    scope: str | None = None,
    site: UUID = SITE_A,
    year: int = 2025,
    month: int = 1,
    method: str | None = None,
    count: int = 1,
) -> DetailRow:
    if scope is None:
        question = lookup(code)
        scope = question.scope if question else "3-ghg"
    if code.startswith("C") and method is None:
        method = "Default"
    return DetailRow(
        site_id=site,
        scope=scope,
        question_code=code,
        year=year,
        month=month,
        methodology=method,
        entry_count=count,
        emission=Decimal(emission),
    )
