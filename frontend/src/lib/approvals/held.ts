import { useQueryClient } from '@tanstack/react-query'

import {
  getApprovalsAccessQueryKey,
  getApprovalsChangesQueryKey,
  getApprovalsPendingCountsQueryKey,
  getApprovalsWaitingChangesQueryKey,
} from '@/api/generated/approvals/approvals'
import type { HeldResult } from '@/api/generated/model'

/** A staff write that waits for Super Admin approval answers 202 with this body instead of
 * the operation's result (approvals.md, "Admin change requests"). */
export function isHeld(result: unknown): result is HeldResult {
  return (
    typeof result === 'object' &&
    result !== null &&
    'changeRequestId' in result &&
    typeof (result as HeldResult).detail === 'string'
  )
}

/** The toast after a write: the server's "Sent to Super Admin for approval" when it was
 * held, else the screen's own success text. */
export function savedText(result: unknown, applied: string): string {
  return isHeld(result) ? result.detail : applied
}

/** Everything a request or a decision changes: the lists, the badges and the "Waiting for
 * approval" marks on the staff lists. */
export function useRefreshApprovals() {
  const queryClient = useQueryClient()
  return () =>
    Promise.all(
      [
        getApprovalsPendingCountsQueryKey(),
        getApprovalsChangesQueryKey(),
        getApprovalsWaitingChangesQueryKey(),
        getApprovalsAccessQueryKey(),
      ].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
    )
}
