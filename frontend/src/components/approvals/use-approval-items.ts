import { useApprovalsAccess, useApprovalsChanges } from '@/api/generated/approvals/approvals'
import { COUNTS_REFRESH_MS } from '@/lib/approvals/counts'
import {
  type ApprovalItem,
  type ApprovalType,
  type ApprovalView,
  mergeRequests,
} from '@/lib/approvals/requests'

export interface ApprovalList {
  items: ApprovalItem[]
  loading: boolean
  /** Why nothing could be read; a list read in part shows what it has. */
  error: unknown
  retry: () => void
}

/** The Super Admin's requests in one view, changes and edit access together, newest first. */
export function useApprovalItems(view: ApprovalView, type?: ApprovalType): ApprovalList {
  const ask = (on: boolean) => ({
    query: { enabled: on, refetchInterval: COUNTS_REFRESH_MS, refetchIntervalInBackground: false },
  })
  const wantsChanges = view !== 'active' && type !== 'access'
  const wantsAccess = view === 'active' || type !== 'changes'
  const changes = useApprovalsChanges(
    { view: view === 'history' ? 'history' : 'pending' },
    ask(wantsChanges),
  )
  const access = useApprovalsAccess(
    { view: view === 'waiting' ? 'pending' : view },
    ask(wantsAccess),
  )
  return {
    items: mergeRequests(
      wantsChanges ? (changes.data?.requests ?? []) : [],
      wantsAccess ? (access.data?.requests ?? []) : [],
    ),
    loading: changes.isLoading || access.isLoading,
    error: (wantsChanges && changes.error) || (wantsAccess && access.error) || null,
    retry: () => {
      if (wantsChanges) void changes.refetch()
      if (wantsAccess) void access.refetch()
    },
  }
}
