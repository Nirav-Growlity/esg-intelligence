import { useMemo } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import type { SiteRef } from '@/api/generated/model'

const middle = (month: string) => new Date(`${month}-15T00:00:00Z`)

/** Months as "2025-04" in the reader's words. */
export function useMonths() {
  const format = useFormatter()
  return useMemo(
    () => ({
      one: (month: string) =>
        format.dateTime(middle(month), { month: 'short', year: 'numeric', timeZone: 'UTC' }),
      /** An axis under one year needs no year. */
      short: (month: string, withYear: boolean) =>
        format.dateTime(middle(month), {
          month: 'short',
          ...(withYear ? { year: '2-digit' } : {}),
          timeZone: 'UTC',
        }),
      range: (start: string, end: string) =>
        start === end
          ? format.dateTime(middle(start), { month: 'short', year: 'numeric', timeZone: 'UTC' })
          : format.dateTimeRange(middle(start), middle(end), {
              month: 'short',
              year: 'numeric',
              timeZone: 'UTC',
            }),
    }),
    [format],
  )
}

/** "Pune and 2 more sites", or "all 12 sites" when none were named. */
export function useSites() {
  const t = useTranslations('assistant.result')
  return (sites: SiteRef[], count: number) => {
    const first = sites.at(0)
    if (!first) return t('allSites', { count })
    if (sites.length === 1) return first.name
    return t('someSites', { first: first.name, count: sites.length - 1 })
  }
}
