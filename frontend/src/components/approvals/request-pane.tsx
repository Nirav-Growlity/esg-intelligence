import { Link, useNavigate } from '@tanstack/react-router'
import { type Ref, useEffect, useRef } from 'react'
import { useTranslations } from 'use-intl'

import { OrgLine } from '@/components/admin/org-line'
import { OrgMark } from '@/components/admin/org-mark'
import { RecentActivity } from '@/components/admin/recent-activity'
import { buttonVariants } from '@/components/ui/button'
import { useOrgRow } from '@/lib/admin/orgs'
import { useStaffRole, useRequestTitle } from '@/lib/approvals/labels'
import { type ApprovalItem, decidable } from '@/lib/approvals/requests'
import { useFormatDate } from '@/lib/format'

import { RequestDecision } from './request-decision'
import { RequestDetails, RequestStatus } from './request-details'

const ACTIVITY_SHOWN = 4

/** One request with what the decision needs beside it: the customer's plan, limits and latest
 * changes. Key it by the request. */
export function RequestPane({
  item,
  focused,
  onDecided,
}: {
  item: ApprovalItem
  /** It opened by itself or by a key, so the reader is taken to it. */
  focused: boolean
  onDecided: () => void
}) {
  const t = useTranslations('approvals.desk')
  const titleOf = useRequestTitle()
  const role = useStaffRole()
  const formatDate = useFormatDate()
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (focused) heading.current?.focus({ preventScroll: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only on opening
  }, [])
  return (
    <>
      <div className="grid gap-1.5 border-b px-4 pb-4 md:px-6">
        <RequestHeading ref={heading}>{titleOf(item)}</RequestHeading>
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-sm text-muted-foreground">
          <RequestStatus item={item} />
          {item.kind === 'change' && (
            <span>
              {item.requesterName} ({role(item.requesterRole)}), {formatDate(item.createdAt, true)}
            </span>
          )}
        </div>
      </div>
      <div className="grid min-h-0 flex-1 content-start gap-6 overflow-y-auto overscroll-contain px-4 py-5 md:px-6">
        {item.orgId && <CustomerCard orgId={item.orgId} name={item.orgName} />}
        <RequestDetails item={item} />
        {item.orgId && (
          <section aria-label={t('recent')} className="min-w-0">
            <CustomerActivity orgId={item.orgId} />
          </section>
        )}
      </div>
      {decidable(item) && (
        <RequestDecision
          item={item}
          onDecided={onDecided}
          className="border-t bg-background px-4 py-3 max-lg:sticky max-lg:bottom-0 max-lg:z-10 md:px-6"
        />
      )}
    </>
  )
}

function RequestHeading({ ref, children }: { ref: Ref<HTMLHeadingElement>; children: string }) {
  return (
    <h2
      ref={ref}
      tabIndex={-1}
      className="text-lg font-medium tracking-[-0.01em] text-pretty [overflow-wrap:anywhere] outline-none"
    >
      {children}
    </h2>
  )
}

function CustomerCard({ orgId, name }: { orgId: string; name: string | null }) {
  const org = useOrgRow(orgId)
  const title = org?.companyName ?? name ?? ''
  return (
    <div className="flex items-start gap-3 rounded-xl bg-muted/60 p-3.5">
      <OrgMark name={title} logoUrl={org?.logoUrl} />
      <div className="grid min-w-0 gap-1">
        {org ? (
          <>
            <Link
              to="/admin/organization/$orgId"
              params={{ orgId }}
              className="w-fit rounded-sm text-sm font-medium [overflow-wrap:anywhere] outline-none hover:text-primary hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              {title}
            </Link>
            <OrgLine org={org} counts={org} />
          </>
        ) : (
          // A deleted organization has no page to go to.
          <span className="py-2 text-sm font-medium [overflow-wrap:anywhere]">{title}</span>
        )}
      </div>
    </div>
  )
}

function CustomerActivity({ orgId }: { orgId: string }) {
  const t = useTranslations('approvals.desk')
  const navigate = useNavigate()
  const exists = !!useOrgRow(orgId)
  return (
    <>
      <div className="mb-2 flex min-h-8 items-center justify-between gap-3">
        <h3 className="text-sm font-medium">{t('recent')}</h3>
        {exists && (
          <Link
            to="/admin/organization/$orgId/history"
            params={{ orgId }}
            className={buttonVariants({ variant: 'ghost', size: 'sm' })}
          >
            {t('allActivity')}
          </Link>
        )}
      </div>
      <RecentActivity
        orgId={orgId}
        count={ACTIVITY_SHOWN}
        onFilter={(log, patch) =>
          void navigate({
            to: '/admin/organization/$orgId/history',
            params: { orgId },
            search: { ...patch, log: log === 'admin' ? 'admin' : undefined },
          })
        }
      />
    </>
  )
}
