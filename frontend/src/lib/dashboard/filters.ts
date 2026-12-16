/** The GHG dashboard's filters, all in the URL (ADR 0004 C2): dashboard.md O1 rules 4-8 and O3.
 * Future years are measured in Asia/Kolkata, as `/sites` does (`@/lib/period`). */
import { calendarNow } from '@/lib/period'

export type YearType = 'CY' | 'FY' | 'TIMEFRAME'
export type EmissionType = 'defra' | 'ghg_protocol'
export type Scope1Mode = 'total' | 'breakdown' | 'Q1' | 'Q2' | 'Q3'
export type Scope2Mode = 'total' | 'breakdown' | 'Q4' | 'Q5' | 'Q19'

export const SCOPE1_MODES: readonly Scope1Mode[] = ['total', 'breakdown', 'Q1', 'Q2', 'Q3']
export const SCOPE2_MODES: readonly Scope2Mode[] = ['total', 'breakdown', 'Q4', 'Q5', 'Q19']

/** The search params as the router hands them over: numbers stay numbers, the rest text. */
export interface DashboardSearch {
  year?: number | string
  yearType?: string
  fromYear?: number | string
  fromMonth?: number | string
  toYear?: number | string
  toMonth?: number | string
  baselineYear?: number | string
  emissionType?: string
  scope1ViewMode?: string
  scope2ViewMode?: string
}

export interface Filters {
  yearType: YearType
  fromYear: number
  fromMonth: number
  toYear: number
  toMonth: number
  /** CY and FY only; a Timeframe never compares (O3 rule 3). */
  baselineYear: number | null
  /** Only an explicit `ghg_protocol` in the URL overrides the org's choice (Dashboard.tsx:165). */
  emissionType: EmissionType | null
  scope1: Scope1Mode
  scope2: Scope2Mode
}

const MONTH_NAMES = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
]

// The page's accepted year range (O1 rule 6).
const MIN_YEAR = 1900
const MAX_YEAR = 2100
// The year and baseline pickers offer this year and the nine before (S1).
export const YEAR_OPTIONS = 10

type Raw = Record<string, unknown>

const text = (value: unknown): string | undefined =>
  typeof value === 'string' || typeof value === 'number' ? String(value) : undefined

const firstOf = (search: Raw, ...keys: string[]) => {
  for (const key of keys) {
    const value = text(search[key])
    if (value !== undefined && value !== '') return value
  }
  return undefined
}

/** `validateSearch`: both of today's vocabularies (snake and camel, `reporting_year_type`) read
 * into one. View modes written by today's app ("Stationary Combustion") still work. */
export function parseDashboardSearch(search: Raw): DashboardSearch {
  const out: DashboardSearch = {}
  const set = (key: keyof DashboardSearch, ...aliases: string[]) => {
    const value = firstOf(search, key, ...aliases)
    if (value !== undefined) out[key] = value
  }
  set('year')
  set('yearType', 'reporting_year_type')
  set('fromYear', 'from_year')
  set('fromMonth', 'from_month')
  set('toYear', 'to_year')
  set('toMonth', 'to_month')
  set('baselineYear')
  set('emissionType')
  set('scope1ViewMode')
  set('scope2ViewMode')
  return out
}

/** parseInt, as today: "2025-26" reads as 2025. */
const startYear = (value: string | undefined) =>
  value === undefined ? NaN : Number.parseInt(value.split('-')[0], 10)

const inRange = (year: number) => !Number.isNaN(year) && year >= MIN_YEAR && year <= MAX_YEAR

/** A number 1..12 or an English month name, as the clean route reads them; else null. */
export function parseMonth(value: string | undefined): number | null {
  if (value === undefined) return null
  const number = Number(value)
  if (Number.isInteger(number) && number >= 1 && number <= 12) return number
  const index = MONTH_NAMES.indexOf(value)
  return index >= 0 ? index + 1 : null
}

const LEGACY_MODES: Record<string, string> = {
  Total: 'total',
  Breakdown: 'breakdown',
  'Stationary Combustion': 'Q1',
  'Mobile Combustion': 'Q2',
  'Fugitive Emissions': 'Q3',
  'Imported Electricity': 'Q4',
  'Imported Energy': 'Q5',
  'Renewable Electricity Generation': 'Q19',
}

function viewMode<T extends string>(value: string | undefined, modes: readonly T[]): T {
  const mode = value === undefined ? undefined : (LEGACY_MODES[value] ?? value)
  return modes.find((m) => m === mode) ?? modes[0]
}

