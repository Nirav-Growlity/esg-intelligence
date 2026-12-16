import { atSiteLimit, matchesSite } from './sites'

const SITE = {
  name: 'Chakan Plant',
  siteCode: 'PUNE-001',
  type: 'Factory',
  address: '12 MIDC Road',
  city: 'Pune',
}

describe('atSiteLimit', () => {
  it('blocks a new site once live sites reach the limit', () => {
    expect(atSiteLimit(4, 5)).toBe(false)
    expect(atSiteLimit(5, 5)).toBe(true)
    expect(atSiteLimit(7, 5)).toBe(true)
  })

  it('never blocks an org without a limit', () => {
    expect(atSiteLimit(500, null)).toBe(false)
  })
})

describe('matchesSite', () => {
  it('finds a site by name, code, type, address or city, ignoring case', () => {
    for (const query of ['chakan', 'pune-0', 'factory', 'midc', 'PUNE']) {
      expect(matchesSite(SITE, query)).toBe(true)
    }
  })

  it('keeps every site for an empty query and drops the rest', () => {
    expect(matchesSite(SITE, '  ')).toBe(true)
    expect(matchesSite(SITE, 'warehouse')).toBe(false)
  })
})
