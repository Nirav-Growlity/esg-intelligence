import { describe, expect, it } from 'vitest'

import { footerTotal } from './totals'

const row = (emission: string | null, approvalStatus: string | null = null, info = {}) => ({
  emission,
  approvalStatus,
  info,
})

describe('footerTotal', () => {
  it('sums every row while no row has a status', () => {
    expect(footerTotal([row('2.431596'), row('0.0011')])).toBe(2.43)
  })

  it('sums only approved rows once any row has a status', () => {
    expect(footerTotal([row('1.5', 'approved'), row('10', 'review'), row('3', 'rejected')])).toBe(
      1.5,
    )
  })

  it('falls back to the stored emissions, then totalConsumption, and skips the rest', () => {
    expect(
      footerTotal([
        row(null, null, { emissions: 1.25 }),
        row(null, null, { totalConsumption: '2' }),
        row(null, null, {}),
        row('abc'),
      ]),
    ).toBe(3.25)
  })

  it('rounds the double sum as toFixed(2) does', () => {
    expect(footerTotal([row('0.1'), row('0.2')])).toBe(0.3)
    expect(footerTotal([row('0.00013')])).toBe(0)
    expect(footerTotal([row('1.005')])).toBe(1)
  })

  it('is 0 with no rows', () => {
    expect(footerTotal([])).toBe(0)
  })
})
