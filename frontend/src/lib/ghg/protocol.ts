/** GHG Protocol page rules: which methodology a page opens, which fields and columns belong to
 * it, and what a saved form keeps (AssessmentFormDetailV2.tsx, AssessmentEntriesGridV2.tsx,
 * FormEngine.tsx). */
import type { FormField, Option, Values } from './form-engine'
import { category } from './questions'

/** The methodology a page opens with: one the walk or the year's form knows, else the form's
 * first option, else the walk's first. Without the form's options (`null`, the lookup failed)
 * the asked one stays. Today any value opened a form that showed nothing and saved 0. */
export function pageMethodology(
  code: string,
  wanted: string,
  options: readonly Option[] | null,
): string {
  if (options === null) return wanted
  const known = category(code).methodologies
  if (known.includes(wanted) || options.some((o) => o.value === wanted)) return wanted
  return options.at(0)?.value ?? known[0]
}

/** The methodology's name when the messages have none: `average_data_method` reads
 * "Average Data Method". */
export const methodologyTitle = (methodology: string) =>
  methodology.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

/** A field belongs to the methodology unless its `methodology equals` condition names another
 * (bulk-import-utils.ts:37-58). The methodology select itself never does. */
export function forMethodology(field: FormField, methodology: string): boolean {
  if (field.id === 'methodology') return false
  const condition = field.visibility?.conditions?.find(
    (c) => c.field === 'methodology' && (c.operator === 'equals' || c.operator === '==='),
  )
  if (!condition) return true
  return String(condition.value).toLowerCase() === methodology.toLowerCase()
}

const filled = (value: unknown) =>
  value !== null && value !== undefined && value !== '' && value !== '-'

/** The grid's Source and Emission Factor columns. For a category they show when some row has
 * one: today's per-category hidden list (grid-hidden-columns.ts) is overridden by this check
 * for every C code (AssessmentEntriesGridV2.tsx:347-362). */
export function factorColumns(
  code: string,
  rows: readonly { info: Values }[],
): { source: boolean; factor: boolean } {
  if (!code.toUpperCase().startsWith('C')) return { source: true, factor: true }
  return {
    source: rows.some((r) => filled(r.info.emissionSourceLabel || r.info.emissionSource)),
    factor: rows.some((r) => filled(r.info.emissionFactor)),
  }
}

// The methodologies with a bulk import (AssessmentFormDetailV2.tsx:174-190).
const BULK_METHODS: Record<string, readonly string[]> = {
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
    'average_data_method',
    'site_specific_method',
  ],
  C5: ['waste_type_specific_method', 'supplier_specific_method', 'average_data_method'],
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
  C11: ['average_data_method', 'direct_use_phase_emissions', 'indirect_use_phase_method'],
  C12: ['average_data_method', 'waste_specific_method', 'material_composition_method'],
  C13: ['average_data_method', 'asset_specific_method', 'lesor_specific_method'],
  C14: ['average_data_method', 'frenchises_specific_method'],
  C15: ['average_data_method', 'investmentspecific_method'],
}

/** Every DEFRA question has a bulk import; a category only for the methodologies above. */
export function hasBulkImport(code: string, methodology?: string): boolean {
  if (/^Q\d+$/.test(code)) return true
  return Boolean(
    methodology && Object.hasOwn(BULK_METHODS, code) && BULK_METHODS[code].includes(methodology),
  )
}

// C6 keeps these after a save so the next row needs no re-selection (FormEngine.tsx:393-410).
const C6_KEPT = [
  'methodology',
  'travel_category',
  'travel_mode',
  'country',
  'fb_travel_mode',
  'fb_fuel_type',
] as const

/** The values a form starts over with after a save: its defaults, and for C6 the trip's
 * choices. */
export function valuesAfterSave(code: string, defaults: Values, saved: Values): Values {
  if (code !== 'C6') return defaults
  const kept: Values = Object.fromEntries(C6_KEPT.map((id) => [id, saved[id]]))
  if (saved.reporting_year) kept.reporting_year = saved.reporting_year
  return { ...defaults, ...kept }
}
