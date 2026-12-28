import type { ReactNode } from 'react'

import { useCustomer } from '@/components/admin/customer-context'
import type { Fact } from '@/components/admin/facts'
import { ExpiryBadge } from '@/components/admin/org-badges'
import { WebsiteLink } from '@/components/admin/website-link'
import { useOrgFieldLabel, useOrgText } from '@/lib/admin/labels'
import type { OrgField } from '@/lib/admin/org-edits'
import { useFormatDate } from '@/lib/format'

const WIDE = new Set<OrgField>(['about', 'address'])

/** An organization's facts by field, as every read view of it shows them. */
export function useOrgFacts(fields: readonly OrgField[]): Fact[] {
  const { org, draft } = useCustomer()
  const labelOf = useOrgFieldLabel()
  const text = useOrgText(draft.saved)
  const formatDate = useFormatDate()
  const valueOf = (field: OrgField): ReactNode => {
    if (field === 'website') return org.website && <WebsiteLink url={org.website} />
    if (field === 'expiryDate') {
      return (
        <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
          {formatDate(org.expiryDate)}
          <ExpiryBadge date={org.expiryDate} />
        </span>
      )
    }
    return text(field)
  }
  return fields.map((field) => ({
    label: labelOf(field),
    value: valueOf(field),
    wide: WIDE.has(field),
  }))
}
