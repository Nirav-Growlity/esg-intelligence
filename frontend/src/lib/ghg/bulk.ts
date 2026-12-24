/** The bulk import grid's rules (BulkImportGrid.tsx, bulk-import-utils.ts): which fields are
 * columns, how typed, pasted and uploaded cells become values, and how a row is checked. */
import { calendarNow } from '@/lib/period'

import {
  asText,
  fieldOptions,
  type FormConfig,
  type FormField,
  isVisible,
  MONTH_TO_NUMBER,
  type Option,
  resetsFor,
  validate,
  type Values,
} from './form-engine'
import { forMethodology } from './protocol'
import { isProtocol } from './questions'

const SHORT_MONTHS = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
]

export const BATCH_SIZE = 50

/** Every field but hidden ones, widgets, calculated, disabled and `hideInExcel` fields
 * (BulkImportGrid.tsx:1856). File fields are left out too: bulk rows carry no file. */
export function importFields(config: FormConfig): FormField[] {
  return config.fields.filter(
    (f) =>
      f.type !== 'hidden' &&
      f.type !== 'widget' &&
      f.type !== 'file' &&
      !f.hideInExcel &&
      !f.calculate &&
      !f.disabled,
  )
}

/** Year (the page's) and Month (up to this month in the current year) lead every row. */
export function periodFields(
  year: number,
  labels: { year: string; month: string },
  now = calendarNow(),
): FormField[] {
  const months = year >= now.year ? now.month : 12
  return [
    {
      id: 'year',
      type: 'select',
      label: labels.year,
      options: { static: [{ value: String(year), label: String(year) }] },
      validation: { required: true },
    },
    {
      id: 'month',
      type: 'select',
      label: labels.month,
      options: {
        static: SHORT_MONTHS.slice(0, months).map((label, i) => ({ value: String(i + 1), label })),
      },
      validation: { required: true },
    },
  ]
}

/** The grid's form: period fields first, then the import fields; a methodology keeps only its
 * own fields (BulkImportGrid.tsx:1856-1869). */
export function gridConfig(
  config: FormConfig,
  period: FormField[],
  methodology?: string,
): FormConfig {
  const fields = importFields(config).filter((f) => !methodology || forMethodology(f, methodology))
  return { ...config, fields: [...period, ...fields] }
}

/** A category's rows carry no Year and Month columns; they take the page's period
 * (BulkImportGrid.tsx:809-860). */
export const hasPeriodColumns = (code: string) => !isProtocol(code)

/** A cell's options: the month list waits for a year and the first list for a month. */
export function cellOptions(
  config: FormConfig,
  field: FormField,
  row: Values,
  year: number,
): Option[] {
  if (field.id === 'month' && !row.year) return []
  if ((field.id === 'type' || field.id === 'country') && !row.month) return []
  return fieldOptions(config, field, row, year)
}

/** The option a text names, ignoring case: value, label, "label (group)", "group - label" or
 * "label - group". */
export function namedOption(options: readonly Option[], raw: string): Option | undefined {
  const target = raw.trim().toLowerCase()
  return options.find((o) => {
    const value = asText(o.value).toLowerCase()
    const label = asText(o.label).toLowerCase()
    if (value === target || label === target) return true
    const group = o.group?.trim().toLowerCase()
    return (
      Boolean(group) &&
      (target === `${label} (${group})` ||
        target === `${group} - ${label}` ||
        target === `${label} - ${group}`)
    )
  })
}

/** A typed, pasted or uploaded select text to the value it names, then by month names; anything
 * else stays as typed and validation flags it. A passenger unit is always `passenger_km`. */
export function matchOption(field: FormField, options: Option[], raw: string): string {
  const target = raw.trim().toLowerCase()
  let match = namedOption(options, raw)
  if (!match && (field.id === 'month' || field.label?.toLowerCase() === 'month')) {
    const n = MONTH_TO_NUMBER[target]
    if (n) {
      const short = SHORT_MONTHS[Number(n) - 1].toLowerCase()
      match = options.find((o) => {
        const value = asText(o.value).trim().toLowerCase()
        return value === n || asText(o.label).trim().toLowerCase() === short || value === short
      })
    }
  }
  const value = match ? match.value : raw
  return field.id === 'unit' && value.toLowerCase().includes('passenger') ? 'passenger_km' : value
}

