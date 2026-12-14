"""Migration workflow from ADR 0008. Run through `just mig-*` (inside backend/'s virtualenv).

A migration is a draft until it exists at the latest `v*` tag; released migrations are immutable.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
MIGRATION_FILE = re.compile(r"^\d{4}_\w+\.py$")
HAND_WRITTEN = re.compile(r"\b(RunPython|RunSQL)\b")


def git(*args: str, may_fail: bool = False) -> str:
    # A silent failure would make every migration look like a draft, and drop would then
    # delete a released one; so only expected misses (no tag yet, path absent at a tag) pass.
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    if done.returncode and not may_fail:
        sys.exit(f"git {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout.strip() if done.returncode == 0 else ""


def manage(*args: str) -> None:
    # Schema changes need the owner role; the app role (DATABASE_URL) can't alter tables.
    env = {**os.environ, "DATABASE_URL": os.environ.get("MIGRATE_DATABASE_URL", "")}
    if not env["DATABASE_URL"]:
        sys.exit("MIGRATE_DATABASE_URL is not set (dev.env sets it for just).")
    subprocess.run([sys.executable, "manage.py", *args], cwd=BACKEND, env=env, check=True)


def latest_tag() -> str | None:
    git("rev-parse", "--git-dir")  # outside a repository nothing could be called released
    return git("describe", "--tags", "--abbrev=0", "--match", "v*", may_fail=True) or None


def migration_apps() -> list[str]:
    return sorted(
        p.parent.name for p in BACKEND.glob("*/migrations") if (p / "__init__.py").exists()
    )


def migrations_of(app: str) -> list[str]:
    folder = BACKEND / app / "migrations"
    return sorted(p.stem for p in folder.glob("*.py") if MIGRATION_FILE.match(p.name))


def released_of(app: str, tag: str | None) -> set[str]:
    if tag is None:
        return set()
    listing = git("ls-tree", "--name-only", f"{tag}:backend/{app}/migrations", may_fail=True)
    return {Path(n).stem for n in listing.splitlines() if MIGRATION_FILE.match(n)}


def set_max_migration(app: str, name: str | None) -> None:
    max_file = BACKEND / app / "migrations" / "max_migration.txt"
    if name is None:
        max_file.unlink(missing_ok=True)
    else:
        max_file.write_text(name + "\n", newline="\n")


def depends_on(app: str, names: list[str]) -> list[str]:
    """Other apps' migrations that name one of `names` as a dependency."""
    wanted = [re.compile(rf"""\(\s*["']{app}["']\s*,\s*["']{name}["']\s*\)""") for name in names]
    found = []
    for other in migration_apps():
        if other == app:
            continue
        for name in migrations_of(other):
            text = (BACKEND / other / "migrations" / f"{name}.py").read_text()
            if any(pattern.search(text) for pattern in wanted):
                found.append(f"{other}.{name}")
    return found


def cmd_migrate(args: argparse.Namespace) -> None:
    manage("migrate", *args.target)


def cmd_new(args: argparse.Namespace) -> None:
    manage("makemigrations", args.app, "--name", args.name)


def cmd_drop(args: argparse.Namespace) -> None:
    names = migrations_of(args.app)
    if not names or names[-1] != args.migration:
        latest = names[-1] if names else "none"
        sys.exit(f"Only the latest migration of {args.app} ({latest}) can be dropped.")
    if args.migration in released_of(args.app, latest_tag()):
        sys.exit(f"{args.app}.{args.migration} is released; write a new migration instead.")
    previous = names[-2] if len(names) > 1 else None
    manage("migrate", args.app, previous or "zero")
    (BACKEND / args.app / "migrations" / f"{args.migration}.py").unlink()
    set_max_migration(args.app, previous)
    print(f"Dropped {args.app}.{args.migration}.")


