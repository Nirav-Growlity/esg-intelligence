import { useApprovalsAccess, useApprovalsChanges } from '@/api/generated/approvals/approvals'
import { SUPER_ADMIN } from '@/lib/access'
import { COUNTS_REFRESH_MS } from '@/lib/approvals/counts'
import { mergeRequests, viewOf } from '@/lib/approvals/requests'
import { useSession } from '@/lib/session'

/** One organization's requests. The Super Admin sees them all; other staff their own asks for
 * edit access, the only ones the server shows them. */
export function useCustomerRequests(orgId: string, { past = false, enabled = true } = {}) {
  const isSuper = useSession().staff?.role === SUPER_ADMIN
  const ask = (on: boolean, polls = false) => ({
    query: {
      enabled: on && enabled,
      refetchInterval: polls ? COUNTS_REFRESH_MS : (false as const),
    },
  })
  const lists = [
    useApprovalsChanges({ view: 'pending', orgId }, ask(isSuper, true)),
    useApprovalsAccess({ view: 'pending', orgId }, ask(isSuper, true)),
    useApprovalsAccess({ view: 'active', orgId }, ask(isSuper, true)),
    useApprovalsChanges({ view: 'history', orgId }, ask(isSuper && past)),
    useApprovalsAccess({ view: 'history', orgId }, ask(isSuper && past)),
    useApprovalsAccess({ view: 'mine', orgId }, ask(!isSuper)),
  ] as const
  const [changes, access, active, oldChanges, oldAccess, mine] = lists
  const items = mergeRequests(
    [...(changes.data?.requests ?? []), ...(oldChanges.data?.requests ?? [])],
    [access, active, oldAccess, mine].flatMap((list) => list.data?.requests ?? []),
  )
  return {
    waiting: items.filter((item) => viewOf(item) === 'waiting'),
    active: items.filter((item) => viewOf(item) === 'active'),
    history: items.filter((item) => viewOf(item) === 'history'),
    loading: lists.some((list) => list.isLoading),
    failed: lists.some((list) => list.isError),
  }
}
