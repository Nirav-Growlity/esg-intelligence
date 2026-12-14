# Integrations

|Area|Effect|Evidence|
|---|---|---|
| Platform | MySQL stores shared application records | `src/db/database.tsx:1`, `src/db/database.tsx:18` |
| Platform | Sentry browser error monitoring, plus server and edge configuration | `src/instrumentation-client.ts:9`, `sentry.server.config.ts:9`, `sentry.edge.config.ts:10` |
| Platform | Google Tag Manager on the application shell | `src/app/layout.tsx:72` |
| Accounts & auth | IP-API lookup for session IP details and shared mail delivery for password resets | `src/lib/auth.ts:373`, `src/utils/get-ip-details.tsx:4`, `src/lib/auth.ts:156`, `src/lib/auth.ts:173` |
| Organizations & org settings | Cloudflare R2 for organization logos and shared mail for account setup or changes | `src/app/api/organization/logo/route.ts:63`, `src/app/api/(admin)/organization/insert/route.tsx:354`, `src/app/api/(admin)/organization/update/route.tsx:472` |
| Users & roles & permissions & feature access | Shared mail for user creation and role administration | `src/app/api/(admin)/user/insert/route.tsx:158`, `src/app/api/(user)/org-users/insert/route.tsx:154`, `src/app/api/admin/role-management/users/route.ts:126` |
| Sites | Redis snapshot invalidation on lock, unlock and deletion | `src/lib/cache/site-snapshot-cache.ts:11`, `src/app/api/(admin)/site/lock/route.tsx:115`, `src/app/api/(admin)/site/unlock/route.tsx:112`, `src/app/api/(admin)/site/delete/route.tsx:193` |
| GHG assessment | R2 entry attachments and Redis workbook template cache | `src/app/api/assessment/v2/insert/route.ts:116`, `src/app/api/assessment/v2/update/route.ts:125`, `src/app/api/(user)/download-template/route.ts:36`, `src/lib/cache/excel-template-cache.ts:25` |
| Emission factors | Redis workbook cache invalidation after bulk import and cloning | `src/app/api/admin/emission-factors/bulk-import/route.ts:290`, `src/app/api/admin/emission-factors/bulk-clone/route.ts:197`, `src/lib/cache/excel-template-cache.ts:25` |
| Question builder | Redis template cache invalidation for form versions | `src/app/api/admin/form-versions/route.ts:214`, `src/lib/cache/excel-template-cache.ts:25` |
| GHG calculation | Redis snapshot reads and invalidation. Embedded DuckDB runs administrator snapshot queries and site rankings | `src/services/snapshot-service.ts:850`, `src/services/snapshot-service.ts:832`, `src/services/duckdb-service.ts:14`, `src/app/api/admin/duckdb-visual/route.ts:120`, `src/app/api/admin/duckdb-visual/route.ts:121` |
| Approvals | Redis site snapshot invalidation following ESG decisions | `src/app/api/approvals/esg-data-management/decision/route.ts:330`, `src/lib/cache/site-snapshot-cache.ts:109` |
| GHG dashboard | R2 stores dashboard PDF and serves signed downloads | `src/app/api/export-dashboard-pdf/route.ts:113`, `src/app/api/export-dashboard-pdf/route.ts:114` |
| ESG data | Redis snapshot-backed defaults, reporting and submission invalidation | `src/models/ESG_Data_Management-models/GetESG_Data_ManagementDefaultValues.ts:92`, `src/models/ESG_Data_Management-models/GetESGReportData.ts:42`, `src/models/ESG_Data_Management-models/SaveESG_Data_ManagementSubmission.tsx:642`, `src/services/snapshot-service.ts:850` |
| ESG framework pillars & ESG score | R2 evidence and score PDF storage. Shared email for assessment status and reports | `src/app/api/(user)/esg/entries/insert/route.tsx:94`, `src/services/esg-score-report/generate.ts:113`, `src/app/api/(user)/esg/assessment/update_status/route.tsx:70`, `src/app/api/(user)/esg/report/insert/route.tsx:482` |
| BRSR | Redis-backed snapshot values and R2-hosted PDF and XBRL outputs | `src/services/brsr/brsr-general-disclosures-service.ts:262`, `src/services/snapshot-service.ts:850`, `src/app/api/brsr/report/generate/generate-brsr-pdf-worker.ts:3492`, `src/lib/brsr-xbrl/storage.ts:33`, `src/lib/brsr-xbrl/storage.ts:45` |
| BRSR | Separate XBRL worker claims jobs, returns outputs or reports failure. Reconciliation endpoint handles pending work | `src/app/api/internal/brsr-xbrl/next-job/route.ts:13`, `src/app/api/internal/brsr-xbrl/jobs/[jobId]/complete/route.ts:94`, `src/app/api/internal/brsr-xbrl/jobs/[jobId]/fail/route.ts:33`, `src/app/api/internal/brsr-xbrl/reconcile/route.ts:13` |
| Materiality | Google Cloud Translation for survey text and shared email for invitations | `src/lib/materiality-assessment/translation.ts:101`, `src/services/translation/translation-service.ts:360`, `src/lib/materiality-assessment/emails.ts:115` |
| Supplier | Google Cloud Translation, shared supplier email delivery and R2 evidence for both portal and assessment viewers | `src/lib/supplier-assessment/translation.ts:94`, `src/services/translation/translation-service.ts:360`, `src/lib/supplier-assessment/emails.ts:249`, `src/app/api/supplier-portal/files/[ref]/route.ts:16`, `src/app/api/supplier-assessment/files/[ref]/route.ts:18` |
| Decarbonisation | OpenAI or Anthropic Claude action generation; the model name decides the vendor (`claude-` prefix runs on Claude, `gpt-` on OpenAI). Google Cloud Translation for action text | `src/services/decarbonisation/generation-orchestration.server.ts:96`, `src/services/decarbonisation/generation-orchestration.server.ts:142`, `src/services/decarbonisation/action-ai-provider.ts:6`, `src/services/decarbonisation/action-ai-provider.ts:69`, `src/services/decarbonisation/action-translation.service.ts:493`, `src/services/translation/translation-service.ts:360` |
| KPI monitoring | KPI values are computed when a site snapshot is saved and stored on the snapshot row; a missing row is compiled and saved on read. The snapshot itself is Redis-cached | `src/services/snapshot-service.ts:748-752`, `src/services/kpi-monitoring/kpi-snapshot-values-repository.ts:89`, `src/services/snapshot-service.ts:850`, `src/lib/cache/site-snapshot-cache.ts:64` |
| KPI monitoring reports | R2 stores each generated KPI report file (Word or PDF) under a fingerprinted key and serves it back while the fingerprint still matches | `src/server/reports/kpi-roadmap/storedReport.ts:52`, `src/server/reports/kpi-roadmap/storedReport.ts:74` |
| Reports | R2 downloads and optional remote Chromium package retrieval for hosted PDF generation | `src/app/api/reports/download/route.ts:76`, `src/server/pdf/generator.ts:36`, `src/server/pdf/generator.ts:43`, `src/server/pdf/generator.ts:48` |
| Reports | OpenAI or Anthropic text generation for GHG, ESG and materiality Word reports and GHG label translation | `src/server/ai/providers/index.ts:10`, `src/server/ai/providers/index.ts:11`, `src/server/ai/ghg-word-report/narratives.ts:824`, `src/server/ai/esg-word-report/narratives.ts:66`, `src/server/ai/materiality-word-report/narratives.ts:128`, `src/server/ai/ghg-word-report/translateLabels.ts:70` |
| Reports | OpenAI cover images for GHG, ESG and materiality documents | `src/server/docx/ghgClientReadyCover.ts:227`, `src/server/ai/esg-word-report/coverArtwork.ts:35`, `src/server/ai/providers/index.ts:15`, `src/server/ai/materiality-word-report/coverArtwork.ts:31` |
| Storage | Cloudflare R2 object operations and signed attachment URLs | `src/utils/r2.ts:68`, `src/utils/r2-storage.ts:143`, `src/app/api/attachments/download/route.ts:103` |
| Notifications & emails | Shared mail uses Mailtrap SMTP when configured outside production, otherwise ZeptoMail HTTP delivery | `src/utils/send-mail.tsx:91`, `src/utils/send-mail.tsx:207`, `src/utils/send-mail.tsx:450`, `src/utils/send-mail.tsx:457` |
| AI assistant | OpenAI and Anthropic chat responses, OpenAI knowledge and correction embeddings, R2 knowledge attachments | `src/services/assistant/providers/openaiProvider.ts:444`, `src/services/assistant/providers/claudeProvider.ts:449`, `src/services/assistant/knowledgeStore.ts:58`, `src/services/assistant/correctionStore.ts:54`, `src/app/api/admin/knowledge/presigned-url/route.ts:26` |
| AI assistant | OpenAI evaluations and fine-tuning job submission | `src/services/assistant/evalRunner.ts:26`, `src/services/assistant/fineTuneTrigger.ts:112` |
| Translation | Google Cloud Translation text and batch requests with Redis background work locks | `src/services/translation/translation-service.ts:218`, `src/services/translation/translation-service.ts:360`, `src/services/translation/background-translator.ts:11`, `src/services/translation/background-translator.ts:28` |
| Audit | R2 signed archive downloads | `src/app/api/admin/audit-logs/archives/[archiveId]/route.ts:41` |
| Resources & help | R2 help attachments and shared email for requests | `src/app/api/(user)/help/insert/route.tsx:32`, `src/app/api/(user)/help/insert/route.tsx:61` |
| Growlity | Growlity website articles, case studies, webinars and publications feed assistant knowledge | `src/services/growlity/scraper.ts:18`, `src/services/growlity/scraper.ts:84`, `src/services/growlity/scraper.ts:88`, `src/services/growlity/scraper.ts:92`, `src/services/growlity/scraper.ts:96`, `src/services/growlity/syncService.ts:71` |

