@AGENTS.md

# Skills

Use the skill that fits the work without waiting to be asked, and say in one line which one you loaded. Skills shape how the work is done; they never override `AGENTS.md`, the specs or the ADRs. The look is settled in ADR 0002 as amended by ADR 0023 (brand blue `#4186f3`, Inter, shadcn on Base UI, compact density, collapsible sidebar shell, light and dark), so design skills refine within it and never restyle it. The UI carries no help text.

| When the work is | Load |
|---|---|
| Building or changing a screen, component, form or layout | `frontend-design:frontend-design`, `impeccable`, `all-skills:oiloil-ui-ux-guide` |
| Motion, transitions, interaction polish | `emil-design-eng` |
| Checking a finished screen (accessibility, UX rules) | `web-design-guidelines` |
| A chart, KPI tile or dashboard (ECharts) | `dataviz` |
| New behaviour or a bug fix, test first | `mattpocock-skills:tdd` |
| A bug that resists a first look, or a flaky test | `mattpocock-skills:diagnosing-bugs` |
| Shaping a module, its interface and seams | `mattpocock-skills:codebase-design` |
| Naming domain terms, recording a hard-to-reverse decision | `mattpocock-skills:domain-modeling` |
| Auth, sessions, permissions, RLS, tokens, uploads, anything in `docs/spec/security-findings.md` | `security-review` |
| Writing an `AGENTS.md` or other text agents read | `mattpocock-skills:writing-for-agents` |
| Running the app to see a change work | `run` (or `just up`, `just e2e`) |
| Before showing the owner a change to commit | `code-review`, then the `audit` and `opus-advisor` subagents |
| Writing a pull request body | `mattpocock-skills:pr` |
