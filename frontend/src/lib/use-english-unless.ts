import { useEffect } from 'react'
import { useLocale } from 'use-intl'

import type { FeatureState } from './access'
import { useChangeLocale } from './locale-store'

/** Unless the `translation` feature is on, the org's pages go back to English
 * (UserLayout.tsx:79-93). */
export function useEnglishUnless(state: FeatureState) {
  const current = useLocale()
  const changeLocale = useChangeLocale()
  const off = state !== 'enabled'

  useEffect(() => {
    if (off && current !== 'en') void changeLocale('en').catch(() => undefined)
    // changeLocale is a new function each render; the reset depends on the state alone.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [off, current])
}
