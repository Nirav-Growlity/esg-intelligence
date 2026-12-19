"""Does each imported org add up the way today's app does (build plan M11, ADR 0025)?

Two checks per org:

- Rows: every GHG row of the export against the row it became, field by field: the stored
  emission, period, approval state, deletion and `info`. Exact, no tolerance.
- Totals: the export's totals files (today's report sums per scope, question, site and month,
  per site-month and per financial year, both Scope 3 methods) against the totals engine, with
  ADR 0019's tolerance. The files key orgs and sites by today's ids.

A difference the owner has signed off is listed in an exceptions file, `{"<org id>": ["<the
difference's text>", ...]}`; an org reconciles when every difference it has is in that list.
"""

import json
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Context, Decimal
from pathlib import Path
from typing import Any, Final
from uuid import UUID

from ghg.models import Entry
from ghg.totals import engine
from ghg.totals.rows import DetailRow, detail_rows
from ghg.totals.window import fy_label
from legacy import convert
from legacy.export import TOTALS, Export, Row
from legacy.models import IdMap
from orgs.models import Organization
from tenancy.scope import Scope, scoped

REL: Final = Decimal("1e-12")
ABS: Final = Decimal("1e-9")
DETAIL, MONTHLY, YEARLY = TOTALS
MONTHLY_FIELDS: Final = {
    "scope1": "scope1",
    "scope2": "scope2",
    "scope3Defra": "scope3_defra",
    "scope3GhgProtocol": "scope3_protocol",
    "avoided": "avoided",
}
YEARLY_FIELDS: Final = {
    **MONTHLY_FIELDS,
    "totalDefra": "total_defra",
    "totalGhgProtocol": "total_protocol",
}
PLATFORM: Final = Scope(kind="platform", actor_kind="system")

Key = tuple[Any, ...]


def _key(value: Any) -> str:
    """Today's org id as text, read the way the importer reads it (" 12", 12 and "12" agree)."""
    try:
        found = convert.legacy_id(value)
    except convert.Refused:
        return str(value)
    return str(value) if found is None else str(found)


def _order(key: str) -> tuple[int, int | str]:
    return (0, int(key)) if key.isdigit() else (1, key)


def close(new: Decimal, old: Decimal) -> bool:
    diff = abs(new - old)
    return diff <= ABS or diff <= REL * max(abs(new), abs(old))


@dataclass
class OrgResult:
    org: str
    rows_checked: int = 0
    totals_checked: int = 0
    differences: list[str] = field(default_factory=list)
    signed_off: list[str] = field(default_factory=list)

    @property
    def reconciled(self) -> bool:
        return not self.differences


@dataclass
class Result:
    orgs: list[OrgResult] = field(default_factory=list)

    @property
    def reconciled(self) -> bool:
        return all(o.reconciled for o in self.orgs)

    def text(self) -> str:
        done = sum(o.reconciled for o in self.orgs)
        lines = ["# Legacy reconciliation", "", f"{done} of {len(self.orgs)} orgs reconcile.", ""]
        for o in self.orgs:
            state = "reconciles" if o.reconciled else f"{len(o.differences)} differences"
            lines.append(
                f"## org {o.org}: {state} ({o.rows_checked} rows, {o.totals_checked} totals"
                f"{f', {len(o.signed_off)} signed off' if o.signed_off else ''})"
            )
            lines += [f"- {d}" for d in o.differences[:200]]
            if len(o.differences) > 200:
                lines.append(f"- … and {len(o.differences) - 200} more")
            lines.append("")
        return "\n".join(lines)


