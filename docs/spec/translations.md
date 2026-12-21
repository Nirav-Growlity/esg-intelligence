# Translations

Paths are relative to `D:/esgtech-maindev` (origin/main-dev at d4a35ffd2).

## Purpose
Show the UI, form schemas and stored content in one of 14 locales. Machine translation (Google Cloud Translation) fills gaps. English is the source and the final fallback.

## Actors and permissions
- Any visitor, signed in or not, may set the locale cookie (`src/app/api/user/locale/route.ts:25-28`). The signed-in user is only echoed back. Nothing is persisted per user (`:27`).
- Materiality translation edits require `requireAdmin` (`src/app/api/admin/materiality-assessment/translations/[table]/[id]/route.ts:32`). They are written to the audit log (`:43-50`).
- The supplier cron requires `Authorization: Bearer $CRON_SECRET` and returns 401 if the secret is unset or mismatched (`src/app/api/cron/supplier-translations/route.ts:6-8`).
- Supplier typed-text translation is a paid feature, `supplier_assessment.text_translation`. Only custom plans can enable it, and it starts locked. Every other plan gets `hidden` (`src/lib/feature-access/catalog.ts:253-258`).
- `/api/user/locale` is not gated by the proxy. No session is needed (`src/proxy.tsx:191-200`, `src/app/api/user/locale/route.ts:25`).
- Manual materiality translation edits are limited to Growlity-owned rows: for `ma_questions` and `ma_stakeholder_groups` only `org_id = 0` rows match (`src/models/materiality-assessment/translationCoverage.ts:31,150-151`). See _platform/auth-and-permissions.md.

## Data
See _platform/data-model.md.
- **Locale catalog**: `en de fr es it nl pt pl sv da fi ja zh hi`. Default `en` (`src/utils/locale-constants.ts:2-19`). Cookie name is `app_locale` (`:1`).
- **`ui_translations`** (legacy): `id` (uuid), `source_hash` (sha256 of trimmed text), `source_text`, `target_locale`, `translated_text` (`src/models/translation-models/translation-model.ts:5-13`).
- **`ui_translations_v2`**: `id`, `target_locale`, `source_text`, `translated_text` (`:15-22`).
- **JSON `translations` columns**, one key per locale:
  - Supplier: `sa_questions`, `sa_question_options`, `sa_themes`, `sa_pillars`, `sa_questionnaires` (`src/lib/supplier-assessment/translation.ts:54`).
  - Materiality: `ma_isic_classifications(name)`, `ma_topics(name, short_name, description)`, `ma_frameworks(description)`, `ma_questions(text, help_text, option_labels)` and `ma_stakeholder_groups(name)`. Each stores one value per locale inside the column itself, and each table carries `source_locale`, `reviewed_locales` and `translated_hash` (`src/lib/materiality-assessment/translation.ts:11-17`).
- **`sa_translation_jobs`**: `entity`, `entity_id`, `org_id`, `fields` (comma set), `source_locale`, `attempts`, `created_at`. Entities are `answer`, `action`, `campaign` (`src/lib/supplier-assessment/translation.ts:251-255,279-283`).
- **Message files**: `src/messages/<locale>/<namespace>.json` (`src/i18n/request.ts:15`).

## Operations

### Set locale — POST `/api/user/locale`
- Input: `{locale}`. It is trimmed and lowercased, then must be one of the 14 (`src/app/api/user/locale/route.ts:10-14`).
- Invalid → 400 "Invalid locale provided." (`:16-21`).
- Sets two cookies, `NEXT_LOCALE` and `app_locale`: path `/`, 1 year, `SameSite=Lax`, not httpOnly (`:40-48`).
- Error → 500 "Failed to update locale preference." (`:53-58`).

### Resolve locale per request
Order: `NEXT_LOCALE` cookie, then `app_locale` cookie, then `en`. An unsupported or non-string value is skipped (`src/utils/locale-cookie.ts:13-16`, `src/utils/locale-constants.ts:23-32`). A valid `app_locale` is used when `NEXT_LOCALE` is invalid. The `Accept-Language` header and the user profile are not consulted.

