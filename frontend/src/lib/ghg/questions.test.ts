import { describe, expect, it } from 'vitest'

import {
  byScope,
  categoryFromSlug,
  entryTarget,
  featureFor,
  fromSlugs,
  methodologyFromSlug,
  methodologySlug,
  neighbours,
  nextWrapping,
  PROTOCOL_STEPS,
  siteEntry,
} from './questions'

describe('fromSlugs', () => {
  it('finds a question by scope and slug', () => {
    expect(fromSlugs('scope-1', 'mobile-combustion').code).toBe('Q2')
    expect(fromSlugs('scope-3', 'waste-generated-operations').code).toBe('Q10')
    expect(fromSlugs('scope-2', 'renewable-avoided-emissions').code).toBe('Q19')
    expect(fromSlugs('Scope-1', 'Mobile-Combustion').code).toBe('Q2')
  })

  it('maps the legacy scope-3 slugs', () => {
    expect(fromSlugs('scope-3', 'fuel-energy-related-activities').code).toBe('Q8')
    expect(fromSlugs('scope-3', 'upstream-leased-assets').code).toBe('Q13')
    expect(fromSlugs('scope-3', 'downstream-leased-assets').code).toBe('Q18')
  })

  it('searches the DEFRA slugs first, then the categories under any scope', () => {
    expect(fromSlugs('scope-3', 'business-travel').code).toBe('Q11')
    expect(fromSlugs('scope-3', 'purchased-goods-services').code).toBe('Q6')
    expect(fromSlugs('scope-3', 'fuel-energy-activities').code).toBe('C3')
    expect(fromSlugs('scope-1', 'investments').code).toBe('C15')
    expect(fromSlugs('scope-1', 'upstream-leased-assets').code).toBe('C8')
    expect(fromSlugs('scope-3-ghg', 'purchased-goods-services').code).toBe('C1')
  })

  it('falls back by scope for a slug no question or category has', () => {
    expect(fromSlugs('scope-2', 'nope').code).toBe('Q4')
    expect(fromSlugs('scope-3', 'nope').code).toBe('Q6')
    expect(fromSlugs('scope-1', 'purchased-electricity').code).toBe('Q1')
    expect(fromSlugs('anything', 'nope').code).toBe('Q1')
    expect(fromSlugs('scope-1', 'fuel-energy-related-activities').code).toBe('Q1')
  })
})

describe('the methodology route', () => {
  it('resolves a category slug, falling back to C1', () => {
    expect(categoryFromSlug('business-travel').code).toBe('C6')
    expect(categoryFromSlug('Franchises').code).toBe('C14')
    expect(categoryFromSlug('nope').code).toBe('C1')
  })

  it('reads short and long methodology slugs', () => {
    expect(methodologyFromSlug('average-data')).toBe('average_data_method')
    expect(methodologyFromSlug('Spend-Based-Method')).toBe('spend_based_method')
    expect(methodologyFromSlug('hybrid')).toBe('hybrid_method')
    expect(methodologyFromSlug('frenchises-specific-method')).toBe('frenchises_specific_method')
    expect(methodologyFromSlug('direct-use-phase-emissions')).toBe('direct_use_phase_emissions')
    expect(methodologySlug('investmentspecific_method')).toBe('investmentspecific-method')
    expect(methodologySlug('average_data_method')).toBe('average-data-method')
  })

  it('builds the page of a question or a category', () => {
    expect(entryTarget('s', { code: 'Q11' })).toEqual({
      to: '/ghg-emission/$siteId/$scopeSlug/$categorySlug',
      params: { siteId: 's', scopeSlug: 'scope-3', categorySlug: 'business-travel' },
    })
    expect(entryTarget('s', { code: 'C6', methodology: 'fuel_based_method' })).toEqual({
      to: '/ghg-emission/$siteId/scope-3/$categorySlug/$methodologySlug',
      params: {
        siteId: 's',
        categorySlug: 'business-travel',
        methodologySlug: 'fuel-based-method',
      },
    })
    expect(entryTarget('s', { code: 'C2' }).params).toMatchObject({
      methodologySlug: 'average-product-based-method',
    })
  })
})