/** Spreadsheet numbers: thousands commas dropped; anything not finite is empty. */
export function parseNumber(value: unknown): number | null {
  if (typeof value === 'number') return Number.isFinite(value) ? value : null
  if (typeof value !== 'string') return null
  const normalized = value.replace(/,/g, '').trim()
  if (!normalized) return null
  const n = Number(normalized)
  return Number.isFinite(n) ? n : null
}

/** A period cell: "Mar 2026", "March-26", "3/2026"; a two-digit year gets "20" in front. */
export function parsePeriod(value: string): { month: string; year: string } | null {
  const text = value.trim()
  const named = /^([a-zA-Z]+)[^0-9]*(\d{2,4})$/.exec(text)
  if (named) {
    const month = MONTH_TO_NUMBER[named[1].toLowerCase()]
    if (!month) return null
    return { month, year: named[2].length === 2 ? `20${named[2]}` : named[2] }
  }
  const numeric = /^(\d{1,2})[^0-9]+(\d{2,4})$/.exec(text)
  if (numeric) {
    const month = Number.parseInt(numeric[1], 10)
    if (month < 1 || month > 12) return null
    return { month: String(month), year: numeric[2].length === 2 ? `20${numeric[2]}` : numeric[2] }
  }
  return null
}

/** Rows with both distances: a passenger-km row keeps the value in `travel`, any other unit
 * in `consumption` (BulkImportGrid.tsx:1688-1717). */
export function applyTravelRule(row: Values): Values {
  if (!('consumption' in row) || !('travel' in row)) return row
  const next = { ...row }
  const unit = asText(next.unit ?? '').toLowerCase()
  if (unit.includes('passenger')) {
    if (next.travel === null || next.travel === undefined) next.travel = next.consumption
    next.consumption = null
  } else {
    if (next.consumption === null || next.consumption === undefined) next.consumption = next.travel
    next.travel = null
  }
  return next
}

/** Rows with both airports and no distance get the rounded airport distance, when above 0,
 * in `travel` and `consumption` (BulkImportGrid.tsx:1788-1811). */
export async function applyAirportDistance(
  row: Values,
  distance: (origin: string, destination: string) => Promise<number | null>,
): Promise<Values> {
  const origin = row.origin_airport || row.air_origin
  const destination = row.destination_airport || row.air_destination
  if (
    !origin ||
    !destination ||
    (row.travel !== null && row.travel !== undefined && row.travel !== 0)
  ) {
    return row
  }
  const km = await distance(
    asText(origin).trim().toUpperCase(),
    asText(destination).trim().toUpperCase(),
  )
  if (km === null || !(km > 0)) return row
  return { ...row, travel: Math.round(km), consumption: Math.round(km) }
}

/** The airport columns an uploaded sheet is read for, though the template leaves them out
 * (BulkImportGrid.tsx:1541-1542). */
export function airportColumns(form: FormConfig): FormField[] {
  return form.fields.filter((f) => f.id === 'origin_airport' || f.id === 'destination_airport')
}

/** The page year, or the row's own once it has one; factors are looked up by it. */
export const rowYear = (row: Values, year: number) => Number(row.year) || year

/** A row is empty when no field holds a value. */
export function isRowEmpty(fields: FormField[], row: Values): boolean {
  return fields.every((f) => {
    const value = row[f.id]
    return value === null || value === undefined || asText(value).trim() === ''
  })
}

/** A cell's text after a change: resets, then fields now hidden cleared until nothing moves. */
export function setCell(
  config: FormConfig,
  row: Values,
  field: FormField,
  value: unknown,
  year: number,
): Values {
  let next: Values = { ...row, [field.id]: value, ...resetsFor(config, field.id) }
  for (let pass = 0; pass < config.fields.length; pass++) {
    let changed = false
    for (const f of config.fields) {
      const held = next[f.id]
      if (held === null || held === undefined) continue
      if (!isVisible(config, f, next, year)) {
        next = { ...next, [f.id]: null }
        changed = true
      }
    }
    if (!changed) break
  }
  return next
}

