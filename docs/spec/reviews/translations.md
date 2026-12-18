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

## M9 build notes

Built in M9 part C1 (locales). Read against D:/esgtech-maindev at d4a35ffd2.

### Corrections to translations.md

1. "A locale selector calls POST `/api/user/locale`" was wrong: no client code calls it. `LanguageSelector.tsx` sets both cookies in the browser through `TranslationContext.setLocale` and refreshes (`src/context/TranslationContext.tsx:76-90`). The Screens section now records the selector, its `translation` feature gate, the reset to English when the feature is off (`src/components/layouts/UserLayout.tsx:79-93,610-615`), that the admin and sign-in layouts have none, and the sign-out cookie handling (`src/components/DropdownList.tsx:72-86`).
2. Report labels follow the locale cookie, not the route's `locale`: `getTranslations({locale})` in the GHG PDF and Excel routes goes through `src/i18n/request.ts`, which ignores the requested locale and returns `getServerLocale()` (next-intl 4 uses the config's `locale`). Question names follow the body's `locale` (`jsonLocale`, `src/models/report-models/GetReportSummary.tsx:63`), and so do the Excel's English-or-German labels and the German header table (`locale === "de"`, `export-excel/route.tsx:207,542-1139`, `generate/route.tsx:180`).

### How the rebuild does it

- Set locale is `POST /api/v1/accounts/locale` (`accounts_set_locale`), beside the other `accounts` routes. It takes `PublicAuth` like `check_invitation`: no session, CSRF checked, run in an empty scope. Nothing is saved, so it is not an operation and writes no audit row. It answers `{locale}`; today's `{data: {message, userId, locale}, status, message}` envelope and the echoed user id had no reader.
- The picker posts to that endpoint instead of writing the cookies in the browser; the cookies come out the same. So does the reset to English when `translation` is not enabled.
- Per-request resolution is `core.locale.request_locale`. The GHG PDF, Excel and page preview read their labels in it; mail stays English, as today (no mail in the first release reads a locale).
- The GHG report labels today took from `reports`, `esg` and `common` now live in `reports.ghgFile` (English holds what today printed in English, including "methodology" and "Total:" from keys English lacked). The headers are only those today's lookup lists found in some locale's files; the German table is kept for a German body.
- The Word report's labels are already translated by the model at run time (`reports/word/labels.py`, ai-features A24); unchanged.

### Deviations (wrong-message fixes; no number or rule changes)

1. A key missing inside a locale's file printed the key itself (`src/i18n/request.ts:83-89`). The rebuild fills it from English, on the frontend (`withEnglish`) and in Django (`core.messages.message`). A whole file missing still falls back to the English file, as today. In the reports this replaces today's printed key (e.g. `hub.preparedFor`) and, for a column header the locale's files lacked, the form's own header text, with the English label.
2. A body that is not JSON answered 500 "Failed to update locale preference."; it is now a 400 problem ("Cannot parse request body", as every route). Any other bad body is today's 400 "Invalid locale provided.".

### Message file sources

- Each of the 13 locales (de fr es it nl pt pl sv da fi ja zh hi) has the same keys in the same order as English: 1,869 strings, plus the 85 picker and GHG report keys added in C1.
- 1,290 strings per locale were taken from today's message files by exact English match.
- 579 strings per locale were translated once with Claude (ADR 0024) and checked for ICU arguments, plurals, tags, numbers and units.
- Of the 85 C1 keys, 79 per locale came from today's report labels (`ghg.json` `excelHeaders`, `reports.json` `ghgReport`) and the picker texts in `nav.json`; 6 were new. Wrong-meaning report labels were replaced the same way (for example fi Varastoraportti, a warehouse report, to GHG-inventaarioraportti; zh 网站名称 to 站点名称; fr Taper to Type). Today's report units read "( tCO2e )"; the inner spaces were dropped to match English.
- Where several of today's keys share one English text but carry different translations, the shared text now has one translation.

### Corrections to today's text

These are wrong-message fixes (AGENTS.md exception 2). A machine translation of a single word or short label that meant something else was replaced. Style and terminology were not changed.

