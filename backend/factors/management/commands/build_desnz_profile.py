"""Generate the first DESNZ flat file mapping profile from the 2025 and 2026 flat files and
today's published DEFRA 2025 and 2026 sets (the committed B1 export, not a database).

A set factor is a target: (question, context, unit) with a `defra_v_1_0` source. Its flat row is
found by value first, because the set holds DESNZ's digits; unit, the kg CO2e total, the other
year's value and the descriptor words then narrow the candidates. A target is mapped only when
exactly one row survives; anything else goes to the review report, never into the profile.
"""

import hashlib
import json
import re
import tempfile
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from factors.desnz import PROFILE_PATH, FlatFile, FlatRow, WorkbookError, read_flat_file
from factors.seed import export_dir
from ghg.legacy_config import load_config, split

YEARS = (2025, 2026)
SOURCE_KEY = "defra_v_1_0"
QUESTIONS = tuple(f"Q{n}" for n in range(1, 20))
DEFAULT_REPORT = Path(tempfile.gettempdir()) / "desnz-profile-report.md"
TOTAL = "kg CO2e"
STOPWORDS = frozenset({"", "null", "na", "the", "and", "of", "to", "from", "with", "per", "for"})


def _words(*texts: str) -> frozenset[str]:
    return frozenset(
        w for t in texts for w in re.split(r"[^a-z0-9]+", t.lower()) if w not in STOPWORDS
    )


def _unit(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower().replace("meters", "metres"))


# Set units whose flat file UOM is spelled differently (normalised forms).
UNIT_ALIASES = {"hotelstay": "roompernight"}


def _uom_compatible(unit_key: str, label: str, uom: str) -> bool:
    # A set unit with no key or label (Q14's `_` placeholder) can't be confirmed, so it never
    # matches: a value coincidence alone would map it to an arbitrary row.
    flat = _unit(uom)
    forms = {_unit(unit_key), _unit(label)} - {""}
    return any(flat in (form, UNIT_ALIASES.get(form)) for form in forms)


@dataclass
class Target:
    question: str
    context: str
    unit: str
    unit_label: str
    values: dict[int, Decimal | None] = field(default_factory=dict)
    words: frozenset[str] = frozenset()

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.question, self.context, self.unit)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def _runs(r: FlatRow) -> frozenset[str]:
    """Slugs of every run of consecutive descriptors: today's context keys are built that way
    ("Liquid fuels" + "Fuel oil" is `liquid_fuels_fuel_oil`)."""
    parts = [p for p in (r.level1, r.level2, r.level3, r.level4, r.column_text) if p]
    return frozenset(
        _slug(" ".join(parts[i:j])) for i in range(len(parts)) for j in range(i + 1, len(parts) + 1)
    )


@dataclass(frozen=True)
class Row:
    id: str
    latest: FlatRow
    values: dict[int, Decimal | None]
    words: frozenset[str]
    runs: frozenset[str]

    @property
    def is_total(self) -> bool:
        return self.latest.ghg_unit == TOTAL

    @property
    def kind(self) -> tuple[str, ...]:
        """What a question's rows share and its items do not (level 3 is the item)."""
        r = self.latest
        return (r.scope, r.level1, r.level2, r.level4, r.column_text)


@dataclass
class Outcome:
    target: Target
    row: Row | None
    candidates: list[Row]
    note: str  # which year's value the candidates came from
    how: str = ""  # the step that left a single row


def _labels(parts_lists: Iterable[Any]) -> dict[str, set[str]]:
    labels: dict[str, set[str]] = defaultdict(set)
    for cl in parts_lists:
        for option in cl.options:
            if isinstance(option, dict) and "value" in option:
                labels[str(option["value"])].add(str(option.get("label", "")))
    return labels


def load_targets(root: Path) -> list[Target]:
    targets: dict[tuple[str, str, str], Target] = {}
    for question in QUESTIONS:
        for year in YEARS:
            parts = split(load_config(root / "defra" / question / f"{year}.json"), year)
            labels = _labels(parts.choice_lists)
            for u in parts.units:
                source = next((s for s in u.sources if s.key == SOURCE_KEY), None)
                if source is None:
                    continue
                key = (question, u.context_key, u.unit_key)
                target = targets.get(key)
                if target is None:
                    texts = [u.context_key]
                    for piece in u.context_key.split("."):
                        texts += labels.get(piece, set())
                    target = Target(question, u.context_key, u.unit_key, u.label)
                    target.words = _words(*texts)
                    targets[key] = target
                target.values[year] = source.factor
    return list(targets.values())


