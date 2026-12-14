import { useQueryClient } from '@tanstack/react-query'

import {
  getAccountsOrgUsersQueryKey,
  getAccountsUsersQueryKey,
} from '@/api/generated/accounts/accounts'
import { getOrgsListQueryKey } from '@/api/generated/orgs/orgs'

/** User counts show on the org list too, so every user change refreshes all three. */
export function useRefreshUsers() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all(
      [getAccountsUsersQueryKey(), getAccountsOrgUsersQueryKey(), getOrgsListQueryKey()].map(
        (queryKey) => queryClient.invalidateQueries({ queryKey }),
      ),
    )
}
