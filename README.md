# ESGtech.ai platform

Multi-tenant carbon accounting. Project rules: [AGENTS.md](AGENTS.md). Build order: [docs/build-plan.md](docs/build-plan.md). Decisions: [docs/adr/](docs/adr/README.md).

## Run it

Only Docker is required:

```
docker compose up --build
```

| URL | What |
|---|---|
| http://localhost:5173 | App (Vite, hot reload) |
| http://localhost:8000/api/v1/docs | API docs |
| http://localhost:8025 | Mailpit (outgoing mail) |
| http://localhost:9001 | RustFS console (files) |

Native route, for faster debugging: install [uv](https://docs.astral.sh/uv/), [Bun](https://bun.sh) 1.3 and [just](https://just.systems), then run `just setup` once and `just dev`. Postgres, Mailpit, RustFS and Gotenberg still run in Docker.

## Everyday commands

| Command | Does |
|---|---|
| `just check` | Lint, type checks, tests (backend tests start their own Postgres) |
| `just fmt` | Format everything |
| `just gen-client` | Regenerate `frontend/openapi.json` and the typed API client after an API change |
| `just e2e` | Browser test against a running stack |
| `just manage <command>` | Django management command with local settings |
| `just mig-new <app> <name>` | New migration; the rest of the workflow is in [ADR 0008](docs/adr/0008-migration-workflow.md) |

## Hosting

`compose.prod.yml` runs the production image (SPA and API in one container, served by Granian) with Postgres and Gotenberg. Copy `.env.example` to `.env`, fill it in, then `docker compose -f compose.prod.yml up -d --build`. Migrations run before the app starts. TLS ends at the host's proxy or load balancer, which must send `X-Forwarded-Proto`. Details: [ADR 0009](docs/adr/0009-docker-and-hosting.md).
