"""Fails when a Django app under backend/ has no AGENTS.md (AGENTS.md, "Layout")."""

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"


def main() -> int:
    apps = sorted(p.parent for p in BACKEND.glob("*/apps.py"))
    missing = [app.name for app in apps if not (app / "AGENTS.md").is_file()]
    for name in missing:
        print(f"backend/{name}/ is a Django app without an AGENTS.md")
    print(f"Checked {len(apps)} apps, {len(missing)} missing AGENTS.md.")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
