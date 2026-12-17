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

## Open for later milestones

- C4 rich-text editor: M8.
- UI SDK as a shadcn base, and whether allauth's OAuth provider replaces django-oauth-toolkit: M10.
- Staging host, container registry, secrets tooling, domains, MCP auth details: at the milestone that needs them. The AI provider for reports is settled in ADR 0021; the product agents (M10) choose their own.

## Settled in M1

The M0 review items are done: owner and app database roles with `FORCE ROW LEVEL SECURITY`, the scope set per request under `ATOMIC_REQUESTS`, a custom `AUTH_USER_MODEL`, CSRF and auth in Ninja `auth=`, RLS and trigger SQL in their own migrations (ADR 0011). The main navigation is a top bar, as today (ADR 0002, A8).

## Carried forward

- Playwright runs locally (`just e2e`), not in CI. Add a CI job against compose when the e2e suite grows.
- When Sentry lands (D10), the catch-all 500 handler in `operations/http.py` must report to it explicitly.
- M9: audit log export (CSV, XLSX with XlsxWriter, ADR 0024). Super Admin notifications about staff changes also arrive with notifications.
- M11: audit archives (ADR 0024); the trigger keeps refusing DELETE until then.
- The organization members list (`GET /api/user/organization-members`, `permissions.md`) arrives with the first screen that uses it. Today's frontend has no caller, so nothing in the first release needs it.
- Reporting frameworks: with the modules that use them.
- M11 import: check that imported logo keys use exactly today's `local`, `development`, `staging` and `production` prefixes (`orgs.logo._ENVIRONMENTS`).
- Today's GHG PDF header and Excel export show Growlity's fixed logo (not the organization's); the rebuild has neither yet.
- The `ip_check` column of the sign-in log stays empty until an IP lookup service is chosen.
- M11: decide whether migrated staff who hold `emission_factors.view` also get `emission_factors.manage` and `.approve` (today `view` alone writes; ADR 0013).
- The DESNZ profile leaves 462 DEFRA factors unmapped (Q5 district cooling, Q17 India T&D and a few Q16 and Q18 values) and 5 ambiguous (Q8 carbon dioxide, four Q9 wastes): staff edit those by hand in drafts until the owner reviews the report (ADR 0015).
- Calculated distances for every travel question worldwide (road, rail, sea, from start and end points) are wanted later; options in `docs/proposals/travel-distances.md`. New behaviour, so it needs an ADR and new form versions.
- The GHG entry Playwright spec (`frontend/e2e/ghg-entries.spec.ts`) needs `E2E_EMAIL` and `E2E_PASSWORD` for an org admin with a site and Scope 1; `frontend/e2e/seed-org-admin.py` seeds one. It passes against the compose stack (M9), including a Supporting Document upload and download.
- M10: agent tokens on the forms API (it takes session auth only). The agent write block keys on the operation registry, never on the HTTP method (`ghg` validate is a POST that only reads).
- M11: re-run B1 on the environment going live and import that export.
- Legacy password hashes (bcrypt and 64-hex SHA-256) are accepted when the old users are imported (M11), which needs a bcrypt library; ask then.
- The Playwright specs `frontend/e2e/approvals.spec.ts` and `frontend/e2e/ghg-protocol.spec.ts` have never run. They need the stack plus `E2E_EMAIL`/`E2E_PASSWORD` (org admin) and `E2E_SUPER_EMAIL`/`E2E_SUPER_PASSWORD` (Super Admin).
- The M5 to M7 screens have had no phone-width check.
- The dashboard chunk is about 600 kB; split it when the dashboard next changes.
- Reports: the synchronous GHG PDF and client-ready deck renders call Gotenberg inside the request transaction (`ATOMIC_REQUESTS` plus the tenancy scope), holding a database connection for the render. Build the data in the transaction and render after it when load calls for it.
- Reports: a job whose worker dies mid-build stays "processing" until the daily cleanup; the screens stop waiting at their own limits. Mark a "processing" status older than the build limit as failed in `reports/jobs.py` `read`.
- Reports: after the Word job's deadline, AI calls already started run to completion in their threads and are billed. Pass the remaining deadline as each SDK call's timeout if the cost matters.
- The Word report can't finish in the local stack without `OPENAI_API_KEY` (the cover is required, as today); it has been run only with fake providers.
