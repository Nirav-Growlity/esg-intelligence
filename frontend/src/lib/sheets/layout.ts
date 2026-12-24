/** Which column of a sheet fills which field, and the entries its rows hold (ADR 0040). */
import type { SheetColumns, SheetField, SheetSample } from '@/api/generated/model'
import { airportColumns, cellOptions, importFields } from '@/lib/ghg/bulk'
import type { FormConfig, FormField } from '@/lib/ghg/form-engine'
import { forMethodology } from '@/lib/ghg/protocol'

import {
  amountReadsTwoWays,
  beginsTotal,
  type DayOrder,
  dayOrder,
  decimalMarks,
  isBlank,
  isScaled,
  isScaledTitle,
  isTotal,
  type Mark,
  namesUnit,
  readAmount,
  readDate,
  readMonth,
  readsTwoWays,
  readYear,
  readYearAbove,
  yearsNamed,
} from './cells'
import { type Cell, EMPTY_CELL, type Sheet, type SheetRow } from './file'
import { isUnitField, sameMeasure, saysUnit, unitNamed } from './units'

/** What a column says besides a field of the form, as the server names it. */
export const PLACES = [
  '@site',
  '@date',
  '@from',
  '@to',
  '@month',
  '@year',
  '@month_amount',
] as const
export type Place = (typeof PLACES)[number]

export interface Layout {
  /** The headings' place in the sheet's rows; -1 without any. */
  header: number
  /** For each column a field's id, a place, or nothing. */
  uses: string[]
  /** The field that the months' own columns fill. */
  monthAmountsFill: string
  /** Words from a heading or title that answer a list field for every row. */
  printed: Record<string, string>
}

/** What holds for every row that does not say it itself. */
interface Defaults {
  siteId: string
  /** "2025", or "2025-26" for April to March. */
  year: string
  month: string
  order: DayOrder
  /** How the amounts that read two ways are written. */
  mark?: Mark
}

const SAMPLE_ROWS = 20
const cut = (text: string, length: number) => Array.from(text).slice(0, length).join('')

export const sampleOf = (sheet: Sheet, fileName: string): SheetSample => ({
  fileName: cut(fileName, 200),
  sheetName: cut(sheet.name, 100),
  rows: sheet.rows.slice(0, SAMPLE_ROWS).map((row) => row.cells.map((cell) => cut(cell.text, 80))),
})

/** A field with the units of its list that count millions themselves ("million litres"). */
type ListedField = FormField & { scaledUnits?: string[] }

function scaledUnits(form: FormConfig, { options }: FormField): string[] {
  const units =
    options?.resolver === 'getAvailableUnits'
      ? Object.values(form.emissionFactors)
          .flatMap((years) => Object.values(years))
          .flatMap((year) => Object.entries(year).map(([unit, { label }]) => label || unit))
      : (options?.static ?? []).map((option) => option.label)
  return [...new Set(units)].filter((unit) => isScaled(unit))
}

/** The form's fields a sheet can fill, each once: a form may define one twice for different
 * answers. */
export function sheetFields(form: FormConfig, methodology?: string): ListedField[] {
  const fields = importFields(form).filter((f) => !methodology || forMethodology(f, methodology))
  const seen = new Set<string>()
  return [...fields, ...airportColumns(form)]
    .filter((field) => {
      // Two boxes for one distance: the unit decides which one takes it (applyTravelRule).
      const twin =
        field.id === 'travel' &&
        fields.some((f) => f.id === 'consumption' && f.label === field.label)
      if (twin || seen.has(field.id)) return false
      seen.add(field.id)
      return true
    })
    .map((field) => ({ ...field, scaledUnits: scaledUnits(form, field) }))
}

const KINDS: Record<string, SheetField['kind']> = { number: 'number', select: 'select' }

export const fieldsToMatch = (
  form: FormConfig,
  fields: readonly FormField[],
  year: number,
): SheetField[] =>
  fields.map((field) => ({
    id: field.id,
    label: cut(field.label || field.id, 200),
    kind: KINDS[field.type] ?? 'text',
    options:
      field.type === 'select'
        ? cellOptions(form, field, { year: String(year), month: '1' }, year)
            .slice(0, 30)
            .map((option) => cut(option.label, 200))
        : [],
  }))

