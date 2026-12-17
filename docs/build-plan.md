# v1 build plan: GHG

Build order for the first release. Each milestone lists what to read and when it is done. Take one milestone at a time and get the owner's sign-off before starting the next. The rules in `AGENTS.md` apply throughout, especially "behaviour stays the same".

Each milestone ships backend and frontend together: operations, API, screens and tests.

## Bridge tasks (need the old app)

Three tasks have to run the old app's code, read-only, against the `main-dev` snapshot at `D:\esgtech-maindev` and the development database. They write their output under `D:\esgtech-rebuild-golden`. Do them from a session working in the old repository, not from this one.

| Task | Output | Needed by |
|---|---|---|
| **B1 Form and factor export.** Call today's `getFormConfig` and `getGhgFormConfig` for every question, form year and option combination, plus the CEA periods, and save the merged result (proposal section 6.1). | `factor-export/`: one JSON file per method, question and year | M3 |
| **B2 GHG Protocol replay.** Extend the golden replay to C1–C15 rows using today's protocol calculator, so those 41,477 rows stop being "unverified". | A new run folder with C1–C15 recomputed and matched | M5 |
| **B3 Translation export.** Export today's `ui_translations`, `ui_translations_v2` and the per-locale question names in `questions`, with no client data (ADR 0024). | `translations/`: one JSON file per table and locale | M9 part C |

Factors and form definitions are not client data. After checking that B1 holds no org-specific rows, it can be committed to this repository as seed data. B2 output stays in the golden folder.

## M0 Foundation

- Repository layout from `AGENTS.md`: `backend/` with Django, `frontend/` with Vite.
- docker compose with Postgres 18 and the API. One command starts everything locally.
- CI on every push: Ruff, mypy strict, pytest with Testcontainers, frontend type check, lint and build, and the check that every Django app has an `AGENTS.md`.
- The skeleton for the operation layer: how an operation declares its input schema, permission and dry-run. Prove it with one trivial operation, end to end, including the generated frontend client.
- Health endpoint. Settings read from environment variables, with a `.env.example` holding names only.

**Done when:** a fresh clone runs with one command, CI passes, and the sample operation works from the browser.

## M1 Accounts, organizations, tenancy, audit

Read: `_platform/auth-and-permissions.md`, `_platform/multi-tenancy.md`, `_platform/tenant-enforcement.md`, `_platform/data-model.md`, `accounts.md`, `organizations.md`, `permissions.md`, `audit.md`, `security-findings.md`.

- Sign-in, sessions, password reset and rules, "login as" for staff, roles and feature access, as today but secure.
- Organizations: tenant record, measurement year, Scope 3 method, maker-checker switch.
- RLS policies, the org-scoped manager, and per-operation permission checks.
- Append-only audit log with a database trigger.

**Done when:** the permission matrix from the specs is covered by tests, and a test proves that every org-scoped table returns nothing across orgs.

## M2 Sites

Read: `sites.md`, and `permissions.md` for the org users rules.

Create, edit, delete, limits, lock and unlock.

Also: an org admin adds and edits their own org's users with their sites (`permissions.md`, "Org users insert / update"), carried from M1.

**Done when:** every operation in `sites.md` behaves as specified, including its edge cases.

## M3 Forms and factors

Read: `docs/proposals/question-and-factor-data.md` (all of it), `factors.md`, `question-catalog.md`, `catalog/`. Needs B1.