describe('scope order and features', () => {
  it('orders a scope by number', () => {
    expect(byScope('2').map((q) => q.code)).toEqual(['Q4', 'Q5', 'Q19'])
    expect(byScope('3')).toHaveLength(13)
  })

  it('gates by number, so Q17 and Q19 need Scope 3 DEFRA, and every category the protocol', () => {
    expect(featureFor('Q3')).toBe('ghg.scope1')
    expect(featureFor('Q5')).toBe('ghg.scope2')
    expect(featureFor('Q19')).toBe('ghg.scope3.defra')
    expect(featureFor('C1')).toBe('ghg.scope3.protocol')
    expect(featureFor('C15')).toBe('ghg.scope3.protocol')
  })

  it('wraps Skip & Next to the first step and stops Previous/Next at the ends', () => {
    expect(nextWrapping('Q3')).toEqual({ code: 'Q1' })
    expect(nextWrapping('Q4')).toEqual({ code: 'Q5' })
    expect(neighbours({ code: 'Q1' }).previous).toBeUndefined()
    expect(neighbours({ code: 'Q1' }).next?.code).toBe('Q2')
    expect(neighbours({ code: 'Q19' }).next).toBeUndefined()
  })
})

describe('the GHG Protocol walk', () => {
  it('steps through every methodology of every category', () => {
    expect(PROTOCOL_STEPS).toHaveLength(42)
    expect(neighbours({ code: 'C1', methodology: 'average_data_method' })).toEqual({
      previous: undefined,
      next: { code: 'C1', methodology: 'spend_based_method' },
    })
    expect(neighbours({ code: 'C1', methodology: 'hybrid_method' }).next).toEqual({
      code: 'C2',
      methodology: 'average_product_based_method',
    })
    expect(neighbours({ code: 'C15', methodology: 'average_data_method' })).toEqual({
      previous: { code: 'C15', methodology: 'investment_specific_method' },
      next: undefined,
    })
  })

  it('has no neighbours for a methodology the walk lacks', () => {
    expect(neighbours({ code: 'C14', methodology: 'frenchises_specific_method' })).toEqual({})
    expect(neighbours({ code: 'C4', methodology: 'site_specific_method' })).toEqual({})
  })

  it('skips to the next category on its first methodology, wrapping C15 to C1', () => {
    expect(nextWrapping('C4')).toEqual({ code: 'C5', methodology: 'waste_type_specific_method' })
    expect(nextWrapping('C15')).toEqual({ code: 'C1', methodology: 'average_data_method' })
  })
})

describe('siteEntry', () => {
  const states = (enabled: string[]) =>
    Object.fromEntries(
      ['ghg', 'ghg.scope1', 'ghg.scope2', 'ghg.scope3', 'ghg.scope3.defra', 'ghg.scope3.protocol']
        .map((key) => [key, key === 'ghg' || key === 'ghg.scope3' || enabled.includes(key)])
        .map(([key, on]) => [key, on ? 'enabled' : 'hidden']),
    ) as Record<string, 'enabled' | 'hidden'>

  it('opens the first enabled scope', () => {
    expect(siteEntry(states(['ghg.scope2']), 's', '3', '2026')).toEqual({
      params: { siteId: 's', scopeSlug: 'scope-2', categorySlug: 'purchased-electricity' },
      search: { month: '3', year: '2026' },
    })
  })

  it('opens C1 average data when only the GHG Protocol is on', () => {
    const entry = siteEntry(states(['ghg.scope3.protocol']), 's', '3', '2026')
    expect(entry).toEqual({
      params: { siteId: 's', scopeSlug: 'scope-3-ghg', categorySlug: 'purchased-goods-services' },
      search: { month: '3', year: '2026', methodology: 'average_data_method' },
    })
    if (!entry) throw new Error('no entry')
    expect(fromSlugs(entry.params.scopeSlug, entry.params.categorySlug).code).toBe('C1')
  })

  it('has none when no scope is enabled', () => {
    expect(siteEntry(states([]), 's', '3', '2026')).toBeNull()
  })
})
