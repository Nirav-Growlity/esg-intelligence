/** Today's `/sites` period rule (date-boundary-validator in the old app): no future year or
 * month, measured in Asia/Kolkata. A financial year is written "2025-26" (April to March). */

const TIME_ZONE = 'Asia/Kolkata'

/** The month picker's value for a whole year, on the screens that offer one. */
export const ALL_MONTHS = 'all'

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

/** The entry page's calendar month (entries.md E1): a missing, malformed or future month
 * redirects to the current one in Asia/Kolkata. */
export function entryPeriod(
  search: PeriodSearch,
  now: Date = new Date(),
): { month: number; year: number; redirect: boolean } {
  const current = calendarNow(now)
  const month = given(search.month) ? parse(search.month) : NaN
  const year = given(search.year) ? parse(search.year) : NaN
  const future = year > current.year || (year === current.year && month > current.month)
  if (Number.isNaN(year) || badMonth(month) || future) {
    return { month: current.month, year: current.year, redirect: true }
  }
  const canonical = String(month) === search.month && String(year) === search.year
  return { month, year, redirect: !canonical }
}

/** The month after, and whether it is still open for entries. */
export function nextMonth(month: number, year: number, now: Date = new Date()) {
  const next = month === 12 ? { month: 1, year: year + 1 } : { month: month + 1, year }
  const current = calendarNow(now)
  const future =
    next.year > current.year || (next.year === current.year && next.month > current.month)
  return { ...next, future }
}
