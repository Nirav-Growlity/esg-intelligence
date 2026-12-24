import { describe, expect, it } from 'vitest'

import type { AccessRow, ChangeRow } from '@/api/generated/model'

import { decidable, mergeRequests, neighbourOf, parseApprovalsSearch, viewOf } from './requests'

const change = (id: string, createdAt: string, status = 'pending') =>
  ({ id, createdAt, status, summary: `Update ${id}`, orgId: 'org-1' }) as ChangeRow
const access = (id: string, createdAt: string, state = 'pending') =>
  ({ id, createdAt, state, orgId: 'org-1' }) as AccessRow

describe('mergeRequests', () => {
  it('puts both kinds in one list, newest first', () => {
    const items = mergeRequests(
      [change('c1', '2026-12-20T10:00:00Z'), change('c2', '2026-12-18T10:00:00Z')],
      [access('a1', '2026-12-19T10:00:00Z')],
    )
    expect(items.map((item) => item.id)).toEqual(['c1', 'a1', 'c2'])
    expect(items.map((item) => item.kind)).toEqual(['change', 'access', 'change'])
  })
})

describe('neighbourOf', () => {
  const items = mergeRequests(
    [
      change('one', '2026-12-20T10:00:00Z'),
      change('two', '2026-12-19T10:00:00Z'),
      change('three', '2026-12-18T10:00:00Z'),
    ],
    [],
  )

  it('is the next one, or the one before at the end of the list', () => {
    expect(neighbourOf(items, 'one')?.id).toBe('two')
    expect(neighbourOf(items, 'three')?.id).toBe('two')
  })

  it('is nothing when the last one is decided or the item left the list', () => {
    expect(neighbourOf(items.slice(0, 1), 'one')).toBeNull()
    expect(neighbourOf(items, 'gone')).toBeNull()
  })
})

describe('viewOf', () => {
  it('sorts each request into the view that lists it', () => {
    const [applying] = mergeRequests([change('c', '2026-12-20T10:00:00Z', 'applying')], [])
    const [rejected] = mergeRequests([change('c', '2026-12-20T10:00:00Z', 'rejected')], [])
    const [running] = mergeRequests([], [access('a', '2026-12-20T10:00:00Z', 'approved')])
    const [expired] = mergeRequests([], [access('a', '2026-12-20T10:00:00Z', 'expired')])
    expect([applying, rejected, running, expired].map(viewOf)).toEqual([
      'waiting',
      'history',
      'active',
      'history',
    ])
  })
})

describe('decidable', () => {
  it('leaves a change that is being applied alone', () => {
    const [pending, applying] = mergeRequests(
      [change('c1', '2026-12-20T10:00:00Z'), change('c2', '2026-12-19T10:00:00Z', 'applying')],
      [],
    )
    expect(decidable(pending)).toBe('decide')
    expect(decidable(applying)).toBeNull()
  })

  it('offers only revoke while access runs', () => {
    const [running] = mergeRequests([], [access('a', '2026-12-20T10:00:00Z', 'approved')])
    expect(decidable(running)).toBe('revoke')
  })
})

describe('parseApprovalsSearch', () => {
  it('keeps the links of the old page working', () => {
    expect(parseApprovalsSearch({ tab: 'access' })).toEqual({ type: 'access' })
    expect(parseApprovalsSearch({ id: 'c1' })).toEqual({ id: 'c1' })
  })

  it('drops what it does not know', () => {
    expect(parseApprovalsSearch({ view: 'all', type: 'other', id: '' })).toEqual({})
    expect(parseApprovalsSearch({ view: 'history', type: 'changes' })).toEqual({
      view: 'history',
      type: 'changes',
    })
  })
})
