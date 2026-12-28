import { describe, expect, it } from 'vitest'

import { createPayload, missingIn, NO_ADMIN } from './org-create'
import { initialValues } from './org-edits'

describe('missingIn', () => {
  it('counts the required fields still empty in each section', () => {
    expect(missingIn(initialValues(), NO_ADMIN)).toEqual({
      company: ['orgCode', 'companyName', 'website', 'sector', 'subSector', 'industry', 'employee'],
      address: ['address', 'country', 'city', 'zipCode'],
      subscription: ['subscription', 'expiryDate'],
      admin: ['adminName', 'adminEmail', 'adminMobile', 'adminDesignation'],
    })
  })

  it('leaves optional fields out and treats blanks as empty', () => {
    const values = {
      ...initialValues(),
      address: '  ',
      country: 'KE',
      city: 'Nairobi',
      zipCode: '00100',
      subscription: 'pro',
      expiryDate: '2027-12-24',
    }
    const missing = missingIn(values, { ...NO_ADMIN, adminName: 'Ada Obi' })
    expect(missing.address).toEqual(['address'])
    expect(missing.subscription).toEqual([])
    expect(missing.admin).toEqual(['adminEmail', 'adminMobile', 'adminDesignation'])
  })
})

describe('createPayload', () => {
  const admin = { ...NO_ADMIN, adminName: 'Ada Obi' }

  it('sends the limits as numbers, no limit as null, and the admin beside the organization', () => {
    const values = { ...initialValues(), subscription: 'pro', siteLimit: '5' }
    const payload = createPayload(values, admin, { ghg: 'enabled' })
    expect(payload).toMatchObject({ siteLimit: 5, userLimit: null, adminName: 'Ada Obi' })
    expect(payload).not.toHaveProperty('featureAccess')
  })

  it('sends feature access for a custom plan only', () => {
    const values = { ...initialValues(), subscription: 'custom' }
    expect(createPayload(values, admin, { ghg: 'locked' })).toMatchObject({
      featureAccess: { ghg: 'locked' },
    })
  })
})
