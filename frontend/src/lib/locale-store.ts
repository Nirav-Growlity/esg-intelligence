import { useQueryClient } from '@tanstack/react-query'
import type { AbstractIntlMessages } from 'use-intl'
import { create } from 'zustand'

import { accountsSetLocale } from '@/api/generated/accounts/accounts'

import { DEFAULT_LOCALE, type Locale, readLocale } from './locale'
import { loadMessages, messagesFor } from './messages'

interface LocaleState {
  locale: Locale
  messages: AbstractIntlMessages
}

export const useLocaleStore = create<LocaleState>()(() => ({
  locale: DEFAULT_LOCALE,
  messages: messagesFor(DEFAULT_LOCALE),
}))

function show(locale: Locale, messages: AbstractIntlMessages) {
  document.documentElement.lang = locale
  useLocaleStore.setState({ locale, messages })
}

/** Before the first render, and whenever the cookies may have changed (leaving login as). */
export async function showCookieLocale() {
  const locale = readLocale()
  if (locale === useLocaleStore.getState().locale) return
  show(locale, await loadMessages(locale))
}

export function showEnglish() {
  show(DEFAULT_LOCALE, messagesFor(DEFAULT_LOCALE))
}

/** The server sets both cookies; the screens then redraw in the new messages and server data
 * that carries text (report labels, question names) is fetched again, as today's refresh does. */
export function useChangeLocale() {
  const queryClient = useQueryClient()
  return async (locale: Locale) => {
    await accountsSetLocale({ locale })
    show(locale, await loadMessages(locale))
    await queryClient.invalidateQueries()
  }
}
