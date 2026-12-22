/** Settings opens in a window over the page the person was on (ADR 0035). Its place lives in the
 * history entry's state, so the page underneath keeps its own address, search and form. */
import { useNavigate } from '@tanstack/react-router'

import { type AuditSearch } from '@/lib/audit'

import { canReadOrgAudit } from './access'

export const SECTIONS = [
  'profile',
  'organization',
  'operational-data',
  'sites-users',
  'activity-logs',
] as const
export type Section = (typeof SECTIONS)[number]

export interface SettingsPlace {
  section: Section
  /** The activity log's filters. */
  log?: AuditSearch
}

declare module '@tanstack/react-router' {
  interface HistoryState {
    settings?: SettingsPlace
  }
}

export const isSection = (value: string): value is Section => SECTIONS.includes(value as Section)

/** Operational data is the org admin's (UpdateOrganization.tsx:76), the activity log for org
 * admins and owners (audit D1). */
export function sectionsFor(role: string): Section[] {
  return SECTIONS.filter(
    (section) =>
      (section !== 'operational-data' || role === 'org_admin') &&
      (section !== 'activity-logs' || canReadOrgAudit(role)),
  )
}

/** Opens the window over the current page, or moves it (`replace`), so one Back closes it. The
 * address bar shows the section's own address, which opens on its own in a new tab. */
export function useOpenSettings() {
  const navigate = useNavigate()
  return (place: SettingsPlace, { replace = false } = {}) =>
    void navigate({
      to: '.',
      search: true,
      state: { settings: place },
      mask: { to: '/setting/$tab', params: { tab: place.section }, search: place.log ?? {} },
      resetScroll: false,
      replace,
    })
}
