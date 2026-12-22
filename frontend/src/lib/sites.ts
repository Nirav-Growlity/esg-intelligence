import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslations } from 'use-intl'

import { getAccountsSessionQueryKey } from '@/api/generated/accounts/accounts'
import { getOrgsListQueryKey } from '@/api/generated/orgs/orgs'
import {
  getSitesAccessQueryKey,
  getSitesListQueryKey,
  getSitesOfOrgQueryKey,
} from '@/api/generated/sites/sites'
import type { SiteRow } from '@/api/generated/model'
import type { Option } from '@/components/simple-select'

// The seven facility types; a site stores the English name, as today (sites.md, Data).
export const SITE_TYPES = {
  'Head Quarter': 'headQuarter',
  Factory: 'factory',
  Warehouse: 'warehouse',
  'Corporate Office': 'corporateOffice',
  'Sales Office': 'salesOffice',
  'R&D / Analytical Lab': 'rdLab',
  'Branch Office': 'branchOffice',
} as const

export type StoredType = keyof typeof SITE_TYPES

export const isKnownType = (value: string): value is StoredType => value in SITE_TYPES

/** The label for a stored type; a value outside the list shows as stored. */
export function useSiteTypeLabel(): (stored: string) => string {
  const t = useTranslations('sites.types')
  return (stored) => (isKnownType(stored) ? t(SITE_TYPES[stored]) : stored)
}

export function useSiteTypeOptions(): Option[] {
  const label = useSiteTypeLabel()
  return Object.keys(SITE_TYPES).map((value) => ({ value, label: label(value) }))
}

/** Site counts show on the org list and decide the site gate, so a change refreshes those too. */
export function useRefreshSites() {
  const queryClient = useQueryClient()
  return (orgId?: string) =>
    Promise.all(
      [
        getSitesListQueryKey(),
        getOrgsListQueryKey(),
        getSitesAccessQueryKey(),
        getAccountsSessionQueryKey(),
        ...(orgId ? [getSitesOfOrgQueryKey(orgId)] : []),
      ].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
    )
}

/** Live and limit, as the settings badge shows them; no limit is `null`. */
export function atSiteLimit(live: number, limit: number | null): boolean {
  return limit !== null && live >= limit
}

/** The text search of today's list: name, code, type, address and city. */
export function matchesSite(
  site: { name: string; siteCode: string; type: string; address: string; city: string },
  query: string,
): boolean {
  const needle = query.trim().toLowerCase()
  if (!needle) return true
  return [site.name, site.siteCode, site.type, site.address, site.city].some((field) =>
    field.toLowerCase().includes(needle),
  )
}

// Today's list shows its search box from five sites on.
const SEARCH_FROM = 5

/** Searches the rows once there are enough of them to need it. */
export function useSiteSearch<T extends SiteRow>(rows: T[] | undefined) {
  const [query, setQuery] = useState('')
  const searchable = (rows?.length ?? 0) >= SEARCH_FROM
  return {
    query,
    setQuery,
    searchable,
    rows: searchable ? rows?.filter((site) => matchesSite(site, query)) : rows,
  }
}
