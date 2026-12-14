import re
from pathlib import Path

SPEC = Path("D:/esgtech-rebuild/docs/spec")
SKIP = {"inventory", "progress", "README", "open-questions", "security-findings", "question-catalog"}


def anchor(heading):
    return re.sub(r"[^a-z0-9 -]", "", heading.lower()).strip().replace(" ", "-")


def sections(text):
    out, name, buf = {}, None, []
    for line in text.splitlines():
        if line.startswith("## "):
            if name:
                out[name] = buf
            name, buf = line[3:].strip(), []
        elif name:
            buf.append(line)
    if name:
        out[name] = buf
    return out


def items(lines):
    """Bullets, numbered items and table rows; continuation lines join the previous item."""
    found = []
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cells if c) or cells[0].lower() in {"#", "behaviour", "behavior", "issue", "item", "question"}:
                continue
            if re.fullmatch(r"[A-Z]?\d+", cells[0]):
                cells = cells[1:]
            found.append(" | ".join(c for c in cells if c))
        elif re.match(r"^([-*]|\d+[.)])\s", s):
            found.append(re.sub(r"^([-*]|\d+[.)])\s+", "", s))
        elif found:
            found[-1] += " " + s
    return found


def collect(path, rel):
    secs = sections(path.read_text("utf-8-sig"))
    edge = next((k for k in secs if k.lower().startswith("edge cases")), None)
    openq = next((k for k in secs if k.lower().startswith("open questions")), None)
    decide = [i for i in items(secs[edge]) if "DECIDE" in i] if edge else []
    questions = items(secs[openq]) if openq else []
    if rel.startswith("_platform/"):
        relink = lambda s: re.sub(r"\]\((?!\.\./|https?:|#)([^)]+)\)", r"](_platform/\1)", s).replace("](../", "](")
        decide, questions = [relink(i) for i in decide], [relink(i) for i in questions]
    return [(rel, edge, decide), (rel, openq, questions)]


def main():
    files = sorted(p for p in SPEC.glob("*.md") if p.stem not in SKIP)
    files += sorted((SPEC / "_platform").glob("*.md"))
    files.append(SPEC / "question-catalog.md")
    out = ["# Open questions and decisions", ""]
    total_q = total_d = 0
    body = []
    for f in files:
        rel = f.relative_to(SPEC).as_posix()
        groups = [g for g in collect(f, rel) if g[2]]
        if not groups:
            continue
        body += [f"## {rel[:-3]}", ""]
        for _, heading, entries in groups:
            kind = "Decide" if heading.lower().startswith("edge") else "Open questions"
            body.append(f"### {kind} ([{rel}#{anchor(heading)}]({rel}#{anchor(heading)}))")
            body.append("")
            for n, e in enumerate(entries, 1):
                body.append(f"{n}. {e}")
            body.append("")
            if kind == "Decide":
                total_d += len(entries)
            else:
                total_q += len(entries)
    out += [f"{total_q} open questions and {total_d} DECIDE items, collected from every spec. Each heading links to the section it came from. Answers belong in the source spec; rerun `tools/openQuestions.py` to refresh this file.", ""]
    (SPEC / "open-questions.md").write_text("\n".join(out + body), "utf-8")
    print(total_q, total_d)


main()
