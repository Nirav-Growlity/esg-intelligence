import { distanceKm, findAirport, loadAirports, roundedDistance, searchAirports } from './airports'

// The real airport-data-js 2.0.0: these are the values today's app stores.
beforeAll(async () => {
  await loadAirports()
}, 30_000)

describe('airports', () => {
  it('rounds DEL to LHR to 6732 km', async () => {
    expect(await distanceKm('DEL', 'LHR')).toBeCloseTo(6731.61, 2)
    expect(await roundedDistance('DEL', 'LHR')).toBe(6732)
  })

  it('gives BOM to DEL the same distance both ways', async () => {
    expect(await distanceKm('BOM', 'DEL')).toBe(await distanceKm('DEL', 'BOM'))
    expect(await roundedDistance('BOM', 'DEL')).toBe(1137)
    expect(await roundedDistance('del', 'bom')).toBe(1137)
  })

  it('has no distance for an unknown code or the same airport', async () => {
    expect(await distanceKm('ZZZ', 'DEL')).toBeNull()
    expect(await roundedDistance('ZZZ', 'DEL')).toBeNull()
    expect(await roundedDistance('DEL', 'DEL')).toBeNull()
  })

  it('finds an airport by its upper-case IATA code only', async () => {
    expect(await findAirport('LHR')).toMatchObject({ code: 'LHR', countryCode: 'GB' })
    expect(await findAirport('lhr')).toBeNull()
    expect(await findAirport('ZZZ')).toBeNull()
  })

  it('suggests up to 10 airports from 2 characters', async () => {
    expect(await searchAirports('l')).toEqual([])
    const found = await searchAirports('london')
    expect(found.length).toBeGreaterThan(0)
    expect(found.length).toBeLessThanOrEqual(10)
    expect((await searchAirports('LHR')).map((a) => a.code)).toContain('LHR')
  })
})