Shipped in two parts (owner's decision, 2026-12-15).

**M3a Forms, factor tables and the proof**

- Form structure files in `backend/ghg/forms/`, one per real version, with a JSON Schema and a CI check.
- Factor tables from proposal section 5.2. Runtime lookup that maps one-to-one to today's rules (section 5.3).
- Importer that loads the B1 export, committed as seed data.
- The forms API that the frontend and agents use to render and validate each question.

**M3b Publication workflow** (ADR 0013, ADR 0014)

- Admin workflow: draft, import a DEFRA workbook, diff against last year, approval by someone other than the maker, publish (section 5.4).
- CEA rows, the staff factors screen, and the two new staff grants.

Defaults for the proposal's section 7 decisions: one shared lookup that matches what reports use today; migrate orphan contexts and empty source maps as they are and flag them; only platform staff approve a factor set; a year with no factor set falls back to the latest earlier year, as today.

**Done when:** the factor-level check passes: every method, question, year and option combination returns the same factor as B1, bit-equal (M3a). DEFRA years after the last set return that set, as reports do today; the importer report lists those extra keys. Signed off by the owner on 2026-12-15: 2027 entries may use the 218 units today's 2027 entry form lacks (Q3 165, Q4 26, Q8 25, Q19 2); every factor both offer is identical. M3b is done when a set goes from draft to published only through a second staff member.

## M4 Entries and calculation: DEFRA Q1–Q19

Read: `entries.md`, `calculation.md`, `_platform/json-shapes.md`, `catalog/`.

- Monthly per-site entry capture for Q1–Q19: create, edit, delete, skip, bulk.
- Calculation in `Decimal`, with the factor snapshot stored on the entry.
- Dry-run on every write.
- Entry screens rendered from the forms API.

**Done when:** all 26,389 golden Q1–Q19 rows that matched in the old app match in the new one, with zero new differences.

## M5 GHG Protocol C1–C15

M5, M6 and M7 are built together in one commit, M5 and M7 before B2, each signed off on its own (ADR 0019).


Read: the C1–C15 sections of `entries.md` and `calculation.md`, `question-catalog.md`. Needs B2.

**Done when:** every C1–C15 row that B2 verifies matches.

## M6 Approvals

Read: `approvals.md`.

Maker-checker for GHG entries: submit, approve, reject, and how the org switch changes what counts. Staff change requests and edit-access requests are in scope (A6).

**Done when:** the flows in `approvals.md` pass end to end, and the approval state feeds the totals exactly as specified.

## M7 Dashboard and totals

Read: `dashboard.md`, `intensity.md`, the defaults table in `v1-ghg-decisions.md` (A8–A11).

- The GHG dashboard: totals by period, site, scope and question.
- Site and organization intensity (A3).
- One totals engine. Every other summary in the app calls it.

**Done when:** the golden detail, monthly, yearly and intensity files match.

## M8 Reports

Read: `reports.md`, `dashboard.md#reports-and-exports`.

GHG report as PDF and Excel. Client-ready report: Word with AI-written text, PPTX and a PDF deck (A4). Dashboard-to-PDF (A5).

**Done when:** report numbers match the M7 totals for the golden orgs, and each report renders for an org with both Scope 3 methods.

## M9 Platform features

Read: `files.md`, `_platform/files-and-storage.md`, `notifications.md`, `_platform/notifications.md`, `translations.md`, `navigation.md`, `_platform/jobs-and-schedules.md`.

Attachments on entries, emails and the in-app inbox, translations in 14 locales (A2), the staff landing page with cross-organization totals (A7), and scheduled jobs.

**Done when:** each spec's operations and edge cases are covered by tests.

## M10 Agent layer

Read: `_platform/ai-features.md` and the agent rules in `AGENTS.md`.

- MCP endpoint that exposes the operation layer. OAuth tokens for agents, acting on behalf of a user.
- Pending actions: an agent proposes a change, the server dry-runs it and stores it, and a person confirms, edits or rejects it. Confirmation re-validates. A stale action expires. Confirming twice never creates a duplicate.
- Review queue screen with bulk confirm.
- Per-org switch for outside agents, off by default and controlled by Growlity.

**Done when:** an agent can fill a month of entries for a site, nothing is saved until a person confirms, and the audit log shows both the agent and the confirming user.

## M11 Data migration

Read: `_platform/data-model.md`, `_platform/json-shapes.md`.

Move data from MySQL to Postgres one organization at a time. Entries keep their stored values. After each org, reconcile totals per org and period against the old app.

**Done when:** every org reconciles with zero differences, apart from known exceptions the owner has signed off.
