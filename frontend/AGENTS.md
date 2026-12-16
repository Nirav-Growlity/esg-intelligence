# frontend

React 19 SPA built by Vite and Bun. In production Django serves `dist/` (ADR 0009); in development Vite proxies `/api` to Django.

## Layout

- `src/routes/`: TanStack Router file routes; `routeTree.gen.ts` is generated.
- `src/api/generated/`: Orval client from `openapi.json`. Generated, committed, never edited. Run `just gen-client` after any API change; CI fails if it is stale.
- `src/api/fetcher.ts`: the one fetch wrapper. Adds the CSRF header to writes and turns problem+json into `ApiError` (`fieldErrors` for forms).
- `src/components/ui/`: shadcn registry components (style `base-nova`, on Base UI). Lint skips them.
- `src/index.css`: design tokens (brand colours, light and dark).

## UI components

- Building blocks come from the shadcn registry: add them with `bunx --bun shadcn@latest add <name>` from `frontend/`, never by hand. Screens compose them; don't build a local equivalent of something the registry has (tabs, toggle groups, pagination, input groups, empty states, alerts, avatars, badges, navigation menu, collapsible, ...).
- The CLI asks before overwriting `button`, `input` and `textarea`; answer no (`yes n | bunx ...`). They carry our edits.
- Our edits to registry files stay small, and each is listed here:
  - `field`, `input`, `textarea`: the invalid control points `aria-describedby` at its error. Email inputs don't spellcheck.
  - `input`, `input-group`: the soft filled look from ADR 0002 (no outline, `bg-input`, card on focus).
  - `button`, `badge`, `switch`, `tabs`, `toggle`, `navigation-menu`: `transition` instead of `transition-all`.
- Restyle through `className` at the call site (for example, the top bar's flat links on `navigation-menu`), not by forking the file.

## Pins and quirks

- TypeScript stays on 6.0: typescript-eslint supports `<6.1`.
- `ajv@^8` is a dev dependency only so Orval's ajv-draft-04 finds its peer.
- `cn` is a real package (shadcn's class merger); `@/lib/utils` re-exports it.
- `xlsx` is SheetJS CE 0.20.3 from the SheetJS CDN tarball, not npm (ADR 0017). Import it with `await import('xlsx')` so it stays in its own chunk.
- `airport-data-js` is pinned to exactly 2.0.0, today's library (ADR 0018): later versions move airports and change stored flight distances, so Renovate skips it. Only `src/lib/ghg/airports.ts` imports it, lazily (a 3 MB chunk). Its CC BY 4.0 credit is in `public/third-party-notices.txt`.

## Messages

- Texts live in `../messages/<locale>/<namespace>.json` (ADR 0004), shared with Django and imported through the `@messages` alias; `src/lib/messages.ts` loads them. `mail.json` belongs to the backend. Keys can't contain `.` (use-intl nests on it), so a dotted code such as a permission key is stored with `__`.
- No help text in the UI: titles, labels, buttons and empty/error messages only.

## Sign-in and access

- `src/api/auth.ts`: the small typed client for allauth headless (`/api/auth/browser/v1`): password, email code, password reset, sign out. allauth answers some successes with 401 (a pending code flow, a finished reset or sign-out); the client turns those into `{ ok: true }`.
- `GET /api/v1/accounts/session` is the only source of who is signed in (`src/lib/session.ts`). Any 401 from the API clears the cache and goes to `/login` (`src/main.tsx`).
- Guards run in `beforeLoad`: `/` routes by `landingFor`, `/admin` uses `adminGate` and each section `requireGrant`, `/_org` uses `orgGate` (`src/lib/access.ts`). The server checks everything again; guards only choose the page.
- The session's `siteGate` sends a client to `/no-assign`, `/site-locked` or `/lock-sites` before any org page; each of those pages admits only the clients its gate sends there (`requireSiteGate`). `/sites` redirects a missing or future month and year to the current one in Asia/Kolkata (`src/lib/period.ts`).
- Countries and states are ISO codes picked from `/api/v1/geo` lists (ADR 0012, `src/lib/geo.ts`, `src/components/geo-fields.tsx`); a code the list lacks shows as the code.
- Layout: one top bar for both panels (`src/components/app-shell.tsx`), as the current app has it: logo, section links (admin "More" holds Role Management), theme switch, the org's settings gear, user menu on the right.

## GHG entries

- `/ghg-emission/$siteId/$scopeSlug/$categorySlug?month&year` (`src/routes/_org/ghg-emission...tsx`): one question's form, its month of rows, history, bulk import, and the scope's question menu. `beforeLoad` maps slugs to a question code (legacy slugs and fallbacks included), sends a feature that isn't enabled to `/feature-unavailable`, and redirects a missing, future or non-canonical period or slug.
- `src/lib/ghg/`: `questions.ts` (codes, slugs, scope order, features, `siteEntry`), `form-engine.ts` (today's form engine: visibility, dependent options, resets, auto-select, `validate`), `bulk.ts` (bulk import parsing and row rules), `revisions.ts` (history diffs), `totals.ts` (the footer sum), `api.ts` (form config, rows, scope questions, cache refresh, report number formats), `airports.ts` (airport search, lookup and flight distance), `use-airport-travel.ts` (fills `travel` from the two airports). Pure functions are tested; keep behaviour there, not in components.
- `src/components/ghg/`: `entry-form`, `entry-grid`, `entry-footer`, `scope-nav`, `history` (question and row drawers), `bulk-import` (dialog grid, template, upload, batches of 50), `number-input`, `airport-combobox` (any `airport_autocomplete` field), `flight-route` (the route calculator on entries saved without airports).
- Shared: `src/components/period-picker.tsx` (month and year, no future months), `SiteTable` takes `extraColumns`, `ConfirmDialog` takes a `warning` line. Registry additions for this screen: `breadcrumb`, `progress`, `spinner`.
- Writes go through the operations' `dryRun` flag: the emission preview is a dry run of create and never saves.

## Browser tests

`just e2e` (or `bun run e2e`) runs against a running stack. The sign-in spec needs a seeded active user in `E2E_EMAIL`/`E2E_PASSWORD` and reads the code mail from Mailpit (`E2E_MAILPIT_URL`, default `http://localhost:8025`); without the user it skips. `E2E_BASE_URL` overrides `http://localhost:5173`. `ghg-entries.spec.ts` uses the same user, which must be an org admin with a site and Scope 1 enabled (an admin's entries are approved on save, so the test can delete its row).
