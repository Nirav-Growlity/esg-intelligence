# Decision round

Technical, tooling and look-and-feel choices to settle with the owner before M0 starts. Behaviour is not on this list: the specs and `docs/spec/v1-ghg-decisions.md` settle it, and the owner is not asked behaviour questions.

The "Starting point" column is a suggestion written in December 2026. Check each candidate's current state (latest stable version, maintenance, licence, cost) on the web before recommending it, and change the recommendation if something better or safer exists now.

## Already decided (don't reopen)

Python 3.13, Django 5.2 LTS, Django Ninja, PostgreSQL 18 with RLS, Procrastinate, django-allauth, django-oauth-toolkit, `Decimal` for calculations, React 19, Vite, Bun, TanStack Router/Query/Table (no TanStack Start), Tailwind 4, Orval, pytest + Testcontainers + Hypothesis, Playwright, Docker, GitHub Actions, uv, Ruff, mypy strict.

If research shows one of these is a real problem, raise it once with the evidence. Don't change it without a yes.

## A. Look and feel (show previews before asking)

| # | Decision | Candidates | Starting point |
|---|---|---|---|
| A1 | Visual direction | Close to today's app / same brand, refreshed / new design | Same brand, refreshed |
| A2 | Component library | shadcn/ui on Radix / shadcn/ui on Base UI / Mantine / Ant Design / HeroUI | shadcn/ui (pick the primitive base after checking current state) |
| A3 | Brand: primary colour, font, corner radius, density | Today's colours vs new; Inter / Geist / IBM Plex Sans; compact vs roomy | Today's brand colour, compact density for data screens |
| A4 | Dark mode | From day one / later | From day one |
| A5 | Icons | lucide / Phosphor / Tabler | lucide |
| A6 | Charts | ECharts / Recharts / Nivo / visx | ECharts (handles large series, exports images for reports) |
| A7 | Motion | Motion library / CSS only | CSS only, add a library only when a screen needs it |

## B. Data entry

| # | Decision | Candidates | Starting point |
|---|---|---|---|
| B1 | Bulk entry grid | AG Grid Community / TanStack Table with editable cells / Glide Data Grid / Handsontable (paid) | AG Grid Community |
| B2 | Forms | react-hook-form + Zod / TanStack Form | react-hook-form + Zod |
| B3 | Rendering question forms from the forms API | Own renderer on top of B2 / RJSF / JSON Forms | Own renderer |
| B4 | Dates and financial years | date-fns / Day.js / Temporal polyfill | date-fns |
| B5 | Number display | Indian grouping (12,34,567) / international (1,234,567) / per user locale | Per user locale |
| B6 | File upload UI | Plain input with presigned upload / Uppy | Plain input with presigned upload |

## C. Frontend plumbing

| # | Decision | Candidates | Starting point |
|---|---|---|---|
| C1 | Translations (14 locales, see `docs/spec/translations.md`) | react-i18next / Lingui / Paraglide | Whichever imports today's translation files with least loss |
| C2 | Client state outside TanStack Query | None / Zustand | None until a screen needs it |
| C3 | Toasts | sonner / library's own | sonner |
| C4 | Editing AI-written report text | Plain textarea / Tiptap | Decide at M8, not now |
| C5 | Lint and format | Biome / ESLint + Prettier | Biome |
| C6 | Unit tests | Vitest + Testing Library | Vitest + Testing Library |

## D. Backend

| # | Decision | Candidates | Starting point |
|---|---|---|---|
| D1 | Primary keys | UUIDv7 / bigint | UUIDv7 (safe in URLs, merges cleanly for self-hosted and migration) |
| D2 | Sign-in mode | allauth headless with session cookies / JWT | Session cookies |
| D3 | API errors | RFC 9457 problem+json / own shape | RFC 9457 |
| D4 | API versioning | `/api/v1` prefix / none | `/api/v1` |
| D5 | Settings | pydantic-settings / django-environ | pydantic-settings |
| D6 | Logging | structlog JSON / standard logging | structlog JSON |
| D7 | PDF rendering | Gotenberg (DOCX and HTML) / WeasyPrint / Playwright | Gotenberg |
| D8 | Email | Resend / AWS SES / Postmark, with Mailpit locally | Resend |
| D9 | File storage | Cloudflare R2 / S3, with MinIO locally | R2 |
| D10 | Error tracking | Sentry / self-hosted GlitchTip | Sentry |

## E. Repository and workflow

| # | Decision | Candidates | Starting point |
|---|---|---|---|
| E1 | Local dev setup | Everything in Docker / services in Docker, API and Vite run natively | Services in Docker (Postgres, Mailpit, MinIO, Gotenberg), API and Vite native |
| E2 | Task runner | just / mise tasks / package.json scripts / Makefile | just (works on Windows) |
| E3 | Git hooks | lefthook / pre-commit | lefthook |
| E4 | Dependency updates | Renovate / Dependabot | Renovate |
| E5 | Branch protection on `main` | CI + 1 review / CI only | CI + 1 review |

## F. Product

| # | Decision | Candidates | Starting point |
|---|---|---|---|
| F1 | Product name in the UI | ESGtech.ai / ESG Intelligence / other | Ask |
| F2 | Devices | Desktop only / desktop + tablet / full mobile | Desktop + tablet, phone readable |
| F3 | Accessibility target | WCAG 2.2 AA / best effort | WCAG 2.2 AA |
| F4 | Browsers | Last 2 versions of Chrome, Edge, Firefox, Safari | That |

## Later (ask at the milestone that needs it)

Staging host, container registry, secrets tooling, domain names, AI provider and model choice, MCP auth details.