- de: Armaturenbrett to Dashboard. Websites to Standorte (Site) and Website to Standort, Schleusenstelle to Standort sperren, Wohin möchtest du reisen to Wohin möchten Sie gehen.
- fr: Actes to Actions. Clair to Effacer. Fermé to Verrouillé. Verrouillage to Verrouiller. Ouvrir (Unlock) to Déverrouiller. Site d'éclusage to Verrouiller le site. Économie... to Enregistrement... En bref to En cours d'examen. en vrac to en masse. Scénario to Script. Taper to Type.
- es: Ahorrar to Guardar. Ahorro... to Guardando... Cerca to Cerrar. Comportamiento to Acciones. Cerrar and Descubrir (Lock and Unlock) to Bloquear and Desbloquear. Rever to Reintentar. Desconectar to Cerrar sesión. sede and sitio web to sitio. a granel to masiva. The register was normalized to usted.
- it: Vicino to Chiudi (Close). Registrazione to Accedi (Sign In). Serratura to Blocca (Lock). Sceneggiatura to Script. Posizione to Siti (Locations in the dashboard filter) and Site to Sito. Sito web to Browser (browser column). sede to sito.
- nl: Redden to Opslaan. Besparing... to Opslaan... Slot to Vergrendelen. site and website (as an organization site) to locatie.
- pt: Preparar to Pronto (Ready). Trancar to Bloquear. European forms were switched to Brazilian (A enviar to Enviando, palavra-passe to senha, A importar to Importando). unidade and local (as a site) to site.
- pl, sv, da, fi: "Site" was rendered as a website (witryna, Strona; webbplats; websted; sivusto). It is now a facility term: pl obiekt, sv anläggning, da lokation, fi toimipaikka. Grammatical gender, case and number were adjusted. The organization website field keeps the website word.
  - pl: 80 strings. sv: 74. da: 76. fi: 74.
  - pl, sv, da, fi, hi also had wrong-meaning labels kept from today's files. pl: Ratować to Zapisz, Oszczędność... to Zapisywanie..., Zamknąć to Zamknij, Zamek to Zablokuj, Zwyczaj to Niestandardowy, Nastawić to Resetuj, Pogląd to Podgląd, Aż do to Oczekujące. sv: Nära to Stäng, Sparande... to Sparar..., I avvaktan på to Väntande, Dela (share of total) to Andel, Avboka to Avbryt. da: Tæt to Luk, Spare to Gem, Skik to Brugerdefineret, Indtil to Afventer, Udsigt to Vis, Dele (share of total) to Andel, Ophæve to Annuller. fi: Viedä to Vie, Jakaa (share of total) to Osuus, Lukko (button) to Lukitse. hi: स्पष्ट (Clear button) to साफ़ करें.
- fi: Lähellä to Sulje. Infinitive buttons (Tallentaa, Peruuttaa, Poistaa, Luoda, Hyväksyä, Hylätä) to imperatives.
- ja: 消去 and 取り除く to 削除. 行動, アクション and 措置 (Actions) to 操作.
- zh: 节省 to 保存. 创造 to 创建. 行动 and similar Actions labels to 操作. 待办的 to 待处理. 登入 to 登录. 网站 (Site) to 站点. Chinese numerals in the Scope 3 category names to digits (第二类 to 第2类).
- hi: Infinitive buttons to imperatives (बचाना to सहेजें, मंज़ूरी देना to मंज़ूरी दें, अस्वीकार करना to अस्वीकार करें, प्रकाशित करना to प्रकाशित करें, ताला to लॉक करें). दाखिल करना to साइन इन.
- Plural strings that lacked the categories a language needs were completed (pl few and many, for example). Where today's ja, zh and hi had replaced an ICU plural with `{count, number}`, the plural was restored. fr, es, it and pt carry no `many` category, which falls back to `other`. Strings that mirror English's `=1` and `other` form carry no `one`.
- Where a locale wraps an English `{n, number}` or `{n}` in a plural (days and counts in de, fr, es, pl, sv, da audit summaries, and fr `ghg.bulk.valid` and `notifications.unread`), the argument is still used and the plural has `other`. A plural needs a number, so a caller of such a key must pass a number, as every current caller does.

