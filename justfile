# Every recipe is a single command per line, so it runs the same under PowerShell (Windows)
# and sh (Linux, CI). Logic that needs a real shell lives in scripts/*.py.
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]
# Local development values; deployments use their own environment (.env.example).
set dotenv-path := "dev.env"

python := "uv run --project backend python"

# List recipes
default:
    @just --list

# Full stack in Docker with hot reload (only Docker needed)
up:
    docker compose up --build

# Services in Docker, API and Vite natively (needs uv and Bun)
dev:
    {{python}} scripts/dev.py

# Django management command with the local settings: just manage showmigrations
[working-directory: 'backend']
manage *args:
    uv run python manage.py {{args}}

# Install dependencies and git hooks
setup:
    uv sync --project backend
    bun install --cwd frontend
    lefthook install

# All checks CI runs, except the client freshness check
check: lint typecheck test agents migrations-released

[working-directory: 'backend']
lint-backend:
    uv run ruff check .
    uv run ruff format --check .
    uv run ruff check ../scripts --config ../scripts/ruff.toml
    uv run ruff format --check ../scripts --config ../scripts/ruff.toml

[working-directory: 'frontend']
lint-frontend:
    bun run lint
    bun run format:check

lint: lint-backend lint-frontend

[working-directory: 'backend']
typecheck-backend:
    uv run mypy .
    uv run mypy ../scripts --strict

[working-directory: 'frontend']
typecheck-frontend:
    bun run typecheck

typecheck: typecheck-backend typecheck-frontend

# Backend tests copy a migrated database on a Postgres they keep running (CI: a fresh one)
[working-directory: 'backend']
test-backend:
    uv run pytest

[working-directory: 'frontend']
test-frontend:
    bun run test

test: test-backend test-frontend

# Format everything
fmt:
    uv run --project backend ruff format backend scripts
    bun run --cwd frontend format

# Export the OpenAPI schema and regenerate the typed client
gen-client:
    {{python}} backend/manage.py export_openapi_schema --api config.api.api --sorted --indent 2 --output frontend/openapi.json
    bun run --cwd frontend gen:client

# Regenerate backend/geo/data.json from countrystatecity-countries (ADR 0012)
geo-export:
    {{python}} scripts/export_geo.py

# Regenerate versioned GHG forms and their JSON Schema from the B1 export
forms-build:
    {{python}} backend/manage.py build_form_files

# Browser tests (needs `just up` or `just dev` running)
[working-directory: 'frontend']
e2e:
    bun run e2e

# Every Django app has an AGENTS.md
agents:
    {{python}} scripts/check_app_agents.py

# Run the production image the way a host would (needs .env)
prod-up:
    docker compose -f compose.prod.yml up --build

# --- Migrations (ADR 0008) ---

# Apply migrations as the owner role: just migrate, or just migrate accounts 0002
migrate *target:
    {{python}} scripts/migrations.py migrate {{target}}

# New migration with a required name: just mig-new sites add_lock_reason
mig-new app name:
    {{python}} scripts/migrations.py new {{app}} {{name}}

# Unapply and delete an app's latest draft migration
mig-drop app migration:
    {{python}} scripts/migrations.py drop {{app}} {{migration}}

# Collapse this release's drafts into one migration per app
mig-redo *apps:
    {{python}} scripts/migrations.py redo {{apps}}

# After merging main: move your draft migration after the merged one
mig-rebase app:
    {{python}} scripts/migrations.py rebase {{app}}

# Migrate every app back to a release tag: just mig-rollback v1.2.0
mig-rollback tag:
    {{python}} scripts/migrations.py rollback {{tag}}

# CI: released migrations are unchanged
migrations-released:
    {{python}} scripts/migrations.py check-released
