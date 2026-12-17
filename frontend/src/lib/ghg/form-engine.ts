/** The client half of today's form engine (`validators.ts`, `resolvers.ts`, FormEngine.tsx):
 * which fields show, their options, what a change resets, and the field messages. The server
 * runs the same rules again (`backend/ghg/validation.py`); this port keeps the two in step. */

export type Values = Record<string, unknown>

export interface Option {
  value: string
  label: string
  group?: string
}

export interface Condition {
  field: string
  operator: string
  value?: unknown
}

type DependsOn =
  string[] | { conditional: { field: string; cases: Partial<Record<string, string[]>> } }

export interface FormField {
  id: string
  type: string
  label?: string | null
  options?: {
    static?: Option[]
    resolver?: string
    dependsOn?: DependsOn | null
  } | null
  validation?: {
    required?: boolean | { when?: { conditions?: Condition[]; resolver?: string } }
    requiredMessage?: string
    max?: number | string
    maxMessage?: string
    pattern?: string
    patternMessage?: string
  } | null
  visibility?: {
    hidden?: boolean
    conditions?: Condition[]
    resolver?: string
    showInEntryTable?: boolean
    table?: { columnHeaderLabel?: string }
  } | null
  resetOnChange?: string[] | null
  hideInExcel?: boolean | null
  disabled?: boolean | null
  calculate?: unknown
  placeholder?: string | null
  widget?: { type: string } | null
  file?: { accept?: string; maxSize?: number; maxSizeMessage?: string } | null
}

export interface FactorSource {
  name?: string
  factor?: string | null
  applicableMonths?: string[]
}

export interface FactorUnit {
  label?: string
  source?: Record<string, FactorSource>
}

/** `{context: {"<year>": {unit: {label, source}}}}`, as the forms API returns it. */
export type EmissionFactors = Record<string, Record<string, Record<string, FactorUnit>>>

export interface FormConfig {
  fields: FormField[]
  resolver?: Record<string, unknown> | null
  title?: string | null
  emissionFactors: EmissionFactors
}

/** What the visibility resolvers read: the values the form was opened with. */
export interface EngineContext {
  defaultValues?: Values
}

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

// bulk-import-utils.ts:11-29
export const MONTH_TO_NUMBER: Record<string, string> = Object.fromEntries(
  [
    ['january', 'jan'],
    ['february', 'feb'],
    ['march', 'mar'],
    ['april', 'apr'],
    ['may'],
    ['june', 'jun'],
    ['july', 'jul'],
    ['august', 'aug'],
    ['september', 'sept', 'sep'],
    ['october', 'oct'],
    ['november', 'nov'],
    ['december', 'dec'],
  ].flatMap((names, i) => {
    const n = String(i + 1)
    return [...names, n, n.padStart(2, '0')].map((key) => [key, n])
  }),
)

function monthShortName(value: string): string | null {
  if (SHORT_MONTHS.includes(value)) return value
  return /^([1-9]|1[0-2])$/.test(value) ? SHORT_MONTHS[Number(value) - 1] : null
}

const isEmpty = (value: unknown) => value === null || value === undefined || value === ''

/** JavaScript's `String(value)` for the scalars a form holds. */
export const asText = (value: unknown) => String(value)

export function resolveDependsOn(
  dependsOn: DependsOn | null | undefined,
  values: Values,
): string[] {
  if (Array.isArray(dependsOn)) return dependsOn
  if (dependsOn && 'conditional' in dependsOn) {
    const { field, cases } = dependsOn.conditional
    const value = values[field]
    if (value && asText(value) in cases) return cases[asText(value)] ?? []
    return cases.default ?? []
  }
  return []
}

function contextKey(dependsOn: string[], values: Values): string {
  return dependsOn
    .map((dep) => values[dep])
    .filter((value) => Boolean(value))
    .map(asText)
    .join('.')
}

