# Review: decarbonisation.md

Reviewer: independent (not the writer). Spec reviewed: `docs/spec/decarbonisation.md`. Inventory: `docs/spec/inventory.md:317-344`. Paths below are relative to `D:/esgtech-main-dev/` unless stated. No live requests were made; no source was modified; no secrets were read (env var names only).

Selection method: no random generator or seed was used. I numbered the cited factual claims in document order per section (Actors, Data, Operations, Calculations, Screens, Reports, Edge cases) and took a spread of 20 across all sections, so each section is sampled. Checked count: 20 (minimum is 15).

## Claim log

| # | Claim in the spec | Source checked | Verdict |
|---|---|---|---|
| 1 | Every Target read or write calls `resolveContext`, which throws 403 "Decarbonisation is available only to organization administrators." for a non-`org_admin` | `src/models/decarbonisation-models/target.service.ts:96-97` | Confirmed |
| 2 | `allsites` is refused with 403 when the admin has a restricted site list; site token 403 stays 403, anything else becomes 404 | `target.service.ts:99-108` | Confirmed |
| 3 | Report routes re-read user, session and expiry and require role and the `decarbonization` feature | `src/models/decarbonisation-models/management-report.api.ts:14-40` | Confirmed. Spec omitted the two 401 messages ("Sign in to view this report.", "Session is no longer authorized. Sign in again.", `:17,32`). Added. |
| 4 | `mayManageActions` is `role === "org_admin" && !impersonated` | `src/models/decarbonisation-models/selected-actions.ts:87-89` | Confirmed |
| 5 | Target create, edit, activate, archive and restore do not check impersonation | `src/app/api/user/decarbonisation/targets/route.ts:21-31`; `src/models/user-models/AuthUser.ts:68-71` (`getAuthUser` returns the user whether impersonated or not) | Confirmed |
| 6 | Checklist read and write throw 403 while impersonating (`personal-checklist/route.ts:19,27`) | `src/app/api/user/decarbonisation/targets/[id]/personal-checklist/route.ts:19,28` | Partly wrong. PUT guard is at line 28, not 27. Messages were not given: "Personal checklist access is unavailable while impersonating." (GET), "Personal checklist changes are unavailable while impersonating." (PUT). Corrected. |
| 7 | Only Action plan, Action AI and checklist **writes** refuse an impersonated session | `src/models/decarbonisation-models/action-plan-items.service.ts:495-502` (`readDynamicActionPlan` throws 403 when impersonated); `src/models/user-models/aiConsent.server.ts:17-21` (`readAiConsentSettings` throws 403 "A current organization account is required." when impersonated, used by GET and POST of action-recommendations at `src/app/api/user/decarbonisation/targets/[id]/action-recommendations/route.ts:199,253`) | **Wrong.** Action plan GET and Action recommendations GET are also refused while impersonating. Table and bullet corrected. |
| 8 | Create refuses non-Growlity approach (422 text), physical intensity (422 text) and activate on a provisional baseline (422 text) | `target.service.ts:1176-1178`, `:1182-1184`, `:1189-1191` | Confirmed (all three messages match) |
| 9 | Activate: baseline, DRAFT, snapshot, activation issue, single ACTIVE per org and site scope, with 409 message | `target.service.ts:63-94` | Confirmed |
| 10 | Base year ≥ 2015, target year ≤ 2050; valid target endpoint `targetYear > max(baseYear, current period year)` | `src/models/decarbonisation-models/reporting-periods.ts:2-3,194-200` | Confirmed |
| 11 | FY month position `((month − 4 + 12) mod 12) + 1`, year−1 when month < 4, range Apr Y to Mar Y+1, "now" in Asia/Kolkata | `reporting-periods.ts:65-89` | Confirmed |
| 12 | Period state: `future`, `partial` if current or some scopes, `complete` only if finished with all three scopes | `reporting-periods.ts:417-432` | **Incomplete.** A period with no observed scope returns `unavailable` (current or historical). The spec never named that state. Added. |
| 13 | SBTi submission year is the calendar year even for FY organizations | `reporting-periods.ts:323-325` | Confirmed |
| 14 | Near-term if `targetYear == 2030` or 5 ≤ yearsAhead ≤ 10; long-term if yearsAhead > 10 and ≤ 2050; else unsupported | `src/models/decarbonisation-models/framework-minimum.ts:10-27` | Confirmed |
| 15 | Target API error mapping and id pattern `^[1-9]\d*$` | `src/models/decarbonisation-models/target.api.ts:5-27` | Confirmed |
| 16 | `GENERATE` and `CONTINUE` rate limit 4 per 60 s per org and user, 429 with `Retry-After` | `src/app/api/user/decarbonisation/targets/[id]/action-plan/route.ts:83-89` | Confirmed (default `Retry-After` 60 when the limiter gives none) |
| 17 | Action plan POST operations table: `ACTIVATE` has no message, `SAVE_SELECTION` returns "Action plan saved" | `action-plan/route.ts:133-143` | **Wrong.** `ACTIVATE`, `SAVE_ACTIONS` and `SAVE_SELECTION` all return "Action plan saved". Also missing: "Concurrent Action generation loaded" (`:113`), 409 "Generated Actions are no longer current. Reload before retrying." (`:119`), the 503 storage-width message (`:53`), `maxDuration` 800 s (`:15`), GET message "Action plan loaded" (`:72`), revision bounds (`action-plan-items.service.ts:874,933`). Corrected. |
| 18 | 403 "Current Actions consent is required." (`action-plan-items.service.ts:250`) | `action-plan-items.service.ts:248-250`; `src/models/user-models/aiConsent.server.ts:12-15,40` (consent decision is always automatic) | Confirmed line, but the spec did not say it can never fire. It is only reached by ACTIVATE and SAVE paths, and the decision is always `NONE`. A missing membership throws `AiConsentError`, which the action-plan route does not map, so it becomes 503 (`action-plan/route.ts:60-62`). Added. |
| 19 | Receipt is HMAC-signed, valid 15 minutes, bound to user, org, session, query, fingerprint | `src/models/decarbonisation-models/management-report-receipt.ts:7-35,72-90` | Confirmed. Signing key is the first of two secret env vars with length ≥ 32 (`:20-26`); names only recorded. |
| 20 | Export order: cross-origin, session and role, no key 503, receipt, rebuild, translate and render, rebuild again | `src/app/api/user/decarbonisation/management-summary/export/route.ts:72-126` | **Order wrong.** Body parse (400 "Invalid management report request.") and the preview-is-PDF-only check happen before the signing-key check. Roadmap visual titles are translated as well as Action titles (`:42-55`). Corrected. |
| 21 | File name rule | `src/models/decarbonisation-models/management-report.ts:189-200` | Confirmed; fallback `organization-<id>` when the ASCII name is empty, `none` and `v0` when no Target. Added. |
| 22 | Counted lever saving `saving × timeShare`, with not-counted reasons | `src/models/decarbonisation-models/action-reduction.ts:272-281,350-364` | Confirmed |
| 23 | Group result: identified, remaining gap, coverage %, headroom | `action-reduction.ts:366-396` | Partly. Coverage is null when required = 0 (`:388`). Added. |
| 24 | Resilience: `INSUFFICIENT`, `RESILIENT`, `FRAGILE` | `action-reduction.ts:406-425` | Partly. Missing `NOT_AVAILABLE` (no eligible lever, or required ≤ 0, `:411-413`). Added. |
| 25 | Completion date is the user end date, else horizon from anchor capped the day before the target year | `src/models/decarbonisation-models/generationAnnualPlanning.ts:179-221` | Confirmed. Added the both-dates rule and timing basis names. |
| 26 | Roadmap horizons quick wins ≤ 2, medium ≤ 5, strategic ≤ 10 | `src/models/decarbonisation-models/roadmap.ts:215-251` | Confirmed. The anchor year is the current year in Asia/Kolkata (`src/app/(user)/decarbonisation/targets/components/RoadmapView.tsx:453`), which answers part of the screen gap. |
| 27 | Catalog version `1.2.1`, previous `1.2.0`, legacy `1.1.0`, example codes | `src/models/decarbonisation-models/action-catalog.ts:4-6,388-419` | Confirmed. Catalog has 32 families; full list now in the spec. |
| 28 | `aiConsentDecision` always returns reason `NONE`, both flags false, all 7 categories | `src/models/user-models/aiConsent.ts:18-35`; `aiConsent.server.ts:12-15` | Confirmed |
| 29 | Action AI POST needs org_admin, not impersonated, consent, provider key, provenance; hash must match | `action-recommendations/route.ts:241-261` | Confirmed; the rest of POST (rate limit, revalidation, result shaping) is now documented. |

