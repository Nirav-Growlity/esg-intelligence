/** What a revision shows (form-payload-transformer.ts:76-149): the changed answers of an
 * update, labelled and formatted with the form, and the answers of an insert. */
import {
  asText,
  conditionsHold,
  type FormConfig,
  type FormField,
  selectText,
  type Values,
} from './form-engine'

export type ChangeKind = 'added' | 'removed' | 'modified'

export interface FieldChange {
  /** A field label, or one of the computed rows: `emissions`, `factor`. */
  label: string
  computed?: 'emissions' | 'factor' | 'source'
  kind: ChangeKind
  before: string
  after: string
}

export interface Formatters {
  number: (value: number) => string
}

// Fields whose number reads with the entry's unit after it.
const WITH_UNIT = new Set(['consumption', 'travel', 'kilo_meters_travelled', 'no_of_tonne'])

const EMPTY = '-'

const isBlank = (value: unknown) => value === null || value === undefined || value === ''

function shown(field: FormField): boolean {
  return field.visibility?.showInEntryTable !== false && field.visibility?.hidden !== true
}

export function formatAnswer(
  config: FormConfig,
  field: FormField,
  values: Values,
  year: number,
  fmt: Formatters,
): string {
  const value = values[field.id]
  if (field.type === 'select') return selectText(config, field, values, year)
  if (isBlank(value)) return EMPTY
  if (field.type === 'number') {
    const n = Number(value)
    if (!Number.isFinite(n)) return asText(value)
    const unit = values.unitLabel || values.unit
    const hasUnitField = config.fields.some((f) => f.id === 'unit')
    return WITH_UNIT.has(field.id) && hasUnitField && unit
      ? `${fmt.number(n)} ${asText(unit)}`
      : fmt.number(n)
  }
  return asText(value)
}

const kindOf = (before: string, after: string): ChangeKind =>
  before === EMPTY ? 'added' : after === EMPTY ? 'removed' : 'modified'

export function fieldChanges(
  config: FormConfig,
  before: Values,
  after: Values,
  year: number,
  fmt: Formatters,
): FieldChange[] {
  const changes: FieldChange[] = []
  for (const field of config.fields) {
    if (!shown(field)) continue
    const conditions = field.visibility?.conditions
    if (conditions && !conditionsHold(conditions, before) && !conditionsHold(conditions, after)) {
      continue
    }
    if (JSON.stringify(before[field.id] ?? null) === JSON.stringify(after[field.id] ?? null))
      continue
    const old = formatAnswer(config, field, before, year, fmt)
    const now = formatAnswer(config, field, after, year, fmt)
    if (old === now) continue
    changes.push({
      label: field.label || field.id,
      kind: kindOf(old, now),
      before: old,
      after: now,
    })
  }
  const oldEmission = Number(before.emissions ?? 0)
  const newEmission = Number(after.emissions ?? 0)
  if (Math.abs(newEmission - oldEmission) > 0.0001) {
    const old = isBlank(before.emissions) ? EMPTY : fmt.number(oldEmission)
    const now = isBlank(after.emissions) ? EMPTY : fmt.number(newEmission)
    changes.push({
      label: '',
      computed: 'emissions',
      kind: kindOf(old, now),
      before: old,
      after: now,
    })
  }
  if (before.emissionFactor !== after.emissionFactor) {
    // Shown raw, as today: a factor of 0 reads as empty.
    const old = asText(before.emissionFactor || EMPTY)
    const now = asText(after.emissionFactor || EMPTY)
    changes.push({ label: '', computed: 'factor', kind: kindOf(old, now), before: old, after: now })
  }
  return changes
}

/** An insert's answers as label and value pairs, then the emission, factor and source. */
export function snapshotRows(
  config: FormConfig,
  values: Values,
  year: number,
  fmt: Formatters,
): { label: string; computed?: FieldChange['computed']; value: string }[] {
  const rows: { label: string; computed?: FieldChange['computed']; value: string }[] = config.fields
    .filter((f) => shown(f) && f.type !== 'file' && f.type !== 'widget')
    .filter((f) => !f.visibility?.conditions || conditionsHold(f.visibility.conditions, values))
    .map((f) => ({ label: f.label || f.id, value: formatAnswer(config, f, values, year, fmt) }))
  const emissions = values.emissions
  rows.push({
    label: '',
    computed: 'emissions',
    value: isBlank(emissions) ? EMPTY : fmt.number(Number(emissions)),
  })
  rows.push({ label: '', computed: 'factor', value: asText(values.emissionFactor || EMPTY) })
  rows.push({
    label: '',
    computed: 'source',
    value: asText(values.emissionSourceLabel || values.emissionSource || EMPTY),
  })
  return rows
}
