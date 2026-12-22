/** The organization's yearly figures behind the intensity metrics (intensity.md S2). */
import type { OrgMetricRow } from '@/api/generated/model'

export const AMOUNTS = [
  'revenue',
  'turnover',
  'pppAdjustedRevenue',
  'facilityAreaSqm',
  'employeeCount',
  'productionOutput',
] as const
export type Amount = (typeof AMOUNTS)[number]

const MONEY = new Set<Amount>(['revenue', 'turnover', 'pppAdjustedRevenue'])

/** The field an amount's unit is stored in; area and people need none. */
export function unitField(name: Amount): 'revenueCurrency' | 'productionUnit' | null {
  if (MONEY.has(name)) return 'revenueCurrency'
  return name === 'productionOutput' ? 'productionUnit' : null
}

/** The change on last year as a fraction; null when a year is empty or in another unit. */
export function yearChange(
  name: Amount,
  row: OrgMetricRow | null,
  last: OrgMetricRow | null,
): number | null {
  const now = Number(row?.[name] ?? 0)
  const before = Number(last?.[name] ?? 0)
  const unit = unitField(name)
  if (!now || !before || (unit && row?.[unit] !== last?.[unit])) return null
  return (now - before) / before
}
