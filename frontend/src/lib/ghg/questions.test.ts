import { describe, expect, it } from 'vitest'

import { byScope, featureFor, fromSlugs, neighbours, nextWrapping } from './questions'

describe('fromSlugs', () => {
  it('finds a question by scope and slug', () => {
    expect(fromSlugs('scope-1', 'mobile-combustion').code).toBe('Q2')
    expect(fromSlugs('scope-3', 'waste-generated-operations').code).toBe('Q10')
    expect(fromSlugs('scope-2', 'renewable-avoided-emissions').code).toBe('Q19')
  })

  it('maps the legacy scope-3 slugs', () => {
    expect(fromSlugs('scope-3', 'fuel-energy-related-activities').code).toBe('Q8')
    expect(fromSlugs('scope-3', 'upstream-leased-assets').code).toBe('Q13')
    expect(fromSlugs('scope-3', 'downstream-leased-assets').code).toBe('Q18')
  })

  it('falls back by scope for an unknown slug or a slug of another scope', () => {
    expect(fromSlugs('scope-2', 'nope').code).toBe('Q4')
    expect(fromSlugs('scope-3', 'nope').code).toBe('Q6')
    expect(fromSlugs('scope-1', 'purchased-electricity').code).toBe('Q1')
    expect(fromSlugs('anything', 'nope').code).toBe('Q1')
    expect(fromSlugs('scope-1', 'fuel-energy-related-activities').code).toBe('Q1')
  })
})

describe('scope order and features', () => {
  it('orders a scope by number', () => {
    expect(byScope('2').map((q) => q.code)).toEqual(['Q4', 'Q5', 'Q19'])
    expect(byScope('3')).toHaveLength(13)
  })

  it('gates by number, so Q17 and Q19 need Scope 3 DEFRA', () => {
    expect(featureFor('Q3')).toBe('ghg.scope1')
    expect(featureFor('Q5')).toBe('ghg.scope2')
    expect(featureFor('Q19')).toBe('ghg.scope3.defra')
  })

  it('wraps Skip & Next to the first step and stops Previous/Next at the ends', () => {
    expect(nextWrapping('Q3').code).toBe('Q1')
    expect(nextWrapping('Q4').code).toBe('Q5')
    expect(neighbours('Q1').previous).toBeUndefined()
    expect(neighbours('Q1').next?.code).toBe('Q2')
    expect(neighbours('Q19').next).toBeUndefined()
  })
})