def cmd_redo(args: argparse.Namespace) -> None:
    tag = latest_tag()
    for app in args.apps or migration_apps():
        names = migrations_of(app)
        released = released_of(app, tag)
        drafts = [n for n in names if n not in released]
        if len(drafts) < 2:
            continue
        folder = BACKEND / app / "migrations"
        hand_written = [n for n in drafts if HAND_WRITTEN.search((folder / f"{n}.py").read_text())]
        if hand_written:
            listed = ", ".join(hand_written)
            print(f"Skipped {app}: merge these hand-written drafts by hand: {listed}")
            continue
        dependents = depends_on(app, drafts)
        if dependents:
            listed = ", ".join(dependents)
            print(f"Skipped {app}: other apps' migrations depend on its drafts: {listed}")
            continue
        base = max(released) if released else None
        manage("migrate", app, base or "zero")
        for name in drafts:
            (folder / f"{name}.py").unlink()
        set_max_migration(app, base)
        manage("makemigrations", app, "--name", args.name)
        manage("migrate", app)
        print(f"Collapsed {len(drafts)} drafts of {app} into one.")


def cmd_rebase(args: argparse.Namespace) -> None:
    manage("rebase_migration", args.app)


def cmd_rollback(args: argparse.Namespace) -> None:
    # A mistyped tag must stop here; otherwise every app would look absent and go to zero.
    git("rev-parse", "--verify", "--quiet", f"{args.tag}^{{commit}}")
    for app in reversed(migration_apps()):
        max_file = f"{args.tag}:backend/{app}/migrations/max_migration.txt"
        target = git("show", max_file, may_fail=True) or "zero"
        manage("migrate", app, target)
    print(f"Database migrated back to {args.tag}.")


def cmd_check_released(args: argparse.Namespace) -> None:
    tag = latest_tag()
    if tag is None:
        print("No release tag yet; every migration is a draft.")
        return
    # --staged compares the index (what is about to be committed); otherwise HEAD (CI).
    against = ["--cached", tag] if args.staged else [tag, "HEAD"]
    changed = git("diff", "--name-status", *against, "--", "backend/*/migrations/*.py")
    broken = [
        line
        for line in changed.splitlines()
        if line[:1] in {"M", "D", "R"} and MIGRATION_FILE.match(Path(line.split()[1]).name)
    ]
    for line in broken:
        print(f"Released migration changed since {tag}: {line}")
    for app in migration_apps():
        drafts = [n for n in migrations_of(app) if n not in released_of(app, tag)]
        if len(drafts) > 1:
            print(f"warning: {app} has {len(drafts)} drafts; run `just mig-redo {app}` to collapse")
    if broken:
        sys.exit(1)
    print(f"Released migrations unchanged since {tag}.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="migrations")
    sub = parser.add_subparsers(required=True)

    migrate = sub.add_parser("migrate", help="migrate as the owner role")
    migrate.add_argument("target", nargs="*", help="optional app and migration")
    migrate.set_defaults(run=cmd_migrate)

    new = sub.add_parser("new", help="makemigrations with a required name")
    new.add_argument("app")
    new.add_argument("name")
    new.set_defaults(run=cmd_new)

    drop = sub.add_parser("drop", help="unapply and delete an app's latest draft migration")
    drop.add_argument("app")
    drop.add_argument("migration")
    drop.set_defaults(run=cmd_drop)

    redo = sub.add_parser("redo", help="collapse each app's drafts into one migration")
    redo.add_argument("apps", nargs="*")
    redo.add_argument("--name", default="release_changes")
    redo.set_defaults(run=cmd_redo)

    rebase = sub.add_parser("rebase", help="move your draft after the one merged from main")
    rebase.add_argument("app")
    rebase.set_defaults(run=cmd_rebase)

    rollback = sub.add_parser("rollback", help="migrate every app back to a release tag")
    rollback.add_argument("tag")
    rollback.set_defaults(run=cmd_rollback)

    check = sub.add_parser("check-released", help="CI: released migrations are unchanged")
    check.add_argument("--staged", action="store_true", help="check the index (pre-commit)")
    check.set_defaults(run=cmd_check_released)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
