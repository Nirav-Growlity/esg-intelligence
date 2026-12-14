# frontend

React 19 SPA built by Vite and Bun. In production Django serves `dist/` (ADR 0009); in development Vite proxies `/api` to Django.

## Layout

- `src/routes/`: TanStack Router file routes; `routeTree.gen.ts` is generated.
- `src/api/generated/`: Orval client from `openapi.json`. Generated, committed, never edited. Run `just gen-client` after any API change; CI fails if it is stale.
- `src/api/fetcher.ts`: the one fetch wrapper. Adds the CSRF header to writes and turns problem+json into `ApiError` (`fieldErrors` for forms).
- `src/components/ui/`: shadcn components (Base UI). Ours to edit; lint skips them.
- `src/index.css`: design tokens (brand colours, light and dark).

## Pins and quirks

- TypeScript stays on 6.0: typescript-eslint supports `<6.1`.
- `ajv@^8` is a dev dependency only so Orval's ajv-draft-04 finds its peer.
- `cn` is a real package (shadcn's class merger); `@/lib/utils` re-exports it.
