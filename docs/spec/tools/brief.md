Document the current ESGtech.ai product for a new team rebuilding only from these documents. Work in D:/esgtech-rebuild/docs/spec, inventory.md maps owners. No subagents. Others work concurrently, leave their files alone. The spec source is D:/esgtech-maindev, an extracted snapshot of origin/main-dev at d4a35ffd2; cite paths relative to it. D:/esgtech-main-dev is a checkout of an older branch: never use it as the source, and never edit, delete, format or commit there, run dev, build, migrations, DB or write scripts against it. Treat both folders as read only. Never read or copy secrets. Skip .env*, *key*.json, credentials and tokens. Config names and purposes only. No client data, only made-up examples. Ignore dead code, scratch, backups, one-offs. Cite every rule, formula, validation and permission with relative path:line. Observed behavior only, no new design, framework details or styling. Document uncertainties and contradictions as open questions. Short summary only.
Module template, use these exact sections
# Module
## Purpose
## Actors and permissions
Who can view/create/edit/delete/approve from _platform/auth-and-permissions.md.
## Data
Entities, fields, types, required, allowed values, defaults, link _platform/data-model.md.
## Operations
Subsection each, trigger, exact inputs, validations, messages, ordered rules, side effects, results, citations.
## Calculations
Exact formulas, units, conversions, rounding, selection, fallbacks, worked example per formula.
## Screens
Each screen, content, filters, actions, empty/error states, access.
## Reports and exports
Each format, section contents, number sources.
## Edge cases and quirks
KEEP / FIX / DECIDE each.
## Open questions
## Sources
Platform docs use topic-specific structure. For reviews independently check 15 random claims against source and identify missing operations/rules, give precise corrections with citations. No live requests.
