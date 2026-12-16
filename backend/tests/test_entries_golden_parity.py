"""Editing a saved entry without changing it gives back what today stored (the write path of
ADR 0016, against the golden export outside the repo; skipped when GOLDEN_DIR is unset).

For up to 30 matched entries per question that reuse their stored factor (Q1 to Q11, Q19), the
entry is saved as today stored it, in review so the edit is not a no-op, and edited with its own
payload over the imported B1 factor sets. The emission, the payload's own keys and
`info.emissions` must come back unchanged."""

import json
import os
import re
from collections import Counter
from collections.abc import Callable, Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from django.db import connection, transaction
from django.test import Client

from factors.importer import Report, import_export
from factors.seed import export_dir
from ghg import entry_rules as rules
from ghg.models import Entry
from ghg.questions import lookup
from tenancy.scope import scoped
from tests.conftest import post_json
from tests.factories import make_org, make_site, make_user, org_scope

GOLDEN_DIR = os.environ.get("GOLDEN_DIR")
REUSING = re.compile(r"^Q([1-9]|1[01]|19)$")
PER_QUESTION = 30
# Golden keys that hold personal or free text are hashed; `emissions` is one of them.
HASHED = "h_"

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not GOLDEN_DIR, reason="GOLDEN_DIR (the golden export) not set"),
]


@pytest.fixture(scope="module")
def imported(django_db_setup: Any, django_db_blocker: Any) -> Iterator[Report]:
    with django_db_blocker.unblock(), transaction.atomic():
        report = import_export(export_dir())
        connection.check_constraints()
        yield report
        transaction.set_rollback(True)


def golden_rows() -> Iterator[dict[str, Any]]:
    runs = sorted(
        p for p in Path(GOLDEN_DIR or "").glob("run-*") if (p / "complete.json").is_file()
    )
    assert runs, "no complete golden run"
    taken: Counter[str] = Counter()
    with (runs[-1] / "entries.jsonl").open(encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line, parse_float=Decimal)
            code = str(row.get("question"))
            if row.get("table") != "entries" or row.get("match") is not True:
                continue
            if not REUSING.match(code) or row.get("skipped") or taken[code] >= PER_QUESTION:
                continue
            taken[code] += 1
            yield row


def same(new: Any, old: Any) -> bool:
    """sameValue, with a hashed golden value matching anything."""
    if isinstance(old, str) and old.startswith(HASHED):
        return True
    if isinstance(old, dict) and isinstance(new, dict):
        return old.keys() == new.keys() and all(same(new[k], v) for k, v in old.items())
    return rules.same_value(new, old)


def test_an_unchanged_edit_keeps_todays_stored_values(
    imported: Report, signed_in: Callable[..., Client]
) -> None:
    org = make_org()
    site = make_site(org)
    client = signed_in(make_user(org, role="org_admin"))
    checked = 0
    refused: Counter[str] = Counter()
    failures: list[str] = []
    for row in golden_rows():
        code, info = row["question"], row["inputs"]
        question = lookup(code)
        assert question is not None
        with scoped(org_scope(org)):
            entry = Entry.objects.create(
                org=org,
                site=site,
                question_code=code,
                scope=question.scope,
                month=int(row["entry_month"]),
                year=int(row["entry_year"]),
                info=info,
                emission=Decimal(str(row["stored_emission"])),
                approval_status="review",
            )
        payload = rules.wire(info)
        body = {
            "entryId": str(entry.pk),
            "questionCode": code,
            "year": entry.year,
            "formPayload": payload,
        }
        response = post_json(client, "/api/v1/ghg/update_entry", body)
        label = f"{code} {entry.year}-{entry.month}"
        detail = str(response.json().get("detail")) if response.status_code != 200 else ""
        if detail.startswith("Validation failed"):
            # Today's edit refuses these too: older payloads lack fields today's form requires
            # (Q4 source, Q8 loop, Q10 airports while isNewEntry has no entry to look at), and
            # hashed golden values are no option.
            refused[code] += 1
            continue
        if response.status_code != 200:
            failures.append(f"{label}: {detail}")
            continue
        with scoped(org_scope(org)):
            saved = Entry.objects.get(pk=entry.pk)
        stored = Decimal(str(row["stored_emission"]))
        if saved.emission != stored:
            failures.append(f"{label}: emission {saved.emission} != {stored}")
        if not rules.same_value(saved.info.get("emissions"), stored):
            failures.append(f"{label}: info.emissions {saved.info.get('emissions')}")
        for key, value in info.items():
            # `emissions` is checked against the column above: an edit rewrites it with the
            # column's value where the two disagreed.
            if key.startswith(HASHED) or key == "emissions":
                continue
            if not same(saved.info.get(key), value):
                failures.append(f"{label}: {key} {saved.info.get(key)!r} != {value!r}")
        checked += 1
    print(f"\nchecked {checked}, refused by validation {dict(refused)}")
    assert checked > 0
    assert not failures, "\n".join(failures[:40])
