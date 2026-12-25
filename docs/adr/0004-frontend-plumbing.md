# 0004 Frontend plumbing (section C)

- Status: accepted
- Date: 2026-12-12

## Context

The app ships 14 locales (`en de fr es it nl pt pl sv da fi ja zh hi`). Today's UI text lives in next-intl ICU JSON files, one per namespace per locale (`src/messages/<locale>/<namespace>.json`). The backend also sends emails and builds reports that need the same text.

## Decisions

| # | Decision | Options considered | Choice | Why |
|---|---|---|---|---|
| C1 | Translations | use-intl / react-i18next + i18next-icu / Paraglide / Lingui | **use-intl 4** (the plain-React core of next-intl) | Imports today's ICU files unchanged, so nothing is lost. The owner's rule: **the ICU JSON files are the single source**, in one shared folder that both the frontend and Django read. |
| C1 | Python reader for the same files | icu-messageformat / PyICU / own formatter | **icu-messageformat 0.2** (FormatJS's Rust runtime, BSD-3, wheels for all platforms) | Same engine family as use-intl. PyICU has no Windows wheels. It is a young 0.x package, so we pin it and add a parity test against use-intl. |
| C2 | Client state | None / Zustand | **Zustand 5** | The owner's choice. Rule: server data stays in TanStack Query and shareable state (filters, period, site) in router search params. Zustand holds only UI state that crosses screens. |
| C3 | Toasts | sonner / Base UI Toast | **sonner 2** | shadcn's default. Quiet since August 2026 but stable. |
| C4 | Editing AI-written report text | Plain textarea / Tiptap | **Deferred to M8** | As the decision round planned. Tiptap 3 core is MIT. Its collaboration, AI and DOCX features are paid. |
| C5 | Lint and format | Biome / Oxlint + oxfmt / ESLint + Prettier | **ESLint + Prettier** (ESLint 10, typescript-eslint, React hooks, Prettier 3 with the Tailwind plugin) | The owner's choice. The largest rule ecosystem, and type-aware rules are stable. Python stays on Ruff. |
| C6 | Unit tests | Vitest + Testing Library / Browser Mode only / Bun test | **Vitest 5 + Testing Library**: jsdom for components (`.test.tsx`), plain Node for logic (`.test.ts`), Browser Mode for components that need real layout | Each test runs in the most realistic environment it needs. |
