/** Held changes and edit-access requests as one list (ADR 0039). */
import type { AccessRow, ChangeRow } from '@/api/generated/model'

interface Common {
  id: string
  orgId: string | null
  orgName: string | null
  createdAt: string
  requesterName: string
  requesterRole: string
}

export type ApprovalItem = Common &
  ({ kind: 'change'; row: ChangeRow } | { kind: 'access'; row: AccessRow })

const common = ({
  id,
  orgId,
  orgName,
  createdAt,
  requesterName,
  requesterRole,
}: ChangeRow | AccessRow): Common => ({
  id,
  orgId,
  orgName,
  createdAt,
  requesterName,
  requesterRole,
})

export function mergeRequests(
  changes: readonly ChangeRow[],
  access: readonly AccessRow[],
): ApprovalItem[] {
  return [
    ...changes.map((row): ApprovalItem => ({ ...common(row), kind: 'change', row })),
    ...access.map((row): ApprovalItem => ({ ...common(row), kind: 'access', row })),
  ].sort((a, b) => b.createdAt.localeCompare(a.createdAt))
}

/** What opens after this one is decided: the next in the list, else the one before it. */
export function neighbourOf(items: readonly ApprovalItem[], id: string): ApprovalItem | null {
  const at = items.findIndex((item) => item.id === id)
  if (at < 0) return null
  return items.at(at + 1) ?? (at > 0 ? items[at - 1] : null)
}

export const APPROVAL_VIEWS = ['waiting', 'active', 'history'] as const
export type ApprovalView = (typeof APPROVAL_VIEWS)[number]

/** A change still being applied waits with the pending ones, as the server lists it. */
export const isOpenChange = (status: string) => status === 'pending' || status === 'applying'

export function viewOf(item: ApprovalItem): ApprovalView {
  if (item.kind === 'change') return isOpenChange(item.row.status) ? 'waiting' : 'history'
  if (item.row.state === 'pending') return 'waiting'
  return item.row.state === 'approved' ? 'active' : 'history'
}

/** What the Super Admin can do with it now. */
export function decidable(item: ApprovalItem): 'decide' | 'revoke' | null {
  if (item.kind === 'change') return item.row.status === 'pending' ? 'decide' : null
  if (item.row.state === 'pending') return 'decide'
  return item.row.state === 'approved' ? 'revoke' : null
}

export const APPROVAL_TYPES = ['changes', 'access'] as const
export type ApprovalType = (typeof APPROVAL_TYPES)[number]

export interface ApprovalsSearch {
  view?: Exclude<ApprovalView, 'waiting'>
  type?: ApprovalType
  /** The request to open, as notifications and mails link it. */
  id?: string
}

/** `?tab=access` is what mails and notifications already sent out say. */
export function parseApprovalsSearch(raw: Record<string, unknown>): ApprovalsSearch {
  const type = raw.tab === 'access' ? 'access' : APPROVAL_TYPES.find((t) => t === raw.type)
  const view = raw.view === 'active' || raw.view === 'history' ? raw.view : undefined
  return {
    ...(view ? { view } : {}),
    ...(type ? { type } : {}),
    ...(typeof raw.id === 'string' && raw.id ? { id: raw.id } : {}),
  }
}