## Configuration names

Direct references under src, including maintenance scripts where noted. The first cited consumer identifies the setting. No deployment values are included.

|Name|Use|Consumer|
|---|---|---|
|ACTION_AI_CHECK_MODEL|AI model, provider, credentials or generation limits — model for the live action quality check; only read in test runs|src/services/decarbonisation/action-ai-provider.ts:19|
|ACTION_GENERATION_CALL_CONCURRENCY|AI model, provider, credentials or generation limits — action generation call concurrency|src/services/decarbonisation/generation-orchestration.ts:202|
|ADMIN_EMAIL|Mail routing, transport or message template — admin email|src/config.tsx:689|
|AI_ASSISTANT_PROVIDER|AI model, provider, credentials or generation limits — ai assistant provider|src/services/assistant/adapter.ts:98|
|AI_IMAGE_MODEL|AI model, provider, credentials or generation limits — ai image model|src/server/ai/config.ts:5|
|AI_IMAGE_PROVIDER|AI model, provider, credentials or generation limits — ai image provider|src/server/ai/config.ts:5|
|AI_TEXT_MODEL|AI model, provider, credentials or generation limits — ai text model. Defaults to claude-haiku-5-5 when unset|src/server/ai/config.ts:4|
|AI_TEXT_PROVIDER|AI model, provider, credentials or generation limits — ai text provider. Defaults to anthropic when unset|src/server/ai/config.ts:4|
|ANTHROPIC_API_KEY|AI model, provider, credentials or generation limits — anthropic api key. Alias accepted by the assistant adapter alongside CLAUDE_API_KEY (src/services/assistant/adapter.ts:101); report text generation reads only CLAUDE_API_KEY|src/services/assistant/adapter.ts:101|
|ANTHROPIC_MODEL|AI model, provider, credentials or generation limits — anthropic model|src/services/assistant/providers/claudeProvider.ts:46|
|APP_ENV|Deployment mode or application address — app env. Prefix of the R2 key for organization logos; falls back to production when NODE_ENV is production, otherwise local|src/app/api/(admin)/organization/insert/route.tsx:185|
|AUDIT_ARCHIVE_DATABASE_URL|Database connection — optional separate database for the audit-log archive script|src/scripts/archive-audit-logs.ts:57|
|BETTER_AUTH_SECRET|Sign-in, session or recovery configuration — better auth secret|src/app/developer/login/actions.ts:9|
|BRSR_CRON_SECRET|BRSR worker, upload or template control — brsr cron secret|src/lib/brsr-xbrl/workerAuth.ts:27|
|BRSR_JOB_TIMEOUT_MINUTES|BRSR worker, upload or template control — brsr job timeout minutes|src/lib/brsr-xbrl/jobRepository.ts:364|
|BRSR_MAX_UPLOAD_MB|BRSR worker, upload or template control — brsr max upload mb|src/lib/brsr-xbrl/validation.ts:64|
|BRSR_TEMPLATE_VERSION|BRSR worker, upload or template control — brsr template version|src/lib/brsr-xbrl/jobRepository.ts:160|
|BRSR_XBRL_WORKER_SECRET|BRSR worker, upload or template control — brsr xbrl worker secret|src/lib/brsr-xbrl/workerAuth.ts:22|
|CHROMIUM_PACK_URL|PDF browser package source — chromium pack url. A built-in pack URL is used when unset|src/server/pdf/generator.ts:43|
|CLAUDE_API_KEY|AI model, provider, credentials or generation limits — claude api key. Also selects the Claude assistant provider|src/server/ai/providers/index.ts:10|
|CLAUDE_MAX_CONTEXT_TOKENS|AI model, provider, credentials or generation limits — claude max context tokens. Defaults to 100000|src/services/assistant/providers/claudeProvider.ts:41|
|CLAUDE_MODEL|AI model, provider, credentials or generation limits — claude model. Falls back to ANTHROPIC_MODEL, then claude-haiku-5-5 (src/services/assistant/providers/claudeProvider.ts:45)|src/services/assistant/providers/claudeProvider.ts:46|
|CRON_SECRET|Scheduled request authorization — cron secret|src/app/api/admin/cron/cleanup-reports/route.ts:14|
|DATABASE|Database connection — database|src/config.tsx:702|
|DATABASE_URL|Database connection — only logged by a maintenance script|src/scripts/fix-aggregation.ts:13|
|DB_USER_NAME|Database connection — db user name|src/config.tsx:704|
|DECARBONISATION_ACTION_GENERATION_DIAGNOSTICS_LOCAL_ENABLED|Decarbonisation feature or diagnostic control — decarbonisation action generation diagnostics local enabled|src/services/decarbonisation/generation-orchestration.server.ts:42|
|DECARBONISATION_SBTI_PEER_DATA_COMMERCIAL_APPROVED|Decarbonisation feature or diagnostic control — decarbonisation sbti peer data commercial approved|src/models/decarbonisation-models/target.service.ts:421|
|ENABLE_DUAL_WRITE|Feature switch — enable dual write|src/services/question-packet/question-packet.service.ts:49|
|ENABLE_I18N_V2|Feature switch — enable i18n v2|src/models/translation-models/translation-model.ts:38|
|ENABLE_JSON_QUESTION_PACKETS|Feature switch — enable json question packets|src/models/ESG_Data_Management-models/GetESG_Data_ManagementSubmissionDetail.tsx:35|
|GOOGLE_APPLICATION_CREDENTIALS|Google translation credentials, project or glossary — google application credentials|src/services/translation/translation-service.ts:130|
|GOOGLE_TRANSLATE_API_KEY|Google translation credentials, project or glossary — google translate api key|src/services/translation/translation-service.ts:88|
|GOOGLE_TRANSLATE_CLIENT_EMAIL|Google translation credentials, project or glossary — google translate client email|src/services/translation/translation-service.ts:86|
|GOOGLE_TRANSLATE_CLIENT_ID|Google translation credentials, project or glossary — google translate client id|src/services/translation/translation-service.ts:117|
|GOOGLE_TRANSLATE_GLOSSARY_ID|Google translation credentials, project or glossary — google translate glossary id|src/services/translation/translation-service.ts:177|
|GOOGLE_TRANSLATE_PRIVATE_KEY|Google translation credentials, project or glossary — google translate private key|src/services/translation/translation-service.ts:87|
|GOOGLE_TRANSLATE_PRIVATE_KEY_ID|Google translation credentials, project or glossary — google translate private key id|src/services/translation/translation-service.ts:116|
|GOOGLE_TRANSLATE_PROJECT_ID|Google translation credentials, project or glossary — google translate project id|src/services/translation/translation-service.ts:89|
|GROWLITY_JWT_SECRET|Signed or protected references and authentication — growlity jwt secret|src/config.tsx:710|
|HOST|Database connection — host|src/config.tsx:703|
|IS_PRODUCTION|Deployment mode — production flag for the emission factor backfill script|src/scripts/backfill-emission-factor-values.ts:13|
|KPI_REPORT_REVISION|Build-time revision baked into production builds; part of the stored KPI report fingerprint, hashed from the sources when unset|src/server/reports/kpi-roadmap/storedReport.ts:8|
|KPI_VALUES_REVISION|Build-time revision baked into production builds; stamps the KPI values stored on snapshots, hashed from the sources when unset|src/kpi-monitoring/kpi-snapshot-values.ts:8|
|KPI_URL_ENCRYPTION_KEY|Signed or protected references and authentication — kpi url encryption key|src/services/kpi-monitoring/kpi-url-cipher.ts:11|
|MAILTRAP_HOST|Mail routing, transport or message template — mailtrap host|src/utils/send-mail.tsx:91|
|MAILTRAP_PASSWORD|Mail routing, transport or message template — mailtrap password|src/utils/send-mail.tsx:98|
|MAILTRAP_PORT|Mail routing, transport or message template — mailtrap port. Defaults to 587|src/utils/send-mail.tsx:95|
|MAILTRAP_USERNAME|Mail routing, transport or message template — mailtrap username|src/utils/send-mail.tsx:97|
|MAIL_DEV_OVERRIDE_TO|Mail routing, transport or message template — mail dev override to|src/config.tsx:717|
|MAIL_EMAIL|Mail routing, transport or message template — mail email|src/config.tsx:715|
|MAIL_FROM_NAME|Mail routing, transport or message template — mail from name|src/config.tsx:716|
|MASTER_PASSWORD|Sign-in, session or recovery configuration — master password|src/config.tsx:727|
|MA_SURVEY_TOKEN_SECRET|Signed or protected references and authentication — ma survey token secret|src/lib/materiality-assessment/refs.ts:15|
|NEXT_PUBLIC_APP_ENV|Deployment mode or application address — next public app env|src/utils/env-check.ts:15|
|NEXT_PUBLIC_APP_URL|Deployment mode or application address — next public app url|src/app/api/export-dashboard-pdf/route.ts:169|
|NEXT_PUBLIC_BASE_URL|Deployment mode or application address — next public base url|src/config.tsx:708|
|NODE_ENV|Deployment mode or application address — node env|src/app/developer/login/actions.ts:49|
|OPENAI_API_KEY|AI model, provider, credentials or generation limits — openai api key|src/app/api/assistant/status-check/route.ts:9|
|OPENAI_MODEL|AI model, provider, credentials or generation limits — openai model|src/services/assistant/evalRunner.ts:27|
|PASSWORD|Database connection — password|src/config.tsx:705|
|PORT|Database connection — port|src/config.tsx:706|
|R2_ACCESS_KEY_ID|Object storage and upload addressing — r2 access key id|src/utils/r2.ts:34|
|R2_ACCOUNT_ID|Object storage and upload addressing — r2 account id|src/utils/r2.ts:29|
|R2_BUCKET|Object storage and upload addressing — r2 bucket|src/app/api/(user)/report/client-ready/generate/route.ts:309|
|R2_ENDPOINT|Object storage and upload addressing — r2 endpoint|src/utils/r2.ts:28|
|R2_PUBLIC_BASE_URL|Object storage and upload addressing — r2 public base url|src/config.tsx:707|
|R2_REGION|Object storage and upload addressing — r2 region|src/utils/r2.ts:33|
|R2_SECRET_ACCESS_KEY|Object storage and upload addressing — r2 secret access key|src/utils/r2.ts:35|
|REDIS_URL|Shared cache connection — redis url|src/lib/cache/excel-template-cache.ts:17|
|RESET_PASSWORD_JWT_TOKEN_VALIDITY_IN_HR|Sign-in, session or recovery configuration — reset password jwt token validity in hr|src/config.tsx:712|
|SITE_HASH_SECRET|Signed or protected references and authentication — site hash secret. A built-in fallback value exists in source when unset (src/utils/site-hash-encoder.ts:3); value not recorded here|src/utils/site-hash-encoder.ts:3|
|SUPPLIER_REF_SECRET|Signed or protected references and authentication — supplier ref secret|src/lib/supplier-assessment/refs.ts:13|
|UPLOAD_URL|Object storage and upload addressing — upload url|src/config.tsx:707|
|USER_NAME|Database connection — user name. Fallback for DB_USER_NAME|src/config.tsx:704|
|USE_R2_STORAGE|Object storage and upload addressing — use r2 storage|src/config.tsx:728|
|VERCEL|Deployment mode or application address — vercel|src/app/api/brsr/report/generate/generate-brsr-pdf-worker.ts:3469|
|ZEPTOMAIL_CONTACT_US_KEY|Mail routing, transport or message template — zeptomail contact us key|src/config.tsx:722|
|ZEPTOMAIL_ESG_REPORT_PUBLISHED_KEY|Mail routing, transport or message template — zeptomail esg report published key|src/config.tsx:725|
|ZEPTOMAIL_ESG_REVIEW_KEY|Mail routing, transport or message template — zeptomail esg review key|src/config.tsx:723|
|ZEPTOMAIL_LOGIN_CREDENTIALS_KEY|Mail routing, transport or message template — zeptomail login credentials key|src/config.tsx:720|
|ZEPTOMAIL_RESET_PASSWORD_KEY|Mail routing, transport or message template — zeptomail reset password key|src/config.tsx:721|
|ZEPTOMAIL_TOKEN|Mail routing, transport or message template — zeptomail token|src/config.tsx:718|

## Open questions

Which optional providers and switches are enabled in each deployment? Source references alone cannot establish the active configuration.
