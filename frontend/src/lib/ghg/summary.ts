/** A site's scope summaries and site summary (ADR 0036): the address, the figures as those
 * screens show them, and the CSV. Pure, so they are tested without a page. */
import type { ScopeSummary, SummaryCategory, SummaryProgress } from '@/api/generated/model'
import { windowMonths } from '@/lib/dashboard/charts'
import {
  type DashboardSearch,
  type Filters,
  parseDashboardSearch,
  resolveFilters,
  toSearch,
} from '@/lib/dashboard/filters'
import { toNumber } from '@/lib/dashboard/format'
import { entryPeriod, parsePeriodSearch } from '@/lib/period'

import type { ScopeKey } from './questions'

export const SCOPE_SUMMARY_ROUTE = '/ghg-emission/$siteId/$scopeSlug/summary'
export const SITE_SUMMARY_ROUTE = '/ghg-emission/$siteId/summary'
export const ENERGY_ROUTE = '/ghg-emission/$siteId/energy'

/** The period on show, as the dashboard's address holds it, and the month the question list
 * goes back to. */
export interface SummarySearch extends DashboardSearch {
  entryMonth?: number | string
  entryYear?: number | string
}

export interface EntryMonth {
  month: number
  year: number
}

export function parseSummarySearch(raw: Record<string, unknown>): SummarySearch {
  const search: SummarySearch = parseDashboardSearch(raw)
  // Today's summary links carry the entry month as `month`, beside the year on show.
  const entry = parsePeriodSearch({
    month: raw.entryMonth ?? raw.month,
    year: raw.entryYear ?? raw.year,
  })
  if (entry.month !== undefined) search.entryMonth = entry.month
  if (entry.year !== undefined) search.entryYear = entry.year
  return search
}

/** The address for a period and an entry month. */
export const summarySearch = (filters: Filters, entry: EntryMonth): SummarySearch => ({
  ...toSearch({ ...filters, baselineYear: null, scope1: 'total', scope2: 'total' }),
  entryMonth: entry.month,
  entryYear: entry.year,
})

/** What the address asks for, and whether it is not the canonical one for it. */
export function summaryView(search: SummarySearch, now: Date = new Date()) {
  const filters: Filters = {
    ...resolveFilters(search, now),
    baselineYear: null,
    scope1: 'total',
    scope2: 'total',
  }
  const { month, year } = entryPeriod(
    parsePeriodSearch({ month: search.entryMonth, year: search.entryYear }),
    now,
  )
  const entry: EntryMonth = { month, year }
  const canonical: Record<string, unknown> = { ...summarySearch(filters, entry) }
  const asked: Record<string, unknown> = { ...search }
  const redirect = [...new Set([...Object.keys(canonical), ...Object.keys(asked)])].some(
    (key) => String(canonical[key]) !== String(asked[key]),
  )
  return { filters, entry, redirect }
}

export const summaryScopeSlug = (scope: ScopeKey) => `scope-${scope}`

const SCOPE_KEYS: readonly ScopeKey[] = ['1', '2', '3', '3-ghg']

export const scopeFromSlug = (slug: string): ScopeKey | null =>
  SCOPE_KEYS.find((scope) => summaryScopeSlug(scope) === slug.toLowerCase()) ?? null

const fixed = (value: number, digits: number, locale: string) =>
  new Intl.NumberFormat(locale, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value)

const percent = (ratio: number, digits: number, locale: string) =>
  new Intl.NumberFormat(locale, {
    style: 'percent',
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(ratio)

/** Scope 2's avoided emission: listed with the scope, and in no total. */
export const AVOIDED = 'Q19'

/** The change against the period before, from the exact totals, to the 0.1 % it shows; none after
 * a period with nothing (Scope1KpiGrid.tsx). */
export function previousRatio(total: number, previous: number): number | null {
  if (!(previous > 0)) return null
  const ratio = Math.round((total / previous - 1) * 1000) / 1000
  return ratio === 0 ? 0 : ratio
}

/** Two decimals, or six for an amount under 0.01 (Scope1DetailTable.tsx). */
export const summaryAmount = (value: number, locale: string) =>
  fixed(value, value > 0 && value < 0.01 ? 6 : 2, locale)

const shareWith = (digits: number) => (value: number, total: number, locale: string) => {
  const ratio = total > 0 ? value / total : 0
  return ratio > 0 && ratio < 0.001
    ? `< ${percent(0.001, 1, locale)}`
    : percent(ratio, digits, locale)
}

/** A category's share beside its bar (Scope1SourceBreakdown.tsx). */
export const categoryShare = shareWith(1)

/** A category's share in the inventory table (Scope1DetailTable.tsx). */
export const inventoryShare = shareWith(2)

/** A category's share in the site summary's tables (ScopeBreakdownTable.tsx). */
export const tableShare = (value: number, total: number, locale: string) =>
  percent(total > 0 ? value / total : 0, 2, locale)

/** A bar's width in percent: a small category stays visible, and Scope 2's avoided emission,
 * which its total leaves out, can't run past the end. */
export const barWidth = (value: number, total: number, least = 3) =>
  value > 0 && total > 0 ? Math.min(Math.max((value / total) * 100, least), 100) : 0

/** The answered questions in whole percents; 100 only when every one is. */
export function completion({ answered, total }: SummaryProgress): number {
  if (total <= 0) return 0
  const rounded = Math.round((answered / total) * 100)
  return answered < total ? Math.min(rounded, 99) : 100
}

/** The scope's total, or one question's emission, for each month of the window. */
export function monthlyValues(
  { window, years }: Pick<ScopeSummary, 'window' | 'years'>,
  code?: string,
): number[] {
  return windowMonths(window).map(({ year, month }) => {
    const cells = years.find((y) => y.year === year)
    return toNumber((code === undefined ? cells?.total : cells?.monthly[code])?.[month - 1])
  })
}

/** Today's "Export CSV" (Scope1DetailTable.tsx): the amounts as stored, not as shown. */
export function inventoryCsv(
  rows: (Pick<SummaryCategory, 'code' | 'emission' | 'entryCount'> & { name: string })[],
  total: number,
): string {
  const header = [
    'Category Code',
    'Category Name',
    'Emissions (tCO2e)',
    'Contribution %',
    'Entries Count',
  ]
  const lines = rows.map((row) => {
    const share = total > 0 ? (toNumber(row.emission) / total) * 100 : 0
    return [
      row.code,
      `"${row.name.replaceAll('"', '""')}"`,
      row.emission,
      share.toFixed(2),
      row.entryCount,
    ]
  })
  // Without the mark in front, Excel on Windows reads translated names in the system's code page.
  return `\uFEFF${[header, ...lines].map((cells) => cells.join(',')).join('\n')}`
}