function yearBucket(
  factors: EmissionFactors,
  key: string,
  year: number | string,
): Record<string, FactorUnit> | undefined {
  const exact = (factors as Partial<EmissionFactors>)[key]?.[String(year)]
  if (exact) return exact
  const lower = key.toLowerCase()
  const match = Object.keys(factors).find((k) => k.toLowerCase() === lower)
  return match ? factors[match][String(year)] : undefined
}

export function availableUnits(
  config: FormConfig,
  values: Values,
  year: number | string,
  dependsOn: DependsOn | null | undefined,
): Option[] {
  const key = contextKey(resolveDependsOn(dependsOn, values), values)
  const bucket = yearBucket(config.emissionFactors, key, year)
  if (!bucket) return []
  return Object.entries(bucket).map(([unit, data]) => ({ value: unit, label: data.label || unit }))
}

function unitData(
  config: FormConfig,
  values: Values,
  year: number | string,
  dependsOn: DependsOn | null | undefined,
): FactorUnit | undefined {
  const deps = resolveDependsOn(dependsOn, values)
  const unitField = deps.find((dep) => dep === 'unit' || dep.endsWith('_unit'))
  const unit = unitField ? values[unitField] : undefined
  if (!unit) return undefined
  const key = contextKey(
    deps.filter((dep) => dep !== unitField),
    values,
  )
  return yearBucket(config.emissionFactors, key, year)?.[asText(unit)]
}

export function hasMultipleSources(
  config: FormConfig,
  values: Values,
  year: number | string,
  dependsOn: DependsOn | null | undefined,
): boolean {
  return Object.keys(unitData(config, values, year, dependsOn)?.source ?? {}).length > 1
}

export function availableSources(
  config: FormConfig,
  values: Values,
  year: number | string,
  dependsOn: DependsOn | null | undefined,
): Option[] {
  const sources = unitData(config, values, year, dependsOn)?.source ?? {}
  // resolvers.ts:257-262: a month number or a short name filters; anything else doesn't.
  const month = values.month ? monthShortName(asText(values.month)) : null
  const options = Object.entries(sources)
    .filter(([, data]) => !month || !data.applicableMonths || data.applicableMonths.includes(month))
    .map(([key, data]) => ({ value: key, label: data.name || key }))
  const country = values.country || values.sb_country || values.ad_country
  if (!options.length && country === 'india') return [{ value: 'exiobase_3', label: 'EXIOBASE 3' }]
  return options
}

/** Walks `config.resolver[name]` by the dependency values (exact key, then any case). */
function resolverTree(
  config: FormConfig,
  name: string,
  dependsOn: string[],
  values: Values,
): Option[] {
  let node: unknown = config.resolver?.[name]
  if (!node) return []
  for (const dep of dependsOn) {
    const value = values[dep]
    if (!value || typeof node !== 'object' || node === null || Array.isArray(node)) return []
    const tree = node as Record<string, unknown>
    const key = asText(value)
    if (tree[key]) {
      node = tree[key]
      continue
    }
    const match = Object.keys(tree).find((k) => k.toLowerCase() === key.toLowerCase())
    if (match === undefined) return []
    node = tree[match]
  }
  return Array.isArray(node) ? (node as Option[]) : []
}

/** The options a select shows (FormEngine.tsx:303-357): units and sources from the factors,
 * other resolvers from their tree, static lists as given. */
export function fieldOptions(
  config: FormConfig,
  field: FormField,
  values: Values,
  year: number | string,
): Option[] {
  const options = field.options
  if (!options) return []
  if (options.static) return options.static
  const { resolver, dependsOn } = options
  if (!resolver) return []
  if (resolver === 'getAvailableUnits') return availableUnits(config, values, year, dependsOn)
  if (resolver === 'getAvailableSources') return availableSources(config, values, year, dependsOn)
  return resolverTree(config, resolver, resolveDependsOn(dependsOn, values), values)
}

/** The options a select is checked against (resolvers.ts:34-51): the server's rule, where
 * every resolver but units walks the config tree. */
