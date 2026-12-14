# Start here

## Setup

1. Open `D:\esgtech-rebuild` as a new project in a new chat. It already holds the specs (`docs/spec/`), the forms and factors proposal (`docs/proposals/`), the build plan (`docs/build-plan.md`) and the project rules (`AGENTS.md`, which `CLAUDE.md` loads automatically).
2. Create an empty GitHub repository for the new platform. Have its URL ready.
3. Install Docker Desktop. That is enough to run the platform (see `README.md`); uv, Bun and just are optional for the native route.

Reference material on this machine, outside the repository:

| Path | What | Rule |
|---|---|---|
| `D:\esgtech-maindev` | Read-only copy of the old app at `main-dev` d4a35ffd2 | Read to settle spec gaps. Never copy code from it. Never open `.env*` or key files |
| `D:\esgtech-rebuild-golden` | Anonymized golden data from the dev database | Never commit it or copy it into the repository |

## First prompt

Paste this into the new chat:

```
We are starting the ESGtech.ai rebuild in this repository. Read AGENTS.md, docs/build-plan.md, docs/spec/README.md and docs/decision-round.md first.

Part 1: decision round. No code yet.
- Go through every decision in docs/decision-round.md, sections A to F. First check each candidate's current state on the web (latest stable version, maintenance, licence, cost), and update your recommendation if something better exists now.
- Ask me with the question tool, up to 4 questions at a time, in section order. Put your recommendation first, marked "(Recommended)", and give a one-line trade-off for each option. Start by asking whether I want to answer every decision or only the visual ones and those with cost, letting your recommendations stand for the rest.
- Before asking any section A question, build a small preview of the same sample screen (a GHG dashboard card, a few rows of the entry grid and one entry form) in each candidate style, and show it to me side by side. Keep previews in tmp/, which git ignores.
- If you think something on the "Already decided" list is wrong, say so once with evidence. Don't change it without my yes.
- Record the answers: docs/adr/0001-stack.md for what was already decided, then one short ADR per section (context, options, choice, why), and docs/adr/README.md as an index. Update the stack table in AGENTS.md. Show me a one-screen summary and wait for my OK.

Part 2: milestone M0 (Foundation) from docs/build-plan.md, and nothing beyond it, using the choices from part 1:
- git is already initialized with remote origin https://github.com/Nirav-Growlity/esg-intelligence.git (empty, no commits); work on a branch called fea/m0-foundation
- backend/ (Django 5.2 LTS, Django Ninja, uv, Ruff, mypy strict) and frontend/ (React 19, Vite, Bun, TanStack Router/Query, Tailwind 4, plus the libraries chosen in part 1, Orval)
- docker compose with Postgres 18 and the services chosen in part 1, started with one command
- GitHub Actions CI: lint, type checks, pytest with Testcontainers, frontend build, and the AGENTS.md-per-app check
- the operation-layer skeleton (input schema, permission check, dry-run) proved by one trivial operation called from the browser through the generated client
- .env.example with variable names only

Before writing code, show me the folder layout and how the operation layer will work, and wait for my OK. When M0 is done, show me what changed and ask before any commit or push.
```

## After M0

Run one milestone per chat or branch, in the order of `docs/build-plan.md`, with a prompt like:

```
Do milestone M<n> from docs/build-plan.md. Read everything its "Read" line lists first. Behaviour must match the specs exactly (see AGENTS.md). Show me the plan before coding, and ask before any commit or push.
```

Two milestones need output from the old app first:

- **M3** needs B1, the form and factor export.
- **M5** needs B2, the GHG Protocol replay.

Both run from a session in the old repository (`D:\esgtech-main-dev`) against the development database, read-only.
