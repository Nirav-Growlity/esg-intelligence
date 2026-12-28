/** Which page the person has open, as the question's context names it, and where the pages an
 * answer links to are. The server knows pages by key only (backend/assistant/pages.py). */
import type { AskContext, LinkPart } from '@/api/generated/model'
import {
  type DashboardSearch,
  type Filters,
  parseDashboardSearch,
  resolveFilters,
  toSearch,
} from '@/lib/dashboard/filters'
import { categoryFromSlug, fromSlugs } from '@/lib/ghg/questions'
import { entryPeriod, parsePeriodSearch, sitesPeriod } from '@/lib/period'
import { isSection, type Section } from '@/lib/settings'

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i

const monthText = (year: number, month: number) => `${year}-${String(month).padStart(2, '0')}`

const oneMonth = (year: number, month: number) => ({
  start: monthText(year, month),
  end: monthText(year, month),
})

function dashboardPeriod(search: Record<string, unknown>) {
  const { fromYear, fromMonth, toYear, toMonth } = resolveFilters(parseDashboardSearch(search))
  return { start: monthText(fromYear, fromMonth), end: monthText(toYear, toMonth) }
}

function measurePeriod(search: Record<string, unknown>) {
  const { month, year } = sitesPeriod(parsePeriodSearch(search))
  const at = Number.parseInt(month, 10)
  const first = Number.parseInt(year, 10)
  // In a financial year, January to March belong to the year after its first.
  return oneMonth(year.includes('-') && at < 4 ? first + 1 : first, at)
}

const PLAIN: Record<string, string> = {
  '/intensity-metrics': 'intensity',
  '/notifications': 'notifications',
  '/reports': 'report',
}

const SITE_PAGES = ['energy', 'operating-figures', 'calorific-values']

export function openPlace(
  pathname: string,
  search: Record<string, unknown>,
  settings?: Section,
): AskContext {
  if (settings) return { page: `settings-${settings}` }
  const [first, second = '', third = '', fourth = '', fifth] = pathname.split('/').filter(Boolean)
  if (first === 'approval') return { page: 'approvals' }
  if (first === 'sites') return { page: 'sites', ...measurePeriod(search) }
  if (first !== 'ghg-emission') return { page: PLAIN[pathname] ?? '' }
  if (second === 'report') return { page: 'report' }
  if (second === 'dashboard') {
    return {
      page: 'dashboard',
      ...(UUID.test(third) ? { siteId: third } : {}),
      ...dashboardPeriod(search),
    }
  }
  if (!UUID.test(second)) return { page: '' }
  if (third === 'summary' || fourth === 'summary') {
    return { page: 'site-summary', siteId: second, ...dashboardPeriod(search) }
  }
  const { month, year } = entryPeriod(parsePeriodSearch(search))
  const opened = { siteId: second, ...oneMonth(year, month) }
  if (!fourth) return { page: SITE_PAGES.includes(third) ? third : '', ...opened }
  // A category's address names its methodology last.
  const { code } = fifth ? categoryFromSlug(fourth) : fromSlugs(third, fourth)
  return { page: `entries-${code.toLowerCase()}`, ...opened }
}

const parts = (month: string) => {
  const [year, at] = month.split('-').map(Number)
  return { year, month: at }
}

/** The dashboard's address for a period, shown as a year when it is one. */
export function dashboardSearch(
  start: string | null | undefined,
  end: string | null | undefined,
): DashboardSearch {
  if (!start || !end) return {}
  const from = parts(start)
  const to = parts(end)
  const calendar = from.month === 1 && to.month === 12 && from.year === to.year
  const financial = from.month === 4 && to.month === 3 && to.year === from.year + 1
  const filters: Filters = {
    yearType: calendar ? 'CY' : financial ? 'FY' : 'TIMEFRAME',
    fromYear: from.year,
    fromMonth: from.month,
    toYear: to.year,
    toMonth: to.month,
    baselineYear: null,
    emissionType: null,
    scope1: 'total',
    scope2: 'total',
  }
  return toSearch(filters)
}

/** The month a link opens an entry page or the Measure page on. */
export const periodSearch = (start: string) => {
  const at = parts(start)
  return { month: String(at.month), year: String(at.year) }
}

/** The settings section a link opens, or null for a page of its own. */
export function settingsSection(link: LinkPart): Section | null {
  if (!link.page.startsWith('settings-')) return null
  const section = link.page.slice('settings-'.length)
  return isSection(section) ? section : null
}