class Reconciler:
    def __init__(self, export: Export, exceptions: dict[str, list[str]] | None = None) -> None:
        self.x = export
        self.exceptions = {k: set(v) for k, v in (exceptions or {}).items()}
        with scoped(PLATFORM):
            maps = IdMap.objects.filter(source_table__in=("organizations", "sites"))
            self.new_ids = {(m.source_table, m.legacy_id): m.new_id for m in maps}
        self.old_site: dict[UUID, str] = {
            v: k[1] for k, v in self.new_ids.items() if k[0] == "sites"
        }

    def run(self, only: list[str] | None = None) -> Result:
        """Every org of the export, or each one asked for. One that did not come in (refused, or
        not in the export) is a difference, so a partial import never reads as reconciled."""
        result = Result()
        with scoped(PLATFORM):
            present = set(Organization.objects.values_list("id", flat=True))
        org_rows = {_key(r.get("id")): r for r in self.x.rows("organizations")}
        exported = set(org_rows)
        # Today's totals cover live orgs only (legacy-export-format.md): no report runs for
        # a deleted one, so only its rows are checked.
        self.deleted_today = {
            k for k, r in org_rows.items() if convert.flag(r.get("is_deleted") or 0)
        }
        wanted = sorted(exported if only is None else {_key(k) for k in only}, key=_order)
        imported = [
            k for k in wanted if k in exported and self.new_ids.get(("organizations", k)) in present
        ]
        totals = {name: self._by_org(self.x.totals(name)) for name in TOTALS}
        rows = {
            table: self._by_org(r for r in self.x.rows(table) if _key(r.get("org_id")) in imported)
            for table in ("entries", "ghg_protocol_entries")
        }
        with scoped(PLATFORM):
            self.entry_ids = {
                (m.source_table, m.legacy_id): m.new_id
                for m in IdMap.objects.filter(source_table__in=("entries", "ghg_protocol_entries"))
            }
        for key in wanted:
            if key in imported:
                result.orgs.append(self._org(key, rows, totals))
            else:
                missing = "not imported" if key in exported else "not in the export"
                result.orgs.append(self._signed(OrgResult(key, differences=[missing])))
        return result

    @staticmethod
    def _by_org(rows: Iterable[Row]) -> dict[str, list[Row]]:
        out: defaultdict[str, list[Row]] = defaultdict(list)
        for r in rows:
            out[_key(r.get("org", r.get("org_id")))].append(r)
        return out

    def _signed(self, out: OrgResult) -> OrgResult:
        signed = self.exceptions.get(out.org, set())
        out.signed_off = [d for d in out.differences if d in signed]
        out.differences = [d for d in out.differences if d not in signed]
        return out

    def _org(
        self,
        key: str,
        rows: dict[str, dict[str, list[Row]]],
        totals: dict[str, dict[str, list[Row]]],
    ) -> OrgResult:
        out = OrgResult(key)
        org_id = self.new_ids[("organizations", key)]
        with scoped(Scope(kind="org", org_id=org_id, actor_kind="system")):
            org = Organization.objects.get(pk=org_id)
            stored = {e.id: e for e in Entry.objects.filter(org_id=org_id)}
            for table in ("entries", "ghg_protocol_entries"):
                self._rows(table, rows[table].get(key, []), stored, out)
            detail = detail_rows(org)
        if key not in self.deleted_today:
            self._totals(detail, totals, key, out)
        return self._signed(out)

    # --- rows

    def _rows(self, table: str, rows: list[Row], stored: dict[UUID, Entry], out: OrgResult) -> None:
        for r in rows:
            # The importer leaves C codes stored in `entries` out (golden README); so does today's
            # detail file, which gives them a null scope.
            if table == "entries" and str(r.get("ques_code") or "").startswith("C"):
                continue
            # Left out by the import too; today's totals never count them.
            if convert.no_month(r.get("entry_month")):
                continue
            out.rows_checked += 1
            label = f"{table} {r['id']}"
            new_id = self.entry_ids.get((table, str(r["id"])))
            new = stored.get(new_id) if new_id else None
            if new is None:
                out.differences.append(f"{label}: not imported")
                continue
            out.differences += [f"{label}: {d}" for d in _row_differences(table, r, new)]

    # --- totals

    def _totals(
        self,
        rows: list[DetailRow],
        totals: dict[str, dict[str, list[Row]]],
        key: str,
        out: OrgResult,
    ) -> None:
        def site(r: DetailRow) -> str:
            return self.old_site.get(r.site_id, str(r.site_id))

        detail = totals[DETAIL].get(key, [])
        # DEFRA detail rows: amount and row count per scope, question, site and month.
        new_defra = {
            (site(r), r.scope, r.question_code, r.year, r.month): (r.entry_count, r.emission)
            for r in rows
            if r.is_defra
        }
        old_defra = {
            (str(d["site"]), d["scope"], d["question"], int(d["year"]), int(d["month"])): (
                int(d["entryCount"]),
                Decimal(str(d["emission"])),
            )
            for d in detail
            if d["method"] == "defra" and d["scope"] is not None
        }
        out.totals_checked += len(old_defra)
        out.differences += _compare_pairs("detail", new_defra, old_defra)
        # GHG Protocol detail: per category and site-month, the row count and each method's sum.
        new_protocol: defaultdict[Key, list[tuple[int, Decimal]]] = defaultdict(list)
        for r in rows:
            if r.is_protocol:
                new_protocol[(site(r), r.question_code, r.year, r.month)].append(
                    (r.entry_count, r.emission)
                )
        old_protocol: defaultdict[Key, list[tuple[int, Decimal]]] = defaultdict(list)
        for d in detail:
            if d["method"] == "ghg_protocol":
                old_protocol[
                    (str(d["site"]), d["question"], int(d["year"]), int(d["month"]))
                ].append((int(d["entryCount"]), Decimal(str(d["emission"]))))
        out.totals_checked += len(old_protocol)
        for k in sorted(new_protocol.keys() | old_protocol.keys(), key=str):
            a, b = new_protocol.get(k, []), old_protocol.get(k, [])
            ca, cb = sum(n for n, _ in a), sum(n for n, _ in b)
            sa, sb = sorted(e for _, e in a), sorted(e for _, e in b)
            if ca != cb or len(sa) != len(sb) or not all(map(close, sa, sb, strict=True)):
                out.differences.append(
                    f"detail protocol {k}: {ca} rows {sa} here, {cb} rows {sb} today"
                )
        # Site-months and financial years.
        months = {
            (site_key, y, m): t
            for (site_id, y, m), t in engine.by_site_month(rows).items()
            for site_key in [self.old_site.get(site_id, str(site_id))]
        }
        old_months = {
            (str(r["site"]), int(r["year"]), int(r["month"])): r
            for r in totals[MONTHLY].get(key, [])
        }
        out.totals_checked += len(old_months)
        out.differences += _compare_totals("monthly", months, old_months, MONTHLY_FIELDS)
        years = {(fy_label(start),): t for start, t in engine.by_financial_year(rows).items()}
        old_years = {(r["financialYear"],): r for r in totals[YEARLY].get(key, [])}
        out.totals_checked += len(old_years)
        out.differences += _compare_totals("yearly", years, old_years, YEARLY_FIELDS)
        new_categories = {
            (*k, code): c.emission
            for k, t in years.items()
            for code, c in t.protocol_categories.items()
        }
        old_categories = {
            (*k, code): Decimal(str(c["total"]))
            for k, r in old_years.items()
            for code, c in (r.get("ghgProtocolByCategory") or {}).items()
        }
        out.totals_checked += len(old_categories)
        for k in sorted(new_categories.keys() | old_categories.keys(), key=str):
            here, today = new_categories.get(k, Decimal(0)), old_categories.get(k, Decimal(0))
            if not close(here, today):
                out.differences.append(
                    f"yearly {k} ghgProtocolByCategory: {here} here, {today} today"
                )