### Load UI messages (full template locale preference)
1. Load 15 namespaces in parallel: `common nav ghg materiality sites intensity reports energy esg settings audit brsr auth esgScorePdf decarbonisation` (`src/i18n/request.ts:30-62`).
2. A namespace missing for the locale falls back to the whole English file (`:13-25`).
3. `decarbonisation` has no fallback. A load failure throws (`:17-22`).
4. `esgScorePdf` is merged key by key. A blank or missing localized string falls back to the English value (`src/i18n/esgReportMessages.ts:5-25,27-35`).
5. A missing message key is silent, and the key itself is rendered. Other message errors are logged (`src/i18n/request.ts:83-89`).
6. `esgScorePdf` is loaded outside the namespace fallback. A non-`en` locale without `esgScorePdf.json` makes the import throw, so the whole request config fails (`src/i18n/esgReportMessages.ts:27-35`, `src/i18n/request.ts:60`).
7. KPI monitoring pages load their own `kpiMonitoring` messages through `getKpiMessages(locale)` instead of `request.ts`. `en` returns the English file. Another locale imports `src/messages/<locale>/kpiMonitoring.json` and fills any key it lacks from English (`withEnglish`, shared with the supplier-assessment loader). A failed import returns the whole English file (`src/i18n/kpiMonitoring.ts:1-13`, `src/i18n/supplierAssessment.ts:10-13`).

### Translate a batch of UI strings (`translateBatch`)
Order, with `en` or an empty locale returning the input unchanged (`src/services/translation/translation-service.ts:153-158`):
1. In-memory L1 cache, keyed `locale:sha256(text)`. It holds at most 5000 entries and evicts the oldest first (`:28-41`).
2. MySQL. The `ENABLE_I18N_V2=true` flag selects `ui_translations_v2`, matched by text. Otherwise `ui_translations`, matched by hash (`translation-model.ts:38,56-84`). A DB read error is logged and treated as a miss (`:85-87`).
3. Google API, `text/plain`, source `en`, location `global`. `zh` is sent as `zh-CN`. Texts go in chunks of 250, and the chunks run in parallel (`:182-199`).
4. A glossary is attached when `GOOGLE_TRANSLATE_GLOSSARY_ID` is set, under location `global` (`:212-216`). `translateTexts` states that `global` rejects a glossary and uses `us-central1` (`:340-341`). With a glossary set, every `translateBatch` chunk probably fails and falls back to English. See open question 6.
5. Placeholders `{{x}}`, `{x}`, `%s` and `%d` are masked as `<span class="notranslate">` and restored afterwards. HTML entities are decoded (`src/services/translation/glossary.ts:44-73`, `translation-service.ts:224-229`). The mask pattern is `\{\{[\w\s]+\}\}|\{[\w\s]+\}|%[sd]` (`glossary.ts:44`), so a placeholder such as `{user.name}` is not masked.
6. A failed chunk, or a missing client or project, returns the English text and persists nothing (`:242-255`).
7. New results are saved with a dual write to both tables (`translation-model.ts:132-193`). A failure on the active table throws. A failure on the other table is only logged (`:184-192`). Callers have no retry.
8. Results are keyed by the trimmed text, so a caller passing untrimmed text finds no entry (`:52,167-168`). An empty Google result falls back to the English text, and that English text is saved as the translation (`:223,235-240`).

### Read cached only (`getCachedTranslations`)
Same L1 and DB order, with no API call. Missing strings stay in English (`translation-service.ts:43-76`).

### Translate a form schema (`translateFormSchema`)
- It only runs for non-`en` locales (`src/services/translation/schema-translator.ts:201-204`).
- It collects the strings in `title subTitle label description placeholder tooltip helpText sectionTitle header` and in option `label`/`text`. It skips the keys `emissionFactors validation rules formula calculation dependencies` (`:86-133`).
- Lookup order:
  1. DB cache (`:213`), read only. This function never calls Google, so strings missing from every source stay in English.
  2. The offline catalog from `ghg.json` (`excelHeaders` and top-level strings), `sites.json` (`form`) and `esg.json` (`:9-71,216-220`).
  3. The patterns "Enter X" and "Select X". These use the translated X in the locale's `enterPlaceholder` or `selectPlaceholder` template, replacing `{label}` (`:221-233`).
  4. Anything left stays in English.
