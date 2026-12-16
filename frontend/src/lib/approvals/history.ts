/** The queue's row details, built from the stored answers and the question's form as today's
 * queue route builds them (approvals/ghg-emissions/route.ts:38-166): the form's table fields,
 * then Source, Emission Factor, the emission, the supporting document and the remarks. */
import type { QueueItem } from '@/api/generated/model'
import { asText, type FormConfig, type FormField, selectText } from '@/lib/ghg/form-engine'

export type HistoryKind =
  'methodology' | 'field' | 'source' | 'factor' | 'emission' | 'file' | 'remarks'

export interface HistoryField {
  key: string
  kind: HistoryKind
  /** The form's label for a `field`; the screen names the other columns by kind. */
  label: string
  value: string
}

export const EMPTY = '—'

/** Columns today's grid hides per category and methodology (grid-hidden-columns.ts). */
export function hiddenColumns(code: string, methodology: string | null): Set<'source' | 'factor'> {
  const hidden = new Set<'source' | 'factor'>()
  const both = () => {
    hidden.add('source')
    hidden.add('factor')
  }
  const is = (c: string) => code === c || code.startsWith(`${c}-`) || code.startsWith(`${c}_`)
  if (['C15', 'C14', 'C10', 'C11'].some((c) => code.startsWith(c))) both()
  if (code.startsWith('C5') && methodology === 'supplier_specific_method') both()
  if (code.startsWith('C4') && methodology === 'site_specific_method') both()
  if (
    (is('C1') || is('C2') || is('C3')) &&
    (methodology === 'supplier_specific_method' || methodology === 'hybrid_method')
  ) {
    both()
  }
  if (is('C2') && methodology === 'average_product_based_method') hidden.add('source')
  if (is('C3') && methodology === 'average_data_method') hidden.add('source')
  if (is('C7') && methodology === 'average_data_method') hidden.add('source')
  if (code.startsWith('C13')) {
    hidden.add('factor')
    if (
      !methodology ||
      ['lesor_specific_method', 'asset_specific_method', 'average_data_method'].includes(
        methodology,
      )
    ) {
      hidden.add('source')
    }
  }
  if (code.startsWith('C12') && methodology === 'average_data_method') hidden.add('source')
  if (code.startsWith('C8')) {
    hidden.add('factor')
    if (methodology !== 'average_data_method') hidden.add('source')
  }
  return hidden
}

const isBlank = (value: unknown) => value === null || value === undefined || value === ''

/** parseFloat of the text without thousands commas, as today; not a number shows a dash. */
export function historyNumber(value: unknown): number | null {
  const n = Number.parseFloat(String(value).replaceAll(',', ''))
  return Number.isNaN(n) ? null : n
}

const isRemarkField = (f: FormField) =>
  f.label?.toLowerCase() === 'remarks' || /remarks?$/.test(f.id.toLowerCase())
const isFileField = (f: FormField) =>
  f.type === 'file' || f.id === 'supporting_document_url' || f.id === 'supporting_document'

// Values the fallback (no form) never lists: calculated or shown in their own column.
const CALCULATED = new Set([
  'emission',
  'emissionfactor',
  'emissions',
  'emissionsource',
  'emissionsourcelabel',
  'methodology',
  'remark',
  'remarks',
  'supportingdoc',
  'supportingdocument',
  'supportingdocumenturl',
  'unitlabel',
])

const titleCase = (key: string) =>
  key.replaceAll(/[_-]+/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())

