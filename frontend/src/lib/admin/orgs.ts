import type { OrgRow } from '@/api/generated/model'
import { useOrgsList } from '@/api/generated/orgs/orgs'
import { useSession } from '@/lib/session'

/** Every organization, for the switcher, the palette and the customer page's counts. One list
 * for all of them, asked again after any change to an organization, its sites or its users. */
export function useAllOrgs() {
  const grants = useSession().staff?.grants ?? []
  return useOrgsList(
    { pageSize: 'all' },
    { query: { enabled: grants.includes('organizations.view'), staleTime: 60_000 } },
  )
}

export function useOrgRow(orgId: string | null | undefined): OrgRow | undefined {
  return useAllOrgs().data?.items.find((org) => org.id === orgId)
}
