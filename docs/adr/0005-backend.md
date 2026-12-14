# 0005 Backend (section D)

- Status: accepted
- Date: 2026-12-12

## Context

Backend conventions and the outside services the API depends on. Today's app uses MySQL auto-increment IDs, better-auth, ZeptoMail (HTTP API with ZeptoMail templates), Cloudflare R2, Sentry, and Puppeteer for PDFs.

## Decisions

| # | Decision | Options considered | Choice | Why |
|---|---|---|---|---|
| D1 | Primary keys | UUIDv7 / bigint | **UUIDv7**, defaulted in the database by PostgreSQL 18 `uuidv7()`. Python code uses `uuid.uuid7()` (3.14+). | Time-ordered, so indexes stay compact. Safe in URLs. No clashes when merging migrated or self-hosted data. Django has no built-in function, so a small custom `Func` supplies `db_default`. |
| D2 | Sign-in | allauth headless with session cookies / JWT / WorkOS AuthKit / Clerk | **django-allauth headless, "browser" client**: HttpOnly session cookie plus CSRF | The owner asked about WorkOS and Clerk. Both are US-only for data, cost about $525–800 a month at our size, have no Django integration and no self-hosting option. allauth keeps data in our region and covers MFA, passkeys and later SSO. Requires the SPA and the API on the same site. "Login as" is built as an audited operation. |
| D3 | API errors | RFC 9457 / own shape | **RFC 9457 `application/problem+json`**, plus an `errors` list of field errors | A standard contract for the frontend and for agents. Ninja has no built-in support, so we write the handlers, covering Ninja's own 405 responses too. |
| D4 | API versioning | `/api/v1` / none | **`/api/v1`**, one `NinjaAPI` per version | The pattern Ninja documents. Outside agents (M10) need a stable contract. |
| D5 | Settings | pydantic-settings / django-environ | **pydantic-settings 2** | Typed and checked at startup, using the Pydantic the API already depends on. |
| D6 | Logging | structlog JSON / standard logging | **structlog 26 + django-structlog 11** | JSON lines in production, a readable console in development. Request id, org and actor on every line. |
| D7 | PDF rendering | Gotenberg / WeasyPrint / Playwright | **Gotenberg 9**, run as a Docker service | The only option that also converts DOCX and PPTX to PDF (the M8 reports). v9 changed routes from v8, so build against v9. |
| D8 | Email | Resend / SES / Postmark / ZeptoMail | **ZeptoMail**, today's provider, through Django's SMTP backend. **Mailpit** locally. | The owner's choice. SMTP needs no new library and works the same against Mailpit. Email bodies are rendered by us from the shared ICU files (C1), not from ZeptoMail templates. |
| D9 | File storage | R2 / S3, with MinIO / RustFS / SeaweedFS locally | **Cloudflare R2** in production, as today. **RustFS** (Apache-2.0) locally. | No egress fees. MinIO's community edition is archived, and LocalStack's free tier is now non-commercial only. RustFS reached 1.0 in November 2026. |
| D10 | Error tracking | Sentry SaaS / GlitchTip / Sentry self-hosted | **Sentry, free Developer plan** | The owner's choice, and today's tool. The plan allows 1 user and 5k errors a month; upgrade to Team when that is not enough. Scrub PII before sending. |
