import { describe, expect, it } from 'vitest'

import type { CatalogNode, OrgDetail } from '@/api/generated/model'

import {
  changedFields,
  editPayload,
  featureChanges,
  initialValues,
  type OrgValues,
  undoValues,
} from './org-edits'

const ORG = {
  id: 'org-1',
  orgCode: 'AURELIA',
  companyName: 'Aurelia Foods',
  address: '1 Mill Lane',
  country: 'IN',
  state: 'MH',
  city: 'Pune',
  zipCode: '411001',
  website: '',
  classification: { sector: 'Manufacturing', subSector: 'Food products' },
  industry: 'Bakery',
  employee: '101_500_employee',
  about: '',
  subscription: 'pro',
  expiryDate: '2027-03-30T00:00:00Z',
  siteLimit: 5,
  userLimit: null,
  measurementYear: 'Financial Year',
  scope3Selection: 'both',
  makerCheckerEnabled: false,
  logoUrl: null,
} as unknown as OrgDetail

const base = initialValues(ORG)
const edited = (changes: Partial<OrgValues>): OrgValues => ({ ...base, ...changes })

const node = (key: string, label: string, children: CatalogNode[] = []): CatalogNode => ({
  key,
  label,
  children,
})
const CATALOG = [
  node('ghg', 'GHG Emission', [node('ghg.scope3', 'Scope 3', [node('ghg.scope3.defra', 'DEFRA')])]),
  node('translation', 'Language Translation'),
]

describe('changedFields', () => {
  it('lists nothing until a value differs from the saved one', () => {
    expect(changedFields(base, base)).toEqual([])
    expect(changedFields(base, edited({ city: 'Mumbai' }))).toEqual(['city'])
  })

  it('forgets a field typed back to what it was', () => {
    expect(changedFields(base, edited({ city: 'Pune' }))).toEqual([])
  })

  it('keeps the order of the page, not of typing', () => {
    const now = edited({ makerCheckerEnabled: true, companyName: 'Aurelia' })
    expect(changedFields(base, now)).toEqual(['companyName', 'makerCheckerEnabled'])
  })
})

describe('undoValues', () => {
  it('puts one field back', () => {
    expect(undoValues(base, 'city')).toEqual({ city: 'Pune' })
  })

  it('puts back what the change cleared with it', () => {
    expect(undoValues(base, 'country')).toEqual({ country: 'IN', state: 'MH' })
    expect(undoValues(base, 'state')).toEqual({ country: 'IN', state: 'MH' })
    expect(undoValues(base, 'sector')).toEqual({
      sector: 'Manufacturing',
      subSector: 'Food products',
      industry: 'Bakery',
    })
  })
})

describe('featureChanges', () => {
  const saved = { ghg: 'enabled', 'ghg.scope3': 'enabled', 'ghg.scope3.defra': 'enabled' }

  it('names each change by its path in the catalog', () => {
    const now = { ...saved, 'ghg.scope3.defra': 'locked' }
    expect(featureChanges(CATALOG, saved, now)).toEqual([
      {
        key: 'ghg.scope3.defra',
        path: ['GHG Emission', 'Scope 3', 'DEFRA'],
        before: 'enabled',
        after: 'locked',
      },
    ])
  })

  it('reads a key with no saved row as hidden', () => {
    expect(featureChanges(CATALOG, saved, { ...saved, translation: 'hidden' })).toEqual([])
    expect(featureChanges(CATALOG, saved, { ...saved, translation: 'enabled' })).toEqual([
      { key: 'translation', path: ['Language Translation'], before: 'hidden', after: 'enabled' },
    ])
  })
})

describe('editPayload', () => {
  it('sends the whole organization, limits as numbers or none', () => {
    const now = edited({ siteLimit: ' 12 ', userLimit: '' })
    const payload = editPayload(ORG, now, { states: {}, removeLogo: false })
    expect(payload).toMatchObject({
      id: 'org-1',
      orgCode: 'AURELIA',
      companyName: 'Aurelia Foods',
      siteLimit: 12,
      userLimit: null,
      expiryDate: '2027-03-30',
    })
    expect(payload).not.toHaveProperty('featureAccess')
    expect(payload).not.toHaveProperty('removeCompanyImage')
  })

  it('sends the feature states only for a custom plan', () => {
    const states = { ghg: 'locked' }
    const custom = edited({ subscription: 'custom' })
    expect(editPayload(ORG, custom, { states, removeLogo: true })).toMatchObject({
      featureAccess: states,
      removeCompanyImage: true,
    })
  })
})
