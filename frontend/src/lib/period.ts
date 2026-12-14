/** Today's `/sites` period rule (date-boundary-validator in the old app): no future year or
 * month, measured in Asia/Kolkata. A financial year is written "2025-26" (April to March). */

const TIME_ZONE = 'Asia/Kolkata'

export interface PeriodSearch {
  month?: string
  year?: string
}

export interface Period {
  month: string
  year: string
  /** The URL lacks a period or asks for one that isn't allowed: replace it with this one. */
  redirect: boolean
}

export function calendarNow(now: Date = new Date()): { year: number; month: number } {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: TIME_ZONE,
    year: 'numeric',
    month: 'numeric',
  }).formatToParts(now)
  const part = (type: string) => Number(parts.find((p) => p.type === type)?.value)
  return { year: part('year'), month: part('month') }
}

const given = (value: string | undefined): value is string => value !== undefined && value !== ''

// parseInt, as today: "2025abc" reads as 2025.
const parse = (value: string) => Number.parseInt(value, 10)

const badMonth = (month: number) => Number.isNaN(month) || month < 1 || month > 12

export function sitesPeriod(search: PeriodSearch, now: Date = new Date()): Period {
  const { year: currentYear, month: currentMonth } = calendarNow(now)
  const fyStart = currentMonth >= 4 ? currentYear : currentYear - 1
  const currentFY = `${fyStart}-${String(fyStart + 1).slice(-2)}`
  const { month, year } = search
  const isFY = given(year) && year.includes('-')
  const fallback: Period = {
    month: String(currentMonth),
    year: isFY ? currentFY : String(currentYear),
    redirect: true,
  }
  // Only a URL without both is redirected for being empty; `?month=&year=` shows today.
  if (month === undefined && year === undefined) return fallback
  const monthNumber = given(month) ? parse(month) : null
  if (monthNumber !== null && badMonth(monthNumber)) return fallback

  if (given(year)) {
    if (isFY) {
      const start = parse(year.trim().split('-')[0])
      if (Number.isNaN(start) || start > fyStart) return fallback
      if (monthNumber !== null && start === fyStart) {
        const calendarYear = monthNumber >= 4 ? start : start + 1
        if (
          calendarYear > currentYear ||
          (calendarYear === currentYear && monthNumber > currentMonth)
        ) {
          return fallback
        }
      }
    } else {
      const yearNumber = parse(year)
      if (Number.isNaN(yearNumber) || yearNumber > currentYear) return fallback
      if (monthNumber !== null && yearNumber === currentYear && monthNumber > currentMonth) {
        return fallback
      }
    }
  } else if (monthNumber !== null && monthNumber > currentMonth) {
    return fallback
  }

  return {
    month: given(month) ? month : fallback.month,
    year: given(year) ? year : fallback.year,
    redirect: false,
  }
}

/** TanStack parses `?month=3` as a number; the rule reads strings, as the URL holds them. */
export function parsePeriodSearch(search: Record<string, unknown>): PeriodSearch {
  const text = (value: unknown) =>
    typeof value === 'string' || typeof value === 'number' ? String(value) : undefined
  return { month: text(search.month), year: text(search.year) }
}
