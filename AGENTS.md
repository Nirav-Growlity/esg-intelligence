# ESGtech.ai platform (rebuild)

Ground-up rebuild of ESGtech.ai, a multi-tenant SaaS for carbon accounting. The current app (Next.js + MySQL) is described in `docs/spec/`. This repository builds its replacement.

## First release

GHG emissions only: Scope 1, 2 and 3, with both Scope 3 methods, DEFRA (Q1–Q19) and GHG Protocol (C1–C15). Release boundary and defaults: `docs/spec/v1-ghg-decisions.md`. Build order: `docs/build-plan.md`. Other modules (ESG, BRSR, KPI, decarbonisation, materiality, suppliers) come later, one at a time.

## The rule that overrides everything else

**Behaviour stays the same as the current platform.** Calculations, totals, factor selection, rounding, stored values and business rules work exactly as the specs describe, including items the specs mark FIX or DECIDE. Don't ask the owner behaviour questions and don't "improve" a rule. Where today's app behaves two ways, the default table in `docs/spec/v1-ghg-decisions.md` says which one wins.

Four deliberate exceptions:

1. **Security problems are not carried over.** `docs/spec/security-findings.md` lists them. Build the secure version.
2. **Crashes, hangs and wrong messages get fixed** when the fix changes no number and no rule.
3. **Form definitions and emission factors get new storage**, per `docs/proposals/question-and-factor-data.md`. Results must stay bit-identical.
4. **Changes the owner has decided, recorded in an ADR that says what it overrides.** The ADR wins over the spec for exactly that behaviour, and nothing else. ADR 0010 (sign-in, invitations, sessions) is the first.

## Reading the specs

- Start at `docs/spec/README.md`. Read the `_platform/` documents and the module spec before building a module, including its **Edge cases and quirks**.
- Specs cite `path:line` in the old app at `main-dev` commit d4a35ffd2. A read-only copy is at `D:\esgtech-maindev`. Use it only to settle a gap or ambiguity in a spec. Rebuild the behaviour, never port the code. Never open `.env*`, `*key*.json` or credential files there.
- If a spec and the old code disagree, the code is the truth. Note the correction in the spec's `reviews/` file.
- `docs/spec/catalog/` has the field-level definition of every question and form year.

## Stack

