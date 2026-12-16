import { ALL_SITES, offersAllSites, siteRedirect } from './sites'

const A = { id: 'a', name: 'Plant A' }
const B = { id: 'b', name: 'Plant B' }

describe('siteRedirect', () => {
  it('sends a restricted user with one site from all sites to that site', () => {
    expect(siteRedirect(ALL_SITES, { sites: [A], hasAllSitesAccess: true }, 'user')).toBe('a')
    expect(siteRedirect(ALL_SITES, { sites: [A], hasAllSitesAccess: false }, 'user')).toBe('a')
  })

  it('sends a restricted user with several sites, but not all, to the first one', () => {
    expect(siteRedirect(ALL_SITES, { sites: [A, B], hasAllSitesAccess: false }, 'user')).toBe('a')
  })

  it('keeps a user who reaches every site, and the org admin, on all sites', () => {
    expect(siteRedirect(ALL_SITES, { sites: [A, B], hasAllSitesAccess: true }, 'user')).toBeNull()
    expect(siteRedirect(ALL_SITES, { sites: [A], hasAllSitesAccess: true }, 'org_admin')).toBeNull()
  })

  it('leaves a chosen site and an empty list alone', () => {
    expect(siteRedirect('b', { sites: [A, B], hasAllSitesAccess: false }, 'user')).toBeNull()
    expect(siteRedirect(ALL_SITES, { sites: [], hasAllSitesAccess: false }, 'user')).toBeNull()
  })
})

describe('offersAllSites', () => {
  it('offers "All Site" only to users who reach every site, unless they have one', () => {
    expect(offersAllSites({ sites: [A, B], hasAllSitesAccess: true }, 'user')).toBe(true)
    expect(offersAllSites({ sites: [A, B], hasAllSitesAccess: false }, 'user')).toBe(false)
    expect(offersAllSites({ sites: [A], hasAllSitesAccess: true }, 'user')).toBe(false)
    expect(offersAllSites({ sites: [A], hasAllSitesAccess: true }, 'org_admin')).toBe(true)
  })
})
