import { useApprovalsPendingCounts } from '@/api/generated/approvals/approvals'

// The console asks again every 30 seconds (AdminNotificationsProvider.tsx:53).
export const COUNTS_REFRESH_MS = 30_000

/** A count badge's text: nothing at 0, "99+" above 99 (PendingApprovalsCount.tsx:6-15). */
export function badgeText(count: number | undefined): string | null {
  if (!count || count <= 0) return null
  return count > 99 ? '99+' : String(count)
}

/** The Super Admin's waiting changes and access requests; nobody else asks. */
export function usePendingCounts(enabled: boolean) {
  return useApprovalsPendingCounts({
    query: { enabled, refetchInterval: COUNTS_REFRESH_MS, refetchIntervalInBackground: false },
  })
}
