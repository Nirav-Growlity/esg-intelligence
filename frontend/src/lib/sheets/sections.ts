/** The tables that stand below each other in one sheet, each read by itself (ADR 0041, decision 2),
 * and the sheets that hold nothing to read. */
import { beginsTotal, isBlank, isNumber, isTotal } from './cells'
import type { Cell, Sheet, SheetRow } from './file'
import { holdAmounts, isYear } from './layout'
import { UNIT_NAME } from './units'

const filled = (row: SheetRow) => row.cells.filter((cell) => !isBlank(cell))
const textsOf = (row: SheetRow) => new Set(filled(row).map(({ text }) => text.toLowerCase()))
const isAmount = (cell: Cell) => isNumber(cell) && !isYear(cell)

/** Words alone, at most two: the title of what stands below. */
const isTitle = (row: SheetRow) =>
  textsOf(row).size < 3 &&
  !row.cells.some((cell) => isAmount(cell) || isTotal(cell.text) || beginsTotal(cell.text))

// The rows below a heading can begin with a blank or a second line of headings.
const BELOW = 5
const MAX_TITLES = 3

/** Whether a row can be the heading of the numbers below it: words alone, that stand over them. */
function isHeading(rows: readonly SheetRow[], n: number): boolean {
  const { cells } = rows[n]
  if (cells.some(isAmount) || textsOf(rows[n]).size < 2) return false
  const first = rows.slice(n + 1, n + 1 + BELOW).find((row) => row.cells.some(isAmount))
  if (!first) return false
  const below = first.cells.flatMap((cell, c) => (isBlank(cell) ? [] : [{ cell, over: cells[c] }]))
  const headed = below.filter(({ over }) => !isBlank(over))
  return headed.length * 2 >= below.length && headed.some(({ cell }) => isAmount(cell))
}

// Fewer rows of amounts above the first heading are no table, but what the sheet says of itself.
const MIN_ROWS = 3

/** One or more: a table begins where the headings are said again, or where others follow a gap.
 * Each later one begins with the titles from the top of the sheet, which can hold its unit or
 * year. */
export function sectionsOf(sheet: Sheet): Sheet[] {
  const { rows } = sheet
  const headings = rows.flatMap((_, n) => (isHeading(rows, n) ? [n] : []))
  if (!headings.length) return [sheet]

  // What only headings say. A row without its amount looks like a heading too, but its words
  // stand in other rows as well.
  const candidates = new Set(headings)
  const elsewhere = new Set<string>()
  rows.forEach((row, n) => {
    if (!candidates.has(n)) row.cells.forEach(({ text }) => elsewhere.add(text.toLowerCase()))
  })

  const known: { at: number; words: string[] }[] = []
  const starts: number[] = []
  const again = new Set<SheetRow>()
  for (const at of headings) {
    const words = [...textsOf(rows[at])].filter((text) => !elsewhere.has(text))
    const last = known.at(-1)
    if (last && words.length < 2) continue
    const after = last ? last.at + 1 : 0
    let from = at
    while (at - from < MAX_TITLES && from > after && isTitle(rows[from - 1])) from -= 1
    // Without any the two are the lines of one heading.
    const amounts = rows.slice(after, from).filter((row) => row.cells.some(isAmount)).length
    const isApart = from > 0 && rows[at].number - rows[from - 1].number > at - from + 1
    const isSaidAgain = known.some((heading) => {
      const shared = words.filter((text) => heading.words.includes(text)).length
      return shared > 1 && shared * 2 >= Math.min(words.length, heading.words.length)
    })
    if (last && (!amounts || !(isSaidAgain || isApart))) continue
    if (last && from === at && isSameRow(rows[at], rows[last.at])) {
      // The same table goes on, on the next page.
      again.add(rows[at])
      continue
    }
    if (last || (isApart && amounts >= MIN_ROWS)) starts.push(from)
    known.push({ at, words })
  }
  if (!starts.length && !again.size) return [sheet]

  const top = rows.slice(0, Math.min(headings[0], starts.at(0) ?? headings[0]))
  const end = top.findIndex((row) => !isTitle(row))
  const titles = end < 0 ? top : top.slice(0, end)
  return [0, ...starts].map((from, n) => ({
    ...sheet,
    rows: [
      ...(n ? titles : []),
      ...rows.slice(from, starts.at(n)).filter((row) => !again.has(row)),
    ],
  }))
}

const isSameRow = (a: SheetRow, b: SheetRow) =>
  a.cells.every(({ text }, c) => text === b.cells[c].text)

/** A pivot table, whose sums stand in another sheet row by row. One beside a register is left to
 * be found by its amounts. */
export function isPivot({ rows }: Sheet): boolean {
  const first = rows.map((row) => row.cells.find((cell) => !isBlank(cell))?.text ?? '')
  if (first.some((text) => /^(?:row|column) labels$/i.test(text))) return true
  return (
    first.some((text) => /^(?:sum|count|average) of \S/i.test(text)) &&
    first.some((text) => /^grand total$/i.test(text))
  )
}

// 1200 kWh, 35601/3767Unit, ₹ 5,000.
const WITH_UNIT = new RegExp(
  String.raw`[1-9][\d.,]*\s*(?:${UNIT_NAME}|units?)(?![\p{L}\d])|(?:\p{Sc}|\b(?:rs\.?|inr|usd|eur|gbp))\s*[1-9]`,
  'iu',
)

/** Whether nothing in the sheet can be an amount: an empty template, a list of names. */
export const hasNoAmounts = ({ rows, width }: Sheet): boolean =>
  !Array.from({ length: width }, (_, c) => rows.map((row) => row.cells[c])).some(
    (cells) =>
      holdAmounts(cells.filter((cell) => !isBlank(cell) && isNumber(cell))) ||
      cells.some(({ text }) => WITH_UNIT.test(text)),
  )
