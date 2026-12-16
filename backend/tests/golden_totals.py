"""Reading the golden report totals (outside the repo, `GOLDEN_DIR`) and loading their entries.

The golden files are derived from today's database: a detail file (per scope, question, site and
month, and per method for C rows), a monthly file per site, a yearly file per org and financial
year and an intensity file. B2's run (`protocol-run-*`, `tools/reports-protocol.mjs`) wrote them
again with the GHG Protocol grouping fixed (the 12-12 run's reports.mjs:34 grouped protocol rows
by a field detail rows don't have), so report files are read from the newest protocol run that
holds them. The entries themselves come from the newest `run-*` (`entries.jsonl`), which B2 did
not rewrite. `protocol_expected` rebuilds the protocol figures from the detail file's own rows,
a cross-check that doesn't depend on the report tool's grouping.
"""

import json
import os
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any, Final
from uuid import UUID

from ghg.models import Entry
from ghg.questions import PROTOCOL_SCOPE
from ghg.totals.protocol import pick_monthly_minimums
from ghg.totals.rows import EXACT
from orgs.models import Organization
from sites.models import Site
from tenancy.scope import scoped
from tests.factories import make_org, make_site, org_scope

GOLDEN_DIR = os.environ.get("GOLDEN_DIR")
DETAIL: Final = "ghg-detail-by-scope-question-site-month.json"
MONTHLY: Final = "ghg-monthly-by-site.json"
YEARLY: Final = "ghg-totals-by-org-financial-year.json"
# ADR 0019: golden totals match within these.
REL: Final = Decimal("1e-12")
ABS: Final = Decimal("1e-9")


def close(new: Decimal, old: Decimal) -> bool:
    diff = abs(new - old)
    return diff <= ABS or diff <= REL * max(abs(new), abs(old))


def run_with(name: str) -> Path:
    """The newest complete protocol run that holds the file, else the newest complete run."""
    for pattern in ("protocol-run-*", "run-*"):
        runs = sorted(
            p
            for p in Path(GOLDEN_DIR or "").glob(pattern)
            if (p / "complete.json").is_file() and (p / name).is_file()
        )
        if runs:
            return runs[-1]
    raise AssertionError(f"no complete golden run with {name}")


def read(name: str) -> list[dict[str, Any]]:
    with (run_with(name) / name).open(encoding="utf-8") as f:
        rows: list[dict[str, Any]] = json.load(f, parse_float=Decimal)["rows"]
    return rows


def entry_lines() -> Iterator[dict[str, Any]]:
    with (run_with("entries.jsonl") / "entries.jsonl").open(encoding="utf-8") as lines:
        for line in lines:
            yield json.loads(line, parse_float=Decimal)


def counted_detail(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Detail rows the rebuild can hold: five `entries` rows carry C codes (emission 0) and come
    out with a null scope; they are not loaded, so their detail rows are left out."""
    return [r for r in rows if r["method"] == "ghg_protocol" or r["scope"] is not None]


@dataclass
class Loaded:
    orgs: dict[str, Organization] = field(default_factory=dict)
    # (org pseudonym, site pseudonym) to the site, and back.
    sites: dict[tuple[str, str], Site] = field(default_factory=dict)
    names: dict[UUID, str] = field(default_factory=dict)
    maker_checker: dict[str, bool] = field(default_factory=dict)


def load(detail: list[dict[str, Any]]) -> Loaded:
    """Every undeleted golden entry, one org and site per pseudonym. A site is live when it
    appears in the detail file (which reads live sites only), else deleted. Maker-checker is
    inferred per org: the one choice whose counted rows match the detail file's count."""
    live = {(r["org"], r["site"]) for r in detail}
    expected: Counter[str] = Counter()
    for r in detail:
        expected[r["org"]] += r["entryCount"]
    lines = [
        r
        for r in entry_lines()
        if not r["deleted"] and not (r["table"] == "entries" and r["question"].startswith("C"))
    ]
    every: Counter[str] = Counter()
    approved: Counter[str] = Counter()
    for r in lines:
        if (r["org"], r["site"]) in live and r["stored_emission"] is not None:
            every[r["org"]] += 1
            approved[r["org"]] += r["status"] == "approved"
    out = Loaded()
    for org in sorted({r["org"] for r in lines}):
        fits = [on for on, n in ((False, every[org]), (True, approved[org])) if n == expected[org]]
        assert len(fits) == 1, f"maker-checker of {org[:10]}: {fits} fit"
        out.maker_checker[org] = fits[0]
        out.orgs[org] = make_org(maker_checker_enabled=fits[0])
    for org, site in sorted({(r["org"], r["site"]) for r in lines}):
        made = make_site(out.orgs[org], status="live" if (org, site) in live else "deleted")
        out.sites[(org, site)] = made
        out.names[made.pk] = site
    by_org: defaultdict[str, list[Entry]] = defaultdict(list)
    for r in lines:
        by_org[r["org"]].append(_entry(out, r))
    for org, entries in by_org.items():
        with scoped(org_scope(out.orgs[org])):
            Entry.objects.bulk_create(entries, batch_size=2000)
    return out


def _entry(loaded: Loaded, r: dict[str, Any]) -> Entry:
    emission = r["stored_emission"]
    protocol = r["table"] == "ghg_protocol_entries"
    info: dict[str, Any] = {}
    if protocol and "methodology" in (r["inputs"] or {}):
        info["methodology"] = r["inputs"]["methodology"]
    if emission is None:
        info["status"] = "skipped"
    return Entry(
        org=loaded.orgs[r["org"]],
        site=loaded.sites[(r["org"], r["site"])],
        question_code=r["question"],
        scope=PROTOCOL_SCOPE if protocol else r["scope"],
        month=int(r["entry_month"]),
        year=int(r["entry_year"]),
        info=info,
        emission=None if emission is None else Decimal(emission),
        approval_status=r["status"],
    )


@dataclass
class ProtocolExpected:
    """Scope 3 GHG Protocol by the right rule, from the file's protocol detail rows."""

    monthly: dict[tuple[str, str, int, int], Decimal]
    yearly: dict[tuple[str, str], Decimal]
    yearly_categories: dict[tuple[str, str], dict[str, Decimal]]


def protocol_expected(detail: list[dict[str, Any]]) -> ProtocolExpected:
    groups: defaultdict[tuple[str, str, str, int, int], list[dict[str, Any]]] = defaultdict(list)
    for r in detail:
        if r["method"] == "ghg_protocol":
            groups[(r["org"], r["question"], r["site"], r["year"], r["month"])].append(r)
    monthly: defaultdict[tuple[str, str, int, int], Decimal] = defaultdict(Decimal)
    yearly: defaultdict[tuple[str, str], Decimal] = defaultdict(Decimal)
    categories: defaultdict[tuple[str, str], dict[str, Decimal]] = defaultdict(dict)
    with localcontext(EXACT):
        for (org, code, site, year, month), rows in groups.items():
            # One category and site-month per group, so the rule picks one method.
            pick = pick_monthly_minimums((None, r["methodology"], r["emission"]) for r in rows)
            fy = rows[0]["financialYear"]
            monthly[(org, site, year, month)] += pick.total
            yearly[(org, fy)] += pick.total
            categories[(org, fy)][code] = categories[(org, fy)].get(code, Decimal(0)) + pick.total
    return ProtocolExpected(dict(monthly), dict(yearly), dict(categories))
