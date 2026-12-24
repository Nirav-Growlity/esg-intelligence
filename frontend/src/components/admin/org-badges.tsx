import { Clock } from 'lucide-react'
import { useTranslations } from 'use-intl'

import { StatusBadge } from '@/components/approvals/status'
import { Badge } from '@/components/ui/badge'
import { expiryNotice } from '@/lib/admin/customers'
import { usePlanLabel } from '@/lib/admin/labels'

export function PlanBadge({ plan }: { plan: string }) {
  const label = usePlanLabel()
  return <Badge variant={plan ? 'secondary' : 'outline'}>{label(plan)}</Badge>
}

/** Said only near or after the end of a plan (30 days). */
export function ExpiryBadge({ date }: { date: string }) {
  const t = useTranslations('admin.customer.notice')
  const notice = expiryNotice(date)
  if (!notice) return null
  return (
    <StatusBadge tone={notice.kind === 'soon' ? 'warning' : 'danger'}>
      {t(notice.kind, { days: notice.days })}
    </StatusBadge>
  )
}

/** A record with a change held for a Super Admin. */
export function WaitingBadge() {
  const t = useTranslations('approvals')
  return (
    <StatusBadge tone="warning">
      <Clock aria-hidden />
      {t('waitingForApproval')}
    </StatusBadge>
  )
}
