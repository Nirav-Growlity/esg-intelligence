import { Link } from '@tanstack/react-router'
import { GitCompare, KeyRound, Trash2 } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { useFormatter, useNow, useTranslations } from 'use-intl'

import { useRequestTitle } from '@/lib/approvals/labels'
import { type ApprovalItem, type ApprovalsSearch, viewOf } from '@/lib/approvals/requests'
import { useFormatDate } from '@/lib/format'

import { RequestStatus } from './request-details'
import { StatusBadge } from './status'

const ICON = 'mt-0.5 size-4 shrink-0 text-muted-foreground'

function KindIcon({ item }: { item: ApprovalItem }) {
  if (item.kind === 'access') return <KeyRound aria-hidden className={ICON} />
  return item.row.changeType.endsWith('.delete') ? (
    <Trash2 aria-hidden className={ICON} />
  ) : (
    <GitCompare aria-hidden className={ICON} />
  )
}

/** Requests to pick from, the open one marked and kept in sight. */
export function RequestList({
  items,
  openId,
  replace,
}: {
  items: ApprovalItem[]
  openId: string | undefined
  /** Beside the open request, picking another is no step to go back from. */
  replace: boolean
}) {
  const list = useRef<HTMLUListElement>(null)
  useEffect(() => {
    list.current?.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest' })
  }, [openId])
  return (
    <ul ref={list} className="divide-y border-b">
      {items.map((item) => (
        <li key={item.id}>
          <RequestLink item={item} open={item.id === openId} replace={replace} />
        </li>
      ))}
    </ul>
  )
}

function RequestLink({
  item,
  open,
  replace,
}: {
  item: ApprovalItem
  open: boolean
  replace: boolean
}) {
  const t = useTranslations('approvals.desk')
  const titleOf = useRequestTitle()
  const formatDate = useFormatDate()
  const format = useFormatter()
  const now = useNow({ updateInterval: 60_000 })
  const view = viewOf(item)
  const failed = view === 'waiting' && item.kind === 'change' && !!item.row.lastError
  return (
    <Link
      to="/admin/approvals"
      search={(search: ApprovalsSearch) => ({ ...search, id: item.id })}
      replace={replace}
      resetScroll={!replace}
      aria-current={open ? 'true' : undefined}
      className="relative flex gap-2.5 px-4 py-2.5 text-sm transition-colors outline-none hover:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset aria-[current]:bg-accent aria-[current]:before:absolute aria-[current]:before:inset-y-0 aria-[current]:before:left-0 aria-[current]:before:w-0.5 aria-[current]:before:bg-primary"
    >
      <KindIcon item={item} />
      <span className="grid min-w-0 flex-1 justify-items-start gap-0.5">
        <span className="line-clamp-2 font-medium [overflow-wrap:anywhere]">{titleOf(item)}</span>
        <span className="text-xs text-muted-foreground">
          {[item.orgName, item.requesterName].filter(Boolean).join(', ')}
        </span>
        {failed && <StatusBadge tone="danger">{t('failed')}</StatusBadge>}
        {view !== 'waiting' && <RequestStatus item={item} />}
      </span>
      <time
        dateTime={item.createdAt}
        title={formatDate(item.createdAt, true)}
        className="shrink-0 text-xs whitespace-nowrap text-muted-foreground"
      >
        {format.relativeTime(new Date(item.createdAt), now)}
      </time>
    </Link>
  )
}
