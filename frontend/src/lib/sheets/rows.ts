/** A sheet's entries as rows of the bulk import grid, and the words that stand for their answers:
 * those that name no option of their list, and answers the sheet does not give (ADRs 0040 and
 * 0041). Amounts are converted here and nowhere else. */
import { applyTravelRule, cellOptions, gridConfig, namedOption, periodFields } from '@/lib/ghg/bulk'
import {
  type FormConfig,
  type FormField,
  isRequired,
  isVisible,
  type Option,
  resolveDependsOn,
  type Values,
} from '@/lib/ghg/form-engine'

import { beginsTotal, isBlank } from './cells'
import type { Sheet } from './file'
import { headingUnits, type Layout, type SheetEntry, unitFieldOf, writtenUnits } from './layout'
import {
  isResult,
  isUnitField,
  movePoint,
  sameMeasure,
  saysUnit,
  shift,
  unitNamed,
  WEIGHT,
} from './units'

export const SITE = 'site'
/** An answer whose rows make no entry. */
export const LEAVE_OUT = '@leave_out'

export interface SheetSite {
  id: string
  name: string
  /** Its English name, as the forms' lists have it. */
  country: string
}

/** The columns every row of a sheet carries before the form's own. */
export function sheetGrid(
  form: FormConfig,
  sites: readonly SheetSite[],
  year: number,
  labels: { site: string; year: string; month: string },
  methodology?: string,
): FormConfig {
  const site: FormField = {
    id: SITE,
    type: 'select',
    label: labels.site,
    options: { static: sites.map((s) => ({ value: s.id, label: s.name })) },
    validation: { required: true },
  }
  const grid = gridConfig(form, [site, ...periodFields(year, labels)], methodology)
  return { ...grid, fields: grid.fields.map(withDistance) }
}

/** The entry form hides a flight's distance and fills it from the airports. A sheet can bring its
 * own, and a flight without one would pass every check and save as no emission. */
const withDistance = (field: FormField): FormField =>
  field.type === 'number' && field.visibility?.resolver === 'isEditingHistoricalEntry'
    ? {
        ...field,
        visibility: { ...field.visibility, resolver: undefined },
        validation: { ...field.validation, required: true },
      }
    : field

export interface Word {
  key: string
  field: FormField
  /** As the sheet writes it; empty when the sheet says nothing. */
  text: string
  /** The one answer before it that its list depends on ("Diesel" for a unit). */
  of: string
  options: Option[]
  /** Where the text comes from when it is no cell of the row. */
  from?: 'heading' | 'site'
  /** The option it stands for: chosen, suggested, or named by the text itself. */
  value: string | null
  /** Nobody needs to look at it: the text says it, or the answer was certain. */
  sure: boolean
  /** The file's rows that wait for it. */
  rows: Set<number>
  /** The years of those rows. A list can hold other options in another year. */
  years: Set<number>
}

export interface Choice {
  /** An option's value, `LEAVE_OUT`, or `null` when nothing fits. */
  value: string | null
  sure: boolean
}

/** The person's, the remembered and Claude's answers by word. */
export type Choices = ReadonlyMap<string, Choice>

export interface BuiltRow {
  /** The rows of the file it stands for. */
  rows: number[]
  values: Values
}

interface Built {
  /** By year, in the file's order. */
  rows: Map<number, BuiltRow[]>
  words: Word[]
  /** The file's rows of a year that has no form. */
  formless: number[]
  /** The rows answered with "leave out". */
  skipped: number[]
}

interface Source {
  text: string
  from?: Word['from']
}

/** What is the same for all rows with the same period, site and list answers. */
interface Pattern {
  /** Everything but the amounts and texts. */
  values: Values
  /** The number fields that show, and what their amounts need. */
  numbers: { id: string; by: number | null; unit: string }[]
  texts: string[]
  words: Word[]
  leftOut: boolean
}

export const asksCountry = (field: FormField) => /country/i.test(field.label ?? field.id)