function validationOptions(
  config: FormConfig,
  field: FormField,
  values: Values,
  year: number | string,
): Option[] {
  const options = field.options
  if (!options) return []
  if (options.static) return options.static
  const { resolver, dependsOn } = options
  if (!resolver) return []
  if (resolver === 'getAvailableUnits') {
    return dependsOn ? availableUnits(config, values, year, dependsOn) : []
  }
  if (dependsOn == null) return []
  return resolverTree(config, resolver, resolveDependsOn(dependsOn, values), values)
}

export function conditionsHold(conditions: Condition[], values: Values): boolean {
  return conditions.every(({ field, operator, value: target }) => {
    const value = values[field]
    switch (operator) {
      case 'equals':
      case '===':
        return field === 'methodology'
          ? asText(value).toLowerCase() === asText(target).toLowerCase()
          : value === target
      case 'in':
        return Array.isArray(target) && target.includes(value)
      case 'notIn':
        return Array.isArray(target) && !target.includes(value)
      case 'isNotEmpty':
        return !isEmpty(value)
      case 'notEquals':
        return value !== target
      default:
        return false
    }
  })
}

/** resolvers.ts:295-299: an entry opened for edit that was saved without airport codes. */
export function editingHistoricalEntry(context: EngineContext): boolean {
  const dv = context.defaultValues ?? {}
  return Boolean(dv.id) && !dv.origin_airport && !dv.air_origin
}

/** Forms with both airport fields get the airport list and the flight distance
 * (FormEngine.tsx:122-125). */
export function hasAirportFields(config: FormConfig): boolean {
  return (
    config.fields.some((f) => f.id === 'origin_airport') &&
    config.fields.some((f) => f.id === 'destination_airport')
  )
}

function runResolver(
  config: FormConfig,
  name: string,
  values: Values,
  dependsOn: DependsOn | null | undefined,
  year: number | string,
  context: EngineContext,
): unknown {
  const dv = context.defaultValues ?? {}
  const isNew = !dv.id || (!dv.origin_airport && !dv.air_origin)
  const hasCodes = Boolean(context.defaultValues) && Boolean(dv.origin_airport || dv.air_origin)
  switch (name) {
    case 'getAvailableUnits':
      return availableUnits(config, values, year, dependsOn)
    case 'hasMultipleSources':
      return hasMultipleSources(config, values, year, dependsOn)
    case 'getAvailableSources':
      return availableSources(config, values, year, dependsOn)
    case 'isNewEntry':
      return isNew
    case 'isEditingHistoricalEntry':
      return editingHistoricalEntry(context)
    case 'hasAirportCodes':
      return hasCodes
    case 'showAirportFields':
      return isNew || hasCodes
    default:
      return resolverTree(config, name, resolveDependsOn(dependsOn, values), values)
  }
}

/** validators.ts:179-213. An empty option list from a resolver is still truthy, as in
 * JavaScript, so such a field stays visible. */
export function isVisible(
  config: FormConfig,
  field: FormField,
  values: Values,
  year: number | string,
  context: EngineContext = {},
): boolean {
  const visibility = field.visibility
  if (!visibility) return true
  if (visibility.hidden === true) return false
  if (visibility.conditions && !conditionsHold(visibility.conditions, values)) return false
  if (visibility.resolver) {
    return Boolean(
      runResolver(config, visibility.resolver, values, field.options?.dependsOn, year, context),
    )
  }
  return true
}

export function isRequired(
  config: FormConfig,
  field: FormField,
  values: Values,
  year: number | string,
  context: EngineContext = {},
): boolean {
  const required = field.validation?.required
  if (!required) return false
  if (required === true) return true
  const when = required.when
  if (!when) return false
  if (when.conditions) return conditionsHold(when.conditions, values)
  if (when.resolver) {
    return Boolean(
      runResolver(config, when.resolver, values, field.options?.dependsOn, year, context),
    )
  }
  return false
}

/** The star shows for any `required`, conditional or not, as today. */
export const showsRequired = (field: FormField) => Boolean(field.validation?.required)

/** Yup's `number()` cast: numbers stay, numeric text converts, anything else is not a number. */
function castNumber(value: unknown): number | null {
  if (typeof value === 'number') return Number.isNaN(value) ? null : value
  if (typeof value !== 'string') return null
  const trimmed = value.trim()
  if (trimmed === '') return null
  const n = Number(trimmed)
  return Number.isNaN(n) ? null : n
}

