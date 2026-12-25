# One image definition for the whole platform (ADR 0009).
#   target "dev":  backend with dev tools, source bind-mounted by docker-compose.yml
#   target "prod": built SPA + backend, served by Granian; WhiteNoise serves the SPA

FROM oven/bun:1.4.5-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/bun.lock ./
RUN bun install --frozen-lockfile
COPY frontend/ ./
# The SPA bundles the shared message files from ../messages.
COPY messages/ /app/messages/
# The SPA and the print entry the dashboard PDF is rendered from (ADR 0022). CI type-checks.
RUN bunx vite build && bun run build:print

FROM python:3.15-slim-trixie AS backend-base
COPY --from=astral/uv:0.13.15 /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"
WORKDIR /app/backend

FROM backend-base AS dev
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-install-project
# Source arrives through the bind mount in docker-compose.yml.
# Migrations run as the owner role; the server then connects as the app role.
CMD ["sh", "-c", "DATABASE_URL=\"$MIGRATE_DATABASE_URL\" python manage.py migrate && python manage.py runserver 0.0.0.0:8000"]

FROM backend-base AS prod
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
COPY messages/ /app/messages/
COPY --from=frontend-build /app/frontend/dist /app/frontend-dist
# Report rendering: the dashboard print bundle and the ECharts build the PDF deck draws with.
COPY --from=frontend-build /app/frontend/dist-print /app/frontend-print
COPY --from=frontend-build /app/frontend/node_modules/echarts/dist/echarts.min.js \
    /app/frontend/node_modules/echarts/dist/echarts.min.js
ENV FRONTEND_DIST=/app/frontend-dist \
    REPORT_PRINT_DIR=/app/frontend-print \
    MESSAGES_DIR=/app/messages
RUN DJANGO_SECRET_KEY=build-only DATABASE_URL=postgresql://build@localhost/build \
    python manage.py collectstatic --noinput
RUN useradd --system --uid 10001 app
USER app
EXPOSE 8000
# Any Granian option can be overridden at run time with its GRANIAN_* variable.
ENV GRANIAN_INTERFACE=wsgi \
    GRANIAN_HOST=0.0.0.0 \
    GRANIAN_PORT=8000 \
    GRANIAN_WORKERS=2
CMD ["granian", "config.wsgi:application"]
