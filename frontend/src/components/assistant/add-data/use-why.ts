import { useTranslations } from 'use-intl'

import type { Why } from '@/lib/sheets/work'

/** Why a sheet makes no entry, in words. */
export function useWhy() {
  const t = useTranslations('assistant.addData.out.why')
  return (reason: Why): string => {
    switch (reason.why) {
      case 'otherUnit':
        return t('otherUnit', { written: reason.written, wanted: reason.wanted })
      case 'tooManyNames':
        return t('tooManyNames', { field: reason.field, count: reason.count })
      default:
        return t(reason.why)
    }
  }
}
