import { useCallback } from 'react'
import { useFormatter } from 'use-intl'

import { windowMonths } from './charts'
import { fyLabel, type YearType } from './filters'

interface Window {
  fromYear: number
  fromMonth: number
  toYear: number
  toMonth: number
}

const middle = (year: number, month: number) => new Date(Date.UTC(year, month - 1, 15))

/** A period as its button says it: "2026", "2025-26" or "Jan 2025 – Mar 2026". */
export function usePeriodLabel() {
  const format = useFormatter()
  return (window: Window, yearType: YearType) => {
    if (yearType === 'FY') return fyLabel(window.fromYear)
    if (yearType === 'CY') return String(window.fromYear)
    return format.dateTimeRange(
      middle(window.fromYear, window.fromMonth),
      middle(window.toYear, window.toMonth),
      { month: 'short', year: 'numeric', timeZone: 'UTC' },
    )
  }
}

/** The window's months for a chart: axis labels and tooltip titles, oldest first. */
export function useWindowLabels() {
  const format = useFormatter()
  return useCallback(
    (window: Window) => {
      const list = windowMonths(window)
      // Past twelve months a month name alone repeats, so the axis names the year too.
      const short =
        list.length > 12
          ? ({ month: 'short', year: '2-digit', timeZone: 'UTC' } as const)
          : ({ month: 'short', timeZone: 'UTC' } as const)
      return {
        months: list.map((m) => format.dateTime(middle(m.year, m.month), short)),
        titles: list.map((m) =>
          format.dateTime(middle(m.year, m.month), {
            month: 'long',
            year: 'numeric',
            timeZone: 'UTC',
          }),
        ),
      }
    },
    [format],
  )
}
