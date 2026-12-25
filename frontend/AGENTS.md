# frontend

React 19 SPA built by Vite and Bun. In production Django serves `dist/` (ADR 0009); in development Vite proxies `/api` to Django.

## Layout

- `src/routes/`: TanStack Router file routes; `routeTree.gen.ts` is generated.
- `src/api/generated/`: Orval client from `openapi.json`. Generated, committed, never edited. Run `just gen-client` after any API change; CI fails if it is stale.
- `src/api/fetcher.ts`: the one fetch wrapper. Adds the CSRF header to writes and turns problem+json into `ApiError` (`fieldErrors` for forms).
- `src/components/ui/`, `src/hooks/`: shadcn registry components and the hooks they bring (style `base-nova`, on Base UI). Lint skips them.
- `src/index.css`: design tokens (brand colours, light and dark).

## UI components

- **`DESIGN.md`**: the craft rules for every screen, component, style or animation change. Check the change against its checklist before showing it.

- Building blocks come from the shadcn registry: add them with `bunx --bun shadcn@latest add <name>` from `frontend/`, never by hand. Screens compose them; don't build a local equivalent of something the registry has (tabs, toggle groups, pagination, input groups, empty states, alerts, avatars, badges, navigation menu, collapsible, ...).
- The CLI asks before overwriting `button`, `input` and `textarea`; answer no (`yes n | bunx ...`). They carry our edits.
- Our edits to registry files stay small, and each is listed here:
  - `field`, `input`, `textarea`: the invalid control points `aria-describedby` at its error. Email inputs don't spellcheck.
  - `input`, `input-group`: the soft filled look from ADR 0002 (no outline, `bg-input`, card on focus).
  - `badge`, `switch`, `tabs`, `toggle`, `navigation-menu`: `transition` instead of `transition-all`; `progress` and the `sidebar` rail name the properties they move.
  - `button`, `input`, `input-group`, `textarea`, `toggle`, `toggle-group`, the `select` trigger and the `combobox` input: one 8px control radius (ADR 0028). `button` also moves only its colours, ring and scale, and scales to 0.97 on press. A disabled button that is `aria-busy` (working, ADR 0029) keeps full opacity.
  - `tabs`: the default list draws its selected pill with Base UI's `Tabs.Indicator`, which glides between tabs (ADR 0029); triggers no longer paint their own active background.
  - `button`, `toggle`: label text wraps and balances instead of clipping, so text sizes set a `min-h` rather than a fixed height (`input-group` buttons reset it with `min-h-0`); the `sm` text is `text-xs`. `button` takes `pending`: disabled, `aria-busy` and a leading spinner (ADR 0030).
  - `toggle-group`: a controlled group draws one selected pill (`data-slot="toggle-group-pill"`) that glides between items with a shared Motion `layoutId`.
  - `switch`: the thumb stretches about 12% while pressed, from the side it leaves.
  - `dialog`: `DialogContent` takes `keepMounted`, for a window that keeps its contents while it is closed.
  - `dialog`, `alert-dialog`, `popover`, `select`, `combobox`, `dropdown-menu`: open in 200 ms ease-out and close in 160 ms; `tooltip` 150/120 ms; the `sheet` panel 240/190 ms ease-in-out; `sidebar` opens in 300 ms and closes in 240 ms on `ease-drawer`, all its parts together (DESIGN.md motion rules).
  - `dropdown-menu`: shortcuts without the wide letter spacing.
  - `sidebar`: Ctrl/⌘B does nothing while focus is in a field, so typing keeps its own shortcuts. `Sidebar` takes a `title` for the phone sheet (translated, no description), and the state cookie lasts a year.
- Restyle through `className` at the call site (for example, the active-link classes on `SidebarMenuButton` in the shell), not by forking the file.

## Pins and quirks

