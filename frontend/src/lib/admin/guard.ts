import type { QueryClient } from '@tanstack/react-query'
import { redirect } from '@tanstack/react-router'

import { loadSession } from '@/lib/session'

import { type CustomerSection, customerSections } from './customers'

/** For a customer section's `beforeLoad`: the sidebar shows only what passes here. */
export async function requireSection(queryClient: QueryClient, section: CustomerSection) {
  const staff = (await loadSession(queryClient))?.staff
  if (!staff?.grants.includes('organizations.view') || !customerSections(staff).includes(section)) {
    throw redirect({ to: '/admin/access-denied' })
  }
}
