import { accessBadge, openRequest, reviewAction, startingHours } from './access'

describe('access request states', () => {
  it('labels and tones each state as today', () => {
    expect(accessBadge({ state: 'pending', expiresAt: null })).toEqual({
      key: 'pending',
      tone: 'warning',
      until: null,
    })
    expect(accessBadge({ state: 'expired', expiresAt: '2026-01-01T10:00:00Z' })).toEqual({
      key: 'expired',
      tone: 'muted',
      until: null,
    })
    expect(accessBadge({ state: 'rejected', expiresAt: null }).tone).toBe('outline')
    expect(accessBadge({ state: 'revoked', expiresAt: null }).tone).toBe('outline')
    expect(accessBadge({ state: 'cancelled', expiresAt: null }).tone).toBe('muted')
  })

  it('shows an active grant until its end', () => {
    expect(accessBadge({ state: 'approved', expiresAt: '2026-12-16T12:00:00Z' })).toEqual({
      key: 'approved',
      tone: 'success',
      until: '2026-12-16T12:00:00Z',
    })
  })

  it('shows an unknown state as stored', () => {
    expect(accessBadge({ state: 'odd', expiresAt: null }).key).toBeNull()
  })

  it('names the row action by state', () => {
    expect(reviewAction('pending')).toBe('review')
    expect(reviewAction('approved')).toBe('manage')
    expect(reviewAction('expired')).toBe('view')
  })
})

describe('asking for access', () => {
  const rows = [
    { orgId: 'a', state: 'pending' },
    { orgId: 'b', state: 'approved' },
    { orgId: 'c', state: 'expired' },
  ]

  it('blocks a second request while one waits or a grant runs', () => {
    expect(openRequest(rows, 'a')).toBe('pending')
    expect(openRequest(rows, 'b')).toBe('approved')
    expect(openRequest(rows, 'c')).toBeNull()
    expect(openRequest(rows, 'd')).toBeNull()
  })

  it('starts a decision from the requested hours when they are a choice', () => {
    expect(startingHours(8)).toBe(8)
    expect(startingHours(3)).toBe(1)
  })
})