/** The financial year running now, by its start year (April to March). */
export function currentFyStart(now: Date = new Date()): number {
  const { year, month } = calendarNow(now)
  return month >= 4 ? year : year - 1
}

export const fyLabel = (start: number) => `${start}-${String(start + 1).slice(-2)}`

export function periodFor(yearType: 'CY' | 'FY', year: number) {
  return yearType === 'FY'
    ? { fromYear: year, fromMonth: 4, toYear: year + 1, toMonth: 3 }
    : { fromYear: year, fromMonth: 1, toYear: year, toMonth: 12 }
}

/** The filters the URL asks for, with today's fallbacks and redirects applied. */
export function resolveFilters(search: DashboardSearch, now: Date = new Date()): Filters {
  const current = calendarNow(now)
  const rawType = (text(search.yearType) ?? '').toUpperCase()
  const year = text(search.year)
  const fromYearParam = text(search.fromYear)
  // O1 rule 4, in today's order.
  let yearType: YearType = 'CY'
  if (rawType === 'CY') yearType = 'CY'
  else if (rawType === 'FY' || (year?.includes('-') ?? false)) yearType = 'FY'
  else if (fromYearParam !== undefined || rawType === 'CUSTOM' || rawType === 'TIMEFRAME') {
    yearType = 'TIMEFRAME'
  }

  const yearStart = startYear(year)
  const common = {
    baselineYear: null as number | null,
    emissionType: text(search.emissionType) === 'ghg_protocol' ? ('ghg_protocol' as const) : null,
    scope1: viewMode(text(search.scope1ViewMode), SCOPE1_MODES),
    scope2: viewMode(text(search.scope2ViewMode), SCOPE2_MODES),
  }

  if (yearType !== 'TIMEFRAME') {
    // A non-numeric or future year falls back to the current one (O1 rule 5).
    const latest = yearType === 'FY' ? currentFyStart(now) : current.year
    let start = inRange(yearStart) ? yearStart : startYear(fromYearParam)
    if (!inRange(start) || start > latest) start = latest
    const baseline = startYear(text(search.baselineYear))
    return {
      yearType,
      ...periodFor(yearType, start),
      ...common,
      baselineYear: inRange(baseline) ? baseline : null,
    }
  }

  let fromYear = startYear(fromYearParam)
  if (!inRange(fromYear)) fromYear = inRange(yearStart) ? yearStart : current.year
  let toYear = startYear(text(search.toYear))
  if (!inRange(toYear)) toYear = inRange(yearStart) ? yearStart : fromYear
  let fromMonth = parseMonth(text(search.fromMonth)) ?? 1
  const toMonth = parseMonth(text(search.toMonth)) ?? 12
  // A start after the end collapses to the end month (O1 rule 8).
  if (fromYear * 12 + fromMonth > toYear * 12 + toMonth) {
    fromYear = toYear
    fromMonth = toMonth
  }
  return { yearType, fromYear, fromMonth, toYear, toMonth, ...common }
}

/** The URL for these filters, as today's page writes it (O3 rule 2), plus the view modes. */
export function toSearch(filters: Filters): DashboardSearch {
  const out: DashboardSearch =
    filters.yearType === 'CY'
      ? { year: filters.fromYear }
      : filters.yearType === 'FY'
        ? { year: fyLabel(filters.fromYear) }
        : {
            fromYear: filters.fromYear,
            fromMonth: filters.fromMonth,
            toYear: filters.toYear,
            toMonth: filters.toMonth,
          }
  if (filters.yearType !== 'TIMEFRAME' && filters.baselineYear !== null) {
    out.baselineYear = filters.baselineYear
  }
  if (filters.emissionType) out.emissionType = filters.emissionType
  if (filters.scope1 !== 'total') out.scope1ViewMode = filters.scope1
  if (filters.scope2 !== 'total') out.scope2ViewMode = filters.scope2
  return out
}

/** True when the URL is not already the canonical one for what it asks. */
export function needsRedirect(search: DashboardSearch, filters: Filters): boolean {
  const canonical = toSearch(filters)
  const keys = new Set([...Object.keys(search), ...Object.keys(canonical)]) as Set<
    keyof DashboardSearch
  >
  for (const key of keys) {
    if (text(search[key]) !== text(canonical[key])) return true
  }
  return false
}

