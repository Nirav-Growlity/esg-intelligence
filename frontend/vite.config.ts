import path from 'node:path'

import tailwindcss from '@tailwindcss/vite'
import { tanstackRouter } from '@tanstack/router-plugin/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Inside docker compose the API is the "api" service; natively it is localhost.
const apiTarget = process.env.API_PROXY_TARGET ?? 'http://localhost:8000'
const messagesDir = path.resolve(import.meta.dirname, '..', 'messages')

export default defineConfig({
  plugins: [tanstackRouter({ target: 'react', autoCodeSplitting: true }), react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, 'src'),
      // ICU message files shared with Django (ADR 0004 C1), at the repository root.
      '@messages': messagesDir,
    },
  },
  server: {
    port: 5173,
    fs: { allow: ['.', messagesDir] },
    // The agent sign-in (ADR 0025) and MCP endpoint are Django pages, not SPA routes.
    proxy: Object.fromEntries(
      ['/api', '/identity', '/.well-known', '/mcp'].map((path) => [
        path,
        { target: apiTarget, changeOrigin: false },
      ]),
    ),
    // Bind mounts from Windows don't deliver file events into Linux containers.
    watch: process.env.VITE_USE_POLLING ? { usePolling: true, interval: 1000 } : undefined,
  },
  build: { target: ['chrome142', 'edge142', 'firefox145', 'safari26'] },
  test: {
    globals: true,
    // A jsdom worker takes a few hundred MB. One per core leaves none for Docker and the editor,
    // and then workers fail to start. `--maxWorkers` overrides it.
    maxWorkers: process.env.CI ? undefined : 2,
    // jsdom costs more than the tests it serves, so plain logic (.test.ts) runs without it. A .ts
    // test that needs a DOM starts with `// @vitest-environment jsdom`.
    projects: [
      {
        extends: true,
        test: { name: 'node', environment: 'node', include: ['src/**/*.test.ts'] },
      },
      {
        extends: true,
        test: {
          name: 'jsdom',
          environment: 'jsdom',
          setupFiles: ['./src/test-setup.ts'],
          include: ['src/**/*.test.tsx'],
        },
      },
    ],
  },
})
