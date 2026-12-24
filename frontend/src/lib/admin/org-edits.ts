/** An organization's form for staff: its values, what changed since the last save, and what is
 * sent (ADR 0039). */
import type { CatalogNode, OrgDetail } from '@/api/generated/model'

export const PLANS = ['basic', 'pro', 'premium', 'enterprise', 'custom'] as const
export const SCOPE3 = ['both', 'defra', 'ghg_protocol'] as const
export const MEASUREMENT_YEARS = ['Calendar Year', 'Financial Year'] as const

export interface OrgValues {
  orgCode: string
  companyName: string
  website: string
  sector: string
  subSector: string
  industry: string
  employee: string
  about: string
  address: string
  country: string
  state: string
  city: string
  zipCode: string
  subscription: string
  expiryDate: string
  siteLimit: string
  userLimit: string
  measurementYear: string
  scope3Selection: string
  makerCheckerEnabled: boolean
}
export type OrgField = keyof OrgValues

/** The blocks an organization is read and edited in; the logo is a block of its own. */
export const ORG_BLOCKS = {
  company: [
    'orgCode',
    'companyName',
    'website',
    'sector',
    'subSector',
    'industry',
    'employee',
    'about',
  ],
  address: ['address', 'country', 'state', 'city', 'zipCode'],
  subscription: [
    'subscription',
    'expiryDate',
    'siteLimit',
    'userLimit',
    'measurementYear',
    'scope3Selection',
    'makerCheckerEnabled',
  ],
} as const satisfies Record<string, readonly OrgField[]>
export type OrgBlock = keyof typeof ORG_BLOCKS

export const ORG_FIELDS: readonly OrgField[] = Object.values(ORG_BLOCKS).flat()

export function blockOf(field: OrgField): OrgBlock {
  const holds = (block: OrgBlock) => (ORG_BLOCKS[block] as readonly OrgField[]).includes(field)
  return (Object.keys(ORG_BLOCKS) as OrgBlock[]).find(holds) ?? 'company'
}

export function initialValues(org?: OrgDetail): OrgValues {
  return {
    orgCode: org?.orgCode ?? '',
    companyName: org?.companyName ?? '',
    website: org?.website ?? '',
    sector: org?.classification.sector ?? '',
    subSector: org?.classification.subSector ?? '',
    industry: org?.industry ?? '',
    employee: org?.employee ?? '',
    about: org?.about ?? '',
    address: org?.address ?? '',
    country: org?.country ?? '',
    state: org?.state ?? '',
    city: org?.city ?? '',
    zipCode: org?.zipCode ?? '',
    subscription: org?.subscription ?? '',
    expiryDate: org?.expiryDate.slice(0, 10) ?? '',
    siteLimit: org?.siteLimit?.toString() ?? '',
    userLimit: org?.userLimit?.toString() ?? '',
    measurementYear: org?.measurementYear ?? MEASUREMENT_YEARS[0],
    scope3Selection: org?.scope3Selection || 'both',
    makerCheckerEnabled: org?.makerCheckerEnabled ?? false,
  }
}

export function changedFields(saved: OrgValues, now: OrgValues): OrgField[] {
  return ORG_FIELDS.filter((field) => now[field] !== saved[field])
}

// Picking the first clears the others, so they go back together.
const TOGETHER: readonly (readonly OrgField[])[] = [
  ['country', 'state'],
  ['sector', 'subSector', 'industry'],
]

/** The saved values that undo a change to one field. */
export function undoValues(saved: OrgValues, field: OrgField): Partial<OrgValues> {
  const fields = TOGETHER.find((group) => group.includes(field)) ?? [field]
  return Object.fromEntries(fields.map((f) => [f, saved[f]]))
}

type States = Record<string, string>

export interface FeatureChange {
  key: string
  /** The labels down to it: "GHG Emission", "Scope 3", "DEFRA". */
  path: string[]
  before: string
  after: string
}

/** Every feature whose state differs, in catalog order. A missing row reads as hidden, as the
 * server treats it. */
export function featureChanges(catalog: CatalogNode[], saved: States, now: States) {
  const walk = (nodes: CatalogNode[], above: string[]): FeatureChange[] =>
    nodes.flatMap(({ key, label, children }) => {
      const path = [...above, label]
      const before = saved[key] ?? 'hidden'
      const after = now[key] ?? 'hidden'
      return [...(before === after ? [] : [{ key, path, before, after }]), ...walk(children, path)]
    })
  return walk(catalog, [])
}

export const asLimit = (value: string) => (value.trim() === '' ? null : Number(value))

/** What both create and update send, less the logo. Only a custom plan keeps its own feature
 * states; every other plan takes its preset. */
export function orgPayload(values: OrgValues, states: States) {
  return {
    ...values,
    siteLimit: asLimit(values.siteLimit),
    userLimit: asLimit(values.userLimit),
    ...(values.subscription === 'custom' ? { featureAccess: states } : {}),
  }
}

export function editPayload(
  org: OrgDetail,
  values: OrgValues,
  { states, removeLogo }: { states: States; removeLogo: boolean },
) {
  return {
    ...orgPayload(values, states),
    id: org.id,
    orgCode: org.orgCode,
    ...(removeLogo ? { removeCompanyImage: true } : {}),
  }
}

/** The first of these fields that was refused, in the order of the page. */
export function firstRefused(
  fields: readonly OrgField[],
  errors: Partial<Record<keyof OrgValues, unknown>>,
): OrgField | undefined {
  return fields.find((field) => errors[field])
}