def load_rows(files: dict[int, FlatFile]) -> list[Row]:
    by_year = {year: {r.id: r for r in f.rows} for year, f in files.items()}
    ids = list(dict.fromkeys(i for year in YEARS for i in by_year[year]))
    rows = []
    for row_id in ids:
        versions = [by_year[y][row_id] for y in YEARS if row_id in by_year[y]]
        texts = [
            " ".join((r.level1, r.level2, r.level3, r.level4, r.column_text)) for r in versions
        ]
        values = {y: by_year[y][row_id].factor if row_id in by_year[y] else None for y in YEARS}
        runs = frozenset().union(*(_runs(r) for r in versions))
        rows.append(Row(row_id, versions[-1], values, _words(*texts), runs))
    return rows


def _slug_score(target: Target, row: Row) -> int:
    """Characters of the context key the row's descriptors spell out, as a whole dotted piece
    or as its tail; the longest run wins, so "board" beats "paper" for `..._board_landfill`."""
    score = 0
    for piece in target.context.split("."):
        score += max((len(s) for s in row.runs if piece == s or piece.endswith("_" + s)), default=0)
    return score


class Matcher:
    def __init__(self, rows: list[Row]) -> None:
        self.index: dict[int, dict[Decimal, list[Row]]] = {y: defaultdict(list) for y in YEARS}
        for row in rows:
            for year, value in row.values.items():
                if value is not None:
                    self.index[year][value].append(row)
        # Filled after a first pass: the descriptors each question's clear matches carry, which
        # settles look-alike rows such as a refrigerant's Kyoto-only and total variants.
        self.kinds: dict[str, Counter[tuple[int, str]]] = {}

    def candidates(self, target: Target) -> tuple[list[Row], str]:
        for year in YEARS:
            value = target.values.get(year)
            if value is None:
                continue
            found = [
                r
                for r in self.index[year].get(value, [])
                if _uom_compatible(target.unit, target.unit_label, r.latest.uom)
            ]
            if found:
                return found, str(year)
        return [], ""

    def _kind_score(self, question: str, row: Row) -> int:
        kinds = self.kinds.get(question)
        if not kinds:
            return 0
        return sum(kinds[(i, v)] for i, v in enumerate(row.kind))

    def match(self, target: Target) -> Outcome:
        found, note = self.candidates(target)
        rows = found
        how = "value"
        steps: list[tuple[str, Any]] = [
            ("kg CO2e total", lambda r: int(r.is_total)),
            *(
                (f"{y} value", _same_value(y, value))
                for y in YEARS
                if (value := target.values.get(y)) is not None
            ),
            ("context key", lambda r: _slug_score(target, r)),
            ("words", lambda r: len(r.words & target.words)),
            ("question's rows", lambda r: self._kind_score(target.question, r)),
        ]
        for name, score in steps:
            if len(rows) <= 1:
                break
            rows = _best(rows, score)
            how = name
        row = rows[0] if len(rows) == 1 else None
        return Outcome(target, row, rows if row is None else found, note, how)

    def learn(self, outcomes: list[Outcome]) -> None:
        self.kinds = defaultdict(Counter)
        for o in outcomes:
            if o.row is not None and o.how in (
                "value",
                "kg CO2e total",
                "2025 value",
                "2026 value",
            ):
                for i, v in enumerate(o.row.kind):
                    self.kinds[o.target.question][(i, v)] += 1


def _same_value(year: int, value: Decimal) -> Any:
    return lambda r: int(r.values[year] == value)


def _best(rows: list[Row], score: Any) -> list[Row]:
    """The top scorers; a step that tells no row apart (all zero) keeps them all, so the other
    year's value narrows but a v1.2 revision never empties the list."""
    scores = [score(r) for r in rows]
    top = max(scores)
    return [r for r, s in zip(rows, scores, strict=True) if s == top] if top > 0 else rows


def _describe(row: Row) -> str:
    r = row.latest
    path = " > ".join(p for p in (r.level1, r.level2, r.level3, r.level4, r.column_text) if p)
    values = ", ".join(f"{y}: {row.values[y]}" for y in YEARS)
    return f"`{row.id}` {r.scope} / {path} / {r.uom} / {r.ghg_unit} ({values})"


def _carried(row: Row, year: int, value: Decimal) -> str:
    earlier = [y for y in YEARS if y < year and row.values[y] == value]
    return f"the {earlier[-1]} value" if earlier else ""


def _kind_text(row: Row) -> str:
    return " / ".join(p for p in row.kind if p)


