/** What a spreadsheet's cell says as a month, a year or an amount. Nothing is guessed: what can't
 * be read for certain is left for the person. */
import { MONTH_TO_NUMBER } from '@/lib/ghg/form-engine'

import type { Cell } from './file'
import { UNIT_NAME } from './units'

export interface Period {
  year: number
  month: number
}

/** 03/04/2026 is the 3rd of April or the 4th of March. */
export type DayOrder = 'day' | 'month'

// To the end of the text: what follows a date can be the end of a period.
const TIME = String.raw`(?:[T\s,]+\d{1,2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?(?:\s*[a-z.]{1,4}){0,2}(?:[+-]\d{2}:?\d{2})?)?$`
const SLASHED = new RegExp(String.raw`^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})${TIME}`, 'i')
const ISO = new RegExp(String.raw`^(\d{4})[/.-](\d{1,2})(?:[/.-]\d{1,2})?${TIME}`, 'i')
const DAY_FIRST = new RegExp(
  String.raw`^\d{1,2}(?:st|nd|rd|th)?[\s,./-]+([a-z]{3,9})\.?[\s,./-]+(\d{4}|\d{2})${TIME}`,
  'i',
)
const NAME_FIRST = new RegExp(
  String.raw`^([a-z]{3,9})\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+(\d{4})${TIME}`,
  'i',
)
const NAMED_MONTH = /^([a-z]{3,9})[^\da-z]*(\d{4}|\d{2})$/i
// Not 05/12, which may be a day, nor 1-12, which may be January to December.
const NUMBERED_MONTH = /^(\d{1,2})[^\da-z]+(\d{4}|1[3-9]|[2-9]\d)$/i
const BETWEEN = /\s*(?:[-–—]|\b(?:to|till|until)\b)\s*/gi

const fullYear = (text: string) => Number(text.length === 2 ? `20${text}` : text)

const period = (year: number, month: number | undefined): Period | null =>
  month && month >= 1 && month <= 12 && year >= 1900 ? { year, month } : null

const named = (text: string): number | undefined =>
  Number(MONTH_TO_NUMBER[text.toLowerCase()]) || undefined

function readText(text: string, order: DayOrder): Period | null {
  const slashed = SLASHED.exec(text)
  if (slashed) {
    const [day, month] = order === 'day' ? [slashed[1], slashed[2]] : [slashed[2], slashed[1]]
    return Number(day) <= 31 ? period(fullYear(slashed[3]), Number(month)) : null
  }
  const iso = ISO.exec(text)
  if (iso) return period(Number(iso[1]), Number(iso[2]))
  const spelled =
    DAY_FIRST.exec(text) ??
    NAME_FIRST.exec(text) ??
    NAMED_MONTH.exec(text) ??
    NUMBERED_MONTH.exec(text)
  return spelled && period(fullYear(spelled[2]), named(spelled[1]))
}

/** The months in which a cell's period begins and ends; a day is a period of its own. */
function endsOf({ text, value, date }: Cell, order: DayOrder): [Period, Period] | null {
  if (date) return [date, date]
  if (typeof value === 'number') return null
  const one = readText(text, order)
  if (one) return [one, one]
  for (const { 0: between, index } of text.matchAll(BETWEEN)) {
    const first = readText(text.slice(0, index), order)
    const last = readText(text.slice(index + between.length), order)
    if (first && last) return [first, last]
  }
  return null
}

const sameMonth = (a: Period, b: Period) => a.year === b.year && a.month === b.month

/** Whether a cell's dates fall in other months when the month stands first. */
export function readsTwoWays(cell: Cell): boolean {
  const [day, month] = [endsOf(cell, 'day'), endsOf(cell, 'month')]
  return Boolean(day && month && !day.every((end, n) => sameMonth(end, month[n])))
}

/** How the dates of a column are written, or `either` when none of them tells. */
export function dayOrder(cells: readonly Cell[]): DayOrder | 'either' {
  for (const cell of cells) {
    const [day, month] = [endsOf(cell, 'day'), endsOf(cell, 'month')]
    if (day && !month) return 'day'
    if (month && !day) return 'month'
  }
  return cells.some(readsTwoWays) ? 'either' : 'day'
}

/** The month of a day, of a month with its year, or of a period within one month. */
export function readDate(cell: Cell, order: DayOrder): Period | null {
  const ends = endsOf(cell, order)
  return ends && sameMonth(...ends) ? { year: ends[0].year, month: ends[0].month } : null
}

/** A month alone (4, Apr, April), or with its year when the cell holds one. */
export function readMonth(cell: Cell): { month: number; year?: number } | null {
  if (cell.date?.yearHidden) return { month: cell.date.month }
  const alone = named(cell.text)
  return alone ? { month: alone } : readDate(cell, 'day')
}

