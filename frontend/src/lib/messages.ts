import type { AbstractIntlMessages } from 'use-intl'

type Files = Record<string, AbstractIntlMessages>

// One file per namespace per locale, shared with Django: messages/<locale>/<namespace>.json.
const FILES: Files = import.meta.glob<AbstractIntlMessages>('@messages/*/*.json', {
  eager: true,
  import: 'default',
})

const BACKEND_ONLY = new Set(['mail'])

export function messagesFor(locale: string, files: Files = FILES): AbstractIntlMessages {
  const messages: AbstractIntlMessages = {}
  for (const [path, content] of Object.entries(files)) {
    const match = /([^/]+)\/([^/]+)\.json$/.exec(path)
    if (!match || match[1] !== locale || BACKEND_ONLY.has(match[2])) continue
    messages[match[2]] = content
  }
  return messages
}
