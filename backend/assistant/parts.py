"""What an answer is made of. The server builds every result and link; the model only says where
one goes (assistant.marks), so a figure in a table can't be one it made up."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import ConfigDict, Field

from core.schema import Schema
from dashboard.schemas import Amount

# "2025-04".
Month = str


class SiteRef(Schema):
    id: UUID
    name: str


class EmissionsRow(Schema):
    # A site id, a month, the first year of a reporting year or a question code; empty for a total.
    key: str
    # The site's name or the year as it is written; empty where the panel words the key itself.
    label: str = ""
    values: dict[str, Amount]
    # The compared period's figures, the difference and its percentage (None from zero).
    previous: dict[str, Amount] | None = None
    change: dict[str, Amount] | None = None
    percent: dict[str, Amount | None] | None = None


class EmissionsResult(Schema):
    kind: Literal["emissions"] = "emissions"
    group_by: Literal["none", "site", "month", "year", "category"]
    start: Month
    end: Month
    compare_start: Month | None = None
    compare_end: Month | None = None
    # The sites asked for; empty means all the person reaches.
    sites: list[SiteRef]
    site_count: int
    # Entries waiting for approval are left out while maker-checker is on.
    approved_only: bool
    # The columns of `rows`. DEFRA and GHG Protocol Scope 3 are two methods for the same
    # activities, so no column holds both.
    measures: list[str]
    rows: list[EmissionsRow]
    total: EmissionsRow
    at: datetime


class Answered(Schema):
    label: str
    value: str


class EntryLine(Schema):
    id: UUID
    site: SiteRef
    question_code: str
    # A GHG Protocol category's page shows one methodology's entries.
    methodology: str = ""
    month: Month
    emission: Amount | None
    # None while maker-checker is off.
    approval_status: str | None
    answers: list[Answered]
    factor: Amount | None
    factor_unit: str
    factor_source: str
    has_file: bool


class EntriesResult(Schema):
    kind: Literal["entries"] = "entries"
    start: Month
    end: Month
    sites: list[SiteRef]
    site_count: int
    question_codes: list[str]
    order: Literal["newest", "largest"]
    # Every entry that matches; `rows` holds the first of them.
    count: int
    rows: list[EntryLine]
    at: datetime


class GapRow(Schema):
    site: SiteRef
    question_code: str
    missing: list[Month]
    filled: int


class GapsResult(Schema):
    kind: Literal["gaps"] = "gaps"
    start: Month
    end: Month
    sites: list[SiteRef]
    site_count: int
    # Questions with entries in some months of the period, or the year before it, but not all.
    rows: list[GapRow]
    # Rows left out of a very long list.
    more: int
    complete: int
    at: datetime


Result = EmissionsResult | EntriesResult | GapsResult


class Private(Schema):
    """Holds what a conversation says: an error about it must not quote it into the log."""

    model_config = ConfigDict(hide_input_in_errors=True)


class TextPart(Private):
    type: Literal["text"] = "text"
    text: str


class ResultPart(Private):
    type: Literal["result"] = "result"
    view: Literal["table", "chart"]
    result: Annotated[Result, Field(discriminator="kind")]


class LinkPart(Private):
    """A page of the app by name; the panel knows its address."""

    type: Literal["link"] = "link"
    page: str
    site: SiteRef | None = None
    question_code: str = ""
    methodology: str = ""
    start: Month | None = None
    end: Month | None = None


Part = Annotated[TextPart | ResultPart | LinkPart, Field(discriminator="type")]