export const emptyLayout = (sheet: Sheet): Layout => ({
  header: 0,
  uses: Array.from({ length: sheet.width }, () => ''),
  monthAmountsFill: '',
  printed: {},
})

/** The server's reading of the columns. A unit beside amounts in thousands is not theirs. */
export function layoutFrom(found: SheetColumns, sheet: Sheet, fields: readonly ListedField[]) {
  const layout: Layout = {
    header: found.headerRow ?? -1,
    uses: Array.from({ length: sheet.width }, (_, c) => found.columns.at(c) ?? ''),
    monthAmountsFill: found.monthAmountsFill,
    printed: found.printed,
  }
  if (hasScaledTitle(sheet, layout, fields) || scaledColumns(sheet, layout, fields).length) {
    layout.printed = Object.fromEntries(
      Object.entries(layout.printed).filter(([id]) => !id.includes('unit')),
    )
  }
  return layout
}

const headingCell = (sheet: Sheet, layout: Layout, at: number): Cell =>
  (layout.header < 0 ? undefined : sheet.rows.at(layout.header)?.cells[at]) ?? EMPTY_CELL

export const headingOf = (sheet: Sheet, layout: Layout, at: number) =>
  headingCell(sheet, layout, at).text

const titlesOf = (sheet: Sheet, layout: Layout) =>
  sheet.rows.slice(0, Math.max(layout.header, 0)).flatMap((row) => row.cells.map((c) => c.text))

const body = (sheet: Sheet, layout: Layout) => sheet.rows.slice(layout.header + 1)

const column = (sheet: Sheet, layout: Layout, at: number): Cell[] =>
  body(sheet, layout).map((row) => row.cells[at])

/** The first different texts of a column, to recognise it by. */
export const examplesOf = (sheet: Sheet, layout: Layout, at: number, count = 3) =>
  [
    ...new Set(
      column(sheet, layout, at)
        .filter((cell) => !isBlank(cell))
        .map((cell) => cell.text),
    ),
  ].slice(0, count)

const columnsFor = (layout: Layout, use: string) =>
  layout.uses.flatMap((u, c) => (u === use ? [c] : []))

const unitsIn = (fields: readonly ListedField[]) => fields.flatMap((f) => f.scaledUnits ?? [])

const hasScaledTitle = (sheet: Sheet, layout: Layout, fields: readonly ListedField[]) =>
  [...titlesOf(sheet, layout), sheet.name].some((text) => isScaledTitle(text, unitsIn(fields)))

/** The columns of amounts, each with the field it fills. */
const amountColumns = (layout: Layout, fields: readonly FormField[]) =>
  layout.uses.flatMap((use, column) => {
    const months = use === '@month_amount'
    const id = months ? layout.monthAmountsFill : use
    const field = fields.find((f) => f.id === id && f.type === 'number')
    return field || months ? [{ column, field }] : []
  })

/** The columns of amounts that count thousands or lakhs: every one of them when a title says so. */
export function scaledColumns(sheet: Sheet, layout: Layout, fields: readonly ListedField[]) {
  const all = hasScaledTitle(sheet, layout, fields)
  return amountColumns(layout, fields)
    .map(({ column }) => column)
    .filter((c) => all || isScaled(headingOf(sheet, layout, c), unitsIn(fields)))
}

/** The unit that the sheet gives a column's amounts: in the heading, else in a title or its name. */
const unitBeside = (sheet: Sheet, layout: Layout, at: number) =>
  unitNamed([headingOf(sheet, layout, at), titlesOf(sheet, layout).join(' '), sheet.name])

/** The columns whose amounts are in one unit and whose field is in another: kg for "Tonnes". */
export const otherUnits = (sheet: Sheet, layout: Layout, fields: readonly FormField[]) =>
  new Map(
    amountColumns(layout, fields).flatMap(({ column, field }) => {
      const wanted = unitNamed([field?.label ?? ''])
      const written = unitBeside(sheet, layout, column)
      // A title about distances says nothing of the weights below it.
      const about =
        written &&
        (saysUnit(headingOf(sheet, layout, column), written) || sameMeasure(wanted ?? '', written))
      return wanted && about && !saysUnit(wanted, written)
        ? [[column, { wanted, written }] as const]
        : []
    }),
  )