- Any error returns the original schema (`:238-241`).
- Callers: `src/app/(user)/sites/[siteId]/assessment/_form/server/get.ts:29,121` and `src/models/log-models/ghgFormLabels.ts:49`.

### Translate with protection (`translateTexts`)
Used by materiality and supplier content.
- Any source or target locale. There is no English fallback and no `ui_translations` cache (`translation-service.ts:327-329`).
- Throws if Google is not configured (`:337`). Chunks run in parallel (`:358`).
- With a glossary, the result is read from `glossaryTranslations`, otherwise from `translations` (`:369`).
- Protected terms and framework references (`ESRS E1-6`, `GRI 305-1`, `E1`, …) are wrapped in `<span translate="no">`. Text is sent as `text/html` and newlines become `<br>` (`:269-305`).
- With a glossary, the request region is `us-central1`. Otherwise it is `global` (`:341`).
- Chunks hold at most 1024 strings or 30,000 characters (`:275-277,345-356`).
- A response count that differs from the request count throws (`:370-372`).
- The result is cleaned of the spans, entities, zero-width spaces and padding inside brackets (`:307-323`).

### Quality check (`checkTranslation`)
Returns the first problem found (`src/services/translation/checkTranslation.ts:8-18`):
1. `empty`.
2. `markup`: the output has tags or entities that the source lacks.
3. `protectedTerm`: a protected term from the source is missing from the output.
4. `unchanged`: the output equals the source and the source has words beyond its protected terms.
5. `questionMark`: the source ends in `?` or `？` and the output does not.

### Supplier library translation
- Locales: all 13 except `en`. Questions, options, topics and pillars are written only in English (`src/lib/supplier-assessment/translation.ts:13-15`).
- Translated fields: `text guidance unit evidence_example why fix`, plus row labels, document labels and option `label`/`meaning` (`:17,114-159`).
- Unchanged texts keep their stored translations. Only new, edited or missing ones are sent (`:111-112,124-131`).
- Per language, one request carries each distinct text once. Any failed request or any check problem other than `unchanged` throws `TranslationFailedError` (message key `translationFailed`), so nothing is saved (`:83-109`).
- With the admin's Google switch off, nothing is sent and the text shows in English until a seed fills it (`:112-113,157`).
- A copy of a question reuses its stored translations (`:161-178`).
- Protected terms are `UNTRANSLATABLE_TERMS`, `{client}`, `Growlity` and standard codes matching `[A-Z]{2,5} ?\d{3,5}(:\d{4})?` (`:75-79`).
- Read with fallback: `COALESCE(JSON_UNQUOTE(JSON_EXTRACT(translations, '$.<locale>.<column>')), <source column>)`. Without a locale, the source column is read (`:56-62`).

### Buyer questionnaire translation
- Written in the buyer's `source_locale` and translated to every other locale after the save, inside `after()` (`:213-216`).
- Failed locales are logged and left out. `translated_hash` is set only if all succeeded (`:225-243`).
- The write applies only while name, description and source_locale are unchanged (`:239-243`). It replaces the whole `translations` column with the languages that succeeded this run, so a partial failure drops languages stored earlier and sets `translated_hash` to null. A bulk script's `--pending` run retries the rest (`:215`).

### Supplier typed text (answers, action fields, campaign message)
- Enabled only when the org has the feature. Fields:
  - answer: `value_text`, `comment`.
  - action: `action_text`, `review_note`, `response_comment`, `extension_reason`.
  - campaign: `message` (`:251-255`).
- Queue, in the writer's transaction (`queueTypedText`, `:275-295`):
  1. Insert or merge a job row. Merging resets `attempts` to 0 (`:279-284`).
  2. Mark each field's source language only if it has none, scoped by `org_id` (`:286-293`).
