import { useQueryClient } from '@tanstack/react-query'
import { useFormatter, useTranslations } from 'use-intl'

/** Every factors read (sets, rows, diff, CEA) after a write: a publish moves several at once. */
export function useRefreshFactors() {
  const queryClient = useQueryClient()
  return () =>
    queryClient.invalidateQueries({
      predicate: (query) =>
        typeof query.queryKey[0] === 'string' && query.queryKey[0].startsWith('/api/v1/factors/'),
    })
}

/** A factor as today's tables show it: up to 10 fraction digits (CEA: 6), N/A for none. The
 * stored string is converted only to format it. */
export function useFactorText(maxDigits = 10) {
  const format = useFormatter()
  const t = useTranslations('factors')
  return (value: string | null) =>
    value === null
      ? t('notAvailable')
      : format.number(Number(value), { maximumFractionDigits: maxDigits })
}
