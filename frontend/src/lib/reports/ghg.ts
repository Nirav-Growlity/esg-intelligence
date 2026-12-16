/** The GHG report page's URL and requests (reports.md "Screens", "GHG report PDF"). Filters live
 * in the URL: `/ghg-emission/report/<allsites|site id>`, several sites as
 * `/ghg-emission/report?sites=a,b`, plus `myear`, `start` and `end` (yyyy-MM-dd). */
import { endOfMonth, format, parseISO, startOfMonth } from 'date-fns'

import type { GhgReportIn, SiteListRow } from '@/api/generated/model'
import { ALL_SITES } from '@/lib/dashboard/sites'

export type MeasurementYear = 'cy' | 'fy'

export interface ReportSearch {
  myear?: MeasurementYear
  start?: string
  end?: string
  sites?: string
}

const DATE = /^\d{4}-\d{2}-\d{2}$/

const text = (value: unknown) =>
  typeof value === 'string' || typeof value === 'number' ? String(value).trim() : ''

/** `validateSearch`: unknown values drop out, as today's schema `.catch('')` does. */
export function parseReportSearch(search: Record<string, unknown>): ReportSearch {
  const out: ReportSearch = {}
  const myear = text(search.myear)
  if (myear === 'cy' || myear === 'fy') out.myear = myear
  for (const key of ['start', 'end'] as const) {
    const value = text(search[key])
    if (DATE.test(value)) out[key] = value
  }
  const sites = text(search.sites)
  if (sites) out.sites = sites
  return out
}

/** The search without the `sites` list, for a single-site or all-sites path. */
export function withoutSites(search: ReportSearch): Omit<ReportSearch, 'sites'> {
  const rest: ReportSearch = { ...search }
  delete rest.sites
  return rest
}

export const splitSites = (sites: string | undefined) =>
  (sites ?? '')
    .split(',')
    .map((id) => id.trim())
    .filter(Boolean)

/** The site ids a report path names; all sites is none. */
export const siteIdsFor = (site: string) => (site === ALL_SITES ? [] : [site])

/** Where a site choice goes: none is all sites, one is its own path, several the `sites` list. */
export function siteTarget(ids: string[]): { site: string } | { sites: string } {
  if (ids.length > 1) return { sites: ids.join(',') }
  return { site: ids[0] ?? ALL_SITES }
}

/** Only the org admin reaches every site; a restricted user with one site has no "All Sites"
 * (report/page.tsx:63-66). */
export const offersAllSites = (role: string, sites: SiteListRow[]) =>
  role === 'org_admin' || sites.length > 1

export const siteName = (ids: string[], sites: SiteListRow[], allSites: string) =>
  ids.length === 0
    ? allSites
    : sites
        .filter((s) => ids.includes(s.id))
        .map((s) => s.name)
        .join(', ') || allSites

/** Today's `exportedAtLabel`: the reader's date and time with their time zone. */
export function exportedAtLabel(now: Date = new Date()): string {
  const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone
  const when = now.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
  return `${when} (${timeZone})`
}

/** The body the PDF and Excel take; the shown period is sent so the file matches the page. */
export function reportBody({
  ids,
  search,
  start,
  end,
  locale,
  name,
}: {
  ids: string[]
  search: ReportSearch
  start: string
  end: string
  locale: string
  name: string
}): GhgReportIn {
  return {
    locale,
    siteId: ids.join(',') || null,
    myear: search.myear ?? null,
    start,
    end,
    exportedAtLabel: exportedAtLabel(),
    siteName: name,
  }
}

export interface YearMonth {
  year: number
  month: number
}

export const toYearMonth = (iso: string): YearMonth => {
  const date = parseISO(iso)
  return { year: date.getFullYear(), month: date.getMonth() + 1 }
}

/** A picked From month starts on its first day, a To month ends on its last (TableData.tsx). */
export const monthStart = (v: YearMonth) =>
  format(startOfMonth(new Date(v.year, v.month - 1)), 'yyyy-MM-dd')
export const monthEnd = (v: YearMonth) =>
  format(endOfMonth(new Date(v.year, v.month - 1)), 'yyyy-MM-dd')
