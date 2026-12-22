/** Intensity screens' rules (intensity.md S1-S3, O2, O5). The server calculates; this decides
 * what is shown and how a period maps to the stored rows. */
import type { IntensityMetricOut, IntensityOut } from '@/api/generated/model'

export const CATEGORIES = ['GHG', 'Energy', 'Water', 'Waste'] as const
export type Category = (typeof CATEGORIES)[number]

export const WASTE_METHODS = [
  'waste_type_specific_method',
  'supplier_specific_method',
  'average_data_method',
] as const
export const DEFAULT_WASTE = WASTE_METHODS[0]

export const SCOPE3_METHODS = ['GHG Protocol', 'DEFRA'] as const

export interface CategoryGroup {
  category: Category
  metrics: IntensityMetricOut[]
}

/** The categories in today's order with their metrics that have data. A category without any is
 * left out, except Waste on the org page, which stays so its method can be switched back
 * (IntensityDashboardView.tsx:264-268). */
export function categoryGroups(result: IntensityOut, { keepWaste }: { keepWaste: boolean }) {
  const groups: CategoryGroup[] = []
  for (const category of CATEGORIES) {
    const metrics = result.groupedMetrics[category] ?? []
    if (metrics.length || (keepWaste && category === 'Waste')) groups.push({ category, metrics })
  }
  return groups
}

const formatters = new Map<string, Intl.NumberFormat>()

function fixed(locale: string, digits: number) {
  const key = `${locale}|${digits}`
  let formatter = formatters.get(key)
  if (!formatter) {
    formatter = new Intl.NumberFormat(locale, {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    })
    formatters.set(key, formatter)
  }
  return formatter
}

/** A metric value: exactly two decimals with separators; no value shows a dash (C1). */
export function formatValue(value: string | null, locale: string): string {
  if (value === null) return '—'
  const number = Number(value)
  return Number.isFinite(number) ? fixed(locale, 2).format(number) : '—'
}

/** The site view's coverage, a whole percent (IntensityDashboardFormBody.tsx:267-292). */
export function wholePercent(coverage: string, locale: string): string {
  return new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 0 }).format(
    Number(coverage) / 100,
  )
}

export interface YearOption {
  value: string
  label: string
}

export const yearLabel = (year: number, financial: boolean) =>
  financial ? `${year - 1}-${String(year).slice(2)}` : String(year)

/** getYearOptions: newest first down to 2015, never before 2026. A financial year is named by
 * the year it ends in and labelled "2025-26"; the list then reaches one year further. */
export function yearOptions(financial: boolean, now: Date = new Date()): YearOption[] {
  const newest = Math.max(now.getFullYear(), 2026) + (financial ? 1 : 0)
  const options: YearOption[] = []
  for (let year = newest; year >= 2015; year--) {
    options.push({
      value: String(year),
      label: yearLabel(year, financial),
    })
  }
  return options
}

export type PeriodKind = 'cy' | 'fy'

/** `myear` wins; otherwise the org's measurement year (O2 rule 3). */
export function periodKind(myear: string | undefined, measurementYear: string): PeriodKind {
  if (myear === 'cy' || myear === 'fy') return myear
  return measurementYear === 'Financial Year' ? 'fy' : 'cy'
}

/** The stored row a period's figures live in: its start year and month (O3). FY 2026 starts in
 * April 2025. */
export function periodStart(year: number, kind: PeriodKind) {
  return kind === 'fy'
    ? { reportingYear: year - 1, reportingMonth: 4 as const }
    : { reportingYear: year, reportingMonth: 1 as const }
}

/** An org on one Scope 3 method always gets it; "both" offers the choice (O2 rule 6). */
export function scope3For(selection: string, asked: string | undefined): string {
  if (selection === 'defra') return 'DEFRA'
  if (selection === 'ghg_protocol') return 'GHG Protocol'
  return asked === 'DEFRA' ? 'DEFRA' : 'GHG Protocol'
}

export interface IntensitySearch {
  year?: number
  myear?: PeriodKind
  wasteMethodology?: string
  scope3Methodology?: string
}

const text = (value: unknown) =>
  typeof value === 'string' || typeof value === 'number' ? String(value) : undefined

/** The page's search params, each dropped when it isn't one the page understands. */
export function parseIntensitySearch(search: Record<string, unknown>): IntensitySearch {
  const out: IntensitySearch = {}
  const year = Number.parseInt(text(search.year) ?? '', 10)
  if (year >= 1900 && year <= 2100) out.year = year
  const myear = text(search.myear)
  if (myear === 'cy' || myear === 'fy') out.myear = myear
  const waste = text(search.wasteMethodology)
  if (waste) out.wasteMethodology = waste
  const scope3 = text(search.scope3Methodology)
  if (scope3) out.scope3Methodology = scope3
  return out
}

/** Today's settings page shows a stored 0 as empty (page.tsx:76-83). */
export function storedField(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return ''
  return Number(value) ? String(value) : ''
}

// Today's currency and unit lists (OrgIntensityMetricsDashboard.tsx), shared by the site figures.
export const CURRENCIES = [
  'USD',
  'EUR',
  'GBP',
  'INR',
  'JPY',
  'CNY',
  'AUD',
  'CAD',
  'CHF',
  'SGD',
  'HKD',
  'AED',
  'SAR',
  'ZAR',
  'NZD',
] as const

export const PRODUCTION_UNITS = [
  'Unit',
  'Nos',
  'Piece',
  'Dozen',
  'Batch',
  'kg',
  'MT',
  'L',
  'cu m',
  'sq m',
  'm',
  'Pack',
  'Box',
  'Carton',
  'Bag',
  'Bottle',
  'Drum',
] as const