/** The list that holds an amount's unit: `ad_unit` for `ad_quantity`, else `unit`. */
function unitFieldOf(field: FormField, fields: readonly FormField[]): string | undefined {
  // "Tonnes" is no amount of the kilometres beside it.
  if (unitNamed([field.label ?? ''])) return undefined
  const units = fields.filter((f) => f.type === 'select' && isUnitField(f.id)).map((f) => f.id)
  return (
    units.find((id) => id.startsWith(`${field.id.split('_')[0]}_`)) ??
    units.find((id) => id === 'unit')
  )
}

/** The layout with the units that the sheet prints beside its amounts. They go before Claude's
 * reading, which can be of another column, and stand in when there is none. */
export function withUnits(sheet: Sheet, layout: Layout, fields: readonly FormField[]): Layout {
  const beside = new Map<string, Set<string>>()
  for (const { column, field } of amountColumns(layout, fields)) {
    const list = field && unitFieldOf(field, fields)
    const unit = unitBeside(sheet, layout, column)
    if (list && unit) beside.set(list, (beside.get(list) ?? new Set()).add(unit))
  }
  const printed = { ...layout.printed }
  for (const [list, units] of beside) {
    const [unit, ...others] = units
    if (others.some((other) => !saysUnit(other, unit))) {
      Reflect.deleteProperty(printed, list)
    } else if (!printed[list] || !saysUnit(printed[list], unit)) printed[list] = unit
  }
  return { ...layout, printed }
}

/** The decimal marks of each column of amounts: its own, else the ones of the whole sheet. */
function marksOf(sheet: Sheet, layout: Layout, fields: readonly FormField[]) {
  const own = new Map<number, ReadonlySet<Mark>>()
  const columns = amountColumns(layout, fields).map(({ column: c }) => c)
  // The months' columns are one column of amounts, laid out sideways.
  const months = columnsFor(layout, '@month_amount')
  const monthMarks = decimalMarks(months.flatMap((c) => column(sheet, layout, c)))
  for (const c of columns) {
    own.set(c, months.includes(c) ? monthMarks : decimalMarks(column(sheet, layout, c)))
  }
  const all = new Set([...own.values()].flatMap((marks) => [...marks]))
  const rest: ReadonlySet<Mark> =
    all.size === 1 ? all : new Set(!all.size && sheet.mark ? [sheet.mark] : [])
  return new Map([...own].map(([c, marks]) => [c, marks.size ? marks : rest]))
}

/** The first amount that the sheet doesn't settle, or settles both ways: 1.234 may be 1234. */
export function undecidedAmount(sheet: Sheet, layout: Layout, fields: readonly FormField[]) {
  for (const [c, marks] of marksOf(sheet, layout, fields)) {
    const cell = marks.size === 1 ? undefined : column(sheet, layout, c).find(amountReadsTwoWays)
    if (cell) return cell
  }
  return undefined
}

interface HeadingMonth {
  month: number
  year?: number
  /** The year that the row above the headings puts over it; null when that row names several
   * years and none of them stands over this month. */
  yearAbove?: number | null
}

function headingMonth(sheet: Sheet, layout: Layout, at: number): HeadingMonth | null {
  const named = readMonth(headingCell(sheet, layout, at))
  if (!named || layout.header < 1) return named
  const above = sheet.rows[layout.header - 1].cells
  const years = yearsNamed(columnsFor(layout, '@month_amount').map((c) => above[c].text))
  const own = readYearAbove(above[at].text, named.month)
  return { ...named, yearAbove: own ?? (years.length > 1 ? null : undefined) }
}

/** The months' own columns whose heading names no month. */
export const unnamedMonths = (sheet: Sheet, layout: Layout) =>
  columnsFor(layout, '@month_amount').filter((c) => !readMonth(headingCell(sheet, layout, c)))

