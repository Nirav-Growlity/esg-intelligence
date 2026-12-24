/** Creating an organization: its own fields plus its first admin, and what is still to fill in. */
import { ORG_BLOCKS, type OrgField, orgPayload, type OrgValues } from '@/lib/admin/org-edits'

export const ADMIN_FIELDS = ['adminName', 'adminEmail', 'adminMobile', 'adminDesignation'] as const
export type AdminField = (typeof ADMIN_FIELDS)[number]
export type AdminValues = Record<AdminField, string>

export const NO_ADMIN: AdminValues = {
  adminName: '',
  adminEmail: '',
  adminMobile: '',
  adminDesignation: '',
}

/** The parts of the page, top to bottom. */
export const CREATE_SECTIONS = [
  'company',
  'address',
  'logo',
  'subscription',
  'features',
  'admin',
] as const
export type CreateSection = (typeof CREATE_SECTIONS)[number]

// The server decides (OrgCreateIn); this only says what is left before asking it.
const OPTIONAL: readonly OrgField[] = [
  'about',
  'state',
  'siteLimit',
  'userLimit',
  'makerCheckerEnabled',
]

const isEmpty = (value: string | boolean) => typeof value === 'string' && value.trim() === ''

export type MissingFields = Partial<Record<CreateSection, (OrgField | AdminField)[]>>

/** The required fields still empty, by section. A section without required fields isn't in it. */
export function missingIn(values: OrgValues, admin: AdminValues): MissingFields {
  const left = (fields: readonly OrgField[]) =>
    fields.filter((field) => !OPTIONAL.includes(field) && isEmpty(values[field]))
  return {
    company: left(ORG_BLOCKS.company),
    address: left(ORG_BLOCKS.address),
    subscription: left(ORG_BLOCKS.subscription),
    admin: ADMIN_FIELDS.filter((field) => isEmpty(admin[field])),
  }
}

export const createPayload = (
  values: OrgValues,
  admin: AdminValues,
  states: Record<string, string>,
) => ({ ...orgPayload(values, states), ...admin })