- Process after the response (`translateTypedText`, `:302-312`):
  1. Target locales are every locale except the field's source that lacks a translation (`:326`).
  2. One request per source→target pair. An `unchanged` result is stored. Any other check problem is logged and that text is not stored (`:331-351`).
  3. Each row's write applies only if the text and source language are unchanged. A newer save keeps its own job (`:366-371`).
  4. Complete → delete the job row. Incomplete → `attempts += 1`. At 5 attempts it logs "gave up" (`:373-379`).
- Failure never throws to the user. The viewer sees the original (`:266`).
- Callers: `src/app/api/supplier-portal/assessments/[ref]/submit/route.ts:44`, `actions/[ref]/respond/route.ts:65` and `actions/[ref]/extension/route.ts:48`.

### Cron: GET `/api/cron/supplier-translations`
- Schedule `*/15 * * * *` (`vercel.json:36-37`).
- Rules (`retryTypedText`, `translation.ts:385-407`):
  1. Take up to 50 jobs with `attempts < 5` and `created_at` older than 2 minutes, oldest first. Fresh jobs are left to `after()`.
  2. Delete the jobs of orgs that lost the feature.
  3. Retry the rest, grouped by entity.
- Success message: `Retried N supplier text translations, dropped M` (`route.ts:13`). Failure: 500 "Supplier translation retry failed" (`:16`).

### Materiality content translation
- Table and column map: `src/lib/materiality-assessment/translation.ts:11-17`.
- Triggered after create, edit, import or copy via `after()` (see inventory.md J17-J19).
- Rules (`translateRow`, `:79-126`):
  1. Targets are all locales except the row's `source_locale` and `reviewed_locales`.
  2. Protected terms are `UNTRANSLATABLE_TERMS`, `ESRS`, `ICT`, `ISIC` and the code and name of every undeleted framework (`:39-42`).
  3. Option labels are translated one by one and put back under their option ids (`:91-94,109-111`).
  4. The check problem list includes `unchanged`, so it fails here. That differs from the supplier rule, which tolerates `unchanged` (`:102`).
  5. Failed locales are logged. The write is skipped for them (`:115-117`).
- Write (`writeTranslations`, `:48-76`):
  - Each locale is replaced whole via `JSON_SET`.
  - It writes nothing if a source text changed since reading (`sourceGuard`), or if the target became the source or a reviewed locale.
  - `translated_hash` is updated only if every locale succeeded (`:121-122`).
