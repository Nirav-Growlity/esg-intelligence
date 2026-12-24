/** A sheet's entries as rows of the bulk import grid, and the words that need a person: those
 * that name no option of their list, and answers the sheet does not give (ADR 0040). */
import { applyTravelRule, cellOptions, gridConfig, namedOption, periodFields } from '@/lib/ghg/bulk'
import {
  asText,
  type FormConfig,
  type FormField,
  isRequired,
  isVisible,
  type Option,
  resolveDependsOn,
  type Values,
} from '@/lib/ghg/form-engine'

import { beginsTotal } from './cells'
import type { Layout, SheetEntry } from './layout'
import { isUnitField } from './units'

export const SITE = 'site'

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
  /** The file's rows that wait for it. */
  rows: Set<number>
  /** The years of those rows. A list can hold other options in another year. */
  years: Set<number>
}

/** The person's and Claude's answers by word; `null` when nothing fits. */
export type Choices = ReadonlyMap<string, string | null>

interface BuiltRow {
  /** Its number in the file. */
  row: number
  values: Values
}

interface Built {
  /** By year, in the file's order. */
  rows: Map<number, BuiltRow[]>
  words: Word[]
  /** The file's rows of a year that has no form. */
  formless: number[]
}

interface Source {
  text: string
  from?: Word['from']
}

const asksCountry = (field: FormField) => /country/i.test(field.label ?? field.id)

/** The option a text names, when it names only one: a small car stands under every fuel. */
function onlyNamed(options: readonly Option[], text: string): Option | undefined {
  const named = options.filter((option) => namedOption([option], text))
  return new Set(named.map((option) => option.value)).size === 1 ? named[0] : undefined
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

export function buildRows({
  entries,
  grids,
  layout,
  sites,
  siteId,
  methodology,
  choices,
}: {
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

  for (const entry of entries) {
    // A row without a year is put right in the grid, so it joins the latest one.
    const year = entry.year ?? Math.max(...years)
    const grid = grids.get(year)
    if (!grid) {
      formless.add(entry.row)
      continue
    }
    let asked: Word[] = []
    const lookUp = (
      field: FormField,
      options: Option[],
      source: Source,
      of: string,
      guess: () => string | null = () => null,
    ): string | null => {
      const named = source.text ? onlyNamed(options, source.text)?.value : undefined
      // A cell that names its option needs nobody.
      if (named !== undefined && !source.from) return named
      // Diesel and LPG may each lack a unit of their own, but a word means one thing.
      const key = JSON.stringify([
        field.id,
        plain(source.text),
        // Where only one unit can be meant, it is one question for them all.
        source.text || options.length === 1 ? '' : of,
        options.map((o) => o.value),
      ])
      const chosen = choices.get(key)
      const value = chosen === undefined ? (named ?? guess()) : chosen
      asked.push({
        key,
        field,
        ...source,
        of,
        options,
        value,
        rows: new Set([entry.row]),
        years: new Set([year]),
      })
      return value
    }
    const fields = grid.fields.filter((f) => ![SITE, 'year', 'month'].includes(f.id))
    const site =
      entry.site === undefined
        ? siteId || null
        : entry.site &&
          lookUp(grid.fields[0], siteOptions, { text: entry.site }, '', () =>
            likelySite(sites, entry.site ?? ''),
          )
    const start: Values = {
      ...Object.fromEntries(grid.fields.map((f) => [f.id, null])),
      ...(methodology ? { methodology } : {}),
      [SITE]: site,
      year: entry.year === null ? null : String(entry.year),
      month: entry.month === null ? null : String(entry.month),
    }
    // The lists wait for a month; which one makes no difference to them.
    const listed: Values = { ...start, month: start.month ?? '1' }
    const country = sites.find((s) => s.id === site)?.country ?? ''

    const answer = (field: FormField, row: Values): unknown => {
      const cell =
        entry.cells[field.id] ?? (field.id === 'travel' ? entry.cells.consumption : undefined)
      if (field.type === 'number') return cell?.value ?? null
      const text = cell?.text ?? ''
      if (field.type !== 'select') return text || null
      const options = cellOptions(grid, field, row, year)
      if (!options.length) return null
      const printed = layout.printed[field.id]
      const source: Source = text
        ? { text }
        : printed
          ? { text: printed, from: 'heading' }
          : country && (namedOption(options, country) || asksCountry(field))
            ? { text: country, from: 'site' }
            : { text: '' }
      if (!source.text) {
        // As the entry form does with a list of one. A unit is shown: the sheet's amounts may be
        // in another.
        if (options.length === 1 && !isUnitField(field.id)) return options[0].value
        if (options.length > 1 && !isRequired(grid, field, row, year)) return null
      }
      const parents = resolveDependsOn(field.options?.dependsOn ?? [], row)
      const of = parents
        .map((id) => optionLabel(grid, id, row, year))
        .filter(Boolean)
        .join(', ')
      const value = lookUp(field, options, source, of, () =>
        source.text ? null : options.length === 1 ? asText(options[0].value) : null,
      )
      // The grid points out a text that is no option. It doesn't check a factor's source.
      const checked = field.options?.resolver !== 'getAvailableSources'
      return value ?? (text && checked ? text : null)
    }

    // A field can wait for one that stands after it in the form.
    let row = listed
    const ofSite = asked
    for (let pass = 0; pass < 3; pass++) {
      const before = JSON.stringify(row)
      asked = [...ofSite]
      for (const field of fields) {
        const value = isVisible(grid, field, row, year) ? answer(field, row) : null
        row = { ...row, [field.id]: value }
      }
      if (JSON.stringify(row) === before) break
    }
    // Kept in the row for the flight's distance; the grid has no column for them.
    for (const id of ['origin_airport', 'destination_airport']) {
      const code = entry.cells[id]?.text
      if (code) row = { ...row, [id]: code.toUpperCase() }
    }
    rows
      .get(year)
      ?.push({ row: entry.row, values: applyTravelRule({ ...row, month: start.month }) })
    for (const word of asked) {
      const known = words.get(word.key)
      if (!known) words.set(word.key, word)
      else {
        known.rows.add(entry.row)
        known.years.add(year)
        if (known.of !== word.of) known.of = ''
      }
    }
  }
  return { rows, words: [...words.values()], formless: [...formless] }
}

function optionLabel(grid: FormConfig, id: string, row: Values, year: number): string {
  const field = grid.fields.find((f) => f.id === id)
  const value = row[id]
  if (field?.type !== 'select' || !value) return ''
  return cellOptions(grid, field, row, year).find((o) => o.value === value)?.label ?? ''
}
