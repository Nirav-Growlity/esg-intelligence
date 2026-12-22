import { type QueryClient, queryOptions, useQuery, useSuspenseQuery } from '@tanstack/react-query'
import { redirect } from '@tanstack/react-router'

import { ApiError } from '@/api/fetcher'
import {
  accountsSession,
  accountsStopLoginAs,
  getAccountsSessionQueryKey,
} from '@/api/generated/accounts/accounts'
import type { SessionOutSiteGate } from '@/api/generated/model'
import { getOrgsFeaturesQueryKey, orgsFeatures } from '@/api/generated/orgs/orgs'

import { type Destination, type FeatureStates, landingFor } from './access'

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

/** No answer came, or the server failed to give one; anything else is its answer. */
const isDown = (error: unknown) => !(error instanceof ApiError) || error.status >= 500

/** The signed-in session, or null when nobody is (any 401). `fresh` asks the server again
 * instead of trusting the cached minute, for checks today's app ran on every page load. When
 * the server is down, the last answer stands: opening Settings re-runs this check, and an error
 * screen would take the half-filled form behind it. A refusal always counts. */
export async function loadSession(queryClient: QueryClient, { fresh = false } = {}) {
  try {
    return await queryClient.query(fresh ? { ...sessionQuery, staleTime: 0 } : sessionQuery)
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    const last = queryClient.getQueryData(sessionQuery.queryKey)
    if (last && isDown(error)) return last
    throw error
  }
}

/** The org's feature states, with the last answer standing in as for the session. */
export async function loadFeatures(queryClient: QueryClient): Promise<FeatureStates> {
  try {
    return await queryClient.query(featuresQuery)
  } catch (error) {
    const last = queryClient.getQueryData<FeatureStates>([...featuresQuery.queryKey])
    if (last && isDown(error)) return last
    throw error
  }
}

/** Where `/` sends the visitor (accounts.md, "Landing for a signed-in user"). */
export async function landing(queryClient: QueryClient, panel?: string): Promise<Destination> {
  const session = await loadSession(queryClient)
  const features = session?.org && !session.impersonation ? await loadFeatures(queryClient) : null
  return landingFor(session, features, panel)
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

/** A site gate page is only for the clients the gate sends there; anyone else goes home. */
export async function requireSiteGate(queryClient: QueryClient, gate: SessionOutSiteGate) {
  const session = await loadSession(queryClient)
  if (!session) throw redirect({ to: '/login' })
  if (session.siteGate !== gate) throw redirect({ to: '/' })
}