function isMonthAlias(value: string, options: Option[]): boolean {
  const n = MONTH_TO_NUMBER[value.trim().toLowerCase()]
  if (!n) return false
  const short = SHORT_MONTHS[Number(n) - 1].toLowerCase()
  return options.some(
    (o) =>
      asText(o.value) === n ||
      asText(o.label).toLowerCase() === short ||
      asText(o.value).toLowerCase() === short,
  )
}

/** validators.ts:8-143: field id to its first message, in field order. */
export function validate(
  config: FormConfig,
  values: Values,
  year: number | string,
  { bulk = false, context = {} }: { bulk?: boolean; context?: EngineContext } = {},
): Record<string, string> {
  const errors: Record<string, string> = {}
  for (const field of config.fields) {
    const id = field.id
    const label = field.label || id
    if (!isVisible(config, field, values, year, context)) continue
    if (bulk && field.hideInExcel) continue
    const value = values[id]
    const rules = field.validation
    const required = isRequired(config, field, values, year, context)

    if (field.type === 'number') {
      if (value === null || value === undefined) {
        if (required) errors[id] = rules?.requiredMessage || `${label} is required`
        continue
      }
      const n = castNumber(value)
      if (n === null) {
        errors[id] = `${label} must be a number`
        continue
      }
      // The minimum check is commented out today (validators.ts:61-67).
      if (rules?.max !== undefined && (rules.max as unknown) !== null && n > Number(rules.max)) {
        errors[id] = rules.maxMessage || `${label} must be at most ${rules.max}`
      }
      continue
    }

    if (required && isEmpty(value)) {
      errors[id] = rules?.requiredMessage || `${label} is required`
      continue
    }
    if (isEmpty(value)) continue

    if (field.type === 'text' && rules?.pattern) {
      if (!new RegExp(rules.pattern).test(asText(value))) {
        errors[id] = rules.patternMessage || `${label} format is invalid`
      }
      continue
    }

    if (field.type === 'select') {
      const options = validationOptions(config, field, values, year)
      if (!options.length) continue
      const chosen = asText(value)
      let valid = options.some((o) => o.value === chosen || o.label === chosen)
      if (!valid && (id === 'month' || id === '_month' || label.toLowerCase() === 'month')) {
        valid = isMonthAlias(chosen, options)
      }
      if (!valid) errors[id] = `${label} is invalid: "${chosen}"`
    }
  }
  return errors
}

/** The fields a change to `id` clears (`resetOnChange`), set to null. */
export function resetsFor(config: FormConfig, id: string): Values {
  const field = config.fields.find((f) => f.id === id)
  return Object.fromEntries((field?.resetOnChange ?? []).map((target) => [target, null]))
}

/** Visible selects with exactly one option and no value take that option (FormEngine.tsx:342). */
export function autoSelections(
  config: FormConfig,
  values: Values,
  year: number | string,
  context: EngineContext = {},
): Values {
  const picks: Values = {}
  for (const field of config.fields) {
    if (field.type !== 'select' || values[field.id]) continue
    if (!isVisible(config, field, values, year, context)) continue
    const options = fieldOptions(config, field, values, year)
    if (options.length === 1) picks[field.id] = options[0].value
  }
  return picks
}

/** A select value's display text: the unit label stored with the entry, else the option's
 * "group - label", else the value as stored (AssessmentEntriesGridV2 formatValue). */
export function selectText(
  config: FormConfig,
  field: FormField,
  values: Values,
  year: number | string,
): string {
  const value = values[field.id]
  if (field.id === 'unit' && typeof values.unitLabel === 'string' && values.unitLabel) {
    return values.unitLabel
  }
  if (isEmpty(value)) return '-'
  const option = fieldOptions(config, field, values, year).find((o) => o.value === asText(value))
  if (!option) return asText(value)
  return option.group ? `${option.group} - ${option.label}` : option.label
}