/** The value a typed or pasted cell text stands for. */
export function cellValue(
  config: FormConfig,
  field: FormField,
  row: Values,
  raw: string,
  year: number,
): unknown {
  if (raw.trim() === '') return null
  if (field.type === 'select') {
    if (/n\/a|fill previous/i.test(raw)) return null
    return matchOption(field, cellOptions(config, field, row, year), raw)
  }
  if (field.type === 'number') return parseNumber(raw)
  return raw
}

/** The row's messages on its visible columns. */
export function rowErrors(config: FormConfig, row: Values, year: number): Record<string, string> {
  const shown = new Set(config.fields.map((f) => f.id))
  return Object.fromEntries(
    Object.entries(validate(config, row, year, { bulk: true })).filter(([id]) => shown.has(id)),
  )
}

/** Header text: the label, starred when the field has any `required` rule. */
export function headerText(field: FormField): string {
  const label = field.label || field.id
  return field.validation?.required ? `${label} *` : label
}

/** Uploaded sheet rows to grid rows: row 1 holds the headers, matched to fields by label
 * (with or without " *", ignoring case), each column used once; blank rows are skipped.
 * `extra` fields are read from the sheet without being grid columns. */
export function rowsFromSheet(
  config: FormConfig,
  matrix: unknown[][],
  year: number,
  extra: FormField[] = [],
): Values[] {
  const fields = [
    ...config.fields,
    ...extra.filter((f) => !config.fields.some((g) => g.id === f.id)),
  ]
  const [headers = [], ...body] = matrix
  const keys = headers.map((h) =>
    asText(h ?? '')
      .trim()
      .toLowerCase(),
  )
  const used = new Set<number>()
  const columns: { field: FormField; index: number }[] = []
  for (const field of fields) {
    const label = (field.label || field.id).trim().toLowerCase()
    const index = keys.findIndex((k, i) => !used.has(i) && (k === label || k === `${label} *`))
    if (index === -1) continue
    used.add(index)
    columns.push({ field, index })
  }
  const rows: Values[] = []
  for (const cells of body) {
    const present = columns.filter(({ index }) => {
      const cell = cells[index]
      return cell !== null && cell !== undefined && asText(cell).trim() !== ''
    })
    if (!present.length) continue
    let row: Values = Object.fromEntries(fields.map((f) => [f.id, null]))
    for (const { field, index } of columns) {
      const cell = cells[index]
      if (cell === null || cell === undefined || asText(cell).trim() === '') continue
      const raw = asText(cell)
      if (field.id === 'month') {
        const period = parsePeriod(raw)
        if (period) {
          row = { ...row, month: period.month, year: row.year ?? period.year }
          continue
        }
      }
      row[field.id] = cellValue(config, field, row, raw, year)
    }
    rows.push(applyTravelRule(row))
  }
  return rows
}

// Template file names per question (BulkImportGrid.tsx:1359-1378).
const FILE_NAMES: Record<string, string> = {
  Q1: 'Stationary Combustion',
  Q2: 'Mobile Combustion',
  Q3: 'Fugitive Emissions',
  Q4: 'Imported Electricity',
  Q5: 'Imported Energy',
  Q6: 'Water Supply',
  Q7: 'Water Treatment',
  Q8: 'Purchased Goods and Services',
  Q9: 'Waste Disposal',
  Q10: 'Business Travel Air',
  Q11: 'Business Travel Sea',
  Q12: 'Business Travel Land',
  Q13: 'Upstream transportation of goods',
  Q14: 'Hotel Stay',
  Q15: 'Food Consumption',
  Q16: 'Employee Commute',
  Q17: 'Transmission and Distribution Loss',
  Q18: 'Downstream transportation of goods',
  Q19: 'Renewable Electricity Avoided Emission',
}

