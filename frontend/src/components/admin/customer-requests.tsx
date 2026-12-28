import { ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { useTranslations } from 'use-intl'

import { PageSection } from '@/components/admin/page-section'
import { useCustomerRequests } from '@/components/admin/use-customer-requests'
import { CountBadge } from '@/components/approvals/count-badge'
import { RequestDecision } from '@/components/approvals/request-decision'
import { RequestDetails, RequestStatus } from '@/components/approvals/request-details'
import { StatusBadge } from '@/components/approvals/status'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Skeleton } from '@/components/ui/skeleton'
import { SUPER_ADMIN } from '@/lib/access'
import { useStaffRole, useRequestTitle } from '@/lib/approvals/labels'
import { type ApprovalItem, viewOf } from '@/lib/approvals/requests'
import { useFormatDate } from '@/lib/format'
import { useSession } from '@/lib/session'

/** Requests as rows that open in place, with the decision beside what is asked. */
export function RequestRows({ items }: { items: ApprovalItem[] }) {
  return (
    <ul className="divide-y overflow-hidden rounded-xl border bg-card">
      {items.map((item) => (
        <RequestRow key={item.id} item={item} />
      ))}
    </ul>
  )
}

function RequestRow({ item }: { item: ApprovalItem }) {
  const t = useTranslations('approvals.desk')
  const titleOf = useRequestTitle()
  const role = useStaffRole()
  const formatDate = useFormatDate()
  const isSuper = useSession().staff?.role === SUPER_ADMIN
  const [open, setOpen] = useState(false)
  const failed = item.kind === 'change' && item.row.lastError && viewOf(item) === 'waiting'
  return (
    <Collapsible open={open} onOpenChange={setOpen} render={<li />}>
      <CollapsibleTrigger className="group/request flex min-h-12 w-full items-center gap-2.5 px-4 py-2 text-left text-sm transition-colors outline-none hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset">
        <ChevronRight
          aria-hidden
          className="size-4 shrink-0 text-muted-foreground transition-transform duration-200 ease-in-out group-data-panel-open/request:rotate-90"
        />
        <span className="min-w-0 flex-1">
          <span className="block font-medium [overflow-wrap:anywhere]">{titleOf(item)}</span>
          <span className="block text-xs text-muted-foreground">
            {item.requesterName} ({role(item.requesterRole)}), {formatDate(item.createdAt, true)}
          </span>
        </span>
        {failed && <StatusBadge tone="danger">{t('failed')}</StatusBadge>}
        <RequestStatus item={item} />
      </CollapsibleTrigger>
      <CollapsibleContent>
        <div className="grid gap-4 px-4 pt-1 pb-4 sm:pl-10">
          <RequestDetails item={item} />
          {isSuper && <RequestDecision item={item} />}
        </div>
      </CollapsibleContent>
    </Collapsible>
  )
}

/** Everything asked about one organization: what waits, who has edit access now, and what was
 * decided. */
export function CustomerRequests({ orgId }: { orgId: string }) {
  const t = useTranslations('admin.customer')
  const tc = useTranslations('app.common')
  const { waiting, active, history, loading, failed } = useCustomerRequests(orgId, { past: true })
  if (loading) {
    return (
      <div aria-hidden className="grid gap-px overflow-hidden rounded-xl border">
        {Array.from({ length: 4 }, (_, i) => (
          <Skeleton key={i} className="h-12.5 rounded-none" />
        ))}
      </div>
    )
  }
  return (
    <div className="grid animate-reveal gap-8">
      {failed && (
        <p role="alert" className="text-sm text-destructive">
          {tc('loadFailed')}
        </p>
      )}
      <PageSection
        title={t('requests.waiting')}
        badge={waiting.length > 0 && <CountBadge count={waiting.length} />}
      >
        {waiting.length ? <RequestRows items={waiting} /> : <NoRows>{t('requests.none')}</NoRows>}
      </PageSection>
      {active.length > 0 && (
        <PageSection title={t('requests.active')}>
          <RequestRows items={active} />
        </PageSection>
      )}
      <PageSection title={t('requests.history')}>
        {history.length ? (
          <RequestRows items={history} />
        ) : (
          <NoRows>{t('requests.noneBefore')}</NoRows>
        )}
      </PageSection>
    </div>
  )
}

function NoRows({ children }: { children: string }) {
  return (
    <p className="rounded-xl border bg-card px-4 py-8 text-center text-sm text-muted-foreground">
      {children}
    </p>
  )
}
