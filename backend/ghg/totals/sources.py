"""What a DEFRA question's emissions came from, for a site's scope summary: the counted rows
summed by the name their payload gives the source (getEntrySummary, entries-models/get.ts:54-59)."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from django.db.models import Sum, TextField, Value
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Coalesce, NullIf

from ghg.totals.rows import DEFRA_CODES, counted_entries
from ghg.totals.window import Window
from orgs.models import Organization

# The first of these a row carries names its source.
_NAMES = ("emissionSourceLabel", "emissionSource", "type", "source")


@dataclass(frozen=True)
class SourceTotal:
    name: str
    emission: Decimal


def source_totals(
    org: Organization, site_ids: Iterable[UUID], window: Window
) -> dict[str, list[SourceTotal]]:
    """Per question code, largest first. A row with no name for its source is in no source, so a
    question's sources can add up to less than its total, as today."""
    rows = (
        counted_entries(org)
        .filter(DEFRA_CODES)
        .filter(window.q(), site_id__in=list(site_ids), emission__isnull=False)
        # Today a stored text "null" counts as no value too.
        .annotate(
            name=Coalesce(
                *(
                    NullIf(KeyTextTransform(key, "info"), Value("null", TextField()))
                    for key in _NAMES
                )
            )
        )
        .exclude(name__isnull=True)
        .exclude(name="")
        .values("question_code", "name")
        .annotate(total=Sum("emission"))
        .order_by("question_code", "-total", "name")
    )
    out: dict[str, list[SourceTotal]] = {}
    for row in rows:
        out.setdefault(row["question_code"], []).append(SourceTotal(row["name"], row["total"]))
    return out