/** The row's detail fields. `number` formats a parsed number the way reports do. */
export function historyFields(
  item: Pick<QueueItem, 'questionCode' | 'year' | 'emission' | 'info' | 'hasFile'>,
  config: FormConfig | null | undefined,
  number: (value: number) => string,
): HistoryField[] {
  const info = item.info as Record<string, unknown>
  const code = item.questionCode.toUpperCase()
  const methodology =
    typeof info.methodology === 'string' && info.methodology ? info.methodology : null
  const isCategory = code.startsWith('C')
  const hidden = hiddenColumns(code, methodology)
  const formatted = (value: unknown) => {
    const n = historyNumber(value)
    return n === null ? EMPTY : number(n)
  }
  const fields: HistoryField[] = []

  const methodologyField = config?.fields.find((f) => f.id === 'methodology')
  if (isCategory && methodologyField) {
    const option = methodologyField.options?.static?.find((o) => o.value === info.methodology)
    fields.push({
      key: 'meta:methodology',
      kind: 'methodology',
      label: '',
      value: option?.label || (isBlank(info.methodology) ? EMPTY : asText(info.methodology)),
    })
  }

  if (config) {
    const shown = config.fields.filter((f) => {
      if (f.visibility?.showInEntryTable === false || f.id === 'methodology') return false
      if (isRemarkField(f) || isFileField(f)) return false
      if (isCategory && methodology && f.visibility?.conditions) {
        const condition = f.visibility.conditions.find(
          (c) => c.field === 'methodology' && c.operator === 'equals',
        )
        if (condition && condition.value !== methodology) return false
      }
      return true
    })
    for (const field of shown) {
      const raw = info[field.id]
      let value: string
      if (field.type === 'select') {
        const hasUnitLabel = field.id === 'unit' && !isBlank(info.unitLabel)
        value = isBlank(raw) && !hasUnitLabel ? EMPTY : selectText(config, field, info, item.year)
      } else if (field.type === 'number') {
        value = formatted(raw)
      } else {
        value = isBlank(raw) ? EMPTY : asText(raw)
      }
      fields.push({
        key: `field:${field.id}`,
        kind: 'field',
        label: field.visibility?.table?.columnHeaderLabel?.trim() || field.label || field.id,
        value,
      })
    }
  } else {
    for (const [key, value] of Object.entries(info)) {
      if (isBlank(value) || typeof value === 'object') continue
      if (CALCULATED.has(key.toLowerCase().replaceAll(/[_-]/g, ''))) continue
      fields.push({
        key: `field:${key}`,
        kind: 'field',
        label: titleCase(key),
        value: asText(value),
      })
    }
  }

  const source: unknown =
    info.emissionSourceLabel || info.emissionSource || info.source_label || info.source || ''
  const factor = info.emissionFactor ?? info.emission_factor
  if (!hidden.has('source') && (isCategory ? Boolean(source && source !== '-') : true)) {
    fields.push({
      key: 'meta:source',
      kind: 'source',
      label: '',
      value: source ? asText(source) : EMPTY,
    })
  }
  if (!hidden.has('factor') && (isCategory ? Boolean(factor) : true)) {
    fields.push({
      key: 'meta:emission-factor',
      kind: 'factor',
      label: '',
      value: formatted(factor),
    })
  }
  fields.push({
    key: 'meta:emission',
    kind: 'emission',
    label: '',
    value: formatted(info.emissions ?? item.emission),
  })

  if (config?.fields.some(isFileField)) {
    const stored = info.supporting_document_url || info.supporting_document || info.supporting_doc
    fields.push({
      key: 'meta:supporting-document',
      kind: 'file',
      label: '',
      value: stored ? (asText(stored).split('/').pop() ?? EMPTY) : item.hasFile ? '' : EMPTY,
    })
  }

  const remarkKey = Object.keys(info).find(
    (key) => /remarks?$/.test(key.toLowerCase()) && !isBlank(info[key]),
  )
  fields.push({
    key: 'meta:remarks',
    kind: 'remarks',
    label: '',
    value: remarkKey ? asText(info[remarkKey]) : EMPTY,
  })
  return fields
}

/** The table's columns: every key any row has, in first-seen order. */
export function historyColumns(rows: readonly HistoryField[][]): HistoryField[] {
  const columns = new Map<string, HistoryField>()
  for (const fields of rows) {
    for (const field of fields) if (!columns.has(field.key)) columns.set(field.key, field)
  }
  return [...columns.values()]
}
