/** Pure helpers for the emission factors screen (factors.md "Screens", ADR 0013). */

export const METHODS = ['defra', 'ghgp'] as const
export type Method = (typeof METHODS)[number]

export interface FactorSearch {
  method: Method
  question?: string
  year?: number
}

/** The screen's URL state: method, question code and year. Anything malformed is dropped. */
export function parseFactorSearch(search: Record<string, unknown>): FactorSearch {
  const method = METHODS.find((m) => m === search.method) ?? 'defra'
  const question =
    typeof search.question === 'string' && /^[A-Za-z]{1,3}\d{1,3}$/.test(search.question)
      ? search.question.toUpperCase()
      : undefined
  const year = Number(search.year)
  return {
    method,
    question,
    year: Number.isInteger(year) && year >= 1900 && year <= 9999 ? year : undefined,
  }
}

interface ContextRow {
  contextKey: string
}

/** Today's layout prints a context's labels on its first row only (EmissionFactorsTable.tsx:537-575). */
export function markContextStarts<T extends ContextRow>(rows: readonly T[]) {
  return rows.map((row, index) => ({
    row,
    first: index === 0 || rows[index - 1].contextKey !== row.contextKey,
  }))
}

interface SearchableRow extends ContextRow {
  context: readonly string[]
  unitKey: string
  unitLabel: string
}

/** Case-insensitive substring match on the context labels and key and the unit, as today. */
export function filterFactorRows<T extends SearchableRow>(rows: readonly T[], query: string): T[] {
  const needle = query.trim().toLowerCase()
  if (!needle) return [...rows]
  return rows.filter((row) =>
    [row.contextKey, row.unitKey, row.unitLabel, ...row.context].some((text) =>
      text.toLowerCase().includes(needle),
    ),
  )
}

const DECIMAL = /^[+-]?(\d+(\.\d*)?|\.\d+)$/

/** A plain decimal as typed (no exponent, no thousands separators). */
export function isDecimalText(text: string): boolean {
  return DECIMAL.test(text.trim())
}

/** The clone multiplier: empty means 1 (sent as null); anything else must be a decimal. */
export function parseMultiplier(text: string): { ok: true; value: string | null } | { ok: false } {
  const trimmed = text.trim()
  if (!trimmed) return { ok: true, value: null }
  return isDecimalText(trimmed) ? { ok: true, value: trimmed } : { ok: false }
}

/** The server's one-decimal change, signed: "12.0" → "+12.0%". */
export function formatPercent(percent: string): string {
  const value = Number(percent)
  if (value > 0 && !percent.startsWith('+')) return `+${percent}%`
  return `${percent}%`
}

export interface Validity {
  fromMonth: number
  fromYear: number
  toMonth: number | null
  toYear: number | null
}

/** "Apr 2030 – Mar 2031", or "Apr 2030 – Ongoing" for an open end (CEAFactorsSection.tsx:125-149). */
export function formatValidity(
  row: Validity,
  monthName: (month: number) => string,
  ongoing: string,
): string {
  const from = `${monthName(row.fromMonth)} ${row.fromYear}`
  const to =
    row.toYear === null
      ? ongoing
      : row.toMonth === null
        ? String(row.toYear)
        : `${monthName(row.toMonth)} ${row.toYear}`
  return `${from} – ${to}`
}

/** A new CEA row starts in April this year and ends in March next year (CEAFactorsSection.tsx:32-40). */
export function ceaDefaults(today: Date): Validity {
  const year = today.getFullYear()
  return { fromMonth: 4, fromYear: year, toMonth: 3, toYear: year + 1 }
}

/** A page of a long list, the page clamped to the ones that exist. */
export function pageOf<T>(items: readonly T[], page: number, size: number) {
  const pages = Math.max(1, Math.ceil(items.length / size))
  const current = Math.min(Math.max(1, page), pages)
  return { items: items.slice((current - 1) * size, current * size), page: current, pages }
}

/** Equal as decimals, so "0.52480" and "0.5248" are the same value. Compares digits, never
 * floats, as the server compares Decimals. */
export function sameDecimal(a: string, b: string): boolean {
  const normal = (text: string) => {
    let [whole = '', fraction = ''] = text.trim().replace(/^\+/, '').split('.')
    const negative = whole.startsWith('-')
    whole = whole.replace(/^-/, '').replace(/^0+(?=\d)/, '')
    fraction = fraction.replace(/0+$/, '')
    const digits = `${whole || '0'}${fraction ? `.${fraction}` : ''}`
    return negative && digits !== '0' ? `-${digits}` : digits
  }
  return isDecimalText(a) && isDecimalText(b) && normal(a) === normal(b)
}
