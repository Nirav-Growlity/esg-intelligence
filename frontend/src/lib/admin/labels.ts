/** What the admin pages call an organization's fields, plan and sections. */
import { useTranslations } from 'use-intl'

import { type CustomerSection, readsFeatures } from '@/lib/admin/customers'
import type { OrgField, OrgValues } from '@/lib/admin/org-edits'
import { employeeLabel } from '@/lib/employees'
import { useFormatDate } from '@/lib/format'
import { useCountryName, useStateOptions } from '@/lib/geo'
import { useSession } from '@/lib/session'

export function usePlanLabel(): (plan: string) => string {
  const t = useTranslations('app.plans')
  return (plan) => (plan && t.has(plan) ? t(plan as 'basic') : plan || t('none'))
}

export function useLimitText() {
  const t = useTranslations('app.common')
  return (count: number, limit: number | null) => `${count} / ${limit ?? t('unlimited')}`
}

/** One field of an organization as it reads. Empty shows nothing, so the caller marks it. */
export function useOrgText(values: OrgValues): (field: OrgField) => string {
  const t = useTranslations('app')
  const tc = useTranslations('admin.customer')
  const plan = usePlanLabel()
  const formatDate = useFormatDate()
  const countryName = useCountryName()
  const states = useStateOptions(values.country)
  return (field) => {
    switch (field) {
      case 'subscription':
        return plan(values.subscription)
      case 'expiryDate':
        return formatDate(values.expiryDate)
      case 'siteLimit':
      case 'userLimit':
        return values[field].trim() || t('common.unlimited')
      case 'measurementYear':
        return values.measurementYear === 'Financial Year'
          ? t('orgSettings.financialYear')
          : values.measurementYear === 'Calendar Year'
            ? t('orgSettings.calendarYear')
            : values.measurementYear
      case 'scope3Selection': {
        const key = `scope3.${values.scope3Selection}`
        return t.has(key as 'scope3.both') ? t(key as 'scope3.both') : values.scope3Selection
      }
      case 'makerCheckerEnabled':
        return values.makerCheckerEnabled ? tc('on') : tc('off')
      case 'employee':
        return employeeLabel(values.employee)
      case 'country':
        return values.country && countryName(values.country)
      case 'state':
        return states.find((state) => state.value === values.state)?.label ?? values.state
      default:
        return values[field]
    }
  }
}

export function useOrgFieldLabel(): (field: OrgField) => string {
  const t = useTranslations('app.orgFields')
  return (field) => (field === 'makerCheckerEnabled' ? t('makerChecker') : t(field))
}

/** The names of a customer's sections; staff who can't read feature access see only the plan. */
export function useSectionLabel(): (section: CustomerSection) => string {
  const t = useTranslations('admin.customer.sections')
  const grants = useSession().staff?.grants ?? []
  return (section) => (section === 'plan' && !readsFeatures(grants) ? t('planOnly') : t(section))
}
