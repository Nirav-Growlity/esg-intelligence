/** Rows that differ in one amount only, as one entry (ADR 0041, decision 3). */
import { asText, type Values } from '@/lib/ghg/form-engine'
import { isProtocol } from '@/lib/ghg/questions'

import type { BuiltRow } from './rows'

const AMOUNTS = [
  'consumption',
  'travel',
  'no_of_passenger',
  'no_of_tonne',
  'no_of_rooms',
  'no_of_nights',
]

/** The amounts whose sum is the sum of the rows' emissions, as the questions are calculated: the
 * consumption alone, else a distance, times what it carries when the unit says so. */
function factorsOf(values: Values): string[] {
  const has = (id: string) => typeof values[id] === 'number'
  if (has('consumption')) return has('travel') ? [] : ['consumption']
  if (has('no_of_rooms') && has('no_of_nights')) return ['no_of_rooms', 'no_of_nights']
  if (!has('travel')) return []
  const unit = asText(values.unit ?? '')
  const load = /passenger/i.test(unit) ? 'no_of_passenger' : /tonne/i.test(unit) && 'no_of_tonne'
  return load && has(load) ? [load, 'travel'] : ['travel']
}

/** Numbers that can be added digit by digit. */
const isPlain = (value: unknown) =>
  value === null ||
  value === undefined ||
  value === 0 ||
  (typeof value === 'number' && value >= 1e-20 && value < 1e15)

const placesOf = (value: number) => {
  const [digits, power = '0'] = String(value).split('e')
  return Math.max(0, (digits.split('.').at(1)?.length ?? 0) - Number(power))
}

/** The sum of the decimals as they are written: 0.1 and 0.2 are 0.3. */
function exactSum(values: readonly number[]): number {
  const places = Math.max(...values.map(placesOf))
  let sum = 0n
  for (const value of values) {
    const own = placesOf(value)
    sum += BigInt(value.toFixed(own).replace('.', '')) * 10n ** BigInt(places - own)
  }
  return Number(`${sum}e-${places}`)
}

/** What must be the same for two rows to be added up in one amount. */
const restOf = (values: Values, amount: string) =>
  JSON.stringify(
    Object.entries(values)
      .filter(([id, value]) => id !== amount && id !== 'remark' && value !== null && value !== '')
      .sort(([a], [b]) => (a < b ? -1 : 1)),
  )

function groupsBy(rows: readonly BuiltRow[], amount: string): BuiltRow[][] {
  const groups = new Map<string, BuiltRow[]>()
  for (const row of rows) {
    const rest = restOf(row.values, amount)
    const group = groups.get(rest)
    if (group) group.push(row)
    else groups.set(rest, [row])
  }
  return [...groups.values()]
}

function merged(rows: readonly BuiltRow[], amount: string): BuiltRow {
  const [first] = rows
  if (rows.length === 1) return first
  const values = { ...first.values }
  values[amount] = exactSum(rows.map((row) => Number(row.values[amount])))
  if (rows.some((row) => row.values.remark !== values.remark)) values.remark = null
  return { rows: [...new Set(rows.flatMap((row) => row.rows))], values }
}

/** One entry, or as few as the form's own limits allow. */
function withinLimits(
  rows: readonly BuiltRow[],
  amount: string,
  fits: (values: Values) => boolean,
): BuiltRow[] {
  const all = merged(rows, amount)
  if (rows.length === 1 || fits(all.values)) return [all]
  const parts: BuiltRow[][] = []
  for (const row of rows) {
    const part = parts.at(-1)
    if (part && fits(merged([...part, row], amount).values)) part.push(row)
    else parts.push([row])
  }
  return parts.map((part) => merged(part, amount))
}

export function addUp(
  rows: readonly BuiltRow[],
  code: string,
  fits: (values: Values) => boolean,
): BuiltRow[] {
  // Their methods mix several amounts.
  if (isProtocol(code)) return [...rows]
  const place = new Map(rows.map((row, n) => [row.rows[0], n]))
  const done: BuiltRow[] = []
  const alike = new Map<string, { factors: string[]; rows: BuiltRow[] }>()
  for (const row of rows) {
    const factors = AMOUNTS.every((id) => isPlain(row.values[id])) ? factorsOf(row.values) : []
    if (!factors.length || !fits(row.values)) {
      done.push(row)
      continue
    }
    const kind = factors.join()
    const known = alike.get(kind)
    if (known) known.rows.push(row)
    else alike.set(kind, { factors, rows: [row] })
  }
  for (const kind of alike.values()) {
    const [best] = kind.factors
      .map((amount) => ({ amount, groups: groupsBy(kind.rows, amount) }))
      .sort((a, b) => a.groups.length - b.groups.length)
    done.push(...best.groups.flatMap((group) => withinLimits(group, best.amount, fits)))
  }
  const at = (row: BuiltRow) => place.get(row.rows[0]) ?? 0
  return done.sort((a, b) => at(a) - at(b))
}

/** No single trip is that long, so the column holds a total. 25,000 km are 15,534 miles. */
export function tooFar(code: string, { travel, unit }: Values): boolean {
  if (code !== 'Q13' && code !== 'Q18') return false
  return typeof travel === 'number' && travel > (unit === 'miles' ? 15_534 : 25_000)
}
