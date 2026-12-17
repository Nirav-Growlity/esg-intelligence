import { describe, expect, it } from 'vitest'

import { columnWidths, ipShown, parseStaffSearch, userShown } from './staff-dashboard'

const NOW = new Date('2026-12-17T20:00:00Z')

describe('parseStaffSearch', () => {
  it('opens on the current UTC month up to today', () => {
    expect(parseStaffSearch({}, NOW)).toEqual({
      page: 1,
      pageSize: 10,
      from: '2026-12-01',
      to: '2026-12-17',
    })
  })

  it('treats empty dates as no filter', () => {
    expect(parseStaffSearch({ from: '', to: '' }, NOW)).toMatchObject({
      from: '2026-12-01',
      to: '2026-12-17',
    })
  })

  it('takes the UTC day, not the local one', () => {
    expect(parseStaffSearch({}, new Date('2027-01-01T02:00:00+05:30'))).toMatchObject({
      from: '2026-12-01',
      to: '2026-12-31',
    })
  })

  it('keeps real dates and leaves a bad bound open', () => {
    expect(parseStaffSearch({ from: '2026-02-01', to: '2026-02-30' }, NOW)).toEqual({
      page: 1,
      pageSize: 10,
      from: '2026-02-01',
    })
    expect(parseStaffSearch({ to: '2026-03-01' }, NOW)).toEqual({
      page: 1,
      pageSize: 10,
      to: '2026-03-01',
    })
  })

  it('drops both bounds of a reversed range', () => {
    expect(parseStaffSearch({ from: '2026-03-02', to: '2026-03-01' }, NOW)).toEqual({
      page: 1,
      pageSize: 10,
    })
  })

  it('falls back to page 1 and 10 rows, at most 100', () => {
    expect(parseStaffSearch({ page: '0', pageSize: 'x' }, NOW)).toMatchObject({
      page: 1,
      pageSize: 10,
    })
    expect(parseStaffSearch({ page: 3, pageSize: 500 }, NOW)).toMatchObject({
      page: 3,
      pageSize: 100,
    })
  })
})

describe('login display', () => {
  const words = { unknownUser: 'Unknown user', deleted: (name: string) => `${name} (Deleted)` }

  it('names a deleted or unnamed user as today', () => {
    expect(userShown({ userName: 'Ana', userDeleted: false }, words)).toBe('Ana')
    expect(userShown({ userName: 'Ana', userDeleted: true }, words)).toBe('Ana (Deleted)')
    expect(userShown({ userName: '', userDeleted: true }, words)).toBe('Unknown user')
  })

  it('shows a blank or all-zero IP as not detected', () => {
    for (const ip of ['', '  ', '0.0.0.0', '::', '0:0:0:0:0:0:0:0']) {
      expect(ipShown(ip, 'Not detected')).toBe('Not detected')
    }
    expect(ipShown(' 10.0.0.1 ', 'Not detected')).toBe('10.0.0.1')
  })
})

describe('columnWidths', () => {
  it('fits each column between 12 and 40 characters', () => {
    expect(columnWidths(['Date', 'Organization'], [['1 Dec', 'x'.repeat(60)]])).toEqual([
      { wch: 12 },
      { wch: 40 },
    ])
    expect(columnWidths(['Email'], [['someone@example.com']])).toEqual([{ wch: 21 }])
  })
})
