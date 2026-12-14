# ESGtech.ai behaviour specs

These documents describe what the current ESGtech.ai platform does, so it can be rebuilt without reading its code. They record observed behaviour only. Where the code was unclear, contradictory or looked wrong, the spec says so and the item is listed in [open-questions.md](open-questions.md) instead of being resolved by guesswork.

## First release scope

The first release of the new platform covers GHG emissions only, with both Scope 3 methods: DEFRA (questions Q1–Q19) and GHG Protocol (categories C1–C15). The other modules (ESG, BRSR, KPI, decarbonisation, materiality, suppliers and the rest) follow later, one at a time. The new platform keeps the current logic: calculation, totals and business rules behave exactly as described here, including items marked FIX or DECIDE. Security problems are not carried over, and form definitions and emission factors get a new storage model. The full rule and its few defaults are in [v1-ghg-decisions.md](v1-ghg-decisions.md#owner-decision-keep-the-current-logic-2026-12-12).

## How to read them

1. [_platform/glossary.md](_platform/glossary.md) for the domain terms (scopes, Q1–Q19 and C1–C15, context keys, financial year, BRSR principles).
2. [_platform/data-model.md](_platform/data-model.md), [_platform/auth-and-permissions.md](_platform/auth-and-permissions.md) and [_platform/multi-tenancy.md](_platform/multi-tenancy.md). Every module spec builds on these.
3. The GHG core, in dependency order: [factors](factors.md) → [entries](entries.md) → [calculation](calculation.md) → [sites](sites.md) → [approvals](approvals.md). [question-catalog.md](question-catalog.md) and `catalog/` hold the field-level definition of every question and form year.
4. Any other module, as needed.

Before building a module, read its **Edge cases and quirks** and **Open questions**. Items there are marked:

- **KEEP**: current behaviour is intended; rebuild it.
- **FIX**: current behaviour is a bug; rebuild the corrected behaviour.
- **DECIDE**: a person has to choose. Collected in [open-questions.md](open-questions.md).

Security problems found in the current app are in [security-findings.md](security-findings.md). Don't carry them over.

## Conventions

- The source is branch `main-dev` at commit d4a35ffd2 (5 Dec 2026). Citations are `path:line` relative to the repository root at that commit. They point to evidence, not to code to port.
- Examples use made-up organisations, sites and numbers. No client data is in these documents.
- Module specs follow one template: Purpose, Actors and permissions, Data, Operations, Calculations, Screens, Reports and exports, Edge cases and quirks, Open questions, Sources. Platform documents use a topic-specific structure.

## Layout

| Path | Contents |
|---|---|
| [inventory.md](inventory.md) | Every page, API handler, server action, job and maintained script, each assigned to exactly one module (0 unassigned) |
| [progress.md](progress.md) | Status checklist |
| `_platform/` | Cross-cutting documents (below) |
| `*.md` | One spec per module (below) |
| `catalog/` | 228 generated question-year files: fields, options, units, context keys |
| `reviews/` | One independent review log per spec: claims checked against source, verdicts, corrections applied |
| `tools/` | Scripts that generated the inventory, catalog and open-questions register, plus the writer and reviewer briefs |

Golden comparison data (exported entries, recomputed emissions and report totals) lives outside this repository in `D:\esgtech-rebuild-golden` and must never be committed. See its README.

## Platform documents

| Document | Covers |
|---|---|
| [data-model.md](_platform/data-model.md) | Every table: purpose, key columns, relationships, org scoping, soft delete, unused tables |
| [json-shapes.md](_platform/json-shapes.md) | Shape of every JSON column |
| [auth-and-permissions.md](_platform/auth-and-permissions.md) | Sign-in, sessions, password rules, roles, feature access, permission matrix per module |
| [multi-tenancy.md](_platform/multi-tenancy.md) | How organisation isolation works and where it is missing |
| [tenant-enforcement.md](_platform/tenant-enforcement.md), [tenant-scope-index.md](_platform/tenant-scope-index.md) | Per-handler record of how org isolation is enforced |
| [integrations.md](_platform/integrations.md) | External services and the environment variable names they use |
| [jobs-and-schedules.md](_platform/jobs-and-schedules.md) | Cron and background jobs, maintained admin scripts |
| [files-and-storage.md](_platform/files-and-storage.md) | Uploads, storage, access, generated files and cleanup |
| [notifications.md](_platform/notifications.md) | Every email and in-app notification |
| [ai-features.md](_platform/ai-features.md) | Every LLM feature: inputs, data read, provider, prompts, writes |
| [glossary.md](_platform/glossary.md) | Domain terms |

## Modules

All specs below have been independently reviewed against source, with corrections applied.

| Spec | Module | Scope |
|---|---|---|
| [factors.md](factors.md) | Emission factors | Factor data, CEA and exceptional factors, admin edit, import and clone |
| [entries.md](entries.md) | GHG assessment entries | Monthly per-site capture for Q1–Q19 and C1–C15 |
| [calculation.md](calculation.md) | GHG calculation and aggregation | Per-entry tCO2e and every rollup path |
| [question-catalog.md](question-catalog.md) | GHG question catalog | Index of `catalog/` |
| [sites.md](sites.md) | Sites | Facilities, limits, lock and unlock |
| [approvals.md](approvals.md) | Approvals | Maker-checker, change requests, access requests |
| [dashboard.md](dashboard.md) | GHG dashboard | Totals by period and site |
| [intensity.md](intensity.md) | Intensity metrics | Site and organisation intensities |
| [operations.md](operations.md) | Operational metrics | Monthly per-site business figures |
| [esg.md](esg.md) | ESG data management | ESG disclosures per site and company |
| [score.md](score.md) | ESG score | Scored ESG assessment |
| [brsr.md](brsr.md) | BRSR | SEBI BRSR report for India |
| [materiality.md](materiality.md) | Materiality | Stakeholder survey and material topics |
| [suppliers.md](suppliers.md) | Supplier assessment | Supplier questionnaire, portal and scoring |
| [decarbonisation.md](decarbonisation.md) | Decarbonisation | Reduction targets and actions |
| [kpi.md](kpi.md) | KPI monitoring | KPI catalogue, targets, progress, deck |
| [reports.md](reports.md) | Reports and exports | PDF, DOCX, PPTX, XLSX and XBRL outputs |
| [files.md](files.md) | Attachments and documents | Evidence and file access |
| [organizations.md](organizations.md) | Organisations | Tenant record and settings |
| [permissions.md](permissions.md) | Users, roles and feature access | Who may do what |
| [accounts.md](accounts.md) | Accounts and auth | Sign-in, sessions, passwords |
| [notifications.md](notifications.md) | Notifications | Inboxes and email |
| [assistant.md](assistant.md) | AI assistant | Chat assistant, AI settings, corrections |
| [translations.md](translations.md) | Translation and i18n | 14 locales, machine translation |
| [audit.md](audit.md) | Audit and admin logs | Activity log and its screens |
| [question-builder.md](question-builder.md) | Admin question builder | Versioned form definitions |
| [resources.md](resources.md) | Resources and help | Help requests and resources |
| [sync.md](sync.md) | Growlity sync and developer tools | Content sync, developer mappings |
| [navigation.md](navigation.md) | Navigation and platform dashboard | Staff landing and cross-org totals |
| [remove.md](remove.md) | Remove candidates | Test and demo endpoints not to rebuild |