def _compare_pairs(
    name: str, new: dict[Key, tuple[int, Decimal]], old: dict[Key, tuple[int, Decimal]]
) -> list[str]:
    out = []
    for k in sorted(new.keys() | old.keys(), key=str):
        if k not in old:
            out.append(f"{name} {k}: only here {new[k]}")
        elif k not in new:
            out.append(f"{name} {k}: only today {old[k]}")
        elif new[k][0] != old[k][0] or not close(new[k][1], old[k][1]):
            out.append(
                f"{name} {k}: {new[k][0]} rows {new[k][1]} here, {old[k][0]} rows {old[k][1]} today"
            )
    return out


def _compare_totals(
    name: str, new: dict[Key, engine.Totals], old: dict[Key, Row], fields: dict[str, str]
) -> list[str]:
    out = []
    for k in sorted(new.keys() | old.keys(), key=str):
        row = old.get(k)
        totals = new.get(k, engine.Totals())
        if row is None:
            # A period with no counted rows today has no line; here it would be all zeros.
            if any(getattr(totals, attr) for attr in fields.values()):
                out.append(f"{name} {k}: only here")
            continue
        for file_field, attr in fields.items():
            if file_field not in row:
                continue
            here, today = getattr(totals, attr), Decimal(str(row[file_field]))
            if not close(here, today):
                out.append(f"{name} {k} {file_field}: {here} here, {today} today")
    return out


def _row_differences(table: str, r: Row, new: Entry) -> Iterable[str]:
    protocol = table == "ghg_protocol_entries"
    want_emission = (
        convert.number(r.get("emission")) if protocol else convert.emission(r.get("emission"))
    )
    if not _same_number(new.emission, want_emission):
        yield f"emission {new.emission} here, {r.get('emission')!r} today"
    if (new.month, new.year) != (convert.month(r["entry_month"]), convert.year(r["entry_year"])):
        yield f"period {new.month}/{new.year} here, {r['entry_month']}/{r['entry_year']} today"
    if new.approval_status != (r.get("approval_status") or "review"):
        yield f"approval {new.approval_status} here, {r.get('approval_status')} today"
    if (new.deleted_at is not None) != convert.flag(r.get("is_deleted") or 0):
        yield "deleted state differs"
    if _canonical(new.info) != _canonical(convert.json_value(r.get("info"))):
        yield "info differs"


def _same_number(new: Decimal | None, old: Decimal | None) -> bool:
    """Exact value, no tolerance. numeric keeps the value, not today's spelling (6.79e+147)."""
    return new == old if new is None or old is None else Decimal(new) == Decimal(old)


_NUMBER: Final = "\x00number"
# normalize() rounds to its context's precision; this one keeps every digit an export holds.
_EXACT: Final = Context(prec=1000)


def _numbers_by_value(value: Any) -> Any:
    """jsonb keeps a number's value, not its spelling: 6.79e+147 reads back as plain digits."""
    if isinstance(value, dict):
        return {k: _numbers_by_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_numbers_by_value(v) for v in value]
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        return [_NUMBER, str(Decimal(str(value)).normalize(_EXACT))]
    return value


def _canonical(value: Any) -> str:
    return json.dumps(_numbers_by_value(value), sort_keys=True, default=str)


def read_exceptions(path: Path | None) -> dict[str, list[str]]:
    if path is None:
        return {}
    raw: dict[str, list[str]] = json.loads(path.read_text(encoding="utf-8"))
    return raw
