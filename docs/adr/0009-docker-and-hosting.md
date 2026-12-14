# 0009 Docker for developers and hosting

- Status: accepted
- Date: 2026-12-14
- Amends: ADR 0006 E1

## Context

The owner wants a second developer, and later a hosting provider, to run the platform with as little setup as possible. ADR 0006 E1 had Docker running only the services, with uv, Bun and just installed on every machine.

## Options

- Development: everything in Docker, or services only.
- App server: Granian 2.8 (BSD), Gunicorn 27 (MIT), Uvicorn 0.56 (BSD).
- Frontend in production: Django with WhiteNoise 6.12 (MIT) in the same image, Caddy in front, or nginx in front.

## Decision

1. **`docker compose up` runs the whole stack**: Postgres 18, Mailpit, RustFS, Gotenberg, migrations, the API and Vite, both with hot reload. Docker is the only requirement. The native route (`just dev`: services in Docker, API and Vite on the host) stays available for faster debugging.
2. **One production image** (`Dockerfile` at the repository root, multi-stage): Bun builds the SPA, uv installs the backend, and the final image runs **Granian**. Django serves the SPA and static files through **WhiteNoise**, so the SPA and API share one origin, as session cookies require (ADR 0005 D2). The same image runs the web process and, from M9, the Procrastinate worker with a different command.
3. **`compose.prod.yml`** runs that image with Postgres and Gotenberg, the way a host would, configured only through environment variables. TLS is terminated by the host or a load balancer. CI builds the image on every push.

## Why

A new developer needs nothing but Docker. A host needs one image, one Postgres and the environment variables listed in `.env.example`. Granian handles WSGI now and ASGI later, which the M10 MCP endpoint needs for streaming. A single image avoids keeping a reverse-proxy configuration in step with the app.