def _closest(target: Target, rows: list[Row]) -> Row | None:
    pool = [
        r
        for r in rows
        if r.is_total and _uom_compatible(target.unit, target.unit_label, r.latest.uom)
    ]
    scored = [(r, _slug_score(target, r)) for r in pool]
    top = max((s for _, s in scored), default=0)
    best = [r for r, s in scored if s == top]
    return best[0] if top > 0 and len(best) == 1 else None


def profile_json(files: dict[int, tuple[FlatFile, str]], outcomes: list[Outcome]) -> str:
    targets: dict[str, list[dict[str, str]]] = defaultdict(list)
    rows: dict[str, Row] = {}
    for o in outcomes:
        if o.row is None:
            continue
        rows[o.row.id] = o.row
        t = o.target
        targets[o.row.id].append(
            {
                "method": "defra",
                "question": t.question,
                "context": t.context,
                "unit": t.unit,
                "unitLabel": t.unit_label,
            }
        )
    order = {q: i for i, q in enumerate(QUESTIONS)}

    for listed in targets.values():
        listed.sort(key=lambda t: (order[t["question"]], t["context"], t["unit"]))

    body = {
        "format": "desnz-flat",
        "generatedFrom": [
            {"year": f.year, "version": f.version, "sha256": digest}
            for f, digest in (files[y] for y in YEARS)
        ],
        "rows": [
            {
                "id": row.id,
                "scope": row.latest.scope,
                "level1": row.latest.level1,
                "level2": row.latest.level2,
                "level3": row.latest.level3,
                "level4": row.latest.level4,
                "columnText": row.latest.column_text,
                "uom": row.latest.uom,
                "ghgUnit": row.latest.ghg_unit,
                "targets": targets[row.id],
            }
            for row in sorted(rows.values(), key=lambda r: _id_order(r.id))
        ],
    }
    return json.dumps(body, indent=2, ensure_ascii=False) + "\n"


def _id_order(row_id: str) -> tuple[Any, ...]:
    return tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in row_id.split("_"))


def report_text(
    files: dict[int, tuple[FlatFile, str]], rows: list[Row], outcomes: list[Outcome]
) -> str:
    lines = ["# DESNZ flat file profile review", ""]
    for year in YEARS:
        f, digest = files[year]
        lines.append(f"- {year} flat file v{f.version}: {len(f.rows)} rows, sha256 `{digest}`")
    matched = [o for o in outcomes if o.row is not None]
    ambiguous = [o for o in outcomes if o.row is None and o.candidates]
    unmatched = [o for o in outcomes if o.row is None and not o.candidates]
    rate = 100 * len(matched) / len(outcomes) if outcomes else 0.0
    lines += [
        "",
        "## Totals",
        "",
        f"- Set factors (question, context, unit with `{SOURCE_KEY}`, 2025 or 2026): "
        f"{len(outcomes)}",
        f"- Matched: {len(matched)} ({rate:.1f}%)",
        f"- Ambiguous: {len(ambiguous)}",
        f"- Unmatched: {len(unmatched)}",
        "",
        "Matched by the step that left a single candidate:",
        "",
        *(f"- {how}: {n}" for how, n in Counter(o.how for o in matched).most_common()),
        "",
        "|Question|Set factors|Matched|Ambiguous|Unmatched|Rate|",
        "|---|---|---|---|---|---|",
    ]
    for q in QUESTIONS:
        mine = [o for o in outcomes if o.target.question == q]
        if not mine:
            lines.append(f"|{q}|0|0|0|0|n/a|")
            continue
        m = sum(o.row is not None for o in mine)
        a = sum(o.row is None and bool(o.candidates) for o in mine)
        lines.append(f"|{q}|{len(mine)}|{m}|{a}|{len(mine) - m - a}|{100 * m / len(mine):.1f}%|")

    lines += ["", f"## Unmatched ({len(unmatched)})", ""]
    lines.append("Closest row: the kg CO2e total in the same unit that spells most of the context")
    lines.append("key, for review only; it is not in the profile.")
    lines += ["", "|Question|Context|Unit|2025|2026|Closest row|", "|---|---|---|---|---|---|"]
    for o in unmatched:
        t = o.target
        v = [str(t.values.get(y, "absent")) for y in YEARS]
        near = _closest(t, rows)
        hint = _describe(near) if near is not None else ""
        lines.append(f"|{t.question}|`{t.context}`|`{t.unit}`|{v[0]}|{v[1]}|{hint}|")

    lines += ["", f"## Ambiguous ({len(ambiguous)})", ""]
    for o in ambiguous:
        t = o.target
        both = ", ".join(f"{y}: {t.values.get(y, 'absent')}" for y in YEARS)
        lines.append(f"- {t.question} `{t.context}` / `{t.unit}` ({both}), by the {o.note} value:")
        lines += [f"  - {_describe(r)}" for r in o.candidates]

    preferred: Counter[tuple[str, str, str]] = Counter()
    for o in matched:
        if o.row is not None and o.how in ("words", "question's rows"):
            others = sorted({_kind_text(r) for r in o.candidates if r.kind != o.row.kind})
            preferred[(o.target.question, _kind_text(o.row), "; ".join(others))] += 1
    lines += [
        "",
        f"## Chosen over look-alike rows with the same value ({sum(preferred.values())})",
        "",
        "Settled by descriptor words or by the rows the question's clear matches use.",
        "",
        "|Question|Chosen|Over|Set factors|",
        "|---|---|---|---|",
    ]
    lines += [f"|{q}|{chosen}|{over}|{n}|" for (q, chosen, over), n in sorted(preferred.items())]

    differs = [
        f"|{o.target.question}|`{o.target.context}`|`{o.target.unit}`|{y}|{value}|"
        f"{o.row.values[y]}|`{o.row.id}`|{_carried(o.row, y, value)}|"
        for o in matched
        if o.row is not None
        for y in YEARS
        if (value := o.target.values.get(y)) is not None and o.row.values[y] != value
    ]
    lines += ["", f"## Set value differs from the matched row's value ({len(differs)})", ""]
    lines.append(
        "Either the set kept an earlier year's value, or DESNZ revised the row (2026 v1.2)."
    )
    lines += [
        "",
        "|Question|Context|Unit|Year|Set|Flat file|Row|Set holds|",
        "|---|---|---|---|---|---|---|---|",
    ]
    lines += differs

    mapped = {o.row.id for o in matched if o.row is not None}
    by_level: Counter[tuple[str, str]] = Counter(
        (r.latest.scope, r.latest.level1) for r in rows if r.id not in mapped
    )
    totals_unmapped = sum(1 for r in rows if r.id not in mapped and r.is_total)
    lines += [
        "",
        f"## DESNZ rows mapped to nothing ({len(rows) - len(mapped)} of {len(rows)}; "
        f"{totals_unmapped} of them kg CO2e totals)",
        "",
        "|Scope|Level 1|Rows|",
        "|---|---|---|",
    ]
    lines += [f"|{s}|{lvl}|{n}|" for (s, lvl), n in sorted(by_level.items())]

    shared = Counter(o.row.id for o in matched if o.row is not None)
    many = [(row_id, n) for row_id, n in shared.most_common() if n > 1]
    lines += ["", f"## Rows feeding more than one set factor ({len(many)})", ""]
    lines += [f"- `{row_id}`: {n}" for row_id, n in many[:50]]
    if len(many) > 50:
        lines.append(f"- ... and {len(many) - 50} more")
    return "\n".join(lines) + "\n"


