/** The print bundle (ADR 0022): `bun run build:print` writes dist-print/index.html, which the
 * server fills with the dashboard's data and sends to Gotenberg. Gotenberg opens it from disk
 * without network access, and Chromium refuses module scripts over file://, so the script and
 * the stylesheet are written into the page itself. */
import path from 'node:path'

import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

const root = path.resolve(import.meta.dirname, 'print')
const messagesDir = path.resolve(import.meta.dirname, '..', 'messages')

// Inside an inline <script>, "</script" would end the element early.
const safeScript = (code: string) => code.replace(/<\/script/gi, '<\\/script')
const literal = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

function inlineAssets(): Plugin {
  return {
    name: 'print-inline-assets',
    apply: 'build',
    enforce: 'post',
    transformIndexHtml: {
      order: 'post',
      handler(html, context) {
        const bundle = context.bundle
        if (!bundle) return html
        let page = html
        for (const [name, item] of Object.entries(bundle)) {
          if (item.type === 'chunk' && name.endsWith('.js')) {
            const tag = new RegExp(`<script[^>]*src="[^"]*${literal(name)}"[^>]*></script>`)
            page = page.replace(
              tag,
              () => `<script type="module">${safeScript(item.code)}</script>`,
            )
            Reflect.deleteProperty(bundle, name)
          } else if (item.type === 'asset' && name.endsWith('.css')) {
            const tag = new RegExp(`<link[^>]*href="[^"]*${literal(name)}"[^>]*>`)
            page = page.replace(tag, () => `<style>${String(item.source)}</style>`)
            Reflect.deleteProperty(bundle, name)
          }
        }
        return page
      },
    },
  }
}

export default defineConfig({
  root,
  base: './',
  plugins: [react(), tailwindcss(), inlineAssets()],
  resolve: {
    // In order: the print page loads ECharts statically (print/load-echarts.ts).
    alias: [
      {
        find: '@/components/charts/load-echarts',
        replacement: path.resolve(root, 'load-echarts.ts'),
      },
      { find: '@', replacement: path.resolve(import.meta.dirname, 'src') },
      { find: '@messages', replacement: messagesDir },
    ],
  },
  build: {
    outDir: path.resolve(import.meta.dirname, 'dist-print'),
    emptyOutDir: true,
    // Gotenberg receives the files flat, so nothing goes in a sub-folder.
    assetsDir: '',
    assetsInlineLimit: 100_000_000,
    cssCodeSplit: false,
    modulePreload: false,
    target: ['chrome142'],
    rolldownOptions: { output: { codeSplitting: false } },
  },
})
