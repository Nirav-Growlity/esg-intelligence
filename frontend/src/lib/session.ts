import { type QueryClient, queryOptions, useQuery, useSuspenseQuery } from '@tanstack/react-query'
import { redirect } from '@tanstack/react-router'

import { ApiError } from '@/api/fetcher'
import {
  accountsSession,
  accountsStopLoginAs,
  getAccountsSessionQueryKey,
} from '@/api/generated/accounts/accounts'
import { getOrgsFeaturesQueryKey, orgsFeatures } from '@/api/generated/orgs/orgs'

import type { Destination } from './access'

export const sessionQuery = queryOptions({
  queryKey: getAccountsSessionQueryKey(),
  queryFn: ({ signal }) => accountsSession({ signal }),
  staleTime: 60_000,
  retry: false,
})

export const featuresQuery = queryOptions({
  queryKey: getOrgsFeaturesQueryKey(),
  queryFn: async ({ signal }) => (await orgsFeatures({ signal })).states,
  staleTime: 60_000,
})

/** The signed-in session, or null when nobody is (any 401). */
export async function loadSession(queryClient: QueryClient) {
  try {
    return await queryClient.query(sessionQuery)
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

/** Follows a guard's answer. Login as reaching a place it may not be ends, as today's
 * exit route does: errors are ignored and the staff member lands in the admin panel. */
export async function goTo(destination: Destination, queryClient: QueryClient): Promise<never> {
  if (destination === 'stop-login-as') {
    await accountsStopLoginAs({}).catch(() => undefined)
    queryClient.clear()
    throw redirect({ href: '/admin' })
  }
  throw redirect({ href: destination })
}

/** Inside a guarded layout the session is always loaded. */
export function useSession() {
  return useSuspenseQuery(sessionQuery).data
}

export function useFeatures() {
  const session = useSession()
  return useQuery({ ...featuresQuery, enabled: session.org !== null }).data ?? {}
}

/** For an admin section's `beforeLoad`: staff without the grant see the access-denied page. */
export async function requireGrant(queryClient: QueryClient, grant: string) {
  const session = await loadSession(queryClient)
  if (!session?.staff?.grants.includes(grant)) throw redirect({ to: '/admin/access-denied' })
  return session
}
