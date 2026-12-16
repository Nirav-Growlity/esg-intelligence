/** A site's intensity on the GHG dashboard (ADR 0019) and its monthly operating figures. */
import type { IntensitySiteParams, SiteMetricRow } from '@/api/generated/model'
import type { Filters } from '@/lib/dashboard/filters'

/** The dashboard's period as the site read takes it: a calendar or financial year by its start
 * year (as today's site form names it), or the Timeframe's months. */
export function siteIntensityParams(
  siteId: string,
  filters: Filters,
  wasteMethodology: string,
): IntensitySiteParams {
  if (filters.yearType === 'TIMEFRAME') {
    return {
      siteId,
      fromYear: filters.fromYear,
      fromMonth: filters.fromMonth,
      toYear: filters.toYear,
      toMonth: filters.toMonth,
      wasteMethodology,
    }
  }
  return { siteId, year: filters.fromYear, yearType: filters.yearType, wasteMethodology }
}

export const MONTHS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12] as const

/** One row per calendar month of the year, with the stored figures when there are any. */
export function monthRows(year: number, rows: SiteMetricRow[]) {
  return MONTHS.map((month) => ({
    month,
    row: rows.find((r) => r.reportingYear === year && r.reportingMonth === month) ?? null,
  }))
}

/** Calendar years for the operating figures, newest first down to 2015. */
export function calendarYears(now: Date = new Date()): number[] {
  const years: number[] = []
  for (let year = now.getFullYear(); year >= 2015; year--) years.push(year)
  return years
}