/** The option a text names, when it names only one: a small car stands under every fuel. */
function onlyNamed(options: readonly Option[], text: string): string | undefined {
  const named = options.filter((option) => namedOption([option], text))
  return new Set(named.map((option) => option.value)).size === 1 ? named[0].value : undefined
}

/** A list of hundreds is looked through once for each word, however many rows and passes ask. */
function listReader() {
  const lists = new WeakMap<readonly Option[], { key: string; named: Map<string, string> }>()
  return (options: readonly Option[], text: string) => {
    const list = lists.get(options) ?? {
      key: JSON.stringify(options.map((o) => o.value)),
      named: new Map<string, string>(),
    }
    lists.set(options, list)
    if (text && !list.named.has(text)) list.named.set(text, onlyNamed(options, text) ?? '')
    return { key: list.key, named: list.named.get(text) || undefined }
  }
}

const plain = (text: string) => text.trim().toLowerCase().replace(/\s+/g, ' ')

/** The one site whose name holds the text, or the other way round. */
export function likelySite(sites: readonly SheetSite[], text: string): string | null {
  const wanted = plain(text)
  // Total Pune is not Pune.
  if (wanted.length < 3 || beginsTotal(wanted)) return null
  const alike = sites.filter(({ name }) => {
    const known = plain(name)
    return known.includes(wanted) || (known.length > 2 && wanted.includes(known))
  })
  return alike.length === 1 ? alike[0].id : null
}

// A few unknown names are sites that nobody has set up yet.
const MOST_PLACES = 5

/** A column of more places than there are sites, none of them a site, is about something else. */
export function withoutPlaces(sheet: Sheet, layout: Layout, sites: readonly SheetSite[]): Layout {
  const at = layout.uses.indexOf('@site')
  if (at < 0) return layout
  const cells = sheet.rows.slice(layout.header + 1).map((row) => row.cells[at])
  const named = new Set(cells.flatMap((cell) => (isBlank(cell) ? [] : [cell.text.toLowerCase()])))
  const strange =
    named.size > Math.max(sites.length, MOST_PLACES) &&
    ![...named].some((text) => likelySite(sites, text))
  if (!strange) return layout
  return { ...layout, uses: layout.uses.map((use) => (use === '@site' ? '' : use)) }
}

const OPEN: Choice = { value: null, sure: false }
const isPerPassenger = ({ label }: Option) => /passenger/i.test(label)

/** The option in the sheet's own unit, else, where the amounts can be converted, the one the
 * shortest exact step away. */
function unitOption(options: readonly Option[], text: string, converts: boolean): Choice {
  // The distance is a passenger's when nothing says how many shared it.
  if (options.every(isPerPassenger) && saysUnit(text, 'km')) {
    return { value: options[0].value, sure: false }
  }
  const steps = options.flatMap((option) => {
    const by = isPerPassenger(option) ? null : shift(text, option.label)
    return by === null ? [] : [{ value: option.value, by: Math.abs(by) }]
  })
  const shortest = Math.min(...steps.map(({ by }) => by))
  const nearest = steps.filter(({ by }) => by === shortest)
  if (!nearest.length || (shortest > 0 && !converts)) return OPEN
  if (nearest.length === 1) return { value: nearest[0].value, sure: true }
  // kWh by net or by gross calorific value: which of them is meant is a question of words.
  return shortest === 0 ? OPEN : { value: nearest[0].value, sure: false }
}

/** How many places the decimal point moves; null when the units are of one kind and no exact step
 * leads from one to the other. */
const stepTo = (written: string, wanted: string): number | null =>
  shift(written, wanted) ??
  (sameMeasure(written, wanted) && !saysUnit(wanted, unitNamed([written]) ?? written) ? null : 0)

// Of the numbers beside a unit's list, the ones that are written in that unit.
const IN_UNIT = /consum|quantity|volume|travel/
const PER_UNIT = /factor|pcf|(?:^|_)ef(?:_|$)/