## Corrections applied to the spec

1. Actors and permissions: impersonation bullet and table now cover action-plan GET, action-recommendations GET and POST, generation, checklist (messages and `:19,28`). Report session 401 messages added. `maker_checker_enabled` mentioned as unused by this module.
2. Operations: Action plan table (messages, revision bounds, rate limit, duration); checklist messages; Submission preparation and SBTi readiness now point to full rules; Action recommendations POST documented in full; new AI consent section (mode, policy version, 7 categories, filter rules, generation consent).
3. Operations: Management summary export order corrected; filename fallbacks; Word label locale rule.
4. Data: Action catalog version 1.2.1 listed in full (32 families), source code table, requirement rules, previous and legacy differences.
5. Calculations: `unavailable` period state; Action applicability algorithm and target compatibility; SBTi readiness checks (10 rules), unified readiness engine, Scope 3 completeness items and company evidence; gap, resilience and annual planning details.
6. Screens: API call map per screen, Roadmap ordering and anchor year, English UI copy by screen from `src/messages/en/decarbonisation.json`.
7. Edge cases: new KEEP/FIX/DECIDE items (catalog has no dependencies or exclusions, readiness always partly unimplemented, consent block reasons unreachable, `AiConsentError` shown as 503, `impersonated` argument unused in unified readiness).
8. Open questions 5 and 7 closed or narrowed; question 6 narrowed to what is still not traced; questions 10 and 11 added.
9. Report and export while impersonating: a 403 refusal, "Personal checklist reports are unavailable while impersonating." (`src/models/decarbonisation-models/management-report.service.ts:122,369`), not a dropped checklist. Actors, table and Edge cases corrected.
10. The management summary `checklist` query parameter is ignored in production (`management-report.service.ts:122,369`); added to Edge cases.
11. The Edge-cases claim "no warning was seen in source" for the Target-edit Action reset was wrong: a confirm dialog "Reset Generated and Saved Actions?" exists (`src/app/(user)/decarbonisation/targets/components/ConfigureTargetForm.tsx:566-574,1222-1240`; `src/messages/en/decarbonisation.json:798-799`). Screens and Edge cases corrected; the API itself has no guard.
12. Catalog-selection model (`roadmap.ts`, `selected-actions.ts`) has no traced production writer and the production report `selections` and `scenarios` readers return null (`management-report.service.ts:184-189`); documented in Data, Screens and Edge cases.