const MONTH_NAME =
  '(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)'
// nov24, Apr'25 and Oct 2024, among other words.
const MONTH_AMONG = new RegExp(
  String.raw`(?<![a-z])(${MONTH_NAME})(?![a-z])(?:[\s.,'’/_(-]{0,3}(20\d{2}|[1-3]\d)(?!\d))?`,
  'gi',
)
// 5 Dec 2025 and April 3, 2026.
const DAY_BESIDE = new RegExp(
  String.raw`(?<!\d)\d{1,2}(?:st|nd|rd|th)?[\s.,/-]*${MONTH_NAME}(?![a-z])|(?<![a-z])${MONTH_NAME}\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+20\d{2}`,
  'i',
)

/** The one month that a heading names, also among other words: "for Oct 2024 in KM". */
export function readHeadingMonth(cell: Cell): { month: number; year?: number } | null {
  const plain = readMonth(cell)
  if (plain) return plain
  const found = [...cell.text.matchAll(MONTH_AMONG)]
  const months = new Set(found.map(([, name]) => named(name)))
  const month = found.length ? named(found[0][1]) : undefined
  if (months.size !== 1 || !month) return null
  const beside = found.map(([, , year]) => year).find(Boolean)
  // A year written out goes before two digits, which can be a day.
  const year =
    beside?.length === 4 || (beside && readYear(cell.text, month) === null)
      ? fullYear(beside)
      : readYear(cell.text, month)
  return year ? { month, year } : { month }
}

// 1.17 above the headings is an amount or a factor, not January 2017.
const BARE = /^-?[\d.,\s]+$/
const WITH_FULL_YEAR = /^\d{1,2}[.\s]+20\d{2}$/

/** The same for a title or a sheet's name. The day it was printed is about something else. */
export const readTitleMonth = (text: string): number | null =>
  DAY_BESIDE.test(text) || /\bmay\b/.test(text) || (BARE.test(text) && !WITH_FULL_YEAR.test(text))
    ? null
    : (readHeadingMonth({ text, value: text })?.month ?? null)

// 2025-26, FY 2025/26, 2025-2026.
const FINANCIAL = /(?<!\d)(20\d{2})\s*[-/–]\s*(20\d{2}|\d{2})(?!\d)/g
// April 2025 to March 2026, 01-04-2025 to 31-03-2026, Apr 25 to Mar 26.
const APRIL_TO_MARCH =
  /\b(?:(?:apr(?:il)?|0?4)\b[^\da-z]*(20\d{2})|apr(?:il)?\b[^\da-z]*(\d{2}))\D{1,12}(?:\d{1,2}(?:st)?[^\da-z]+)?\b(?:(?:mar(?:ch)?|0?3)\b[^\da-z]*(20\d{2})|mar(?:ch)?\b[^\da-z]*(\d{2}))(?!\d)/gi
// FY 2025 ends or begins in 2025, by country and by company.
const VAGUE = new RegExp(
  [
    String.raw`(?:(?:\bf\.?y\.?e?|\b(?:financial|fiscal)(?:\s+year)?)(?:\s*end(?:ing|ed|s)?)?|\byear\s+end(?:ing|ed|s)?)`,
    // The day and month it ends on.
    String.raw`[^\da-z]*(?:\d{1,2}(?:st|th)?[^\da-z]+)?(?:[a-z]{3,9}[^\da-z]+)?(20\d{2})(?!\d)`,
    String.raw`|(?<!\d)(20\d{2})\s*f\.?y\b`,
  ].join(''),
  'gi',
)
const CALENDAR = /(?<!\d)20\d{2}(?!\d)/g

/** The different years and financial years a text names, and what else it says. */
function splitYears(text: string): { years: string[]; rest: string } {
  const years = new Set<string>()
  let rest = text
  const spans = (all: string, first: string, last: string) => {
    if (Number(last) % 100 !== (Number(first) + 1) % 100) return all
    years.add(financialYear(2000 + (Number(first) % 100)))
    return ' '
  }
  rest = rest.replace(APRIL_TO_MARCH, (all: string, ...said: (string | undefined)[]) =>
    spans(all, said[0] ?? said[1] ?? '', said[2] ?? said[3] ?? ''),
  )
  rest = rest.replace(FINANCIAL, spans)
  rest = rest.replace(VAGUE, (_, after?: string, before?: string) => {
    years.add(`FY ${after ?? before ?? ''}`)
    return ' '
  })
  rest = rest.replace(CALENDAR, (year) => {
    years.add(year)
    return ' '
  })
  return { years: [...years], rest }
}

