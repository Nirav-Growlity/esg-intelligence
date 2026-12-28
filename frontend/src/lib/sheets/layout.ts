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
  isNumber,
  isScaled,
  isScaledTitle,
  isTotal,
  type Mark,
  namesUnit,
  readAmount,
  readDate,
  readHeadingMonth,
  readMonth,
  readsTwoWays,
  readTitleMonth,
  readYear,
  readYearAbove,
  yearsInName,
  yearsNamed,
} from './cells'
import { type Cell, EMPTY_CELL, type Sheet, type SheetRow } from './file'
import {
  isUnitField,
  sameMeasure,
  saysUnit,
  shift,
  unitNamed,
  WEIGHT,
  withoutLetters,
} from './units'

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

export const SAMPLE_ROWS = 20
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

/** The amounts that the sheet was read for, when the reading of its columns passed them over. */
export function withAmounts(
  layout: Layout,
  fields: readonly FormField[],
  amounts: readonly number[],
): Layout {
  if (amounts.length !== 1 || layout.uses[amounts[0]]) return layout
  const field = ['no_of_tonne', 'consumption', 'travel'].find((id) =>
    fields.some((f) => f.id === id && f.type === 'number'),
  )
  if (!field || layout.uses.includes(field) || layout.monthAmountsFill === field) return layout
  return { ...layout, uses: layout.uses.map((use, c) => (c === amounts[0] ? field : use)) }
}

const DISTANCE = /\b(?:distance|kms?|kilomet(?:re|er)s?)\b/i
const NOT_ONE = /ton|co\s?[2₂]|cost|price|rate|\bper\b|\//i

/** The one unused column of distances, for freight whose distance the reading passed over. */
export function withFreightDistance(
  sheet: Sheet,
  layout: Layout,
  fields: readonly FormField[],
): Layout {
  const has = (id: string) => fields.some((f) => f.id === id && f.type === 'number')
  if (!has('no_of_tonne') || !has('travel') || layout.uses.includes('travel')) return layout
  const found = layout.uses.flatMap((use, c) => {
    const heading = headingOf(sheet, layout, c)
    if (use || !DISTANCE.test(heading) || NOT_ONE.test(heading)) return []
    const said = column(sheet, layout, c).filter((cell) => !isBlank(cell))
    return said.filter((cell) => /\d/.test(cell.text)).length * 2 > said.length ? [c] : []
  })
  if (found.length !== 1) return layout
  return { ...layout, uses: layout.uses.map((use, c) => (c === found[0] ? 'travel' : use)) }
}

/** Whether a text's words stand in the titles or the headings, not only in some row. */
export function isHeaded(sheet: Sheet, layout: Layout, text: string): boolean {
  if (layout.header < 0) return true
  const above = sheet.rows
    .slice(0, layout.header + 1)
    .flatMap((row) => row.cells.map((c) => c.text))
  const said = above.join(' ').toLowerCase()
  return text.split(/\s+/).every((word) => said.includes(word.toLowerCase()))
}

const YEARLY = /\b(?:year(?:ly)?|annual(?:ly)?)\b/i

/** A month's column without a month in its heading, among others that name one, is no month. When
 * none names one, the only column holds the amounts, or the one for a year beside those for a day. */
export function withoutUnnamed(sheet: Sheet, layout: Layout): Layout {
  const unnamed = unnamedMonths(sheet, layout)
  if (!unnamed.length) return layout
  const months = columnsFor(layout, '@month_amount')
  const uses = (as: (c: number) => string) =>
    layout.uses.map((u, c) => (unnamed.includes(c) ? as(c) : u))
  if (unnamed.length < months.length) return { ...layout, uses: uses(() => '') }
  const yearly = months.filter((c) => YEARLY.test(headingOf(sheet, layout, c)))
  const [only, ...more] = yearly.length ? yearly : months
  const fill = layout.monthAmountsFill
  if (more.length || !fill || layout.uses.includes(fill)) return layout
  return { ...layout, monthAmountsFill: '', uses: uses((c) => (c === only ? fill : '')) }
}

/** The sheet with only a read's own rows under its titles and headings. */
export function rowsOnly(sheet: Sheet, own: readonly number[], first: number): Sheet {
  return { ...sheet, rows: sheet.rows.filter((_, n) => n < first || own.includes(n)) }
}

/** Where the amounts begin that stand in one block with the row `from`: none of them is a title or
 * a heading, whether or not a read claims it. */
