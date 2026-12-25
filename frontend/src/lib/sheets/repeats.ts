/** Reads whose amounts another read already holds (ADR 0041, decision 10). */
export interface ReadTotals {
  id: string
  code: string
  unit: string
  /** By month: "2025-04". */
  byMonth: ReadonlyMap<string, number>
}

type Totals = ReadonlyMap<string, number>

const same = (a: number, b: number) => Math.abs(a - b) <= Math.abs(b) * 0.0005

function sumBy(byMonth: Totals, periodOf: (month: string) => string) {
  const sums = new Map<string, { total: number; months: string[] }>()
  for (const [month, total] of byMonth) {
    const sum = sums.get(periodOf(month)) ?? { total: 0, months: [] }
    sum.total += total
    sum.months.push(month)
    sums.set(periodOf(month), sum)
  }
  return sums
}

const calendarYear = (month: string) => month.slice(0, 4)
/** April to March. */
const financialYear = (month: string) =>
  String(Number(month.slice(0, 4)) - (Number(month.slice(5)) < 4 ? 1 : 0))
const always = () => ''

/** Whether every amount of one read is another's: month by month, or as the sum of a period that
 * one of them divides further. Two months that happen to hold as much are no repeat. */
function isIn(some: Totals, all: Totals): boolean {
  if ([...some].every(([month, total]) => same(all.get(month) ?? 0, total))) return true
  return [calendarYear, financialYear, always].some((periodOf) => {
    const theirs = sumBy(all, periodOf)
    return [...sumBy(some, periodOf)].every(([period, { total, months }]) => {
      const other = theirs.get(period)
      return (
        other &&
        same(other.total, total) &&
        (other.months.length !== months.length || other.months.join() === months.join())
      )
    })
  })
}

const sumOf = (reads: readonly { byMonth: Totals }[]): Totals => {
  const sums = new Map<string, number>()
  for (const { byMonth } of reads) {
    for (const [month, total] of byMonth) sums.set(month, (sums.get(month) ?? 0) + total)
  }
  return sums
}

const wholeOf = ({ byMonth }: { byMonth: Totals }) =>
  [...byMonth.values()].reduce((sum, total) => sum + total, 0)

/** 30 is also 10 and 20 by chance; 1,418.43, or two different months together, are not. */
function isTelling({ byMonth }: { byMonth: Totals }): boolean {
  const digits = [...byMonth.values()].map((total) => String(total).replace(/^[0.]+|\D|0+$/g, ''))
  return new Set(digits).size > 1 || digits.some((written) => written.length > 2)
}

/** Whether it is the sum of reads that follow one another, as a total below its parts is. */
function sumsUp(read: ReadTotals, others: readonly ReadTotals[]): boolean {
  const whole = wholeOf(read)
  const wholes = others.map(wholeOf)
  return others.some((_, from) => {
    let sum = wholes[from]
    for (let to = from + 1; to < others.length; to++) {
      sum += wholes[to]
      if (same(sum, whole) && isIn(read.byMonth, sumOf(others.slice(from, to + 1)))) return true
    }
    return false
  })
}

/** The reads that repeat others, each with the id of the one it repeats, or with '' for several
 * together. Of two that hold the same, the one with fewer months or the later one is the repeat. */
export function repeatsOf(reads: readonly ReadTotals[]): Map<string, string> {
  const repeats = new Map<string, string>()
  const kinds = new Map<string, ReadTotals[]>()
  for (const read of reads) {
    const byMonth = new Map([...read.byMonth].filter(([, total]) => total !== 0))
    if (!byMonth.size) continue
    const kind = JSON.stringify([read.code, read.unit])
    kinds.set(kind, [...(kinds.get(kind) ?? []), { ...read, byMonth }])
  }
  for (const alike of kinds.values()) {
    alike.forEach((read, n) => {
      const source = alike.find((other, o) => {
        if (other === read || !isIn(read.byMonth, other.byMonth)) return false
        if (!isIn(other.byMonth, read.byMonth)) return true
        const more = other.byMonth.size - read.byMonth.size
        return more > 0 || (more === 0 && o < n)
      })
      if (source) repeats.set(read.id, source.id)
    })
    for (const read of alike) {
      // What it repeats may itself repeat a third one.
      let source = repeats.get(read.id)
      for (let next = source; next !== undefined; next = repeats.get(next)) source = next
      if (source !== undefined) repeats.set(read.id, source)
    }
    // The last first: a total stands below or after its parts.
    for (const read of [...alike].reverse()) {
      const others = alike.filter((other) => other !== read && !repeats.has(other.id))
      if (repeats.has(read.id) || others.length < 2 || !isTelling(read)) continue
      if (isIn(read.byMonth, sumOf(others)) || sumsUp(read, others)) repeats.set(read.id, '')
    }
  }
  return repeats
}
