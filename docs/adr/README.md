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

## Open for later milestones

- C4 rich-text editor: M8.
- UI SDK as a shadcn base, and whether allauth's OAuth provider replaces django-oauth-toolkit: M10.
- Staging host, container registry, secrets tooling, domains, AI provider, MCP auth details: at the milestone that needs them.

## Carried into M1 from the M0 review

- RLS: every database user in compose and Testcontainers is the Postgres superuser, and a superuser bypasses RLS. M1 needs a table-owner role for migrations (the `migrate` service) and a separate app role for serving, plus `FORCE ROW LEVEL SECURITY`. The cross-org test must run as the app role.
- Reads: `run_operation` can set the org with `set_config(..., true)`, but GET endpoints don't run inside it. Choose `ATOMIC_REQUESTS` or a per-request setting that resets when the request ends.
- Custom `AUTH_USER_MODEL` before the first `contrib.auth` migration.
- Move CSRF and auth into Ninja `auth=`, so they run before body validation (today a bad body without a token gets 422, not 403).
- `just mig-redo` skips apps whose drafts contain `RunSQL`. Keep RLS policies and audit triggers in their own migration so the rest stays collapsible.
- Playwright runs locally (`just e2e`), not in CI. Add a CI job against compose when the e2e suite grows.
- When Sentry lands (D10), the catch-all 500 handler in `operations/http.py` must report to it explicitly.
