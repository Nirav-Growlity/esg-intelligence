import { describe, expect, it } from 'vitest'

import type { FormField } from './form-engine'
import {
  factorColumns,
  forMethodology,
  hasBulkImport,
  methodologyTitle,
  pageMethodology,
  valuesAfterSave,
} from './protocol'

const field = (id: string, methodology?: string, operator = 'equals'): FormField => ({
  id,
  type: 'text',
  visibility: methodology
    ? { conditions: [{ field: 'methodology', operator, value: methodology }] }
    : null,
})

describe('pageMethodology', () => {
  const options = [
    { value: 'frenchises_specific_method', label: 'Franchises' },
    { value: 'average_data_method', label: 'Average' },
  ]

  it('keeps a methodology the walk or the form knows', () => {
    expect(pageMethodology('C14', 'franchise_specific_method', options)).toBe(
      'franchise_specific_method',
    )
    expect(pageMethodology('C14', 'frenchises_specific_method', options)).toBe(
      'frenchises_specific_method',
    )
    expect(pageMethodology('C7', 'spend_based_method', [])).toBe('spend_based_method')
  })

  it("opens the form's first option for any other, else the walk's first", () => {
    expect(pageMethodology('C14', 'nope', options)).toBe('frenchises_specific_method')
    expect(pageMethodology('C1', '', [])).toBe('average_data_method')
  })

  it('keeps the asked methodology when the options could not be loaded', () => {
    expect(pageMethodology('C15', 'investmentspecific_method', null)).toBe(
      'investmentspecific_method',
    )
  })
})

describe('methodology fields', () => {
  it('keeps fields without a methodology condition and those of the methodology', () => {
    expect(forMethodology(field('remark'), 'hybrid_method')).toBe(true)
    expect(forMethodology(field('hb_unit', 'hybrid_method'), 'hybrid_method')).toBe(true)
    expect(forMethodology(field('hb_unit', 'Hybrid_Method', '==='), 'hybrid_method')).toBe(true)
    expect(forMethodology(field('sb_unit', 'spend_based_method'), 'hybrid_method')).toBe(false)
    expect(forMethodology(field('methodology'), 'hybrid_method')).toBe(false)
  })

  it('names a methodology the messages lack in title case', () => {
    expect(methodologyTitle('franchise_specific_method')).toBe('Franchise Specific Method')
  })
})

describe('factorColumns', () => {
  it('always shows source and factor for a DEFRA question', () => {
    expect(factorColumns('Q1', [])).toEqual({ source: true, factor: true })
  })

  it('shows them for a category only when some row has one', () => {
    expect(factorColumns('C14', [])).toEqual({ source: false, factor: false })
    expect(
      factorColumns('C1', [
        { info: { emissionSourceLabel: '-', emissionFactor: '' } },
        { info: { emissionSource: 'DESNZ' } },
      ]),
    ).toEqual({ source: true, factor: false })
    expect(factorColumns('C8', [{ info: { emissionFactor: 0 } }])).toEqual({
      source: false,
      factor: true,
    })
  })
})

describe('hasBulkImport', () => {
  it('covers every question and the listed methodologies', () => {
    expect(hasBulkImport('Q19')).toBe(true)
    expect(hasBulkImport('C4', 'site_specific_method')).toBe(true)
    expect(hasBulkImport('C14', 'frenchises_specific_method')).toBe(true)
    expect(hasBulkImport('C14', 'franchise_specific_method')).toBe(false)
    expect(hasBulkImport('C1')).toBe(false)
  })
})

describe('valuesAfterSave', () => {
  it('starts over with the defaults', () => {
    const defaults = { methodology: 'average_data_method' }
    expect(valuesAfterSave('C1', defaults, { ...defaults, consumption: 4 })).toEqual(defaults)
  })

  it('keeps the trip choices of C6', () => {
    expect(
      valuesAfterSave(
        'C6',
        { methodology: 'distance_based_method' },
        {
          methodology: 'distance_based_method',
          travel_category: 'air',
          travel: 900,
          country: 'IN',
          reporting_year: '2025',
        },
      ),
    ).toEqual({
      methodology: 'distance_based_method',
      travel_category: 'air',
      travel_mode: undefined,
      country: 'IN',
      fb_travel_mode: undefined,
      fb_fuel_type: undefined,
      reporting_year: '2025',
    })
  })
})
