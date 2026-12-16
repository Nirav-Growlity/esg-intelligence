import { axisAmount, chartAmount, kpiAmount, kpiShare, pieAmount, pieShare } from './format'

describe('KPI figures (C8)', () => {
  it('shows two decimals with separators', () => {
    expect(kpiAmount(1234.5, 'en')).toBe('1,234.50')
    expect(kpiAmount(10.004, 'en')).toBe('10.00')
    expect(kpiAmount(0.004, 'en')).toBe('0.00')
  })

  it('shows 0 for zero or below', () => {
    expect(kpiAmount(0, 'en')).toBe('0')
    expect(kpiAmount(-3.2, 'en')).toBe('0')
  })

  it('follows the locale', () => {
    expect(kpiAmount(1234.5, 'de')).toBe('1.234,50')
  })
})

describe('KPI share of total', () => {
  it('has two decimals', () => {
    expect(kpiShare(10.5, 20, 'en')).toBe('52.50%')
    expect(kpiShare(1, 3, 'en')).toBe('33.33%')
  })

  it('is 0.00% when the total is zero or below', () => {
    expect(kpiShare(5, 0, 'en')).toBe('0.00%')
    expect(kpiShare(5, -1, 'en')).toBe('0.00%')
  })
})

describe('donut figures', () => {
  it('shows at most two decimals, and four below 0.01', () => {
    expect(pieAmount(1234.567, 'en')).toBe('1,234.57')
    expect(pieAmount(12, 'en')).toBe('12')
    expect(pieAmount(0.0042, 'en')).toBe('0.0042')
  })

  it('shows shares with one decimal, <0.01% below that, 0% with no total', () => {
    expect(pieShare(1, 3, 'en')).toBe('33.3%')
    expect(pieShare(0.00001, 1, 'en')).toBe('<0.01%')
    expect(pieShare(1, 0, 'en')).toBe('0%')
  })
})

describe('chart text', () => {
  it('shows tooltip values with two decimals and their sign', () => {
    expect(chartAmount(-1.5, 'en')).toBe('-1.50')
  })

  it('makes large axis ticks compact', () => {
    expect(axisAmount(2500, 'en')).toBe('2,500')
    expect(axisAmount(20000, 'en')).toBe('20K')
  })
})
