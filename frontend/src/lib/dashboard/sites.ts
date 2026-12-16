/** The dashboard's site rules (dashboard.md "Actors", O3 rule 8). */
import type { DashboardSite } from '@/api/generated/model'

export const ALL_SITES = 'allsites'

interface SiteData {
  sites: DashboardSite[]
  hasAllSitesAccess: boolean
}

/** Only the org admin reaches every site (sites/access.py `reaches_all_sites`). */
const restricted = (role: string) => role !== 'org_admin'

/** Whether the "All Site" choice is offered. A restricted user with one site, or with several
 * but not every site of the org, has none. */
export function offersAllSites(data: SiteData, role: string): boolean {
  if (!data.hasAllSitesAccess) return false
  return !(restricted(role) && data.sites.length === 1)
}

/** The site to move to from `allsites`, or null to stay: a restricted user with one site goes
 * to it (page.tsx:29), one without the all-sites choice to the first assigned site (:111). */
export function siteRedirect(site: string, data: SiteData, role: string): string | null {
  if (site !== ALL_SITES || data.sites.length === 0) return null
  return offersAllSites(data, role) ? null : data.sites[0].id
}