def _read(path: Path) -> tuple[FlatFile, str]:
    data = path.read_bytes()
    try:
        return read_flat_file(data), hashlib.sha256(data).hexdigest()
    except WorkbookError as error:
        raise CommandError(f"{path}: {error.message}") from error


def build(
    flat: list[Path], export: Path
) -> tuple[dict[int, tuple[FlatFile, str]], list[Row], list[Outcome]]:
    files: dict[int, tuple[FlatFile, str]] = {}
    for path in flat:
        f, digest = _read(path)
        files[f.year] = (f, digest)
    if sorted(files) != list(YEARS):
        raise CommandError(f"Expected flat files for {YEARS}, got {sorted(files)}")
    rows = load_rows({y: files[y][0] for y in YEARS})
    targets = load_targets(export)
    matcher = Matcher(rows)
    first = [matcher.match(t) for t in targets]
    matcher.learn(first)
    return files, rows, [matcher.match(t) for t in targets]


class Command(BaseCommand):
    help = "Generate the DESNZ flat file mapping profile from the 2025 and 2026 flat files."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("flat_2025", type=Path)
        parser.add_argument("flat_2026", type=Path)
        parser.add_argument("--export", type=Path, help="B1 export folder (default: the seed)")
        parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
        parser.add_argument("--out", type=Path, default=PROFILE_PATH)

    def handle(self, *args: Any, **options: Any) -> None:
        export: Path = options["export"] or export_dir()
        files, rows, outcomes = build([options["flat_2025"], options["flat_2026"]], export)
        out: Path = options["out"]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(profile_json(files, outcomes), encoding="utf-8", newline="\n")
        report: Path = options["report"]
        report.write_text(report_text(files, rows, outcomes), encoding="utf-8", newline="\n")
        matched = sum(o.row is not None for o in outcomes)
        self.stdout.write(
            f"Matched {matched} of {len(outcomes)} set factors; profile {out}, report {report}"
        )
