# 0006 Repository and workflow (section E)

- Status: accepted
- Date: 2026-12-12

## Context

The owner develops on Windows. The repository holds a Python backend and a Bun frontend. A fresh clone must start with one command.

## Decisions

| # | Decision | Options considered | Choice | Why |
|---|---|---|---|---|
| E1 | Local development (amended by [0009](0009-docker-and-hosting.md): the full stack also runs in Docker) | Services in Docker, API and Vite native / everything in Docker / both | **Services in Docker** (Postgres 18, Mailpit, RustFS, Gotenberg). **API and Vite run natively.** | Fastest reloads and debugging. One `just dev` starts the containers and both dev servers. Requires uv, Bun and just installed locally. |
| E2 | Task runner | just / package.json + uv scripts / mise / Make | **just** | One justfile for both halves. Works on Windows when its shell is set to Git Bash. |
| E3 | Git hooks | lefthook / pre-commit / none | **lefthook** | A single fast binary that works well on Windows. Runs Ruff, ESLint and Prettier on staged files. CI remains the gate. |
| E4 | Dependency updates | Renovate / Dependabot | **Renovate** (free GitHub app) | Handles both `uv.lock` and `bun.lock`. Dependabot has no security updates for Bun. |
| E5 | Branch protection on `main` | CI + 1 review / CI only | **CI + 1 review**, merge by PR only | A second look at every change. The owner sets this up in GitHub settings. |
