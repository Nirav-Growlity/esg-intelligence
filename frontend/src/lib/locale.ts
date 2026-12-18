/** The UI locale (translations.md, "Set locale", "Resolve locale per request"). */

export const SUPPORTED_LOCALES = [
  'en',
  'de',
  'fr',
  'es',
  'it',
  'nl',
  'pt',
  'pl',
  'sv',
  'da',
  'fi',
  'ja',
  'zh',
  'hi',
] as const

export type Locale = (typeof SUPPORTED_LOCALES)[number]

export const DEFAULT_LOCALE: Locale = 'en'

// Both are written on every change; NEXT_LOCALE is read first (locale-cookie.ts).
const COOKIES = ['NEXT_LOCALE', 'app_locale'] as const

export interface Language {
  code: Locale
  name: string
  nativeName: string
}

// Today's picker list: names are shown as written here in every locale (constants/languages.ts,
// NATIVE_LANGUAGE_LABELS in Header/LanguageSelector.tsx).
export const LANGUAGES: Language[] = [
  { code: 'en', name: 'English', nativeName: 'English' },
  { code: 'de', name: 'German', nativeName: 'Deutsch' },
  { code: 'fr', name: 'French', nativeName: 'Français' },
  { code: 'es', name: 'Spanish', nativeName: 'Español' },
  { code: 'it', name: 'Italian', nativeName: 'Italiano' },
  { code: 'nl', name: 'Dutch', nativeName: 'Nederlands' },
  { code: 'pt', name: 'Portuguese', nativeName: 'Português' },
  { code: 'pl', name: 'Polish', nativeName: 'Polski' },
  { code: 'sv', name: 'Swedish', nativeName: 'Svenska' },
  { code: 'da', name: 'Danish', nativeName: 'Dansk' },
  { code: 'fi', name: 'Finnish', nativeName: 'Suomi' },
  { code: 'ja', name: 'Japanese', nativeName: '日本語' },
  { code: 'zh', name: 'Chinese', nativeName: '中文' },
  { code: 'hi', name: 'Hindi', nativeName: 'हिन्दी' },
]

export function normalizeLocale(...values: unknown[]): Locale {
  for (const value of values) {
    if (typeof value !== 'string') continue
    const locale = value.trim().toLowerCase()
    if ((SUPPORTED_LOCALES as readonly string[]).includes(locale)) return locale as Locale
  }
  return DEFAULT_LOCALE
}

function cookieValue(cookies: string, name: string): string | undefined {
  const part = cookies.split(/;\s*/).find((p) => p.startsWith(`${name}=`))
  if (part === undefined) return undefined
  try {
    return decodeURIComponent(part.slice(name.length + 1))
  } catch {
    // A broken % sequence is not a locale; the next cookie or English applies.
    return undefined
  }
}

/** The cookie is not httpOnly, so the page reads it directly. */
export function readLocale(cookies: string = document.cookie): Locale {
  return normalizeLocale(...COOKIES.map((name) => cookieValue(cookies, name)))
}

/** Sign-out drops both cookies, as today's user menu does (TranslationContext.tsx:166). */
export function clearLocaleCookies() {
  for (const name of COOKIES) document.cookie = `${name}=en; path=/; max-age=0; SameSite=Lax`
}

/** Leaving login as resets only app_locale, as today (DropdownList.tsx:79). */
export function resetAppLocaleCookie() {
  document.cookie = 'app_locale=en; path=/; max-age=31536000; SameSite=Lax'
}
