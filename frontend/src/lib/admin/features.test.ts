import { describe, expect, it } from 'vitest'

import type { CatalogNode } from '@/api/generated/model'

import { enabledIn, limitedAreas, matchingFeatures } from './features'

const node = (key: string, label: string, children: CatalogNode[] = []): CatalogNode => ({
  key,
  label,
  children,
})
const GHG = node('ghg', 'GHG Emission', [
  node('ghg.scope1', 'Scope 1'),
  node('ghg.scope3', 'Scope 3', [node('ghg.scope3.defra', 'DEFRA')]),
])
const REPORTS = node('reports', 'Reports', [node('reports.ghg', 'GHG Report')])
const TRANSLATION = node('translation', 'Language Translation')
const STATES = {
  ghg: 'enabled',
  'ghg.scope1': 'enabled',
  'ghg.scope3': 'locked',
  'ghg.scope3.defra': 'enabled',
  reports: 'enabled',
  'reports.ghg': 'enabled',
  translation: 'hidden',
}

describe('enabledIn', () => {
  it('counts what a person can use, so a locked parent closes what is under it', () => {
    expect(enabledIn(GHG, STATES)).toEqual({ on: 1, total: 3 })
  })
})

describe('matchingFeatures', () => {
  it('keeps the way down to a match', () => {
    const found = matchingFeatures([GHG, REPORTS, TRANSLATION], 'defra')
    expect(found.map(({ node: { key }, depth }) => [key, depth])).toEqual([
      ['ghg', 0],
      ['ghg.scope3', 1],
      ['ghg.scope3.defra', 2],
    ])
  })

  it('shows everything under a match', () => {
    const found = matchingFeatures([GHG, REPORTS, TRANSLATION], 'reports')
    expect(found.map(({ node: { key } }) => key)).toEqual(['reports', 'reports.ghg'])
  })

  it('finds nothing for other words', () => {
    expect(matchingFeatures([GHG], 'nothing')).toEqual([])
  })
})

describe('limitedAreas', () => {
  it('lists the areas that are off, and those with something off inside', () => {
    expect(limitedAreas([GHG, REPORTS, TRANSLATION], STATES)).toEqual([
      { key: 'ghg', label: 'GHG Emission', state: 'enabled', on: 1, total: 3 },
      { key: 'translation', label: 'Language Translation', state: 'hidden', on: 0, total: 0 },
    ])
  })
})
