/** Where a page of one site's GHG data is, for the question list and its jump button. */
import { type Filters, resolveFilters } from '@/lib/dashboard/filters'

import { type ScopeKey, scopeOf, type Step } from './questions'
import { type EntryMonth, summarySearch } from './summary'

/** Entries go back to the year the old picker starts at. */
export const FIRST_ENTRY_YEAR = 2015

export type SitePage =
  | { kind: 'question'; step: Step }
  | { kind: 'scope'; scope: ScopeKey }
  | { kind: 'energy' }
  | { kind: 'site' }

/** The month is the one the entry pages open on; `filters` is the period a summary shows. */
export interface Place extends EntryMonth {
  siteId: string
  page: SitePage
  filters?: Filters
}

/** The scope the page belongs to; none for the pages about the whole site. */
export function pageScope(page: SitePage): ScopeKey | null {
  if (page.kind === 'question') return scopeOf(page.step.code)
  return page.kind === 'scope' ? page.scope : null
}

/** A summary opens on the period already on show, else on the entry month's calendar year. */
export const summaryLinkSearch = ({ month, year, filters }: Place, now?: Date) =>
  summarySearch(filters ?? resolveFilters({ year }, now), { month, year })
