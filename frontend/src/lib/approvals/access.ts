import type { AccessRow } from '@/api/generated/model'

/** The durations a request may ask for and a grant may give (admin-access.ts:36). */
export const ACCESS_HOURS = [1, 2, 4, 8, 24, 48] as const

export const MIN_REASON = 10
export const MAX_NOTE = 1000

export type AccessState = 'pending' | 'approved' | 'expired' | 'rejected' | 'revoked' | 'cancelled'
export type AccessTone = 'warning' | 'success' | 'muted' | 'outline'

const STATES: Record<AccessState, AccessTone> = {
  pending: 'warning',
  approved: 'success',
  expired: 'muted',
  rejected: 'outline',
  revoked: 'outline',
  cancelled: 'muted',
}

const isState = (value: string): value is AccessState => value in STATES

/** The badge for a request: its message key under `approvals.access.states`, its tone, and
 * for an active grant the end time (access-requests.ts:30-45). An unknown state reads as
 * stored. */
export function accessBadge(row: Pick<AccessRow, 'state' | 'expiresAt'>): {
  key: AccessState | null
  tone: AccessTone
  until: string | null
} {
  if (!isState(row.state)) return { key: null, tone: 'outline', until: null }
  return {
    key: row.state,
    tone: STATES[row.state],
    until: row.state === 'approved' ? row.expiresAt : null,
  }
}

/** The request that blocks a new one for the organization: one waiting, or a grant still
 * running (AccessRequests.tsx:37). */
export function openRequest(
  rows: readonly Pick<AccessRow, 'orgId' | 'state'>[],
  orgId: string,
): 'pending' | 'approved' | null {
  const found = rows.find(
    (r) => r.orgId === orgId && (r.state === 'pending' || r.state === 'approved'),
  )
  return found ? (found.state as 'pending' | 'approved') : null
}

/** The hours a decision starts from: the request's, when it is one of the choices. */
export function startingHours(requested: number): number {
  return ACCESS_HOURS.find((h) => h === requested) ?? ACCESS_HOURS[0]
}

/** The row's button: Review a pending request, Manage a grant, else View. */
export function reviewAction(state: string): 'review' | 'manage' | 'view' {
  if (state === 'pending') return 'review'
  if (state === 'approved') return 'manage'
  return 'view'
}