/** The calendar year a month falls in when the sheet says 2025, or 2025-26 for April to March. */
export function readYear(text: string, month: number | undefined): number | null {
  const { years } = splitYears(text)
  if (years.length !== 1) return null
  const first = Number.parseInt(years[0], 10)
  if (!first) return null
  if (years[0].length === 4) return first
  if (month === undefined) return null
  return month >= 4 ? first : first + 1
}

/** The year that a text above a month's heading gives it. One with other numbers is about
 * something else: the day it was printed, a quarter. */
export const readYearAbove = (text: string, month: number): number | null =>
  /\d/.test(splitYears(text).rest) ? null : readYear(text, month)

/** The different years and financial years that titles or a file's name give for the sheet. */
export const yearsNamed = (texts: readonly string[]): string[] => [
  ...new Set(texts.flatMap((text) => splitYears(text).years)),
]

// 23-24, which among a register's rows can be a day and a month too.
const SHORT_FINANCIAL = /(?<![\d./-])(\d{2})\s*[-–/_]\s*(\d{2})(?![\d./-])/g

// The day a file was made or sent, which is not what it is about.
const DAY = /(?<!\d)\d{1,2}([./_-])\d{1,2}\1(?:20)?\d{2}(?!\d)/g

/** The same for the name of a file or a sheet, where people shorten a financial year to 23-24. */
export function yearsInName(full: string): string[] {
  const name = full.replace(DAY, ' ')
  const years = yearsNamed([name])
  if (years.length) return years
  const short = [...name.matchAll(SHORT_FINANCIAL)]
    .map(([, first, last]) => [Number(first), Number(last)])
    // Later than 12, or it may be November and December.
    .filter(([first, last]) => first > 12 && last === first + 1)
  return [...new Set(short.map(([first]) => financialYear(2000 + first)))]
}

export const financialYear = (first: number) =>
  `${first}-${String((first + 1) % 100).padStart(2, '0')}`

const NONE = new Set(['', '-', '–', '—', 'n.a.', 'n.a', 'n/a', 'na', 'nil', 'none'])
export const isBlank = ({ text }: Cell) =>
  text.length < 5 && (NONE.has(text) || NONE.has(text.toLowerCase()))

const PLAIN = /^-?\d+(?:\.\d+)?$/
// 1,234.5 and 1,20,000: whole groups only.
const GROUPED = /^-?\d{1,3}(?:,\d{2,3})*,\d{3}(?:\.\d+)?$/

export type Mark = '.' | ','

// 0.125, 1.5, 1234.567, 1,234.5 and 1,20,000 can't have been written with a decimal comma.
const HAS_POINT =
  /^(?:0\.\d+|\d+\.(?:\d{1,2}|\d{4,})|\d{4,}\.\d{3}|\d{1,3}(?:,\d{2,3})*,\d{3}\.\d+|\d{1,3}(?:,\d{2,3})+,\d{3})$/

const swapped = (text: string) => text.replace(/[.,]/g, (mark) => (mark === ',' ? '.' : ','))

/** The decimal mark that a text can only have been written with. */
function markOf(text: string): Mark | null {
  const number = /^\D*(\d[\d.,]*)\D*$/.exec(text.replace(/\s/g, ''))?.[1] ?? ''
  if (HAS_POINT.test(number)) return '.'
  return HAS_POINT.test(swapped(number)) ? ',' : null
}

/** The decimal marks that the texts of a column show. */
export const decimalMarks = (cells: readonly Cell[]): ReadonlySet<Mark> =>
  new Set(
    cells.flatMap(({ text, value }) => (typeof value === 'number' ? [] : (markOf(text) ?? []))),
  )

// 1.234 and 1,234 alike.
const TWO_WAYS = /^-?[1-9]\d{0,2}[.,]\d{3}$/

/** Whether a text is a thousand times more or less by its decimal mark, and doesn't tell which. */
export const amountReadsTwoWays = ({ text, value }: Cell) =>
  typeof value !== 'number' && TWO_WAYS.test(text)

/** An amount as it stands; one that can't be read for certain stays as its text, which the form's
 * own check points out. `marks` are its column's. */
export function readAmount(
  cell: Cell,
  marks: ReadonlySet<Mark> = new Set(),
): number | string | null {
  const { text, value } = cell
  if (typeof value === 'number') return value
  if (isBlank(cell)) return null
  const own = markOf(text)
  if (!own && marks.size !== 1 && (marks.size ? /[.,]/ : TWO_WAYS).test(text)) return text
  const written = (own ?? [...marks].at(0)) === ',' ? swapped(text) : text
  if (PLAIN.test(written)) return Number(written)
  return GROUPED.test(written) ? Number(written.replace(/,/g, '')) : text
}