| Layer | Choice |
|---|---|
| Backend | Python 3.15, Django 6.1 (6.2 LTS when it ships), Django Ninja (OpenAPI from Pydantic), uv, Ruff, mypy strict with django-stubs, pydantic-settings, structlog + django-structlog, Granian, WhiteNoise, python-calamine (reading uploaded spreadsheets), Pillow (logo images, ADR 0024), argon2-cffi (password hashes) and bcrypt (today's hashes at import, ADR 0026) |
| Migrations | django-linear-migrations, django-migration-linter; workflow in `docs/adr/0008-migration-workflow.md` |
| API conventions | `/api/v1`, errors as RFC 9457 problem+json, UUIDv7 primary keys (Postgres `uuidv7()`) |
| Jobs | Procrastinate (Postgres queue and cron, no Redis) |
| Database | PostgreSQL 18, Row-Level Security on `org_id` |
| Auth | django-allauth headless with session cookies (password, MFA, later OIDC/SAML), allauth's OAuth/OIDC provider for agent tokens (ADR 0025) |
| Numbers | `Decimal` everywhere in calculations, never `float`, except the per-row step in `ghg/calc/jsnum.py` that reproduces today's stored values (ADR 0016); displayed per user locale with `Intl.NumberFormat` |
| Translations | ICU JSON message files shared by both sides: use-intl in the frontend, icu-messageformat in Django |
| Frontend | React 19, Vite, Bun, TanStack Router/Query/Table v9 (no TanStack Start), shadcn/ui on Base UI (UI SDK `@ui-sdk/react` for the M10 agent screens only, ADR 0025), Tailwind 4, Inter (`@fontsource-variable/inter`, ADR 0023), lucide icons, react-hook-form + Zod, Zustand, date-fns, Uppy, SheetJS CE (any spreadsheet in the browser, ADRs 0017 and 0040), airport-data-js 2.0.0 (flight search and distance, ADR 0018), sonner, ECharts, Streamdown (the assistant's answers, ADR 0038), Motion + GSAP (tw-animate-css for simple cases), API client generated from OpenAPI by Orval |
| Frontend tooling | ESLint + Prettier, Vitest + Testing Library |
| Services | Gotenberg (PDF), ZeptoMail over SMTP (Mailpit locally), Cloudflare R2 (RustFS locally), Sentry |
| Reports | XlsxWriter (Excel), python-pptx (PowerPoint), python-docx (Word, native charts via python-pptx), httpx (Gotenberg), boto3 (R2), Anthropic SDK for report text and OpenAI SDK for the cover image (ADRs 0020 to 0022) |
| Tests | pytest + pytest-django, Testcontainers (real Postgres), Hypothesis for calculations, Playwright end to end |
| Delivery | One production Docker image (SPA served by Django), `docker compose up` for the full local stack, `compose.prod.yml` for hosting, GitHub Actions, just, lefthook, Renovate |

Don't add a library outside this table without asking. The reasons behind each choice are in `docs/adr/`.

## Choices that aren't settled yet

When the work needs a choice that neither this file nor `docs/adr/` settles (a library, a pattern, a UX convention, a paid service), stop and ask the owner. Give the options, a recommendation, and a one-line trade-off for each. Check the candidates' current state on the web first. For anything visual, show a preview before asking. Record the answer as an ADR in `docs/adr/` and update the stack table above if it changes. Never ask behaviour questions; the specs settle those.

## Layout

```
backend/          Django project
  config/         settings, urls, asgi
  <app>/          one Django app per module: accounts, orgs, sites, ghg, factors, approvals, reports, audit, ...
  ghg/forms/      form structure files, one per question per real version (see the proposal, section 5.1)
frontend/         Vite app
docs/spec/        behaviour specs of the current app (read-only reference, fix errors in place)
docs/proposals/   design proposals
docs/build-plan.md
```

Each Django app has its own `AGENTS.md` once it holds code: what it owns, its operations, its invariants. CI fails if an app has no `AGENTS.md`.

## Non-negotiables

- **Tenant isolation in three layers.** Every org-scoped table has `org_id` and an RLS policy. Every query goes through an org-scoped manager. Every operation checks permission. A test proves cross-org reads return nothing for every org-scoped table.
- **One operation layer.** Each write (create entry, submit for approval, lock site, ...) is one typed operation with an input schema, a permission check and a dry-run mode that returns the result without saving. The API, the frontend and AI agents all call the same operations.
- **Platform AI agents never write directly.** An agent's write becomes a pending action that a person confirms. This is enforced on the server: agent tokens can't call write operations. (This is about the product's agents, not about you.)
- **Audit.** Every write records actor, actor type (user or agent), org and before/after, in an append-only table enforced by a database trigger.
- **Entries snapshot their factor.** An entry stores the factor value, unit, source and factor-set reference it was calculated with. Publishing new factors never changes a saved entry.
- **No secrets in the repo.** Config comes from environment variables. Document variable names, never values.

## Proving it matches the old app

- **Golden data** is at `D:\esgtech-rebuild-golden` (anonymized entries from the dev database, recomputed emissions, report totals). It must never be committed or copied into this repository. Its README explains every file. Read the path from the `GOLDEN_DIR` environment variable. Golden tests skip when it is unset, so CI runs on made-up fixtures only.
- A calculation is done when every golden Q1–Q19 entry that matched in the old app matches in the new one: 26,389 rows, with zero new differences. The known exceptions are listed in the golden README (the Q12 taxi row, two float-noise rows, 34 unverified).
- Totals are done when the golden detail, monthly and yearly files match.

## Heavy checks

Heavy means a full pytest, Vitest, ESLint, mypy or `tsc` run, Playwright, or a Docker build. On a 16 GB machine, overlapping ones run out of memory: Vitest fails to start its workers and healthy tests time out.

- Read the free RAM before starting one. Below 3 GB, run them one at a time, counting those of subagents and other worktrees.
- While editing, run the tests of what you changed. Run the full set on the final diff, once: a subagent's full run on that same diff counts.
- Start a long run in the background and let its completion wake you, in place of a `sleep` loop.
- When a test times out in a full run, rerun its file alone and report both results.
- Once a worktree's branch is merged, remove it with plain `git worktree remove`, which refuses when work is uncommitted. Each one holds its own `.venv` and `node_modules`.

## Code style

- Write what the task needs now. No speculative config, layers, or helpers for one-time use.
- Comments explain why, never what.
- No help text in the UI: titles, labels, buttons and empty/error messages only.
- Names: snake_case in Python and the database, camelCase in TypeScript, PascalCase for components and types.

## Quick calls

- **Search tracked files:** the Grep tool or `git grep --untracked`. `grep -r` reads `.venv`, `node_modules` and the worktrees before a `grep -v` can filter them (12 s against 1.5 s).
- **Send quick calls before a slow one, or in their own message.** Calls in one message queue, so a file read sent behind a test suite waits for the suite.

## Git

- Work on a branch, never on `main`.
- Never commit or push without the owner's explicit approval for that commit or push. Finish the change, show what changed, then ask.
- Suggest a commit message in the form `type(scope): summary`.

## Finishing a milestone

When a milestone from `docs/build-plan.md` is done and the owner has approved its commit, end with a ready-to-paste prompt for the next milestone, for the owner to use in a new chat. The prompt names the milestone, its "Read" list, any bridge task it needs (B1 before M3, B2 before M5), and the open items carried forward in `docs/adr/README.md`. It also asks for the plan before coding and for approval before any commit or push.