## Residual gaps

- Prompt text, structured-output schemas and validation rules for AI generation (`src/services/decarbonisation/generationPlanningPrompt.ts`, `generation-orchestration.ts`) were not traced.
- `action-estimation.ts`, `action-predictive-estimates.ts`, `action-scenarios.ts` formulas not traced.
- Roadmap screen reads the dynamic Action plan (`RoadmapView.tsx:32,462`); how its items map to horizon groups was not traced. The selection-based `buildRoadmap` has no traced production writer, and the report `selections` reader returns null (`management-report.service.ts:184-189`).
- PowerPoint label selection and the remaining locale files (13 others) were not compared with English.
- `src/messages/en/decarbonisation.json` lines after the SBTi peer-sector list were not read.

## main-dev update (d4a35ffd2)
Source: `D:/esgtech-maindev` (snapshot of origin/main-dev), compared with the old branch via read-only `git diff`/`--stat`.

**Claims re-verified against main-dev:** the API surface (15 routes), Target create/edit/activate/finalize/archive flows and messages, site-Target lock, timezone and reporting-period functions, framework minimum and preset checks, peer-data env flag, baseline loading and thresholds, pathway monthly model, Action plan route (operations, limits, rate limit, errors), lever rules, AI consent and provider, management summary and export routes, personal checklist route, readiness (report-only), tabs and page loading, Roadmap grouping, annual planning, scenario methods and calculation, catalog.

**Changed:** `restore` removed (archive is now permanent); `/baseline` GET/POST added; site Targets read-only; "now" uses the organization's timezone (old Asia/Kolkata FIX closed); monthly pathway fields replaced; consent filtering removed; provider models changed (`claude-haiku-5-5`, fallback `gpt-6-luna`); generation runs in the background with 202; lever edit/custom operations added, `RESET_*` replaced by `REGENERATE*`; management report uses `en` number format and a snapshot cache; Roadmap has 3 timeline buckets; tracking tab shows only the personal checklist; Action reduction gap replaced by the annual portfolio sum.

**Removed:** action-recommendations, restore, sbti-readiness-summary, submission-preparation routes; unified readiness, Scope 3 and company evidence models; catalog-selection model and `roadmap.ts` grouping; `action-estimation`, `action-predictive-estimates`, `action-scenarios`, the action-AI demo.

**Added:** six catalog families (#33–#38) plus codes C8 and C13, `site-targets.ts`, `organization-clock.ts`, `targets/actions.ts`, `[id]/baseline/route.ts`, lever edit and custom tables, `kit/` Word report folder.

**Gaps:**
- The drift list omitted many changed cited files (`pathway.ts`, `reporting-periods.ts`, `framework-minimum.ts`, `target-peer-median.ts`, generation scenario/annual files, `action-planning`, `management-report-*`, `framework-registry`, `target-minimum-comparison`). They were found with `git diff --stat` and re-verified.
- Not re-read: English copy in `en/decarbonisation.json`, `generation-source-projection`, `action-source-evidence.server`, `dashboard-*`, `target-method.service`, `target-gap.ts`, `pathway-table-data`, `management-report-visuals`/`-presentation`, `decarbonisation-export-model`, `baseline/route.ts` and `monthly-inventory` line numbers beyond those cited.
- `submission-preparation.ts` grew about 24 lines; line cites in the readiness checks section are approximate, and the accepted method versions for the ambition row were not re-read.
- Catalog rows #34–#38 steps and the old line cites inside the catalog notes were not re-read; applicability cites may be off by one line.
- `DECARBONISATION_CHANGES.md` says lever amounts have "no cap", while the code caps them at the scope's base-year emissions; the code was followed.