- TypeScript stays on 6.0: typescript-eslint supports `<6.1`.
- `ajv@^8` is a dev dependency only so Orval's ajv-draft-04 finds its peer.
- `cn` is a real package (shadcn's class merger); `@/lib/utils` re-exports it.
- `xlsx` is SheetJS CE 0.20.3 from the SheetJS CDN tarball, not npm (ADRs 0017 and 0040). Import it with `await import('xlsx')` so it stays in its own chunk.
- `airport-data-js` is pinned to exactly 2.0.0, today's library (ADR 0018): later versions move airports and change stored flight distances, so Renovate skips it. Only `src/lib/ghg/airports.ts` imports it, lazily (a 3 MB chunk). Its CC BY 4.0 credit is in `public/third-party-notices.txt`.
- `streamdown` is imported from `streamdown/core`, which leaves out its code highlighting, maths and diagrams, and only by `src/components/assistant/answer-text.tsx`.

## Messages

- Texts live in `../messages/<locale>/<namespace>.json` (ADR 0004), shared with Django and imported through the `@messages` alias; `src/lib/messages.ts` loads them. `mail.json` belongs to the backend. English is in the bundle; another locale's files load on demand, and whatever they lack is filled from English (`withEnglish`).
- The locale: `src/lib/locale.ts` (the 14 locales, today's picker names, the cookies), `src/lib/locale-store.ts` (the current locale and messages; `useChangeLocale` posts `/api/v1/accounts/locale`, loads the files and refetches every query), `src/components/locale-intl.tsx` (the app's `IntlProvider`). `main.tsx` loads the cookie's locale before the first render. Number and date formatting follows it through use-intl.
- The language switch (`src/components/language-picker.tsx`) sits in the org panel's header before the bell, as today: hidden when the `translation` feature is hidden, a lock that only toasts when it is locked, and unless it is enabled the org pages go back to English. The admin panel and the sign-in pages have none, as today. Sign-out clears both cookies; leaving login as resets `app_locale` only. Keys can't contain `.` (use-intl nests on it), so a dotted code such as a permission key is stored with `__`.
- No help text in the UI: titles, labels, buttons and empty/error messages only.

## Sign-in and access

- `src/api/auth.ts`: the small typed client for allauth headless (`/api/auth/browser/v1`): password, email code, password reset, sign out. allauth answers some successes with 401 (a pending code flow, a finished reset or sign-out); the client turns those into `{ ok: true }`.
- `GET /api/v1/accounts/session` is the only source of who is signed in (`src/lib/session.ts`). Any 401 from the API clears the cache and goes to `/login` (`src/main.tsx`).
- Guards run in `beforeLoad`: `/` routes by `landingFor`, `/admin` uses `adminGate` and each section `requireGrant`, `/_org` uses `orgGate` (`src/lib/access.ts`). The server checks everything again; guards only choose the page.
- The session's `siteGate` sends a client to `/no-assign`, `/site-locked` or `/lock-sites` before any org page; each of those pages admits only the clients its gate sends there (`requireSiteGate`). `/sites` redirects a missing or future month and year to the current one in Asia/Kolkata (`src/lib/period.ts`).
- Countries and states are ISO codes picked from `/api/v1/geo` lists (ADR 0012, `src/lib/geo.ts`, `src/components/geo-fields.tsx`); a code the list lacks shows as the code.
- Layout (ADR 0023): one shell for both panels (`src/components/app-shell.tsx`). A collapsible sidebar (Ctrl/⌘B; its state in the `sidebar_state` cookie) holds the logo and section links; at phone width it is a sheet. The header has the toggle, the breadcrumb (org, then section, plain text; the admin panel passes `crumbs` with links), the palette trigger, the bell and the account menu (theme, language, profile, settings; ADR 0035). Settings opens as a window over the current page through `useOpenSettings` (`src/lib/settings.ts`); never link to `/setting/...` inside the app, which would leave the page. The palette (`src/components/command-palette.tsx`, Ctrl/⌘K) lists exactly the sidebar's and account menu's links, so it never shows a page the sidebar hides; the admin panel adds organizations and users through `palette`.

## GHG entries

- `/ghg-emission/$siteId/$scopeSlug/$categorySlug?month&year` (`src/routes/_org/ghg-emission...tsx`): one question's form, its month of rows, history, bulk import, and the scope's question menu. `beforeLoad` maps slugs to a question code (legacy slugs and fallbacks included), sends a feature that isn't enabled to `/feature-unavailable`, and redirects a missing, future or non-canonical period or slug.
- `/ghg-emission/$siteId/scope-3/$categorySlug/$methodologySlug?month&year`: a GHG Protocol category (C1–C15) on one methodology. A category reached through the question route (`scope-3-ghg`, or `?methodology=`) is sent on here. Both routes render `src/components/ghg/entry-page.tsx`; link to either with `EntryLink` or `useGoToEntry` (`entryTarget` picks the route).
- The site's summaries (ADR 0036): `/ghg-emission/$siteId/$scopeSlug/summary`, `/ghg-emission/$siteId/summary` and `/ghg-emission/$siteId/energy?month&year`, in `src/components/ghg/summary/`. A summary's address holds the dashboard's period params plus `entryMonth` and `entryYear`, the month the entry pages return to; build it with `summarySearch`, read it with `summaryView` (`src/lib/ghg/summary.ts`).
- Every page of one site's GHG data renders inside `src/components/ghg/site-shell.tsx`, which takes a `Place` (`src/lib/ghg/place.ts`): the site, the entry month, and which page is open.
- `src/lib/ghg/`: `questions.ts` (codes, slugs, scope order, categories and methodologies, Previous/Next walk, features, `entryTarget`, `siteEntry`), `protocol.ts` (category metadata and methodology names), `form-engine.ts` (today's form engine: visibility, dependent options, resets, auto-select, `validate`), `bulk.ts` (bulk import parsing and row rules), `bulk-rows.ts` (the grid's rows and their checks, each row checked once until it changes), `revisions.ts` (history diffs), `totals.ts` (the footer sum), `energy.ts` (the energy page's flow chart data), `api.ts` (form config, rows, scope questions, cache refresh, report number formats), `airports.ts` (airport search, lookup and flight distance), `use-airport-travel.ts` (fills `travel` from the two airports). Pure functions are tested; keep behaviour there, not in components.
- `src/components/ghg/`: `entry-form`, `entry-grid`, `entry-footer`, `scope-nav`, `history` (question and row drawers), `bulk-import` (dialog, template, upload, batches of 50), `bulk-table` (the editable rows, counts and issues, shared by the dialog and the Add data window), `entry-page`, `site-shell`, `entry-link`, `number-input`, `airport-combobox` (any `airport_autocomplete` field), `flight-route` (the route calculator on entries saved without airports).
- Bills (`/documents`, `/documents/$documentId`, ADR 0037): `src/components/documents/` (`document-upload`, `document-list`, `document-review`, `document-line`, `line-editor`) and `src/lib/documents.ts`. The sidebar item shows when the session's `documentsEnabled` is true. `line-editor` is `EntryForm` with `proposal`, which hands the answers back instead of saving an entry. `DocumentUpload` takes spreadsheets (`isSheet`) only when it is given `onSheet`, which gets the file and the chosen site; they are never uploaded. `DocumentTable` with `onOpen` and `DocumentReview` with `onBack` work without their pages. The Add data window uses all three.
- Shared: `src/components/period-picker.tsx` (month and year, no future months), `SiteTable` takes `extraColumns`, `ConfirmDialog` takes a `warning` line. Registry additions for this screen: `breadcrumb`, `progress`, `spinner`.
- Writes go through the operations' `dryRun` flag: the emission preview is a dry run of create and never saves.

## Dashboard

- `/ghg-emission/dashboard/$site` (`allsites` or a site id; `/ghg-emission/dashboard` is all sites). Every filter lives in the URL (`src/lib/dashboard/filters.ts`); `/dashboard` redirects its old parameters here. A filter or view kept in the address navigates with `resetScroll: false`, here and on every screen where it sits beside what it changes: the router otherwise sends the page to the top (`e2e/filters-keep-place.spec.ts`). `landingFor` sends people who see it here first (`showsGhgDashboard`, `src/lib/access.ts`).
- `src/lib/dashboard/`: filters, site choice, number formats and the ECharts option builders. `src/components/charts/echart.tsx` is the one ECharts wrapper. ECharts loads lazily through `load-echarts.ts` from `echarts-library.ts`, which registers only the charts the screens draw, with the SVG renderer. The print bundle aliases `load-echarts` to `print/load-echarts.ts` (static), since a lazy import leaves Vite's preload placeholder in its inlined script; `print/ready.tsx` waits for it before signalling.
- A single site's view adds `SiteIntensityPanel` (`src/components/intensity`).

## Assistant

- The panel beside every organization page (ADR 0038): `src/components/assistant/`, mounted by `src/routes/_org.tsx` through the shell's `aside` when the session's `assistantEnabled` is true. `assistant.tsx` is the launcher and the frame; `panel.tsx` and everything under it load when it is first opened, and a fault there stays in the panel.
- It stands beside the page from 1536px (1336px with the sidebar folded), lies over the page's edge below that, and is a full sheet at phone width. Page layouts follow the window's width, not their own, so a narrower dock would squeeze them.
- `src/lib/assistant/`: `chat.ts` (the one conversation, in Zustand, so an answer goes on while the panel is closed or the page changes; `resetChat` runs when the person leaves the organization pages), `events.ts` (the answer's server-sent events, read through `apiStream`), `place.ts` (the page, site and period sent with a question, and the pages an answer may link to), `results.ts` (a result as columns, rows and chart series). Pure functions are tested; keep behaviour there.
- An answer's text is untrusted. `answer-text.tsx` draws a short list of elements and never HTML, images or links; links, tables, charts and entries come from the server as parts. Change it only with its hostile-text tests.
- The Add data window (ADRs 0040 and 0041): `src/components/assistant/add-data/`. `window.tsx` holds the bill upload and list, one bill's review, or the spreadsheets, all of them on one screen: `sheet-flow.tsx` with the answers to check (`sheet-questions.tsx`), the entries by sheet and what was left out (`sheet-groups.tsx`), and the columns and rows of one sheet (`sheet-columns.tsx`, `sheet-rows.tsx`). `src/lib/assistant/add-data.ts` is its store: open it with `openAddData(files)`. It keeps its contents while it is closed.
- `src/lib/sheets/work.ts` is the engine behind that screen, a store without React: files, their sections, the reads of each section, the questions, the entries and the sending. It takes everything it calls as `WorkDeps`, so tests drive it with made-up answers. Every sheet, row and column of numbers that makes no entry must show up in its `outSheets` or `outRows`.
- The rest of `src/lib/sheets/`: `file.ts` (opens `.xlsx`, `.xls` and `.csv`, with the row and column limits), `sections.ts` (splits a sheet where its headings repeat), `cells.ts` (a cell as a month, a year or an amount), `units.ts` (the units a heading names; the same list as `backend/documents/units.py`, so change both), `layout.ts` (which column fills what, the sample sent, the entries the rows hold), `rows.ts` (entries as grid rows, the words that need an answer, and every unit conversion), `add-up.ts` (rows of one month, site and answer as one, DEFRA questions only), `repeats.ts` (reads that hold the same amounts), `suggest.ts` (asks Claude for those words, list by list), `save.ts` (the batches and what became of each). Pure functions are tested; keep behaviour there.
- A spreadsheet's cells become entries here and only here. Until the person presses Add, send the server no more of the file than `sampleOf` and `suggest` do, and never the names of the organization's sites. What can't be read for certain stays open or stays as its text, for the person.
- A batch that got no answer keeps its import id in the row's `sentIn`. Such a row can't be edited, and goes out again under the same id, or it could be saved twice.

## Admin panel

ADR 0039. Rules live in `src/lib/admin/` (tested, no React), screens in `src/components/admin/`.

- One customer: `src/routes/admin/organization.$orgId.tsx` with a route per section. A section exists only in `CUSTOMER_SECTIONS` (`customers.ts`) with its grant; the sidebar, the phone menu, the palette and the guard (`requireSection`) all read that list.
- Editing: `CustomerEditorProvider` wraps the sections and holds one `useOrgDraft`, so unsaved changes survive moving between sections. The draft keeps only what differs from the server's values. A new organization field goes into `ORG_BLOCKS` (`org-edits.ts`) and `org-fields.tsx`; editing, review, creating and refused fields follow from those two.
- `PageBar` holds a page's next step at the foot of the window. The shell lays the page out for it only when it is a direct child of the page.
- Role Management (`src/components/roles/`): `use-access-draft.ts` keeps each change as a wish per permission over the server's list, so a refetch or another Super Admin's change is kept. `roles.set_permissions` replaces the whole list, one person per call.
- Emission factors (`src/components/factors/`): `/admin/emission-factors`, `/$question` and `/$question/$step` (`edit`, `check`, `publish`), with `?method&year` on all three. `publish` shows `check` until the draft is approved.
- The panel is always in English: a new string goes in `messages/en` alone.

## Approvals

- Org admin with maker-checker on: `/approval/pending-review` (waiting entries per site and month) and `/approval/ghg-emission/$siteId` (decide entries). Super Admin: `/admin/approvals`, held staff changes and access requests in one list (`src/components/approvals/desk.tsx`). `?id=` opens one request; mails and notifications link it, and the desk puts the first one there itself, so a request that arrives meanwhile never takes the open one's place. Other staff ask for access on `/admin/access-requests`.
- A staff write held for Super Admin approval answers 202 `{pending, changeRequestId, detail}` instead of its result. Every dialog that saves an org, site or user checks `isHeld` and toasts `savedText` (`src/lib/approvals/held.ts`), then refreshes the waiting marks.

## Intensity

- `/intensity-metrics` (org admin, top-bar link): org intensity metrics. `/ghg-emission/$siteId/operating-figures` and `/ghg-emission/$siteId/calorific-values`: a site's operating figures and its fuel calorific values. `src/lib/intensity/` holds the row and draft rules.

## Browser tests

`just e2e` (or `bun run e2e`) runs against a running stack. The sign-in spec needs a seeded active user in `E2E_EMAIL`/`E2E_PASSWORD` and reads the code mail from Mailpit (`E2E_MAILPIT_URL`, default `http://localhost:8025`); without the user it skips. `E2E_BASE_URL` overrides `http://localhost:5173`. `ghg-entries.spec.ts` uses the same user, which must be an org admin with a site and Scope 1 enabled (an admin's entries are approved on save, so the test can delete its row). `ghg-protocol.spec.ts` needs the GHG Protocol enabled for that org; `approvals.spec.ts` also needs Maker-Checker on and a Super Admin in `E2E_SUPER_EMAIL`/`E2E_SUPER_PASSWORD`. Seed them with `e2e/seed-org-admin.py` (`E2E_MAKER_CHECKER=1`) and `e2e/seed-super-admin.py`. `factor-publication.spec.ts` uses two staff users from `e2e/seed-staff.py` (`E2E_STAFF_A_EMAIL`, `E2E_STAFF_B_EMAIL`, `E2E_STAFF_PASSWORD`). `phone-width.spec.ts` uses both users and fails if a GHG entry, approvals, dashboard or intensity screen scrolls sideways at 390 px.

Phone width: a wide table scrolls inside its own `overflow-x-auto` box; a table's empty or error row (`TableMessage`) keeps to that box's visible width; a card header with several actions stacks them under the title below `sm`.