export function firstAmount(sheet: Sheet, columns: readonly number[], from: number): number {
  let first = from
  for (let n = from - 1; n >= 0; n--) {
    const said = columns.map((c) => sheet.rows[n].cells[c]).filter((cell) => !isBlank(cell))
    if (said.some((cell) => !isNumber(cell) || isYear(cell))) break
    if (said.length) first = n
  }
  return first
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
  unitNamed([
    headingOf(sheet, layout, at),
    titlesOf(sheet, layout).map(withoutLetters).join(' '),
    withoutLetters(sheet.name),
  ])

/** The one unit that the heading of a field's own column names, or the headings of its months. */
export function headingUnits(sheet: Sheet, layout: Layout, fields: readonly FormField[]) {
  const units = new Map<string, string | undefined>()
  for (const { column, field } of amountColumns(layout, fields)) {
    if (!field) continue
    const unit = unitNamed([headingOf(sheet, layout, column)])
    const first = units.has(field.id) ? units.get(field.id) : unit
    units.set(field.id, unit && first && saysUnit(first, unit) ? first : undefined)
  }
  return units
}

interface LabelUnit {
  column: number
  field: string
  wanted: string
  written: string
  /** How many places the decimal point moves; null when no exact step leads there. */
  by: number | null
}

// kg CO2e/kg: a rate stays the same number in tonnes per tonne.
const RATE = /co[2₂]\S*\s*(?:\/|per\b)/i

/** The columns whose heading or title gives a unit of what their field's label does. */
const labelUnits = (sheet: Sheet, layout: Layout, fields: readonly FormField[]) =>
  amountColumns(layout, fields).flatMap(({ column, field }): LabelUnit[] => {
    const label = field?.label ?? ''
    const wanted = unitNamed([label])
    const written = unitBeside(sheet, layout, column)
    if (!field || !wanted || !written) return []
    // A title about distances says nothing of the weights below it.
    const about =
      saysUnit(headingOf(sheet, layout, column), written) || sameMeasure(wanted, written)
    if (!about) return []
    const by = saysUnit(wanted, written) ? 0 : RATE.test(label) ? null : shift(written, wanted)
    return [{ column, field: field.id, wanted, written, by }]
  })

/** The unit that the sheet writes a field's amounts in, for the fields whose label has one, and the
 * step to that one. */
export const writtenUnits = (sheet: Sheet, layout: Layout, fields: readonly FormField[]) =>
  new Map(labelUnits(sheet, layout, fields).map((unit) => [unit.field, unit]))

/** The columns whose amounts are in one unit and whose field is in another that no exact step
 * leads to: pounds for "Tonnes". */
export function otherUnits(sheet: Sheet, layout: Layout, fields: readonly FormField[]) {
  const steps = new Map<string, number>()
  return new Map(
    labelUnits(sheet, layout, fields).flatMap(({ column, field, wanted, written, by }) => {
      const first = steps.get(field) ?? by
      if (by !== null) steps.set(field, by)
      // A field has one unit: months in kg beside months in tonnes can't both be converted.
      return by === null || by !== first ? [[column, { wanted, written }] as const] : []
    }),
  )
}

/** Two units that the headings of one field's columns name: kWh for April, MWh for May. */
export function mixedUnits(sheet: Sheet, layout: Layout, fields: readonly FormField[]) {
  const first = new Map<string, string>()
  for (const { column, field } of amountColumns(layout, fields)) {
    const written = unitNamed([headingOf(sheet, layout, column)])
    if (!field || !written) continue
    const wanted = first.get(field.id) ?? written
    if (!saysUnit(wanted, written)) return { wanted, written }
    first.set(field.id, wanted)
  }
  return null
}

/** The weight whose unit the sheet doesn't give, for one row or for all of them. Pieces or litres
 * beside it are a unit, though none of a weight. */
export function bareWeight(sheet: Sheet, layout: Layout, fields: readonly FormField[]) {
  const says = (text = '') => sameMeasure(text, 'tonnes')
  for (const { column, field } of amountColumns(layout, fields)) {
    if (!field || !WEIGHT.test(field.id)) continue
    const heading = headingOf(sheet, layout, column)
    const list = field.id.replace(WEIGHT, 'unit')
    if (says(unitBeside(sheet, layout, column)) || says(layout.printed[list])) continue
    const beside = layout.uses.indexOf(list)
    const isBare = body(sheet, layout).some(
      ({ cells }) => isNumber(cells[column]) && (beside < 0 || isBlank(cells[beside])),
    )
    if (isBare) return { field: field.id, text: heading || (field.label ?? field.id) }
  }
  return null
}

/** The list that holds an amount's unit: `ad_unit` for `ad_quantity`, else `unit`. */
export function unitFieldOf(field: FormField, fields: readonly FormField[]): string | undefined {
  // "Tonnes" is no amount of the kilometres beside it.
  if (unitNamed([field.label ?? ''])) return undefined
  const units = fields.filter((f) => f.type === 'select' && isUnitField(f.id)).map((f) => f.id)
  return (
    units.find((id) => id === `${field.id}_unit`) ??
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
  month: number | null
  year?: number
  /** The year that the row above the headings puts over it; null when that row names several
   * years and none of them stands over this month. */
  yearAbove?: number | null
  /** The year that a column without a month is headed by: 2025, or 2025-26. */
  ofYear?: string
}

/** What the headings of the months' own columns say; null for one that names no month. */
function headingMonths(sheet: Sheet, layout: Layout): Map<number, HeadingMonth | null> {
  const columns = columnsFor(layout, '@month_amount')
  const months = columns.map((c) => {
    const cell = headingCell(sheet, layout, c)
    // A date shown as its year alone names no month that anyone has seen.
    return isYear(cell) ? null : readHeadingMonth(cell)
  })
  // A year beside months is their sum.
  if (!months.some(Boolean)) {
    return new Map(
      columns.map((c) => {
        const years = yearsNamed([headingOf(sheet, layout, c)])
        // Not FY 2025, which can be either of two.
        const one = years.length === 1 && /^\d/.test(years[0])
        return [c, one ? { month: null, ofYear: years[0] } : null]
      }),
    )
  }
  const above = layout.header < 1 ? undefined : sheet.rows[layout.header - 1].cells
  const years = above ? yearsNamed(columns.map((c) => above[c].text)) : []
  return new Map(
    columns.map((c, n) => {
      const named = months[n]
      if (!named || !above) return [c, named]
      const own = readYearAbove(above[c].text, named.month)
      return [c, { ...named, yearAbove: own ?? (years.length > 1 ? null : undefined) }]
    }),
  )
}

/** The months' own columns whose heading names no month, nor a year when none of them does. */
export const unnamedMonths = (sheet: Sheet, layout: Layout) =>
  [...headingMonths(sheet, layout)].flatMap(([c, named]) => (named ? [] : [c]))

const dateCells = (sheet: Sheet, layout: Layout) =>
  ['@date', '@from', '@to'].flatMap((use) =>
    columnsFor(layout, use).flatMap((c) => column(sheet, layout, c)),
  )

/** The first date that reads as a day in either of two months. */
export const undecidedDate = (sheet: Sheet, layout: Layout) =>
  dateCells(sheet, layout).find(readsTwoWays)

export const datesOrder = (sheet: Sheet, layout: Layout) => dayOrder(dateCells(sheet, layout))

/** The only one of them. Not FY 2025, which can be either of two. */
const oneOf = (years: readonly string[]) =>
  years.length === 1 && /^\d/.test(years[0]) ? years[0] : null

/** The year to suggest for a file: the one it is named after, else that of the day in its name. */
export const yearInFileName = (fileName: string) =>
  oneOf(yearsInName(fileName)) ?? oneOf(yearsNamed([fileName]))

const calendarYears = (year: string) => {
  const first = Number.parseInt(year, 10)
  return year.length === 4 ? [first] : [first, first + 1]
}

/** The year that the sheet's titles, else its name or the file's name give; none when the first of
 * them to name a year names several, or when the file is named after another one: the titles may
 * say how old the emission factors are. */
export function yearInTitles(sheet: Sheet, layout: Layout, fileName: string): string | null {
  const said = [yearsNamed(titlesOf(sheet, layout)), yearsInName(sheet.name), yearsInName(fileName)]
  const year = oneOf(said.find((years) => years.length) ?? [])
  const file = oneOf(yearsInName(fileName))
  if (!year || !file) return year
  return calendarYears(year).some((y) => calendarYears(file).includes(y)) ? year : null
}

const RULES =
  /\b(?:iso|defra|desnz|beis|epa|ipcc|cea|protocol|factors?|version|standard|act|rules?)\b/i

/** Whether a title's year can be that of a standard or of the factors: "ISO 14064-1:2018". */
export const namesRules = (sheet: Sheet, layout: Layout) =>
  titlesOf(sheet, layout).some((title) => RULES.test(title) && yearsNamed([title]).length > 0)

/** The one month that the sheet's name, else its titles name. */
export function monthInTitles(sheet: Sheet, layout: Layout): number | null {
  for (const texts of [[sheet.name], titlesOf(sheet, layout)]) {
    const months = new Set(texts.map(readTitleMonth).filter((month) => month !== null))
    if (months.size) return months.size === 1 ? [...months][0] : null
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
  /** How many rows took a month, year or site that stands above them. */
  filled: number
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
  const months = [...headingMonths(sheet, layout)].map(([c, named]) => ({ column: c, named }))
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
  // Set once the sums among the rows are known.
  let above: ReadonlyMap<SheetRow, ReadonlyMap<number, Cell>> = new Map()
  const taken = new Set<SheetRow>()
  /** What the row says there, else what stands above it for its whole group. */
  const cellAt = (row: SheetRow, c: number): Cell => {
    const from = above.get(row)?.get(c)
    if (from) taken.add(row)
    return from ?? row.cells[c]
  }

  const periodUnder = (named: HeadingMonth | null, row: SheetRow): OpenPeriod => {
    if (!named) return NO_PERIOD
    if (named.ofYear !== undefined || named.month === null) {
      const at = Number(defaults.month) || undefined
      return { month: at ?? null, year: readYear(named.ofYear ?? '', at) }
    }
    const { month, year, yearAbove } = named
    if (yearColumn !== undefined) {
      return { month, year: oneYear(year, readYear(cellAt(row, yearColumn).text, month)) }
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
      : [
          {
            from: amounts,
            cells: {},
            periodsIn: (r: SheetRow) => [periodOf(r, at, cellAt, defaults)],
          },
        ]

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

  const found: SheetEntries = { entries: [], totals: [], empty: [], hidden: [], filled: 0 }
  const rows = body(sheet, layout)
  const lastRow = rows.findLast((row) => !row.hidden && row.cells.some((cell) => !isBlank(cell)))
  const sums = new Set<SheetRow>()
  const bare = new Set<SheetRow>()
  for (const row of rows) {
    if (row.hidden) {
      found.hidden.push(row.number)
      if (isSum(row)) sums.add(row)
      else count(row)
    } else if (isSum(row) || addsUp(row)) {
      sums.add(row)
      found.totals.push(row.number)
      since = { shown: new Sums(amounts), all: new Sums(amounts) }
    } else if (amounts.length && amounts.every((c) => isBlank(amount(row, c)))) bare.add(row)
    else count(row)
  }

  const places = (
    ['@site', '@year', at('@month') === undefined ? '@date' : '@month'] as const
  ).flatMap((use) => {
    const column = at(use)
    return column === undefined ? [] : [{ use, column }]
  })
  above = fromAbove(
    rows.filter((row) => !sums.has(row)),
    places,
    (row) => (row.hidden || bare.has(row) ? null : amounts.map((c) => amount(row, c).value)),
    amounts,
    defaults.order,
  )

  // The rows that an amount merged over them already stands for.
  const covered = new Set<SheetRow>()
  rows.forEach((row, n) => {
    if (row.hidden || sums.has(row)) return
    if (bare.has(row)) {
      if (!covered.has(row)) found.empty.push(row.number)
      return
    }
    for (const { from, cells, periodsIn } of partsOf(row)) {
      const last = Math.max(0, ...from.map((c) => row.cells[c].covers?.row ?? 0))
      const end = last ? rows.findIndex((r) => r.number > last) : n + 1
      const under = rows.slice(n + 1, end < 0 ? undefined : end)
      under.forEach((r) => covered.add(r))
      // What those rows say differently stays open.
      const agreed = (c: number) =>
        under.every((r) => isBlank(r.cells[c]) || r.cells[c].text === cellAt(row, c).text)
          ? cellAt(row, c)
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
  found.filled = taken.size
  return found
}

/** The cells that a month, year or site written once for a group of rows gives the rows below it. A
 * column is written that way when it has gaps and never says the same twice in a row (ADR 0041,
 * decision 11). `amountsIn` is null for a row that makes no entry. */
function fromAbove(
  rows: readonly SheetRow[],
  places: readonly { use: Place; column: number }[],
  amountsIn: (row: SheetRow) => Cell['value'][] | null,
  amounts: readonly number[],
  order: DayOrder,
): Map<SheetRow, Map<number, Cell>> {
  const given = new Map<SheetRow, Map<number, Cell>>()
  for (const { use, column: c } of places) {
    const says = (cell: Cell) => {
      const period = use === '@date' ? readDate(cell, order) : use === '@month' && readMonth(cell)
      return period ? `${period.year ?? ''}-${period.month}` : cell.text.toLowerCase()
    }
    const below: [SheetRow, Cell][] = []
    let last: Cell | undefined
    let group = new Sums(amounts)
    const once = rows.every((row) => {
      const cell = row.cells[c]
      const values = amountsIn(row)
      if (!isBlank(cell)) {
        if (last && says(last) === says(cell)) return false
        last = cell
        group = new Sums(amounts)
      } else if (values) {
        // Nothing says what the first rows belong to, so nothing is known of the others.
        if (!last) return false
        // The sum of its group so far is no row of the group.
        if (group.rows.length && group.of(values)) return true
        below.push([row, last])
      }
      if (values) group.add(row, values)
      return true
    })
    if (!once) continue
    for (const [row, cell] of below) {
      given.set(row, (given.get(row) ?? new Map<number, Cell>()).set(c, cell))
    }
  }
  return given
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
  cellAt: (row: SheetRow, column: number) => Cell,
  { year, month, order }: Pick<Defaults, 'year' | 'month' | 'order'>,
): OpenPeriod {
  const cell = (use: Place) => {
    const c = at(use)
    return c === undefined ? undefined : cellAt(row, c)
  }
  const date = cell('@date')
  const day = date && readDate(date, order)
  if (day) return day
  const [from, to] = date ? [] : [cell('@from'), cell('@to')]
  if (from || to) {
    const [first, last] = [from ?? to, to ?? from].map((c) => c && readDate(c, order))
    if (first && last) {
      // A period over two months is never divided: the person says where it goes.
      return first.year === last.year && first.month === last.month
        ? last
        : { year: last.year, month: null }
    }
  }
  const monthCell = cell('@month')
  // A date that can't be read gives way to the month beside it, not to the one for all.
  if (!monthCell && (date || from || to)) return NO_PERIOD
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
  const yearIn = (cells: Cell[]) =>
    cells.every((cell) => isBlank(cell) || readMonth(cell)?.year !== undefined)
  const headed = [...headingMonths(sheet, layout).values()]
  const hasYear = (named: HeadingMonth | null) =>
    named?.year !== undefined || named?.yearAbove !== undefined || named?.ofYear !== undefined
  const month = columnsFor(layout, '@month').at(0)
  const order = datesOrder(sheet, layout)
  const dates = dateCells(sheet, layout)
  // Where a date can't be read, the month beside it stands in, and that needs a year.
  const dated =
    has('@date', '@from', '@to') &&
    (month === undefined ||
      dates.every((cell) => readDate(cell, order === 'month' ? order : 'day')))
  return {
    site: !has('@site'),
    month:
      !has('@date', '@from', '@to', '@month') &&
      (!headed.length || headed.some((named) => named?.ofYear !== undefined)),
    year:
      !dated &&
      !has('@year') &&
      !(headed.length > 0 && headed.every(hasYear)) &&
      !(month !== undefined && yearIn(column(sheet, layout, month))),
  }
}

const usedColumns = (layouts: readonly Layout[]) =>
  new Set(layouts.flatMap(({ uses }) => uses.flatMap((use, c) => (use ? [c] : []))))

/** The sheet as one of its reads sees it, without the cells of the tables beside it: their "Total"
 * would take this read's rows for sums. An unused column belongs to the used one on its right. */
export function viewFor(sheet: Sheet, layouts: readonly Layout[], n: number): Sheet {
  const mine = usedColumns([layouts[n]])
  const others = usedColumns(layouts.filter((_, at) => at !== n))
  const theirs = Array.from({ length: sheet.width }, () => false)
  let right: boolean | undefined
  for (let c = sheet.width - 1; c >= 0; c--) {
    if (mine.has(c)) right = false
    else if (others.has(c)) right = true
    theirs[c] = right ?? false
  }
  if (!theirs.includes(true)) return sheet
  const { header } = layouts[n]
  return {
    ...sheet,
    rows: sheet.rows.map((row, at) => {
      // A lone title is about every table under it.
      const titles = at < header && new Set(row.cells.map((c) => c.text).filter(Boolean)).size < 2
      return titles ? row : { ...row, cells: row.cells.map((c, i) => (theirs[i] ? EMPTY_CELL : c)) }
    }),
  }
}

/** The layout without the number fields whose column holds words: names under "Number of persons". */
export function withoutNames(sheet: Sheet, layout: Layout, fields: readonly FormField[]): Layout {
  const named = new Set(
    amountColumns(layout, fields).flatMap(({ column: c }) => {
      const said = column(sheet, layout, c).filter((cell) => !isBlank(cell))
      return said.filter(({ text }) => !/\d/.test(text)).length * 2 > said.length ? [c] : []
    }),
  )
  if (!named.size) return layout
  return { ...layout, uses: layout.uses.map((use, c) => (named.has(c) ? '' : use)) }
}

/** The layout without a period whose cells hold no date: From and To are also the places of a trip. */
export function withoutRoutes(sheet: Sheet, layout: Layout): Layout {
  const places = layout.uses.map((use, c) => {
    if (use !== '@from' && use !== '@to') return false
    const said = column(sheet, layout, c).filter((cell) => !isBlank(cell))
    return said.length > 0 && !said.some((cell) => readDate(cell, 'day') || readDate(cell, 'month'))
  })
  if (!places.includes(true)) return layout
  return { ...layout, uses: layout.uses.map((use, c) => (places[c] ? '' : use)) }
}

/** The columns of numbers that no read takes, to list them as left out. */
export function unusedColumns(
  sheet: Sheet,
  layouts: readonly Layout[],
): { column: number; heading: string }[] {
  if (!layouts.length) return []
  const used = usedColumns(layouts)
  return Array.from({ length: sheet.width }, (_, c) => c).flatMap((c) => {
    if (used.has(c)) return []
    const cells = column(sheet, layouts[0], c).filter((cell) => !isBlank(cell))
    const numbers = cells.filter(isNumber)
    if (numbers.length * 2 < cells.length || !holdAmounts(numbers)) return []
    return [{ column: c, heading: headingOf(sheet, layouts[0], c) }]
  })
}

export const isYear = ({ text }: Cell) => /^20\d{2}$/.test(text)

/** 1, 2, 3 and so on: the rows' own numbers, begun again for each group. */
const isSerial = (cells: readonly Cell[]) =>
  cells.length > 2 &&
  cells.every(
    ({ text }, n) => text === '1' || (n > 0 && Number(text) === Number(cells[n - 1].text) + 1),
  )

/** Whether a column's numbers can be amounts: not all zeros, years or the rows' own numbers. */
export const holdAmounts = (numbers: readonly Cell[]) =>
  numbers.some(({ text }) => /[1-9]/.test(text)) && !numbers.every(isYear) && !isSerial(numbers)

const TRIPS =
  /\btrips\b|\btrip\s+count\b|\b(?:nos?|number|count|qty)\b[\s.]*(?:of\s+)?(?:trips?|vehicles?|trucks?|loads?|containers?|shipments?|consignments?|deliver(?:y|ies))\b/i

const PER_TRIP = /(?:\/|\b(?:per|each|one)\b)\s*trip\b/i

/** Whether a column counts trips. "Trip #" can also number them, and then no two are alike. */
function countsTrips(sheet: Sheet, layout: Layout, at: number): boolean {
  const heading = headingOf(sheet, layout, at)
  const counted = TRIPS.test(heading)
  if (!counted && (!/\btrip\b/i.test(heading) || PER_TRIP.test(heading))) return false
  const numbers = column(sheet, layout, at).filter(isNumber)
  return (
    numbers.some(({ text }) => Number(text) > 1) &&
    (counted || new Set(numbers.map(({ text }) => text)).size < numbers.length)
  )
}

/** The heading of a freight distance that can be one trip's or all of them together: it says total,
 * or a number of trips stands beside it. */
export function tripsAsked(
  sheet: Sheet,
  layout: Layout,
  fields: readonly FormField[],
): string | null {
  if (!fields.some((f) => f.id.endsWith('no_of_tonne'))) return null
  const at = layout.uses.findIndex((use) => use.endsWith('travel'))
  if (at < 0) return null
  const heading = headingOf(sheet, layout, at)
  if (PER_TRIP.test(heading)) return null
  const isAsked =
    /\btotal\b/i.test(heading) ||
    layout.uses.some((_, c) => c !== at && countsTrips(sheet, layout, c))
  return isAsked ? heading || (fields.find((f) => f.id === layout.uses[at])?.label ?? '') : null
}
