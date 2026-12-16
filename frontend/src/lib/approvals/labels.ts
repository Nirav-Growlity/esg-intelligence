import { useTranslations } from 'use-intl'

import { ACCESS_HOURS } from './access'

export function useHourOptions() {
  const t = useTranslations('approvals.access')
  return ACCESS_HOURS.map((h) => ({ value: String(h), label: t('hours', { count: h }) }))
}

/** A staff role's name ("Admin User"), or the stored value. */
export function useStaffRole() {
  const t = useTranslations('app.roles')
  return (role: string) => (role && t.has(role) ? t(role) : role)
}
