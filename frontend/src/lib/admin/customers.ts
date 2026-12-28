/** The customer page's addresses, sections and expiry notice (ADR 0039). */
import { differenceInCalendarDays } from 'date-fns'

import { CONTEXT_SWITCH, SUPER_ADMIN } from '@/lib/access'

/** Whole days until a plan ends, in the reader's calendar, as the date itself is shown. */
export function daysLeft(expiry: string, now = new Date()): number {
  return differenceInCalendarDays(new Date(expiry), now)
}

const SOON_DAYS = 30

export type ExpiryNotice = { kind: 'expired' | 'today' | 'soon'; days: number }

/** What to say beside an expiry date, or nothing while it is far off. */
export function expiryNotice(expiry: string, now = new Date()): ExpiryNotice | null {
  const days = daysLeft(expiry, now)
  if (days < 0) return { kind: 'expired', days }
  if (days === 0) return { kind: 'today', days }
  return days <= SOON_DAYS ? { kind: 'soon', days } : null
}

const LOOK_AHEAD_DAYS = 60

/** Plans about to end, soonest first, after those that ended in the last weeks. One that ended
 * long ago is not news, and would push the next ones out of a short list. */
export function endingPlans<Org extends { expiryDate: string }>(
  orgs: readonly Org[],
  now = new Date(),
): Org[] {
  return orgs
    .map((org) => ({ org, days: daysLeft(org.expiryDate, now) }))
    .filter(({ days }) => days >= -SOON_DAYS && days <= LOOK_AHEAD_DAYS)
    .sort((a, b) => a.days - b.days)
    .map(({ org }) => org)
}

export const CUSTOMER_SECTIONS = [
  'overview',
  'details',
  'plan',
  'sites',
  'users',
  'requests',
  'history',
  'agents',
] as const
export type CustomerSection = (typeof CUSTOMER_SECTIONS)[number]

const ROOT = '/admin/organization'

export function customerPath(orgId: string, section: CustomerSection = 'overview'): string {
  return section === 'overview' ? `${ROOT}/${orgId}` : `${ROOT}/${orgId}/${section}`
}

/** The customer a page is about, and which part of it is open. */
export function customerAt(pathname: string): { orgId: string; section: CustomerSection } | null {
  if (!pathname.startsWith(`${ROOT}/`)) return null
  const [orgId, part] = pathname.slice(ROOT.length + 1).split('/')
  if (!orgId || orgId === 'create') return null
  return { orgId, section: CUSTOMER_SECTIONS.find((s) => s === part) ?? 'overview' }
}

type Staff = { role: string; grants: readonly string[] }

/** The parts of a customer this person may open; each route checks the same rule. */
export function customerSections(staff: Staff): CustomerSection[] {
  return CUSTOMER_SECTIONS.filter((section) => maySee(staff, section))
}

function maySee({ role, grants }: Staff, section: CustomerSection): boolean {
  if (section === 'users') return grants.includes('users.view')
  if (section === 'requests') return role === SUPER_ADMIN || grants.includes(CONTEXT_SWITCH)
  if (section === 'history') {
    return grants.includes('audit_logs.view') || grants.includes('admin_logs.view')
  }
  return true
}

/** Whether this person's screens may read feature access (`GET /orgs/feature-matrix`). */
export function readsFeatures(grants: readonly string[]): boolean {
  return grants.includes('organizations.create') || grants.includes('organizations.update')
}