export function buildRows({
  sheet,
  fields,
  entries,
  grids,
  layout,
  sites,
  siteId,
  methodology,
  choices,
}: {
  sheet: Sheet
  /** The form's fields a sheet can fill (`sheetFields`). */
  fields: readonly FormField[]
  entries: readonly SheetEntry[]
  /** The grid of each year. */
  grids: ReadonlyMap<number, FormConfig>
  layout: Layout
  sites: readonly SheetSite[]
  /** For a sheet without a site column. */
  siteId: string
  methodology?: string
  choices: Choices
}): Built {
  const words = new Map<string, Word>()
  const years = [...grids.keys()]
  const siteOptions = sites.map((s) => ({ value: s.id, label: s.name }))
  const rows = new Map<number, BuiltRow[]>(years.map((year) => [year, []]))
  const formless = new Set<number>()
  const skipped = new Set<number>()

  const readList = listReader()
  const fills = (id: string) => layout.uses.includes(id) || layout.monthAmountsFill === id
  const written = writtenUnits(sheet, layout, fields)
  const headed = headingUnits(sheet, layout, fields)
  // An amount in another unit would no longer fit the factor per unit that stands beside it.
  const rated = fields.some(({ id }) => PER_UNIT.test(id) && fills(id))
  const inUnit = new Map(
    fields.flatMap((field) => {
      const list = field.type === 'number' && IN_UNIT.test(field.id) && unitFieldOf(field, fields)
      return list ? [[field.id, list] as const] : []
    }),
  )
  const converted = new Set([...inUnit].flatMap(([id, list]) => (fills(id) ? [list] : [])))
  /** By the unit's list the unit in the heading of the amounts themselves, where they agree. */
  const ownUnits = new Map(
    [...converted].flatMap((list) => {
      const units = [...inUnit].flatMap(([id, of]) => (of === list && headed.get(id)) || [])
      return units.length && units.every((unit) => saysUnit(unit, units[0]))
        ? [[list, units[0]] as const]
        : []
    }),
  )
  /** By the unit's list the weight that a freight read fills. */
  const weights = new Map(
    fields.flatMap(({ id }) =>
      WEIGHT.test(id) && fills(id) ? [[id.replace(WEIGHT, 'unit'), id] as const] : [],
    ),
  )

  const patternOf = (entry: SheetEntry, year: number, grid: FormConfig): Pattern => {
    let asked: Word[] = []
    const said = (id: string) => {
      const cell = entry.cells[id]
      return cell && !isBlank(cell) ? cell.text : ''
    }
    // A GHG Protocol category can take emissions; no DEFRA question does.
    const isEmission = (text: string) => !methodology && isResult(text)
    const lookUp = (
      field: FormField,
      options: Option[],
      source: Source,
      of: string,
      guess: Choice,
    ): string | null => {
      const { key: list, named: listed } = readList(options, source.text)
      const result = isUnitField(field.id) && isEmission(source.text)
      const named = result ? undefined : listed
      // A cell that names its option needs nobody.
      if (named !== undefined && !source.from) return named
      // Diesel and LPG may each lack a unit of their own, but a word means one thing.
      const key = JSON.stringify([
        field.id,
        plain(source.text),
        // Where only one unit can be meant, it is one question for them all.
        source.text || options.length === 1 ? '' : of,
        list,
      ])
      const choice =
        choices.get(key) ??
        (result
          ? { value: LEAVE_OUT, sure: true }
          : named === undefined
            ? guess
            : { value: named, sure: true })
      asked.push({
        key,
        field,
        ...source,
        of,
        options,
        ...choice,
        rows: new Set(),
        years: new Set([year]),
      })
      return choice.value === LEAVE_OUT ? null : choice.value
    }
    const site =
      entry.site === undefined
        ? siteId || null
        : entry.site &&
          lookUp(grid.fields[0], siteOptions, { text: entry.site }, '', {
            value: likelySite(sites, entry.site),
            sure: false,
          })
    const start: Values = {
      ...Object.fromEntries(grid.fields.map((f) => [f.id, null])),
      ...(methodology ? { methodology } : {}),
      [SITE]: site,
      year: entry.year === null ? null : String(entry.year),
      month: entry.month === null ? null : String(entry.month),
    }
    const country =
      sites.find((s) => s.id === site)?.country ??
      // The site can be open where the country is not.
      (new Set(sites.map((s) => s.country)).size === 1 ? sites[0].country : '')
    /** The unit that each unit list was answered from. */
    const units = new Map<string, string>()

    const sourceOf = (field: FormField, options: Option[]): Source => {
      const text = said(field.id)
      // Quantity, UoM, Qty (kg): the column of units is about the other amount.
      const own = ownUnits.get(field.id)
      if (own && !saysUnit(text, own)) return { text: own, from: 'heading' }
      if (text) return { text }
      const printed =
        layout.printed[field.id] ||
        // The form's label for a flight's distance names the unit, so its list was not looked for.
        (options.every(isPerPassenger) && isUnitField(field.id)
          ? written.get(field.id.replace(/unit$/, 'travel'))?.written
          : '')
      if (printed) return { text: printed, from: 'heading' }
      return country && (namedOption(options, country) || asksCountry(field))
        ? { text: country, from: 'site' }
        : { text: '' }
    }

    const answer = (field: FormField, row: Values): string | null => {
      const options = cellOptions(grid, field, row, year)
      if (!options.length) return null
      let source = sourceOf(field, options)
      if (weights.has(field.id)) {
        const far = [source, { text: layout.printed[field.id] ?? '', from: 'heading' as const }]
          // The weight's own unit says nothing of the distance.
          .find(({ text }) => sameMeasure(text, 'km'))
        const byWeight = options.find((o) => /tonne/i.test(o.label) && /km/i.test(o.label))
        if (byWeight && !(far && saysUnit(far.text, 'mi'))) return byWeight.value
        source = far ?? { text: '' }
      }
      units.set(field.id, source.text)
      if (!source.text) {
        // As the entry form does with a list of one. A unit is asked for: the sheet's amounts may
        // be in another.
        if (options.length === 1 && !isUnitField(field.id)) return options[0].value
        if (options.length > 1 && !isRequired(grid, field, row, year)) return null
      }
      const of = resolveDependsOn(field.options?.dependsOn ?? [], row)
        .map((id) => optionLabel(grid, id, row, year))
        .filter(Boolean)
        .join(', ')
      const ofFactor = field.options?.resolver === 'getAvailableSources'
      const guess = isUnitField(field.id)
        ? source.text
          ? unitOption(options, source.text, converted.has(field.id) && !rated)
          : OPEN
        : ofFactor && !source.text
          ? { value: options[0].value, sure: false }
          : OPEN
      const value = lookUp(field, options, source, of, guess)
      // The grid points out a text that is no option. It doesn't check a factor's source.
      return value ?? (ofFactor || source.from ? null : source.text || null)
    }

    const conversion = (field: FormField, row: Values): { by: number | null; unit: string } => {
      const own = written.get(field.id)
      const list = WEIGHT.test(field.id) ? field.id.replace(WEIGHT, 'unit') : inUnit.get(field.id)
      if (WEIGHT.test(field.id) && list) {
        const wanted = field.label ?? ''
        const heading = headed.get(field.id) ?? ''
        // 40 pieces or 40 litres are no weight.
        if (!sameMeasure(heading, wanted) && said(list) && !sameMeasure(said(list), wanted)) {
          return { by: null, unit: said(list) }
        }
        const beside = [
          heading,
          said(list),
          own?.written ?? '',
          layout.printed[list] ?? '',
          layout.printed[field.id] ?? '',
        ]
        const unit = beside.find((text) => sameMeasure(text, wanted)) ?? ''
        return { by: unit ? stepTo(unit, wanted) : 0, unit }
      }
      if (own) return { by: own.by, unit: own.written }
      const unit = (list && units.get(list)) ?? ''
      const chosen = list ? optionLabel(grid, list, row, year) : ''
      const by = unit && chosen ? stepTo(unit, chosen) : 0
      return { by: rated && by ? null : by, unit }
    }

    const own = grid.fields.filter((f) => ![SITE, 'year', 'month'].includes(f.id))
    // The lists wait for a month; which one makes no difference to them.
    let row: Values = { ...start, month: start.month ?? '1' }
    const ofSite = asked
    // A field can wait for one that stands after it in the form.
    for (let pass = 0; pass < 3; pass++) {
      const before = JSON.stringify(row)
      asked = [...ofSite]
      for (const field of own) {
        if (field.type !== 'select') continue
        const value = isVisible(grid, field, row, year) ? answer(field, row) : null
        row = { ...row, [field.id]: value }
      }
      if (JSON.stringify(row) === before) break
    }
    // An emission result makes no entry, though its fuel, and so the list of units, is still open.
    for (const field of own) {
      const text = field.type === 'select' && isUnitField(field.id) ? said(field.id) : ''
      if (isEmission(text) && !cellOptions(grid, field, row, year).length) {
        lookUp(field, [], { text }, '', OPEN)
      }
    }
    const out = asked.filter(({ value }) => value === LEAVE_OUT)
    const shown = own.filter((f) => f.type !== 'select' && isVisible(grid, f, row, year))
    return {
      values: { ...row, month: start.month },
      numbers: shown
        .filter((f) => f.type === 'number')
        .map((f) => ({ id: f.id, ...conversion(f, row) })),
      texts: shown.filter((f) => f.type !== 'number').map((f) => f.id),
      // A row that is left out needs no other answer.
      words: (out.length ? out : asked).map((word) => {
        const known = words.get(word.key)
        if (!known) {
          words.set(word.key, word)
          return word
        }
        known.years.add(year)
        if (known.of !== word.of) known.of = ''
        return known
      }),
      leftOut: out.length > 0,
    }
  }

  const listed = fields.filter((f) => f.type === 'select').map((f) => f.id)
  const patterns = new Map<string, Pattern>()
  for (const entry of entries) {
    const { cells } = entry
    // A row without a year is put right in the grid, so it joins the latest one.
    const year = entry.year ?? Math.max(...years)
    const grid = grids.get(year)
    if (!grid) {
      formless.add(entry.row)
      continue
    }
    // Neither the lists nor what shows depend on an amount or a text.
    const alike = JSON.stringify([
      entry.year,
      entry.month,
      entry.site === undefined ? 0 : entry.site,
      ...listed.map((id) => cells[id]?.text),
    ])
    const pattern = patterns.get(alike) ?? patternOf(entry, year, grid)
    patterns.set(alike, pattern)
    for (const word of pattern.words) word.rows.add(entry.row)
    if (pattern.leftOut) {
      skipped.add(entry.row)
      continue
    }
    const values = { ...pattern.values }
    for (const { id, by, unit } of pattern.numbers) {
      const cell = cells[id] ?? (id === 'travel' ? cells.consumption : undefined)
      const amount = cell?.value ?? null
      values[id] =
        typeof amount !== 'number' || by === 0
          ? amount
          : by === null
            ? // No number, so the grid points it out.
              `${cell?.text ?? ''} ${unit}`
            : movePoint(amount, by)
    }
    for (const id of pattern.texts) {
      const cell = cells[id]
      values[id] = cell && !isBlank(cell) ? cell.text : null
    }
    // Kept in the row for the flight's distance; the grid has no column for them.
    for (const id of ['origin_airport', 'destination_airport']) {
      const code = cells[id]?.text
      if (code) values[id] = code.toUpperCase()
    }
    rows.get(year)?.push({ rows: [entry.row], values: applyTravelRule(values) })
  }
  return {
    rows,
    words: [...words.values()],
    formless: [...formless],
    skipped: [...skipped],
  }
}

function optionLabel(grid: FormConfig, id: string, row: Values, year: number): string {
  const field = grid.fields.find((f) => f.id === id)
  const value = row[id]
  if (field?.type !== 'select' || !value) return ''
  return cellOptions(grid, field, row, year).find((o) => o.value === value)?.label ?? ''
}
