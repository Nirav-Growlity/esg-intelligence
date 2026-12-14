# 0001 Base stack

- Status: accepted
- Date: 2026-12-12
- Decided by: owner, before the decision round
- Amended: 2026-12-14, Python 3.15 and Django 6.1 (owner: "use the latest stuff and versions")

## Context

The stack in `AGENTS.md` was set before the decision round. The round re-checked each item on the web (latest stable version, maintenance, licence) and raised one real problem.

## Decision

| Layer | Choice | Version checked 2026-12-12 | Note |
|---|---|---|---|
| Language | **Python 3.15** | 3.15.x | First moved from 3.13 to 3.14 with the owner's yes (3.13 left bug-fix support on 2026-10-01), then to 3.15 on 2026-12-14 when the owner asked for the latest versions. Every backend dependency installs and passes the tests on 3.15. 3.15 needs Django 6.1; Django 5.2 stops at 3.14. |
| Web framework | **Django 6.1** | 6.1.4 | Moved from 5.2 LTS on 2026-12-14 with the owner's yes. 6.1 gets security fixes until about December 2027, so move to 6.2 LTS (due April 2027) when it ships. Renovate asks before any Django minor. django-oauth-toolkit 3.4.2 doesn't list 6.1 yet; re-check at M10. |
| API | Django Ninja | 1.8.0 | Supports Django up to 6.1 and Pydantic 2. |
| Database | PostgreSQL 18, Row-Level Security on `org_id` | 18.7 | Supported until 2030-11. Kept on 2026-12-14: PostgreSQL 19.0 has had no bug-fix release yet, and a major move later needs a dump and restore. |
| Jobs | Procrastinate | 3.12.0 | |
| Auth | django-allauth (headless) | 65.23.1 | Re-confirmed in ADR 0005 (D2) against WorkOS and Clerk. |
| Agent tokens | django-oauth-toolkit | 3.4.2 | allauth's own OAuth/OIDC provider gained DCR and CIMD in 2026. Re-check at M10 whether it makes this package redundant. |
| Numbers | `Decimal` in all calculations | | |
| Tooling | uv, Ruff, mypy strict with django-stubs | uv 0.13, Ruff 0.17, mypy 2.4 | django-stubs 6.1.3 matches Django 6.1 and passes mypy strict. |
| Frontend | React 19, Vite, Bun, TanStack Router, Query and Table (no TanStack Start), Tailwind 4, Orval | Vite 8.4 (Rolldown), Bun 1.4, Router 1.171, Query 5.108, Table 9.3, Orval 8.53 | Vite 8 uses Rolldown and Oxc by default. TanStack Table v9 changed the API (`useTable`), so start on v9. |
| Tests | pytest + pytest-django, Testcontainers, Hypothesis, Playwright | Testcontainers 4.15, Hypothesis 6.173, Playwright 1.66 | |
| Delivery | Docker, docker compose, GitHub Actions | | |

## Why

These choices were made before the round. The web check found no abandonment, licence change or incompatibility, apart from Python 3.13's end of bug fixes, so Python moved to 3.14. Before the first commit the owner asked for the latest versions, which moved Python to 3.15 and Django to 6.1. The version notes above are what M0 builds against.