const dateCells = (sheet: Sheet, layout: Layout) =>
  ['@date', '@from', '@to'].flatMap((use) =>
    columnsFor(layout, use).flatMap((c) => column(sheet, layout, c)),
  )

/** The first date that reads as a day in either of two months. */
export const undecidedDate = (sheet: Sheet, layout: Layout) =>
  dateCells(sheet, layout).find(readsTwoWays)

export const datesOrder = (sheet: Sheet, layout: Layout) => dayOrder(dateCells(sheet, layout))

/** The year that the sheet's titles, else its name or the file's name give; none when the first of
 * them to name a year names several. */
export function yearInTitles(sheet: Sheet, layout: Layout, fileName: string): string | null {
  for (const texts of [titlesOf(sheet, layout), [sheet.name], [fileName]]) {
    const years = yearsNamed(texts)
    // Not FY 2025, which can be either of two.
    if (years.length) return years.length === 1 && /^\d/.test(years[0]) ? years[0] : null
  }
  return null
}

interface OpenPeriod {
  year: number | null
  month: number | null
}

export interface SheetEntry extends OpenPeriod {
  /** The row's number in the file. */
  row: number
  /** What the site column says; null when it is blank or its rows differ, undefined without one. */
  site?: string | null
  /** By field. The value of an amount is the number, or its text when it can't be read. */
  cells: Partial<Record<string, Cell>>
}

export interface SheetEntries {
  entries: SheetEntry[]
  /** Rows left out: sums of other rows, rows without any amount, and rows hidden in the workbook. */
  totals: number[]
  empty: number[]
  hidden: number[]
}

const PERIOD_USES: readonly string[] = ['@date', '@from', '@to', '@month', '@year']

/** What all of them say, or nothing. */
const shared = <T>(values: readonly T[]) =>
  values.every((value) => value === values[0]) ? values[0] : null

