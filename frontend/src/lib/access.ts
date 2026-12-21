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

// The site list: open to every client of an org with GHG on.
export const ORG_HOME = '/sites'
export const DASHBOARD_HOME = '/ghg-emission/dashboard/allsites'

/** The GHG dashboard needs both keys, as its API does (dashboard.md "Actors"). */
export function showsGhgDashboard(features: FeatureStates): boolean {
  return (
    effectiveState(features, 'ghg') === 'enabled' &&
    effectiveState(features, 'dashboards.ghg') === 'enabled'
  )
}

/** Today's landing (src/app/page.tsx:34-37): the GHG dashboard when it is on, else the sites. */
export function orgHome(features: FeatureStates): typeof DASHBOARD_HOME | typeof ORG_HOME {
  return showsGhgDashboard(features) ? DASHBOARD_HOME : ORG_HOME
}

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
  const states = features ?? {}
  return effectiveState(states, 'ghg') === 'enabled' ? orgHome(states) : '/feature-unavailable'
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
  { path: '/admin/dashboard', grant: 'dashboard.view' },
  { path: '/admin/organization', grant: 'organizations.view' },
  { path: '/admin/user', grant: 'users.view' },
  { path: '/admin/emission-factors', grant: 'emission_factors.view' },
  { path: '/admin/role-management', grant: 'role_management.view' },
  { path: '/admin/audit-logs', grant: 'audit_logs.view' },
  { path: '/admin/admin-logs', grant: 'admin_logs.view' },
] as const

export const SUPER_ADMIN = 'super_admin'
export const CONTEXT_SWITCH = 'organizations.context_switch'

/** The staff bar's approvals entry, after Users: the Super Admin's queue, or for other staff
 * who log in as clients their edit-access requests (AdminLayout.tsx:104-108). */
export function approvalsNavPath(
  staff: { role: string; grants: readonly string[] } | null,
): '/admin/approvals' | '/admin/access-requests' | null {
  if (!staff) return null
  if (staff.role === SUPER_ADMIN) return '/admin/approvals'
  return staff.grants.includes(CONTEXT_SWITCH) ? '/admin/access-requests' : null
}

export function firstAdminPath(grants: readonly string[]): string {
  return ADMIN_SECTIONS.find((s) => grants.includes(s.grant))?.path ?? '/admin/access-denied'
}

const ORG_AUDIT_ROLES = new Set(['org_admin', 'owner'])

export function canReadOrgAudit(role: string): boolean {
  return ORG_AUDIT_ROLES.has(role)
}
