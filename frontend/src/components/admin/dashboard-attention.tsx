import { Link } from '@tanstack/react-router'
import { ArrowRight, ChevronRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { useFormatter, useNow, useTranslations } from 'use-intl'

import type { OrgRow } from '@/api/generated/model'
import { EmptyState } from '@/components/admin/empty-state'
import { ExpiryBadge } from '@/components/admin/org-badges'
import { OrgMark } from '@/components/admin/org-mark'
import { PageSection } from '@/components/admin/page-section'
import { CountBadge } from '@/components/approvals/count-badge'
import { StatusBadge } from '@/components/approvals/status'
import { useApprovalItems } from '@/components/approvals/use-approval-items'
import { Button, buttonVariants } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { daysLeft, endingPlans, expiryNotice } from '@/lib/admin/customers'
import { useAllOrgs } from '@/lib/admin/orgs'
import { useRequestTitle } from '@/lib/approvals/labels'
import type { ApprovalItem } from '@/lib/approvals/requests'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'

const SHOWN = 5
const ROW =
  'flex min-h-12 items-center gap-3 px-4 py-2 text-sm transition-colors outline-none hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset'

function List<Item extends { id: string }>({
  items,
  loading,
  error,
  onRetry,
  empty,
  children,
}: {
  items: Item[]
  loading: boolean
  error: unknown
  onRetry: () => void
  empty: string
  children: (item: Item) => ReactNode
}) {
  const t = useTranslations('admin.customer')
  const tc = useTranslations('app.common')
  if (loading) {
    return (
      <div aria-hidden className="divide-y rounded-xl border bg-card">
        {Array.from({ length: SHOWN }, (_, i) => (
          <div key={i} className="flex h-12 items-center gap-3 px-4">
            <Skeleton className="size-6 rounded-sm" />
            <Skeleton className="h-4 w-48" />
            <Skeleton className="ml-auto h-4 w-16" />
          </div>
        ))}
      </div>
    )
  }
  if (error && !items.length) {
    return (
      <div className="grid justify-items-start gap-3 rounded-xl border bg-card p-4">
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(error, tc('loadFailed'))}
        </p>
        <Button variant="outline" size="sm" onClick={onRetry}>
          {t('tryAgain')}
        </Button>
      </div>
    )
  }
  if (!items.length) {
    return (
      <div className="rounded-xl border bg-card">
        <EmptyState title={empty} />
      </div>
    )
  }
  return (
    <ul className="divide-y overflow-hidden rounded-xl border bg-card">
      {items.slice(0, SHOWN).map((item) => (
        <li key={item.id}>{children(item)}</li>
      ))}
    </ul>
  )
}

/** The newest requests a Super Admin has to decide on. */
export function WaitingRequests() {
  const t = useTranslations('admin.dashboard')
  const ta = useTranslations('approvals')
  const { items, loading, error, retry } = useApprovalItems('waiting')
  return (
    <PageSection
      title={t('waiting')}
      badge={<CountBadge count={items.length} />}
      actions={
        <Link to="/admin/approvals" className={buttonVariants({ variant: 'ghost', size: 'sm' })}>
          {ta('nav.approvals')}
          <ArrowRight data-icon="inline-end" />
        </Link>
      }
    >
      <List
        items={items}
        loading={loading}
        error={error}
        onRetry={retry}
        empty={ta('desk.noneWaiting')}
      >
        {(item) => <WaitingRow item={item} />}
      </List>
    </PageSection>
  )
}

function WaitingRow({ item }: { item: ApprovalItem }) {
  const titleOf = useRequestTitle()
  const format = useFormatter()
  const formatDate = useFormatDate()
  const now = useNow({ updateInterval: 60_000 })
  const title = titleOf(item)
  // A request about the organization itself already names it.
  const about = [item.orgName, item.requesterName].filter((name) => name && !title.includes(name))
  const when = (
    <time dateTime={item.createdAt} title={formatDate(item.createdAt, true)}>
      {format.relativeTime(new Date(item.createdAt), now)}
    </time>
  )
  return (
    <Link to="/admin/approvals" search={{ id: item.id }} className={ROW}>
      <OrgMark size="sm" name={item.orgName ?? item.requesterName} />
      <span className="min-w-0 flex-1">
        <span className="block font-medium [overflow-wrap:anywhere]">{title}</span>
        <span className="block text-xs text-muted-foreground">
          {about.join(', ')}
          <span className="block sm:hidden">{when}</span>
        </span>
      </span>
      <span className="shrink-0 text-xs whitespace-nowrap text-muted-foreground max-sm:hidden">
        {when}
      </span>
      <ChevronRight aria-hidden className="size-4 shrink-0 text-muted-foreground" />
    </Link>
  )
}

/** Customers whose plan is about to end, each opening where it is renewed. */
export function EndingPlans() {
  const t = useTranslations('admin.dashboard')
  const orgs = useAllOrgs()
  return (
    <PageSection title={t('expiring')}>
      <List
        items={endingPlans(orgs.data?.items ?? [])}
        loading={orgs.isPending}
        error={orgs.error}
        onRetry={() => void orgs.refetch()}
        empty={t('noneExpiring')}
      >
        {(org) => <EndingRow org={org} />}
      </List>
    </PageSection>
  )
}

function EndingRow({ org }: { org: OrgRow }) {
  const t = useTranslations('admin.customer.notice')
  const formatDate = useFormatDate()
  return (
    <Link to="/admin/organization/$orgId/plan" params={{ orgId: org.id }} className={ROW}>
      <OrgMark size="sm" name={org.companyName} logoUrl={org.logoUrl} />
      <span className="min-w-0 flex-1 font-medium [overflow-wrap:anywhere]">{org.companyName}</span>
      <span className="flex shrink-0 flex-wrap items-center justify-end gap-x-2.5 gap-y-1 text-xs tabular-nums max-sm:flex-col max-sm:items-end">
        <span className="text-muted-foreground">{formatDate(org.expiryDate)}</span>
        {expiryNotice(org.expiryDate) ? (
          <ExpiryBadge date={org.expiryDate} />
        ) : (
          <StatusBadge tone="muted">{t('soon', { days: daysLeft(org.expiryDate) })}</StatusBadge>
        )}
      </span>
      <ChevronRight aria-hidden className="size-4 shrink-0 text-muted-foreground" />
    </Link>
  )
}