// A category's template is named by methodology; an unknown one takes the category's first
// (BulkImportGrid.tsx:1216-1357). C5's waste-specific method shares the waste-type template.
const PROTOCOL_TEMPLATES: Record<string, readonly string[]> = {
  C1: ['average_data_method', 'spend_based_method', 'supplier_specific_method', 'hybrid_method'],
  C2: [
    'average_product_based_method',
    'average_spend_based_method',
    'supplier_specific_method',
    'hybrid_method',
  ],
  C3: ['average_data_method', 'supplier_specific_method'],
  C4: [
    'distance_based_method',
    'spend_based_method',
    'fuel_based_method',
    'site_specific_method',
    'average_data_method',
  ],
  C5: ['waste_type_specific_method', 'average_data_method', 'supplier_specific_method'],
  C6: ['distance_based_method', 'spend_based_method', 'fuel_based_method'],
  C7: ['distance_based_method', 'spend_based_method', 'fuel_based_method', 'average_data_method'],
  C8: ['asset_specific_method', 'average_data_method', 'lesor_specific_method'],
  C9: [
    'distance_based_method',
    'spend_based_method',
    'fuel_based_method',
    'site_specific_method',
    'average_data_method',
  ],
  C10: ['average_data_method', 'site_specific_method'],
  C11: ['direct_use_phase_emissions', 'indirect_use_phase_method', 'average_data_method'],
  C12: ['waste_specific_method', 'average_data_method', 'material_composition_method'],
  C13: ['asset_specific_method', 'average_data_method', 'lesor_specific_method'],
  C14: ['average_data_method', 'frenchises_specific_method'],
  C15: ['average_data_method', 'investmentspecific_method'],
}

const templateWord = (methodology: string) =>
  methodology
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join('_')

/** C6 distance templates per travel category (BulkImportGrid.tsx:1414-1438). */
export const TRAVEL_CATEGORIES = ['air', 'land', 'sea', 'hotel'] as const
export type TravelCategory = (typeof TRAVEL_CATEGORIES)[number]

export const isC6Distance = (code: string, methodology?: string) =>
  code === 'C6' && methodology === 'distance_based_method'

/** The template's file name: "Q1 - Stationary Combustion (2026).xlsx", "C1_Spend_Based_Method.xlsx",
 * "C6_Distance_Based_Method_Air.xlsx". */
export function templateFileName(
  code: string,
  year: number,
  methodology?: string,
  travelCategory?: TravelCategory | null,
): string {
  if (!isProtocol(code)) return `${code} - ${FILE_NAMES[code] ?? code} (${year}).xlsx`
  if (isC6Distance(code, methodology) && travelCategory) {
    return `${code}_Distance_Based_Method_${templateWord(travelCategory)}.xlsx`
  }
  const known = PROTOCOL_TEMPLATES[code] ?? []
  const m = methodology ?? ''
  const name =
    code === 'C5' && m === 'waste_specific_method'
      ? 'waste_type_specific_method'
      : known.includes(m)
        ? m
        : (known[0] ?? m)
  return `${code}_${templateWord(name)}.xlsx`
}

/** The template's columns: a C6 distance template for one travel category leaves out the
 * other categories' fields. */
export function templateFields(
  fields: readonly FormField[],
  travelCategory?: TravelCategory | null,
): FormField[] {
  if (!travelCategory) return [...fields]
  return fields.filter((f) =>
    (f.visibility?.conditions ?? []).every(
      (c) => c.field !== 'travel_category' || c.value === travelCategory,
    ),
  )
}

/** The option lists the template carries on its hidden `_lists` sheet: the period lists,
 * every static select, and the units of each factor context. */
export function templateLists(
  config: FormConfig,
  year: number,
): { name: string; values: string[] }[] {
  const lists: { name: string; values: string[] }[] = []
  for (const field of config.fields) {
    const options = field.options?.static
    if (field.type === 'select' && options) {
      lists.push({
        name: field.id,
        values: options.map((o) => (o.group ? `${o.label} (${o.group})` : o.label)),
      })
    }
  }
  for (const [context, years] of Object.entries(config.emissionFactors)) {
    const units = (years as Partial<typeof years>)[String(year)]
    if (!units) continue
    lists.push({
      name: `units_${context}`,
      values: Object.entries(units)
        .map(([unit, data]) => data.label || unit)
        .sort((a, b) => a.localeCompare(b)),
    })
  }
  return lists
}
