/** Where a signed-in person may go (accounts.md "Landing", permissions.md, navigation.md). */
import type { SessionOut } from '@/api/generated/model'

export type FeatureState = 'enabled' | 'locked' | 'hidden'
export type FeatureStates = Record<string, string>

/** Same walk as the server: a hidden or locked level wins; a missing level is hidden. */
export function effectiveState(states: FeatureStates, key: string): FeatureState {
  const parts = key.split('.')
  for (let length = 1; length <= parts.length; length++) {
    const state = states[parts.slice(0, length).join('.')]
    if (state === 'hidden' || state === 'locked') return state
    if (state !== 'enabled') return 'hidden'
  }
  return 'enabled'
}

// The GHG dashboard is today's landing page; until it is built, the org opens on its sites.
export const ORG_HOME = '/sites'

// Where the server's site gate sends a client before any org page (sites.md, accounts.md).
const SITE_GATE_PAGES = {
  no_assign: '/no-assign',
  site_locked: '/site-locked',
  lock_sites: '/lock-sites',
} as const

function sitePage(session: SessionOut): Destination | null {
  const gate = session.siteGate
  return gate === 'ok' ? null : SITE_GATE_PAGES[gate]
}

const PANEL_ADMINS = new Set(['super_admin', 'admin'])

export type Destination = `/${string}` | 'stop-login-as'

export function landingFor(
  session: SessionOut | null,
  features: FeatureStates | null,
  panel?: string,
): Destination {
  if (!session) return '/login'
  if (session.impersonation) return 'stop-login-as'
  if (PANEL_ADMINS.has(session.user.platformRole)) return '/admin'
  if (!session.org) return session.staff ? '/admin' : '/feature-unavailable'
  if (session.staff && panel !== 'org') return '/choose-panel'
  const blocked = sitePage(session)
  if (blocked) return blocked
  return effectiveState(features ?? {}, 'ghg') === 'enabled' ? ORG_HOME : '/feature-unavailable'
}

export function adminGate(session: SessionOut | null): 'ok' | Destination {
  if (!session) return '/login'
  if (session.impersonation) return 'stop-login-as'
  return session.staff ? 'ok' : '/'
}

export function orgGate(session: SessionOut | null): 'ok' | Destination {
  if (!session) return '/login'
  if (!session.org) return '/'
  if (!session.impersonation && PANEL_ADMINS.has(session.user.platformRole)) return '/'
  return sitePage(session) ?? 'ok'
}

export const ADMIN_SECTIONS = [
  { path: '/admin/organization', grant: 'organizations.view' },
  { path: '/admin/user', grant: 'users.view' },
  { path: '/admin/emission-factors', grant: 'emission_factors.view' },
  { path: '/admin/role-management', grant: 'role_management.view' },
  { path: '/admin/audit-logs', grant: 'audit_logs.view' },
  { path: '/admin/admin-logs', grant: 'admin_logs.view' },
] as const

export function firstAdminPath(grants: readonly string[]): string {
  return ADMIN_SECTIONS.find((s) => grants.includes(s.grant))?.path ?? '/admin/access-denied'
}

const ORG_AUDIT_ROLES = new Set(['org_admin', 'owner'])

export function canReadOrgAudit(role: string): boolean {
  return ORG_AUDIT_ROLES.has(role)
}