### Kept from today's text

- The local GHG abbreviations stay where today's files use them: THG (de), GES (fr), GEI (es). They were restored in the audit module label, the audit entry and record type names, and in the new strings (dashboard card, approval table caption, load errors, report titles). Where today's files already write GHG (for example Émissions GHG, Emisiones GHG, GHG-Emissionen) GHG stays.
- "GHG Protocol" follows today's files. Most strings keep GHG Protocol. The audit entry types keep today's local form (THG-Protokoll-Eintrag, Entrée Protocole GES, Entrada de Protocolo GEI).
- Units (tCO₂e, tCO2e) are unchanged.
- Today's other terms for a site stay in pl (zakład, miejsce, lokalizacja), sv (plats), da (sted) and fi (laitos). Terms for a site that read as a website in it (sito) and pt (site) were accepted from the translators.
- Some weak but not wrong wording remains in the long strings taken from today's files. Only wrong-meaning errors were fixed.
- The wrong-meaning check covered short labels and buttons. It was not an exhaustive read of every long string in pl, sv and da.

### Form labels and question names

- `getCachedTranslationsFromDb` reads one table, never both: `ui_translations_v2` by text when `ENABLE_I18N_V2=true`, else `ui_translations` by hash (`src/models/translation-models/translation-model.ts:38,56-84`). The old repository's own research says the environment runs with the flag on (`docs/features/database-localization/research.md:23`), so today's forms read v2. The rebuild applies v2, the offline catalog and the Enter/Select templates in today's order, and uses the legacy row only where today showed English.
- `getCachedTranslations` keeps an empty cached value, but `translateFormSchema` treats an empty translation as missing and goes on to the catalog (`schema-translator.ts:218`). Entities are decoded on the cached value only (`translation-service.ts:68`), never on catalog values.
- Option `label`/`text` are translated only inside an `options` array (`schema-translator.ts:105,164`). The rebuild's options sit in `options.static`, which today's walk reaches as an ordinary array of objects with a `label`, so the result is the same. A `requiredMessage`, `patternMessage` or other text under `validation` is never translated.
- `translateFormSchema` also runs on the config the insert, update and bulk routes validate with (`get.ts:121`, `src/app/api/assessment/v2/insert/route.ts:148`), so today's server messages name translated labels in the caller's locale. The rebuild translates the forms read and its validate preview; the entry operations still validate against English labels.
- `questions.name`/`title` per locale are read with a real locale only by the menu and page fallbacks (`src/models/question-models/get.ts:69-72,125-128`, behind the message keys every locale has) and the admin emission-factors page (`src/app/admin/emission-factors/page.tsx:26`). Audit question labels pass no locale and read English (`src/models/log-models/queryAuditLogs.ts:517,536,595`). The rebuild's factor catalog now shows today's `questions.title` in the request's locale instead of the form's own title.
- Sources of the 3,202 form texts per locale (`backend/ghg/labels/<locale>.json`): today's v2 cache, catalog, templates and legacy rows give de 3,171, fr 3,097, es 3,118, ja 3,184, zh 3,112, and it 754, nl 745, pt 780, pl 745, sv 770, da 745, fi 745, hi 770 (the cache has no nl, pl, da or fi rows and only 90 it rows). The rest, 19,890 texts, were translated once with Claude and reviewed for numbers, codes, units, formulas and refrigerant names (ADR 0024 decision 1). No locale has a gap.
- Today's cached values are kept as they are, including some wrong ones (ja `toe` as つま先 and `Wh` as えっ). Correcting the cache is left for a later pass.

## M11 build notes

- The six `audit.archive` keys (archive notices on the audit screens, ADR 0026) are new texts with no source in today's message files. They were translated once with Claude for the 13 locales (ADR 0024) and checked for the `{years}` and `{year}` arguments. pt uses Brazilian forms; es uses usted.