- Manual edit: PUT `/api/admin/materiality-assessment/translations/[table]/[id]`.
  - Body: `{locale, fields}`. `fields` is strict and non-empty, and unknown columns are rejected (`route.ts:25-28`).
  - Each value is trimmed, 1 to 2000 characters. `name` is limited to 255 and `short_name` to 100 (`:12-15`).
  - `option_labels` is `{digits: label}` (`:22`).
  - Audited as `translate` with the summary "Edited the <locale> translation of <table> <id>" (`:43-50`). The audit object id is 0 for tables keyed by code.
  - Rules in `saveTranslation` (`src/models/materiality-assessment/translationCoverage.ts:129-153`): only the given columns are replaced for that locale. The locale is added to `reviewed_locales`, so `translateRow` never overwrites it afterwards. A non-numeric `id` (not matching `^[1-9]\d{0,9}$`), a deleted row, or a row whose `source_locale` equals the edited locale all return 404 (the table's not-found key).

### Decarbonisation action translation
- English-only source, 13 targets (`src/services/decarbonisation/action-translation.service.ts:7-8`, `:10-24`).
- The fingerprint is a hash of the exact title and description, with no trimming (`:323-326`).
- Completed locales are reused only if the fingerprint still matches (`:533-540`).
- Provider concurrency defaults to 3, the waiting queue to 20 requests and the wait for a slot to 5,000 ms (then `CAPACITY_UNAVAILABLE`). Timeout defaults to 10,000 ms per locale request, not per batch (`:174-176`, `:271-279`, `:496-505`).
- Checks: protected terms preserved (`:340`), numbers and units preserved (`:370-409`), locale post-sanitizing for `zh` and `hi` (`:411-427`).
- A count mismatch from Google is an error (`:700`, `:454`).
- Endpoint: POST `/api/user/decarbonisation/targets/[id]/action-plan/translations`. Body `{locale, actionIds, customIds?}`: `locale` is `en` or one of the 13 targets, each id list at most 100 positive integers, and at least one id overall is required (message "At least one actionId is required"). An organization whose Actions are unavailable gets 403 "Actions are unavailable for this organization." before anything else. The route allows up to 120 seconds (`src/app/api/user/decarbonisation/targets/[id]/action-plan/translations/route.ts:16`, `:29-44`, `:178-183`).
- Levers (new on main-dev): an AI item that a user has edited, and a custom Action, are translated from their current edited text, not from the generated one. Edited AI items are looked up in `decarbonisation_action_item_edits` and custom Actions in `decarbonisation_custom_actions` (not deleted). Each row's English title and description are fingerprinted as above; a stored `translations.locales.<locale>` entry with the same fingerprint is reused, otherwise the row goes to `translateActionBatch` for that one locale. A completed result is written into the row's `translations` JSON with `JSON_SET`, and only while the row's title and description are still the translated text. Failures are logged and the English text is returned with `isFallback`. Custom Actions come back under their negative id. If the lever tables are missing (`ER_NO_SUCH_TABLE`, `ER_BAD_FIELD_ERROR`) the read returns nothing instead of failing (`src/services/decarbonisation/localized-lever.service.ts:21-32`, `:35-44`, `:46-79`, `:82-92`).
- The generation run itself can also return localized title and description with the English output: the model is asked for `localizedTitle` and `localizedDescription`, which are split off before validation. A text that is unchanged from English, empty, or that loses a number or a protected term is dropped, and that Action is translated on view as above (`src/services/decarbonisation/generation-orchestration.server.ts:67-92`).

### Server-side message table (`src/translate/index.ts`)
- English-only lookup for validation and success messages. An unknown key returns the key (`:415-417`). It is imported by 108 files, and its entries are not localized. Hint strings sit in `hint` (`:421-450`).

## Calculations
No numeric formulas. Derived values:
- L1 key `"<locale>:<sha256(trim(text))>"` (`translation-service.ts:36`, `translation-model.ts:40-42`).
- Questionnaire hash `sha256(JSON([name, description]))` (`translation.ts:211`).
- Materiality source hash `sha256(JSON(fields))` (`materiality-assessment/translation.ts:35-37`).
- Example: `getCachedTranslations(["Fuel type"], "de")` checks L1, then the DB. A miss returns no key. `translateBatch` then calls Google and stores the result under the same hash.

## Screens
- Admin materiality translations page: `src/app/admin/materiality-assessment/translations/page.tsx:19`. Listing API: GET `/api/admin/materiality-assessment/translations` (`route.ts:22`). Both are in inventory.md. Access is admin only. Details of content and filters are in the materiality module spec.
- The language selector (`src/components/Header/LanguageSelector.tsx`) sits in the user layout's header between the AI assistant and the theme switch, bell and user menu. It is hidden when the `translation` feature is hidden and shows a lock that only toasts "Contact your administrator or account manager to enable this feature." when it is not enabled (`src/components/layouts/UserLayout.tsx:610-615`). Unless `translation` is enabled, a signed-in user's locale is reset to `en` (`UserLayout.tsx:79-93`). The admin and sign-in layouts have no selector (`AdminLayout.tsx:138`, `AuthLayout.tsx:20`).
- The selector lists each locale by English name, native name and code, filtered by any of the three, and writes both cookies in the browser, then refreshes (`src/context/TranslationContext.tsx:76-90`). No client code calls POST `/api/user/locale`.
- Sign-out drops both cookies; leaving login as resets `app_locale` only (`src/components/DropdownList.tsx:72-86`).
- No other translation screen was found.

## Reports and exports
- ESG score PDF labels come from `esgScorePdf` with English fallback per key (`src/i18n/esgReportMessages.ts:27-35`).
- GHG Word report labels are translated by `src/server/ai/ghg-word-report/translateLabels.ts` (inventory.md S23). That file is not read here, so see the reports module.

## Edge cases and quirks
- KEEP: any unsupported locale becomes `en` (`locale-constants.ts:23-32`).
- KEEP: translation failures never block a save. They show the source text (`translation.ts:266`).
- KEEP: language writes are guarded so a stale translation cannot overwrite a newer edit (`translation.ts:366-371`, `materiality-assessment/translation.ts:67-74`).
- FIX: the dual write is silent when only the inactive table fails (`translation-model.ts:176-182`).
- FIX: `getAllTranslationsForLocaleFromDb` and `processBackgroundTranslation` (Redis lock `lock:translate:<locale>` for 60 s, bundle key `i18n:bundle:<locale>`) have no callers found. Redis bundle caching described there is not used (`src/services/translation/background-translator.ts:5-33`).
- FIX: `getTranslationConfig` reads a key file from the project root (`translation-service.ts:92-100`). Only the existence of this fallback is recorded here.
- DECIDE: `translateBatch` fallbacks are only English. `translateTexts` throws. The rebuild must choose one rule per content type.
- DECIDE: `translate()` messages are English only, although the UI has 14 locales (`src/translate/index.ts:415`).
- DECIDE: `unchanged` is a failure for materiality (`materiality-assessment/translation.ts:102`) and tolerated for supplier (`translation.ts:100,229,344`).
- DECIDE: `zh` maps to `zh-CN` only inside two places (`translation-service.ts:186-188,325`). The action service has its own mapping, not read here.

- KEEP: a lever (edited AI item or custom Action) translation is written only while the stored English text still equals the translated text, like the other guarded writes (`src/services/decarbonisation/localized-lever.service.ts:35-44`).
- DECIDE: lever translation reads return nothing when the lever tables or columns are missing, so Actions show English instead of failing. That hides an unapplied migration (`src/services/decarbonisation/localized-lever.service.ts:27-30`).
- DECIDE: the KPI message loader catches every import error and returns English, so a broken locale file is silent, unlike `decarbonisation` in `request.ts` which throws (`src/i18n/kpiMonitoring.ts:8-12`, `src/i18n/request.ts:17-22`).

## Open questions
- Who reads `ENABLE_I18N_V2`, and when did the cutover happen? (`translation-model.ts:38`)
- Is the locale preference meant to be saved on the user (comment at `route.ts:27`)?
- Which source order do the `translateLabels.ts` GHG labels use?
- Do the offline catalog's keys collide across `ghg.json`, `sites.json` and `esg.json` in the real message files? Precedence is fixed, lowest first: `ghg.json` `excelHeaders`, `ghg.json` top-level, `sites.json` `form`, `esg.json` top-level (`schema-translator.ts:31-63`). Whether any key actually collides needs the message files compared.
- Where is `ui_translations` seeded for `Q1-Q19` labels? Only the offline catalog was found.
- Does every locale ship `src/messages/<locale>/kpiMonitoring.json`? Files were not compared; a missing one shows English.
- Is `GOOGLE_TRANSLATE_GLOSSARY_ID` set in production? `translateBatch` sends it under location `global`, which `translateTexts` documents as rejected (`translation-service.ts:182,212-216,340-341`). If set, UI strings never translate.

## Sources
`src/i18n/request.ts`, `src/i18n/esgReportMessages.ts`, `src/utils/locale-constants.ts`, `src/utils/locale-cookie.ts`, `src/app/api/user/locale/route.ts`, `src/models/translation-models/translation-model.ts`, `src/services/translation/*.ts`, `src/lib/supplier-assessment/translation.ts`, `src/lib/materiality-assessment/translation.ts`, `src/app/api/admin/materiality-assessment/translations/[table]/[id]/route.ts`, `src/app/api/cron/supplier-translations/route.ts`, `src/services/decarbonisation/action-translation.service.ts`, `src/services/decarbonisation/localized-lever.service.ts`, `src/i18n/kpiMonitoring.ts`, `src/translate/index.ts`, `src/lib/feature-access/catalog.ts`, `vercel.json`.
