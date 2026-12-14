# Review: translations.md

Reviewer: independent, fresh. Selection method: every distinct factual claim was listed per operation, then every operation was covered at least once. 24 claims were read at source in D:/esgtech-main-dev (read only; no key file or .env opened). Claims 1-15 are the logged sample, 16-24 are extra. No live requests.

## Claims checked

|#|Claim|Citation|Verdict|
|---|---|---|---|
|1|14 locales, default `en`, cookie `app_locale`|src/utils/locale-constants.ts:1-19|CONFIRMED|
|2|Locale resolution: `NEXT_LOCALE`, then `app_locale`, then `en`; invalid skipped|src/utils/locale-cookie.ts:11-17; src/utils/locale-constants.ts:23-32|CONFIRMED, fallthrough to second cookie added (fixed)|
|3|Set locale: trim, lowercase, enum; 400 and 500 messages; two cookies, 1 year, Lax, not httpOnly|src/app/api/user/locale/route.ts:10-58|CONFIRMED|
|4|Any visitor can set the locale (no session needed)|src/proxy.tsx:190-199; src/app/api/user/locale/route.ts:25|CONFIRMED|
|5|15 namespaces loaded; fallback to English file; `decarbonisation` throws|src/i18n/request.ts:13-62|CONFIRMED|
|6|`esgScorePdf` merged per key with English fallback|src/i18n/esgReportMessages.ts:5-35|CONFIRMED, missing-file throw added (fixed)|
|7|Missing message key silent, key rendered|src/i18n/request.ts:83-89|CONFIRMED|
|8|L1 cache: 5000 entries, oldest evicted, key `locale:sha256`|src/services/translation/translation-service.ts:28-41|CONFIRMED|
|9|DB lookup by flag: v2 by text, legacy by hash; read error treated as miss|src/models/translation-models/translation-model.ts:38,47-90|CONFIRMED|
|10|Google call: `text/plain`, source `en`, `zh-CN`, chunks of 250, glossary when set|src/services/translation/translation-service.ts:182-216|CONFIRMED, location `global` and parallel chunks added (fixed)|
|11|Failed chunk or missing client returns English and persists nothing|src/services/translation/translation-service.ts:242-255|CONFIRMED|
|12|Dual write; active table failure throws, other only logged|src/models/translation-models/translation-model.ts:132-193|CONFIRMED|
|13|`translateTexts`: html, protected spans, 1024 strings or 30,000 chars, region by glossary, count mismatch throws|src/services/translation/translation-service.ts:269-377|CONFIRMED, glossary result field added (fixed)|
|14|Quality check order and rules|src/services/translation/checkTranslation.ts:8-18|CONFIRMED|
|15|Typed text: unchanged results are not stored|src/lib/supplier-assessment/translation.ts:341-346|CONTRADICTED: `unchanged` is stored, other problems are logged and not stored (fixed)|
|16|Schema translator: collected keys, skipped keys, lookup order, "Enter/Select X" templates, error returns original|src/services/translation/schema-translator.ts:76-241|CONFIRMED, "no Google call" added (fixed)|
|17|Supplier library: 13 targets, jobs per language, failure throws `translationFailed`|src/lib/supplier-assessment/translation.ts:13-15,83-109|CONFIRMED|
|18|Questionnaire translation guarded by name, description and source_locale; hash set only if all succeeded|src/lib/supplier-assessment/translation.ts:216-247|CONFIRMED, partial-failure overwrite added (fixed)|
|19|Queue: job merge resets attempts; source language set only if missing, scoped by org|src/lib/supplier-assessment/translation.ts:275-295|CONFIRMED|
|20|Process: write guarded by text and language; complete deletes job; 5 attempts logs "gave up"|src/lib/supplier-assessment/translation.ts:353-381|CONFIRMED|
|21|Cron: secret check, 50 jobs, attempts below 5, older than 2 minutes, drop orgs without the feature, messages|src/lib/supplier-assessment/translation.ts:385-407; src/app/api/cron/supplier-translations/route.ts:5-17|CONFIRMED|
|22|Materiality `translateRow`: targets exclude source and reviewed; `unchanged` fails; failed locales skipped; hash only if all succeeded|src/lib/materiality-assessment/translation.ts:79-126|CONFIRMED|
|23|Materiality manual edit: body limits, strict fields, audit|src/app/api/admin/materiality-assessment/translations/[table]/[id]/route.ts:12-50|CONFIRMED, saveTranslation rules missing (fixed)|
|24|`src/translate/index.ts` is English only, imported by 108 files|src/translate/index.ts:415-450; count of `@/translate` imports|CONFIRMED (108 files)|

