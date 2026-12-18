import type { AbstractIntlMessages } from 'use-intl'

type Files = Record<string, AbstractIntlMessages>
type LazyFiles = Record<string, () => Promise<AbstractIntlMessages>>

// One file per namespace per locale, shared with Django: messages/<locale>/<namespace>.json.
// English is in the bundle; another locale's files load when it is chosen.
const ENGLISH: Files = import.meta.glob<AbstractIntlMessages>('@messages/en/*.json', {
  eager: true,
  import: 'default',
})
const OTHERS: LazyFiles = import.meta.glob<AbstractIntlMessages>(
  ['@messages/*/*.json', '!@messages/en/*.json'],
  { import: 'default' },
)

const BACKEND_ONLY = new Set(['mail'])

function fileOf(path: string): { locale: string; namespace: string } | null {
  const match = /([^/]+)\/([^/]+)\.json$/.exec(path)
  if (!match || BACKEND_ONLY.has(match[2])) return null
  return { locale: match[1], namespace: match[2] }
}

export function messagesFor(locale: string, files: Files = ENGLISH): AbstractIntlMessages {
  const messages: AbstractIntlMessages = {}
  for (const [path, content] of Object.entries(files)) {
    const file = fileOf(path)
    if (file?.locale === locale) messages[file.namespace] = content
  }
  return messages
}

/** The locale's text where it has it, English everywhere else. Today a missing namespace fell
 * back to the English file but a missing key printed the key itself (i18n/request.ts:83-89). */
export function withEnglish(
  english: AbstractIntlMessages,
  localized: AbstractIntlMessages | undefined,
): AbstractIntlMessages {
  const out: AbstractIntlMessages = {}
  for (const [key, value] of Object.entries(english)) {
    const theirs = localized?.[key]
    if (typeof value === 'string') {
      out[key] = typeof theirs === 'string' ? theirs : value
    } else {
      out[key] = withEnglish(value, typeof theirs === 'object' ? theirs : undefined)
    }
  }
  return out
}

export async function loadMessages(
  locale: string,
  english: Files = ENGLISH,
  lazy: LazyFiles = OTHERS,
): Promise<AbstractIntlMessages> {
  const base = messagesFor('en', english)
  if (locale === 'en') return base
  const loaded = await Promise.all(
    Object.entries(lazy).map(async ([path, load]) => {
      const file = fileOf(path)
      if (file?.locale !== locale) return null
      try {
        return [file.namespace, await load()] as const
      } catch {
        // A file that fails to load is read in English, as today's loader does.
        return null
      }
    }),
  )
  const localized = Object.fromEntries(loaded.filter((entry) => entry !== null))
  return withEnglish(base, localized)
}
