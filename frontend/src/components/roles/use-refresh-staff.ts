import { useQueryClient } from '@tanstack/react-query'

import { getAccountsPlatformUsersQueryKey } from '@/api/generated/accounts/accounts'

export function useRefreshStaff() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: getAccountsPlatformUsersQueryKey() })
}
