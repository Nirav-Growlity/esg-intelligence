import { createContext, useContext } from 'react'

import type { OrgDetail } from '@/api/generated/model'
import type { OrgDraft } from '@/components/admin/use-org-draft'
import type { OrgBlock, OrgField } from '@/lib/admin/org-edits'

export type EditBlock = OrgBlock | 'logo'

export interface CustomerEditor {
  org: OrgDetail
  draft: OrgDraft
  /** Holds `organizations.update`. */
  canEdit: boolean
  /** This person's changes are held, and one for this organization already waits. */
  waiting: boolean
  open: ReadonlySet<EditBlock>
  edit: (block: EditBlock) => void
  onCheckingLogo: (checking: boolean) => void
  /** The field a refused save points at, until its block has focused it. */
  focus: OrgField | null
  focused: () => void
  /** Runs what leaves the page, asking first when changes would be lost. */
  leaveFor: (action: () => void | Promise<void>) => void
  /** The organization is gone, and its unsaved changes with it: nothing left to ask about. */
  abandon: () => void
}

export const CustomerContext = createContext<CustomerEditor | null>(null)

export function useCustomer(): CustomerEditor {
  const value = useContext(CustomerContext)
  if (!value) throw new Error('Outside a customer page')
  return value
}
