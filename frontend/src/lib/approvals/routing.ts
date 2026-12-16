import type { QueryClient } from '@tanstack/react-query'
import { redirect } from '@tanstack/react-router'

import { loadSession } from '@/lib/session'

import { queueMonth } from './queue'

export interface QueueSearch {
  year?: number
  month?: number
}

export function parseQueueSearch(s: Record<string, unknown>): QueueSearch {
  const year = Number(s.year)
  const month = queueMonth(s.month)
  return {
    year: Number.isInteger(year) && year > 0 ? year : undefined,
    month: month ?? undefined,
  }
}

/** Only the org admin checks entries; everyone else goes to the sites (GhgApprovalPageContent
 * .tsx:19). */
export async function requireOrgAdmin(queryClient: QueryClient) {
  const session = await loadSession(queryClient)
  if (session?.user.role !== 'org_admin') throw redirect({ to: '/sites' })
}