export function entriesOf(
  sheet: Sheet,
  layout: Layout,
  fields: readonly FormField[],
  defaults: Omit<Defaults, 'siteId'>,
): SheetEntries {
  const numbers = new Set(fields.filter((f) => f.type === 'number').map((f) => f.id))
  const lists = new Set(fields.filter((f) => f.type === 'select').map((f) => f.id))
  const at = (use: Place) => columnsFor(layout, use).at(0)
  const site = at('@site')
  const months = columnsFor(layout, '@month_amount').map((c) => ({
    column: c,
    named: headingMonth(sheet, layout, c),
  }))
  const own = layout.uses.flatMap((use, c) => (use && !use.startsWith('@') ? [{ use, c }] : []))
  const amounts = [
    ...own.filter(({ use }) => numbers.has(use)).map(({ c }) => c),
    ...months.map((m) => m.column),
  ]
  const periodColumns = layout.uses.flatMap((use, c) => (PERIOD_USES.includes(use) ? [c] : []))
  const listColumns = own.filter(({ use }) => lists.has(use)).map(({ c }) => c)
  const unitColumns = own.filter(({ use }) => lists.has(use) && use.includes('unit'))
  const printedUnits = Object.entries(layout.printed).flatMap(([id, text]) =>
    id.includes('unit') ? [text] : [],
  )

  const chosen = new Set(defaults.mark ? [defaults.mark] : [])
  const marks = new Map(
    [...marksOf(sheet, layout, fields)].map(([c, found]) => [c, found.size === 1 ? found : chosen]),
  )
  const amount = (row: SheetRow, c: number): Cell => {
    const cell = row.cells[c]
    // One amount merged over three rows is still one amount.
    if (cell.merged) return EMPTY_CELL
    const { unit } = cell
    const known =
      unit === undefined ||
      [
        headingOf(sheet, layout, c),
        ...unitColumns.map((u) => row.cells[u.c].text),
        ...printedUnits,
      ].some((text) => namesUnit(text, unit))
    return { ...cell, value: known ? readAmount(cell, marks.get(c)) : cell.text }
  }

  /** A company's name can begin with Total too. Its row says where, when and what, as a sum's row
   * does not. */
  const isSum = (row: SheetRow) =>
    row.cells.some(({ text }, c) => {
      if (isTotal(text)) return true
      if (!beginsTotal(text)) return false
      if (periodColumns.includes(c) || listColumns.includes(c)) return true
      const said = [...(site === undefined ? [] : [site]), ...listColumns].filter((o) => o !== c)
      return !said.length || [...said, ...periodColumns].some((o) => isBlank(row.cells[o]))
    })

  const yearColumn = at('@year')
  const periodUnder = (named: HeadingMonth | null, row: SheetRow): OpenPeriod => {
    if (!named) return NO_PERIOD
    const { month, year, yearAbove } = named
    if (yearColumn !== undefined) {
      return { month, year: oneYear(year, readYear(row.cells[yearColumn].text, month)) }
    }
    if (year !== undefined) return { month, year }
    return { month, year: yearAbove === undefined ? readYear(defaults.year, month) : yearAbove }
  }

  /** The row's amounts that make an entry of their own, and the periods another row gives them. */
  const partsOf = (row: SheetRow) =>
    months.length
      ? months
          .filter(({ named, column: c }) => named && !isBlank(amount(row, c)))
          .map(({ column: c }) => {
            const last = row.cells[c].covers?.column ?? c
            const over = months.filter((m) => m.column >= c && m.column <= last)
            return {
              from: [c],
              cells: { [layout.monthAmountsFill]: amount(row, c) },
              periodsIn: (r: SheetRow) => over.map((m) => periodUnder(m.named, r)),
            }
          })
      : [{ from: amounts, cells: {}, periodsIn: (r: SheetRow) => [periodOf(r, at, defaults)] }]

  // What the rows add up to, since the last sum among them and from the first. The workbook's own
  // sums can count its hidden rows.
  let since = { shown: new Sums(amounts), all: new Sums(amounts) }
  const whole = { shown: new Sums(amounts), all: new Sums(amounts) }
  const count = (row: SheetRow) => {
    const values = amounts.map((c) => amount(row, c).value)
    for (const { shown, all } of [since, whole]) {
      all.add(row, values)
      if (!row.hidden) shown.add(row, values)
    }
  }
  /** A sum that doesn't say so: a row that is what the ones above it add up to, and says less
   * than they do, or is the sheet's last with no period of its own. */
  const addsUp = (row: SheetRow) => {
    const values = amounts.map((c) => amount(row, c).value)
    const undated = periodColumns.every((c) => isBlank(row.cells[c]))
    const several = values.filter(Boolean).length > 1
    return [since.shown, whole.shown, since.all, whole.all].some(
      ({ rows: above, of }) =>
        above.length > 1 &&
        of(values) &&
        ((row === lastRow && undated && (several || above.length > 2)) ||
          row.cells.some(
            (cell, c) =>
              !amounts.includes(c) &&
              isBlank(cell) &&
              above.every((r) => !isBlank(r.cells[c]) && !isTotal(r.cells[c].text)),
          )),
    )
  }

  const found: SheetEntries = { entries: [], totals: [], empty: [], hidden: [] }
  const rows = body(sheet, layout)
  const lastRow = rows.findLast((row) => !row.hidden && row.cells.some((cell) => !isBlank(cell)))
  // The rows that an amount merged over them already stands for.
  const covered = new Set<SheetRow>()
  rows.forEach((row, n) => {
    if (row.hidden) {
      found.hidden.push(row.number)
      if (!isSum(row)) count(row)
      return
    }
    if (isSum(row) || addsUp(row)) {
      found.totals.push(row.number)
      since = { shown: new Sums(amounts), all: new Sums(amounts) }
      return
    }
    if (amounts.length && amounts.every((c) => isBlank(amount(row, c)))) {
      if (!covered.has(row)) found.empty.push(row.number)
      return
    }
    count(row)
    for (const { from, cells, periodsIn } of partsOf(row)) {
      const last = Math.max(0, ...from.map((c) => row.cells[c].covers?.row ?? 0))
      const end = last ? rows.findIndex((r) => r.number > last) : n + 1
      const under = rows.slice(n + 1, end < 0 ? undefined : end)
      under.forEach((r) => covered.add(r))
      // What those rows say differently stays open.
      const agreed = (c: number) =>
        under.every((r) => isBlank(r.cells[c]) || r.cells[c].text === row.cells[c].text)
          ? row.cells[c]
          : EMPTY_CELL
      const dated = under.filter((r) => periodColumns.some((c) => !isBlank(r.cells[c])))
      const periods = [row, ...dated].flatMap(periodsIn)
      const siteCell = site === undefined ? undefined : agreed(site)
      found.entries.push({
        row: row.number,
        site: siteCell && (isBlank(siteCell) ? null : siteCell.text),
        year: shared(periods.map((p) => p.year)),
        month: shared(periods.map((p) => p.month)),
        cells: {
          ...Object.fromEntries(
            own.map(({ use, c }) => [use, numbers.has(use) ? amount(row, c) : agreed(c)]),
          ),
          ...cells,
        },
      })
    }
  })
  return found
}

