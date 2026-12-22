import { describe, expect, it } from 'vitest'

import type { OrgMetricRow } from '@/api/generated/model'

import { yearChange } from './operational'

const row = (values: Partial<OrgMetricRow>) =>
  ({ revenueCurrency: 'USD', productionUnit: 'kg', ...values }) as OrgMetricRow

describe('yearChange', () => {
  it('is the change on last year', () => {
    expect(yearChange('revenue', row({ revenue: '110' }), row({ revenue: '100' }))).toBeCloseTo(0.1)
    expect(
      yearChange('employeeCount', row({ employeeCount: 90 }), row({ employeeCount: 100 })),
    ).toBe(-0.1)
  })

  it('is nothing when a year has no figure, or 0', () => {
    expect(yearChange('revenue', row({ revenue: '110' }), null)).toBeNull()
    expect(yearChange('revenue', row({ revenue: '110' }), row({ revenue: '0' }))).toBeNull()
    expect(yearChange('revenue', row({}), row({ revenue: '100' }))).toBeNull()
  })

  it('never compares two currencies or units', () => {
    const last = row({ revenue: '100', revenueCurrency: 'EUR', employeeCount: 100 })
    expect(yearChange('revenue', row({ revenue: '110' }), last)).toBeNull()
    expect(yearChange('employeeCount', row({ employeeCount: 110 }), last)).toBeCloseTo(0.1)
  })
})