/** O3 rule 5: switching the period type resets the months and years. */
export function switchYearType(filters: Filters, yearType: YearType, now = new Date()): Filters {
  const year = filters.fromYear
  if (yearType === 'TIMEFRAME') {
    const current = calendarNow(now)
    return {
      ...filters,
      yearType,
      fromYear: year,
      fromMonth: 1,
      toYear: year,
      toMonth: year === current.year ? current.month : 12,
      baselineYear: null,
    }
  }
  return { ...filters, yearType, ...periodFor(yearType, year) }
}

/** The year picker's options: this year (or this FY) and the nine before. */
export function yearOptions(yearType: 'CY' | 'FY', now = new Date()) {
  const latest = yearType === 'FY' ? currentFyStart(now) : calendarNow(now).year
  return Array.from({ length: YEAR_OPTIONS }, (_, i) => {
    const year = latest - i
    return { value: String(year), label: yearType === 'FY' ? fyLabel(year) : String(year) }
  })
}

/** Baseline choices: this calendar year and the nine before, FY ones shown as "2023-24". */
export function baselineOptions(yearType: YearType, now = new Date()) {
  const latest = calendarNow(now).year
  return Array.from({ length: YEAR_OPTIONS }, (_, i) => {
    const year = latest - i
    return { value: String(year), label: yearType === 'FY' ? fyLabel(year) : String(year) }
  })
}

export interface YearMonth {
  year: number
  month: number
}

const index = (v: YearMonth) => v.year * 12 + v.month

/** The Timeframe pickers' bounds (S1): From no later than To or this month, To no earlier than
 * From and no later than this month. */
export function timeframeBounds(filters: Filters, now = new Date()) {
  const current = calendarNow(now)
  const from = { year: filters.fromYear, month: filters.fromMonth }
  const to = { year: filters.toYear, month: filters.toMonth }
  const fromMax = index(to) < index(current) ? to : current
  return {
    from: { min: { year: current.year - (YEAR_OPTIONS - 1), month: 1 }, max: fromMax },
    to: { min: from, max: current },
  }
}

/** The years a month-year picker offers, latest first; the value's own year is kept. */
export function yearsBetween(min: YearMonth, max: YearMonth, value: YearMonth): number[] {
  const first = Math.min(min.year, value.year)
  const last = Math.max(max.year, value.year)
  return Array.from({ length: last - first + 1 }, (_, i) => last - i).filter(
    (y) => y === value.year || (y >= min.year && y <= max.year),
  )
}

/** The months of `year` inside the bounds. */
export function monthsBetween(year: number, min: YearMonth, max: YearMonth): number[] {
  const first = year === min.year ? min.month : 1
  const last = year === max.year ? max.month : 12
  return Array.from({ length: Math.max(last - first + 1, 0) }, (_, i) => first + i)
}

/** A picked year can leave the month outside the bounds; move it to the nearest allowed. */
export function clampYearMonth(value: YearMonth, min: YearMonth, max: YearMonth): YearMonth {
  if (index(value) < index(min)) return { ...min }
  if (index(value) > index(max)) return { ...max }
  return value
}

/** The calendar years the window touches, for the charts' year pickers (C6). */
export function windowYears(filters: Pick<Filters, 'fromYear' | 'toYear'>): number[] {
  const first = Math.min(filters.fromYear, filters.toYear)
  const last = Math.max(filters.fromYear, filters.toYear)
  return Array.from({ length: last - first + 1 }, (_, i) => first + i)
}

/** The API's query for these filters and site. */
export function apiParams(filters: Filters, site: string) {
  return {
    site,
    fromYear: filters.fromYear,
    fromMonth: filters.fromMonth,
    toYear: filters.toYear,
    toMonth: filters.toMonth,
    ...(filters.baselineYear !== null ? { baselineYear: filters.baselineYear } : {}),
  }
}

/** Which Scope 3 the screen shows (C8): GHG Protocol for an org on it, or when the URL asks;
 * otherwise DEFRA, which is also the headline for an org on both (A8). */
export function effectiveEmissionType(filters: Filters, selection: string): EmissionType {
  return filters.emissionType === 'ghg_protocol' || selection === 'ghg_protocol'
    ? 'ghg_protocol'
    : 'defra'
}

/** The switch writes `emissionType` only when it differs from the org's default (O3 rule 3). */
export function withEmissionType(filters: Filters, type: EmissionType, selection: string): Filters {
  const override = type === 'ghg_protocol' && selection !== 'ghg_protocol'
  return { ...filters, emissionType: override ? type : null }
}