Also confirmed: feature `supplier_assessment.text_translation` is custom-plan only and starts locked (src/lib/feature-access/catalog.ts:244-249); decarbonisation action translation defaults of 10,000 ms timeout and concurrency 3 and the exact-title-and-description fingerprint (src/services/decarbonisation/action-translation.service.ts:289-326,520).

## Corrections applied to translations.md

1. Operation `translateBatch`: location is `global`, chunks run in parallel; glossary is sent under `global`, which `translateTexts` says is rejected (translation-service.ts:182,212-216,340-341). Opened question 6.
2. `translateBatch`: results are keyed by trimmed text; an empty Google result is saved as the English text (translation-service.ts:52,167-168,223,235-240).
3. Supplier typed text: corrected the claim about `unchanged` (translation.ts:341-346).
4. Materiality manual edit: a hand edit adds the locale to `reviewed_locales`; 404 rules for bad id, deleted row or source locale; org-0 scope for questions and groups (translationCoverage.ts:129-153).
5. Plan gate: every non-custom plan is `hidden`; `/api/user/locale` is not gated by the proxy.
6. Message loading: `esgScorePdf` missing file breaks the request config (request.ts:60; esgReportMessages.ts:27-35); a valid second cookie is used.
7. Schema translator never calls Google; precedence of offline catalog sources recorded; open question narrowed.
8. Mask pattern limits (glossary.ts:44); questionnaire translation overwrites previously stored languages on partial failure; materiality protected terms use undeleted frameworks only; supplier read uses `JSON_UNQUOTE`; decarbonisation queue limits (20 waiting, 5,000 ms acquire).

## Residual gaps

- Not re-read: the decarbonisation service beyond the defaults and fingerprint, `src/server/ai/ghg-word-report/translateLabels.ts`, `background-translator.ts` (caller-less claim), and the admin translations listing route and page.
- Open questions on `ENABLE_I18N_V2` cutover, user-level locale persistence and production glossary configuration need operations knowledge or the database.
- Whether offline catalog keys collide needs the message JSON files compared.

## main-dev update (d4a35ffd2)

Source: D:/esgtech-maindev. Old tip for diffs: 344299c81. Drift list: 3 of 25 cited files changed.

### Claims re-verified against main-dev

- `feature-access/catalog.ts`: the supplier text translation key, its plan rule (custom only, starts locked, otherwise hidden) are now at 253-258 (+9). Behaviour unchanged.
- `proxy.tsx`: `/api/user/locale` is still not gated; the block cited moved to 191-200 (+1).
- `action-translation.service.ts`: removed `resetDefaultActionTranslationLimiter` (test helper) and `mapConcurrent` (no callers elsewhere in the doc). Re-read and renumbered: target locales (10-24), fingerprint (323-326), reuse of completed locales (533-540), limiter defaults 3 / 20 / 5,000 ms (174-176, 271-279), per-locale timeout default 10,000 ms (496-505), protected terms (340), numbers and units (370-409), `zh` and `hi` sanitizing (411-427), count mismatch (700, 454).
- Other files cited (`request.ts`, `esgReportMessages.ts`, locale files, `translation-service.ts`, supplier and materiality translation, cron route) are not in the drift list and show no diff.

### What changed

1. Decarbonisation action translation: the POST route now accepts `customIds` beside `actionIds`, needs at least one id overall, and returns 403 "Actions are unavailable for this organization." when neither the Actions nor the Roadmap feature is enabled (route.ts:16-44, 178-183). New `localized-lever.service.ts` translates edited AI items and custom Actions from their edited text with a stale-source guard. Added to the doc.
2. Generation can return localized title and description from the model; unchanged, empty or number-losing copies are dropped (generation-orchestration.server.ts:67-92). Added.
3. New KPI message loader `src/i18n/kpiMonitoring.ts` loads its own namespace outside `request.ts` with per-key English fill and whole-file English fallback. Added as Load UI messages step 7.
4. Three edge cases and one open question added; sources list extended; header now cites D:/esgtech-maindev.

### Removed or added

- Removed: the two deleted exports above (not documented by name earlier).
- Added: lever translation, `customIds`, the Actions-unavailable 403, KPI messages loader, `withEnglish` reuse.
- Checked for new files in the module directories (src/services/translation, src/i18n, src/translate, locale cookie, user locale route, supplier and materiality translation, cron routes): only `src/i18n/kpiMonitoring.ts` is new and `src/i18n/supplierAssessment.ts` only exports `Tree` and `withEnglish`.

### Gaps

- Whether every locale ships `kpiMonitoring.json` was not compared.
- `localized-action-plan.service.ts` changed (single-row helpers removed); only the batch path used by the route was read.
- Open questions on `ENABLE_I18N_V2`, glossary configuration and user-level locale persistence are unchanged and still need operations knowledge.
