import html
import json
import re
from pathlib import Path

SPEC = Path(__file__).resolve().parents[1]
SOURCE = SPEC / "v1-ghg-decisions.md"
OUT = SPEC / "v1-ghg-decisions.html"


def links(text):
    return [{"label": m.group(1), "href": m.group(2)} for m in re.finditer(r"\[([^\]]+)\]\(([^)]+)\)", text)]


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)


def field(body, label, labels):
    others = "|".join(l for l in labels if l != label)
    m = re.search(rf"(?:^|\s|-\s){label}:\s*(.+?)(?=\s(?:-\s)?(?:{others}):|$)", body, re.S)
    return m.group(1).strip().rstrip(".").strip() if m else ""


def options(text):
    if not text:
        return []
    parts = re.split(r"\(([a-z])\)\s*", text)
    if len(parts) > 2:
        return [{"key": parts[i], "text": parts[i + 1].strip().rstrip(";,").strip()} for i in range(1, len(parts) - 1, 2)]
    return [{"key": chr(97 + i), "text": p.strip()} for i, p in enumerate(text.split(" / "))]


def parse():
    text = SOURCE.read_text("utf-8-sig")
    tiers = {"A": text.split("## A. Blocks the build")[1].split("## B. Before launch")[0],
             "B": text.split("## B. Before launch")[1].split("## C. Can wait")[0]}
    labels = ["Now", "Options", "Recommend", "Links"]
    items = []
    for tier, block in tiers.items():
        group = ""
        for chunk in re.split(r"\n(?=### |\*\*[AB]\d+\. )", block):
            if chunk.startswith("### "):
                group = chunk[4:].split("\n", 1)[0].strip()
                chunk = chunk.split("\n", 1)[1] if "\n" in chunk else ""
            m = re.match(r"\*\*([AB]\d+)\. (.+?)\*\*\s*(.*)", chunk.strip(), re.S)
            if not m:
                continue
            body = " ".join(m.group(3).split())
            sub = re.search(r"Options, per sub-question:\s*(.+?)\s-\sRecommend:", body)
            if sub:
                rec = field(body, "Recommend", labels)
                recs = dict(re.findall(r"\((\d)\)\s*([^;]+)", rec))
                for n, q in re.findall(r"\((\d)\)\s*([^;]+)", sub.group(1)):
                    title, _, choices = q.rpartition(": ") if ": " in q else (f"part {n}", "", q)
                    items.append({
                        "id": f"{m.group(1)}.{n}", "tier": tier, "group": group, "title": f"{m.group(2).rstrip('.')}: {title.strip()}",
                        "now": inline(field(body, "Now", labels)),
                        "options": [{"key": o["key"], "text": inline(o["text"])} for o in options(choices.strip().rstrip("."))],
                        "recommend": inline(recs.get(n, "").strip().rstrip(".")),
                        "links": links(field(body, "Links", labels)),
                    })
                continue
            opts = options(field(body, "Options", labels))
            security = group.startswith("Security")
            if security:
                opts = [{"key": "confirmed", "text": "Confirmed: don't carry this over"}, {"key": "differ", "text": "Differ (explain in the note)"}]
            items.append({
                "id": m.group(1), "tier": tier, "group": group, "title": m.group(2),
                "now": inline(field(body, "Now", labels)),
                "options": [{"key": o["key"], "text": inline(o["text"])} for o in opts],
                "recommend": inline(field(body, "Recommend", labels)),
                "links": links(field(body, "Links", labels)),
            })
    c_block = text.split("## C. Can wait")[1].split("## Left out")[0]
    for m in re.finditer(r"^(\d+)\. (.+)$", c_block, re.M):
        line = m.group(2)
        items.append({"id": "C" + m.group(1), "tier": "C", "group": "", "title": inline(re.sub(r"\s*\[[^\]]+\]\([^)]+\)(,\s*)?", "", line).strip()),
                      "now": "", "options": [], "recommend": "", "links": links(line)})
    return items


items = parse()
template = (SPEC / "tools" / "decisions-template.html").read_text("utf-8")
OUT.write_text(template.replace("/*ITEMS*/[]", json.dumps(items, ensure_ascii=False)), "utf-8")
print({t: sum(i["tier"] == t for i in items) for t in "ABC"}, "without options:", [i["id"] for i in items if i["tier"] != "C" and not i["options"]])
