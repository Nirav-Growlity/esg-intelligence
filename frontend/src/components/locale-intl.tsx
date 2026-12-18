import type { ReactNode } from 'react'
import { IntlProvider } from 'use-intl'

import { useLocaleStore } from '@/lib/locale-store'

/** The chosen locale's messages; numbers and dates format in it too. */
export function LocaleIntl({ children }: { children: ReactNode }) {
  const { locale, messages } = useLocaleStore()
  return (
    <IntlProvider
      locale={locale}
      messages={messages}
      timeZone={Intl.DateTimeFormat().resolvedOptions().timeZone}
    >
      {children}
    </IntlProvider>
  )
}
