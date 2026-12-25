# Architecture decision records

One file per decision or decision group. When `AGENTS.md` or these records don't settle a choice, ask the owner and add a record here.

| ADR | Title | Covers |
|---|---|---|
| [0001](0001-stack.md) | Base stack | The decisions made before the round, re-checked; Python 3.15 and Django 6.1 |
| [0002](0002-look-and-feel.md) | Look and feel | A1–A7: direction, shadcn on Base UI, brand, dark mode, icons, charts, motion |
| [0003](0003-data-entry.md) | Data entry | B1–B6: grid, forms, form renderer, dates, numbers, upload |
| [0004](0004-frontend-plumbing.md) | Frontend plumbing | C1–C6: translations, client state, toasts, rich text (deferred), lint, tests |
| [0005](0005-backend.md) | Backend | D1–D10: keys, sign-in, errors, versioning, settings, logging, PDF, email, storage, error tracking |
| [0006](0006-repository-and-workflow.md) | Repository and workflow | E1–E5: local setup, task runner, hooks, updates, branch protection |
| [0007](0007-product.md) | Product | F1–F4: name and brand, devices, accessibility, browsers |
| [0008](0008-migration-workflow.md) | Migration workflow | Draft vs released migrations, one per app per release, linear history, reversible, rollback by tag |
| [0009](0009-docker-and-hosting.md) | Docker and hosting | Full stack in `docker compose up`, one production image with Granian and WhiteNoise (amends E1) |
| [0010](0010-sign-in.md) | Sign-in, invitations, sessions | Invite link to set a password, sign in by password or emailed code, "keep me signed in" ends after 7 idle days (overrides today's sign-in) |
| [0011](0011-tenancy-and-database-roles.md) | Tenancy and database roles | Owner and app roles, transaction scopes for RLS, model tenancy kinds, the audit trigger, live session checks |
| [0012](0012-countries-and-states.md) | Countries and states | ISO codes from the countrystatecity export, chosen from lists in the site and organization forms (overrides free-text country and state) |
| [0013](0013-factor-publication.md) | Factor publication | Year sets published whole through draft, approval by someone other than the maker, and publish; `emission_factors.manage` and `.approve` grants (overrides immediate factor writes) |
| [0014](0014-spreadsheet-reader.md) | Spreadsheet reader | python-calamine reads uploaded `.xlsx` workbooks |
| [0015](0015-desnz-mapping-and-import.md) | DESNZ mapping and import | Committed mapping profile keyed by DESNZ row ID; one upload fills every DEFRA draft of its year, starting drafts where none is open |
| [0016](0016-entry-arithmetic-and-period.md) | Entry arithmetic and period storage | The per-row calculation runs in binary64 in one module and stores the text JavaScript would; month stored as 1 to 12 (overrides "never float" for that step, and the month stored as sent) |
| [0017](0017-spreadsheets-in-the-browser.md) | Spreadsheets in the browser | SheetJS CE 0.20.3 from its CDN tarball parses bulk uploads and writes templates in the browser |
| [0018](0018-airport-distances.md) | Airport distances | `airport-data-js` pinned to 2.0.0 in the browser for flight search and distance, as today |
| [0019](0019-combined-ghg-milestones.md) | Combined GHG milestones M5 to M7 | Built together before B2; C rows in `ghg_entry`; B2 terms; site intensity screen; totals tolerance; resend invite applies directly |
| [0020](0020-report-files.md) | Report files on the server | XlsxWriter, python-pptx, python-docx (native Word chart), httpx for Gotenberg, boto3 for R2; signed links, report jobs and cleanup as today |
| [0021](0021-report-ai-providers.md) | AI providers for reports | Anthropic SDK (`claude-haiku-5-5`) writes the Word narratives, OpenAI SDK draws the cover, as today |
| [0022](0022-report-rendering.md) | Report rendering, page sizes and report sums | Today's page sizes; dashboard PDF from a print bundle fed by server data (A5, A40); Gotenberg without network; the three entry sums of today's reports kept |
| [0023](0023-modernized-shell.md) | Modernized shell and surfaces | Inter font, collapsible sidebar, breadcrumb header, Ctrl/⌘K palette, layered surfaces, skeletons and one Empty style (overrides ADR 0002 A3 font and A8 navigation) |
| [0024](0024-m9-platform-choices.md) | M9 platform choices | Translations from a B3 export plus Claude; Pillow with SVG drawn by Gotenberg; audit archives in M11; inbox writes and upload bookkeeping audited, off the org log; an edit keeps the file it shows |
| [0025](0025-agent-layer.md) | Agent layer | allauth IdP replaces django-oauth-toolkit; CIMD only, 1 h / 30 d tokens; own stateless MCP endpoint; pending actions confirmed by the person; per-org switch; UI SDK for M10 screens only, never the Bridge (amends 0001, 0002 A2) |
| [0026](0026-data-migration.md) | Data migration | B4 export, deterministic ids, an `import` scope for audit history, Argon2id with today's hashes accepted, staff factor `view` also gets `.manage` and `.approve`, reconcile with signed-off exceptions (amends ADR 0011, overrides ADR 0013 for migrated staff) |
| [0027](0027-audit-archives.md) | Audit archives | Archived rows in `audit_log_archived`, moved by an owner-only command in an `archive` scope; the raw file kept for the download (amends ADR 0011) |
| [0028](0028-data-led-dashboard-and-polish.md) | Data-led dashboard and interface polish | The largest scope or series takes the accent, KPI change vs baseline, empty charts fold, figures move on change, 8px controls, one ease-out (amends 0002 A1 and A3, `dashboard.md` C8, C9 and S1) |
| [0029](0029-sign-in-pages.md) | Sign-in pages and the colour logo | Full-page rotating landscapes behind one sign-in card, the colour logo everywhere, a shake on a refused sign-in, a view transition into the app (amends 0002 on the logo and on fields in the sign-in card) |
| [0030](0030-design-rules.md) | Design rules and the motion pass | `frontend/DESIGN.md` is the UI rulebook; overlays, controls, lists, feedback and search brought up to it; hold to confirm on the most destructive actions |
| [0031](0031-dashboard-scope-colours-and-charts.md) | Dashboard scope colours and added charts | Scope 1 amber, Scope 2 sky, Scope 3 violet; the largest series leads in its scope's hue; KPI lines, stacked monthly total, scope-to-source Sankey, Scope 3 by month; `scopeMonthly` in the API (amends 0028 D1, `dashboard.md` C8, C9, S1 and S2) |
| [0032](0032-measure-site-cards.md) | Measure list as site cards | Each site a card with a type icon; a tower per scope, a floor per question, replaces the progress bars, in the ADR 0031 hues; expiry under the totals (amends `sites.md` `/sites`) |
| [0033](0033-sidebar-modules.md) | Sidebar grouped into modules | GHG Emission (Dashboard, Measure, Intensity Metrics) and Reports (GHG Report, opened directly); one open at a time; the Growlity G when collapsed (amends 0023 G2) |
| [0034](0034-controls-period-panel-and-question-list.md) | Raised controls, the period panel and the question list | Pressed controls raised, fields sunken; one period button and panel on every screen; the entry page's scopes as one list that folds into a button (amends 0023, 0028, `dashboard.md` S1, `entries.md`) |
| [0035](0035-settings-window-and-account-menu.md) | Settings window and account menu | Theme, language and account in one header menu; Settings as a window over the current page; Organization read first, figures as tiles, users by site, activity log beside its details (amends 0023, 0033) |
| [0036](0036-scope-summaries-energy-and-site-summary.md) | Scope summaries, Energy Analytics and Site Summary | Accepted. Per-site summaries in the question list, from the totals engine; Data Completion counts the period's answered questions; the energy page joins the first release (amends 0034, `v1-ghg-decisions.md`) |
| [0037](0037-built-in-data-entry-agent.md) | Built-in data entry agent and compact forms | Claude Haiku 5.5 on our worker under 100k tokens; compact forms without factors (`get_form_fields`); bills proposed for a person, spreadsheets mapped into the bulk grid; own per-org switch, on by default since 0040; ERP rows wait for a person (amends 0021, 0025) |
| [0038](0038-assistant.md) | The assistant | One panel beside every page for questions and data entry; typed tools, never SQL; figures built by the server; conversations private to the person; 20M tokens a day per org; no fine-tuning (amends 0025, 0037; overrides `spec/assistant.md`) |
| [0039](0039-admin-workspace.md) | Customer workspace for staff | One page per customer edited in place, approvals beside the open request, factor drafts in three steps, a permissions grid for everyone; reads only on the server (amends 0023, 0033, 0035) |
| [0040](0040-add-data-window.md) | Add data window | Bills and spreadsheets added from the assistant in a window of its own, `/documents` kept for now; a sheet stays in the browser and only its first 20 rows and unmatched words go to Claude; the person checks every answer; saved by bulk create, each batch once; on for every organization with the assistant (amends 0017, 0037, 0038) |
| [0041](0041-one-screen-for-spreadsheets.md) | Spreadsheets on one screen | Every sheet of every file read at once; rows added up by month, site and type (DEFRA only); guesses filled in to check, answers remembered per organization; exact metric conversions; yearly totals in April; everything left out is listed (amends 0040) |

## Open for later milestones

- C4 rich-text editor: M8.
- UI SDK for the whole app (ADR 0025 uses it on the M10 screens only): a later milestone.
- Staging host, container registry, secrets tooling, domains: at the milestone that needs them. The AI provider for reports is settled in ADR 0021; the product agents (M10) choose their own.

## Settled in M1

The M0 review items are done: owner and app database roles with `FORCE ROW LEVEL SECURITY`, the scope set per request under `ATOMIC_REQUESTS`, a custom `AUTH_USER_MODEL`, CSRF and auth in Ninja `auth=`, RLS and trigger SQL in their own migrations (ADR 0011). The main navigation is a top bar, as today (ADR 0002, A8).

## Carried forward

- Playwright runs locally (`just e2e`), not in CI. Add a CI job against compose when the e2e suite grows.
- When Sentry lands (D10), the catch-all 500 handler in `operations/http.py` must report to it explicitly.
- The organization members list (`GET /api/user/organization-members`, `permissions.md`) arrives with the first screen that uses it. Today's frontend has no caller, so nothing in the first release needs it.
- Reporting frameworks: with the modules that use them.
- Imported logo keys must start with the export's environment prefix, one of `orgs.logo._ENVIRONMENTS`; another prefix refuses the org, and a key with none is left out and listed (owner, 2026-12-19; ADR 0026).
- Today's GHG PDF header and Excel export show Growlity's fixed logo (not the organization's); the rebuild has neither yet.
- The dashboard PDF prints in English (`frontend/print/main.tsx`). Today's capture forwards the user's cookies (`export-dashboard-pdf/route.ts:211-220`), so it prints in the locale cookie's language: pass the locale into the job and the print bundle.
- The `ip_check` column of the sign-in log stays empty until an IP lookup service is chosen.
- The DESNZ profile leaves 462 DEFRA factors unmapped (Q5 district cooling, Q17 India T&D and a few Q16 and Q18 values) and 5 ambiguous (Q8 carbon dioxide, four Q9 wastes): staff edit those by hand in drafts until the owner reviews the report (ADR 0015).
- Calculated distances for every travel question worldwide (road, rail, sea, from start and end points) are wanted later; options in `docs/proposals/travel-distances.md`. New behaviour, so it needs an ADR and new form versions.
- The GHG entry, GHG Protocol, approvals and phone-width Playwright specs pass against the compose stack (M9). They need `E2E_EMAIL`/`E2E_PASSWORD` for an org admin with a site, Scope 1 and the GHG Protocol (`frontend/e2e/seed-org-admin.py`, with `E2E_MAKER_CHECKER=1` for approvals) and `E2E_SUPER_EMAIL`/`E2E_SUPER_PASSWORD` for a Super Admin (`frontend/e2e/seed-super-admin.py`).
- The agent proposals Playwright spec (`frontend/e2e/agent-proposals.spec.ts`) has never run. It needs `E2E_EMAIL`/`E2E_PASSWORD` plus `E2E_PROPOSAL` from `frontend/e2e/seed-agent-proposal.py`.
- Agents (ADR 0025): proposals cover single GHG entries; bulk upload stays a person's job. The audit export's columns don't name the agent yet (the screens do).
- The M10 strings (`messages/en/agents.json`, `audit.json` `drawer.viaAgent`) are English only; the other 13 locales fall back to English until they are translated as ADR 0024 describes.
- Agents: a proposal the person edited still names the agent on its confirmed audit rows. Approve and reject of an entry don't move its `updated_at`, so the changed-since check doesn't see them (the operation rechecks its own rules at confirm). The MCP rate limit is approximate under parallel calls (`DatabaseCache.incr` reads, then writes). `prompt=login` from a signed-in person doesn't ask for the password again.
- Pillow 13.0.0 has an open advisory without a fixed version (GHSA-rr9w-vmjp-9cg9, `ImageMath`). Nothing here uses `ImageMath`; update when a fix ships (`uv audit`).
- Bills (ADR 0037): the numbers Claude reads are not compared with the file, so the person has to. Comparing them with a PDF's text layer needs a new library.
- M11: re-run B1 on the environment going live and import that export.
- M11: the app serves stored files from today's bucket (ADR 0026 item 8), but `orgs/logo.py` and `orgs/AGENTS.md` assume a bucket per environment and write new logo keys with no prefix. Settle the key layout for a bucket shared with today's prefixed keys before go-live.
- M11: users merged by email (ADR 0026 item 10) live only in the importer, not in `legacy_id_map`, whose new ids are unique. A later module's import (suppliers) that points at a merged user's old id must resolve it the same way.
- M11: 7 entry attachments of org 165 (Q4, uploaded 2026-02-17) are missing from the development bucket; the cause is being traced in the old repository.
- ECharts is its own lazy chunk (about 590 kB, 200 kB gzipped), fetched when the first chart draws; the dashboard route is 19 kB. Only Vite's 500 kB warning remains for it, the main chunk and SheetJS.
- The dashboard PDF has ADR 0031's colours and KPI lines but not its stacked total, Sankey or Scope 3 bars.
- The Word report can't finish in the local stack without `OPENAI_API_KEY` (the cover is required, as today); it has been run only with fake providers.
- Entry create, update and bulk still validate against the English form, where today's insert route checks the translated one (`src/app/api/assessment/v2/insert/route.ts:148-182`), so their validation messages and the audit `questionTitle` are English. The forms read and the validate preview are translated (ADR 0024 amendment).
- The shared `DatabaseCache` (`config/settings.py`) holds `MAX_ENTRIES` of 10,000 since M10 (sign-in, codes, resets, audit export and MCP rate limits). Past that, a cull can drop counts early. Revisit once real traffic is known.