const CURRENCY = String.raw`(?:\p{Sc}|\b(?:rs\.?|inr|usd|eur|gbp))`
const SCALED = new RegExp(
  [
    // 000 kWh and (000's), but not the end of 10 000.
    String.raw`(?<!\d|\b\d+[\s.,'’])0{3}(?:['’]?s)?\b`,
    // m3 x1000, kWh x 1,00,000, but not a box of 10 x 100.
    String.raw`(?<!\b\d+\s*)(?:(?<![a-z])x|[×*])\s*1(?:0+|(?:[\s.,]0{2,3})+)\b`,
    String.raw`\bin\s+1(?:0{3,}|(?:[\s.,]0{2,3})+)\b`,
    // 1000 kWh, 1,000 l and kWh/1000, but not Max 1000 kg.
    String.raw`(?<![\d.,]|\b(?:max|min|up to|over|under|above|below)\.?\s*|[<>≤≥]\s*)1(?:[.,\s]?0{3})+\s*${UNIT_NAME}(?![\p{L}\d])`,
    String.raw`[/÷]\s*1(?:[.,\s]?0{3})+(?!\d)`,
    // k kWh and M USD, but not M G Road.
    String.raw`(?<![\p{L}\d])[km]\s+(?=\p{L}{2})(?:${UNIT_NAME}|inr|usd|eur|gbp)(?![\p{L}\d])`,
    String.raw`\b1[.,]?0{3}['’]?s\b|\b10(?:\^\d|[³⁵⁶⁷⁹])`,
    String.raw`\b(?:thousands?|lakhs?|lacs?|crores?|millions?|billions?|mn|mln|mio|bn|tsd)\b`,
    // Crore, but not a company's CR number.
    String.raw`\bcr\b(?!\.?\s*(?:no|num))`,
    String.raw`${CURRENCY}\s*[kml]\b`,
    String.raw`\b[ktm](?:\p{Sc}|(?:inr|usd|eur|gbp)\b)`,
  ].join('|'),
  'iu',
)

/** A heading or title whose amounts count thousands or lakhs, which nothing here converts.
 * `units` are the form's own that do ("million litres"). */
export const isScaled = (text: string, units: readonly string[] = []) =>
  SCALED.test(
    units.reduce((rest, unit) => rest.replaceAll(unit.toLowerCase(), ' '), text.toLowerCase()),
  )

// CR Park and Minneapolis, MN: in a title these count nothing without money or a unit beside them.
const PLACE = new RegExp(
  String.raw`(?<!(?:${CURRENCY}|(?<!\p{L})(?:${UNIT_NAME}|in))[\s(,]*)\b(?:cr|mn)\b(?!\s*(?:${CURRENCY}|${UNIT_NAME}(?!\p{L})))`,
  'giu',
)

/** The same for a title or a sheet's name, which can hold an address too. */
export const isScaledTitle = (text: string, units: readonly string[] = []) =>
  isScaled(text.replace(PLACE, ' '), units)

/** Whether a text names a unit, alone or among other words: MWh in "Qty (MWh)". */
export function namesUnit(text: string, unit: string): boolean {
  const one = unit.replace(/s$/i, '').replace(/[.*+?^${}()|[\]\\/]/g, String.raw`\$&`)
  return new RegExp(String.raw`(?<![\p{L}\d])${one}s?(?![\p{L}\d])`, 'iu').test(text)
}

/** Total, Pune Total, Q1 Total, Total (kWh), Pune Total 2025, Grand Total of all sites. */
export const isTotal = (text: string) =>
  /(?<![a-z])(?:(?:sub|grand)[\s-]*)?totals?\s*(?:\([^)]*\))?\s*(?:(?:fy\s*)?20\d{2}(?:\s*[-/–]\s*\d{2,4})?)?[\s:.)=-]*$/i.test(
    text,
  ) || /^(?:sub|grand)[\s-]*totals?(?![a-z])/i.test(text)

/** Total Pune, but also Total Packaging Ltd. Sum and its like only when they stand alone. */
export const beginsTotal = (text: string) =>
  /^(?:totals?(?![a-z])|(?:sum|summe|gesamt(?:summe)?|somme|suma)[\s:.=]*$)/i.test(text)

const POINT: ReadonlySet<Mark> = new Set(['.'])

/** Whether a cell holds a number, however its decimals are written. */
export const isNumber = (cell: Cell) => typeof readAmount(cell, POINT) === 'number'