/** Rows added up by column. */
class Sums {
  readonly rows: SheetRow[] = []
  private readonly totals: number[]

  constructor(columns: readonly number[]) {
    this.totals = columns.map(() => 0)
  }

  add(row: SheetRow, values: readonly Cell['value'][]) {
    this.rows.push(row)
    values.forEach((value, n) => {
      if (typeof value === 'number') this.totals[n] += value
    })
  }

  /** Whether these amounts are the sums, but for what rounding leaves. */
  readonly of = (values: readonly Cell['value'][]) =>
    values.some((value) => value) &&
    values.every((value, n) => {
      const total = this.totals[n]
      if (typeof value === 'string') return false
      return Math.abs((value ?? 0) - total) <= Math.abs(total) * 0.0005
    })
}

type At = (use: Place) => number | undefined

/** The year of a month that has its own and stands beside a year; none when they differ. */
const oneYear = (own: number | undefined, beside: number | null) =>
  own === undefined ? beside : beside !== null && beside !== own ? null : own

const NO_PERIOD: OpenPeriod = { year: null, month: null }

/** The month a row belongs to. A column that is there but says nothing certain leaves it open:
 * the defaults only stand in for a column the sheet does not have. */
function periodOf(
  row: SheetRow,
  at: At,
  { year, month, order }: Pick<Defaults, 'year' | 'month' | 'order'>,
): OpenPeriod {
  const cell = (use: Place) => {
    const c = at(use)
    return c === undefined ? undefined : row.cells[c]
  }
  const date = cell('@date')
  if (date) return readDate(date, order) ?? NO_PERIOD
  const [from, to] = [cell('@from'), cell('@to')]
  if (from || to) {
    const [first, last] = [from ?? to, to ?? from].map((c) => c && readDate(c, order))
    // A period over two months is never divided: the person says where it goes.
    if (!first || !last) return NO_PERIOD
    return first.year === last.year && first.month === last.month
      ? last
      : { year: last.year, month: null }
  }
  const monthCell = cell('@month')
  const named = monthCell ? readMonth(monthCell) : { month: Number(month), year: undefined }
  if (!named?.month) return NO_PERIOD
  const yearCell = cell('@year')
  return {
    month: named.month,
    year: yearCell
      ? oneYear(named.year, readYear(yearCell.text, named.month))
      : (named.year ?? readYear(year, named.month)),
  }
}

/** What the person must still say for the rows that don't. */
export function missing(sheet: Sheet, layout: Layout) {
  const has = (...uses: Place[]) => uses.some((use) => layout.uses.includes(use))
  const dated = has('@date', '@from', '@to')
  const yearIn = (cells: Cell[]) =>
    cells.every((cell) => isBlank(cell) || readMonth(cell)?.year !== undefined)
  const months = columnsFor(layout, '@month_amount')
  const hasYear = (c: number) => {
    const named = headingMonth(sheet, layout, c)
    return named?.year !== undefined || named?.yearAbove !== undefined
  }
  const month = columnsFor(layout, '@month').at(0)
  return {
    site: !has('@site'),
    month: !dated && !has('@month', '@month_amount'),
    year:
      !dated &&
      !has('@year') &&
      !(months.length > 0 && months.every(hasYear)) &&
      !(month !== undefined && yearIn(column(sheet, layout, month))),
  }
}
