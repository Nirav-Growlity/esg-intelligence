import { useTranslations } from 'use-intl'

import { useFormatDate } from '@/lib/format'
import { TITLE_KEYS } from '@/lib/notifications'
import { cn } from '@/lib/utils'

interface Row {
  id: string
  type: string
  title: string
  message: string
  readAt: string | null
  createdAt: string
}

/** One inbox row: a filled dot while unread, the title, its time and the message. */
export function NotificationItem({
  row,
  organizationName,
  fadeRead = false,
  onOpen,
}: {
  row: Row
  organizationName?: string | null
  /** The Super Admin's panel fades read rows (AdminNotificationBell.tsx:29). */
  fadeRead?: boolean
  onOpen?: () => void
}) {
  const t = useTranslations('notifications.titles')
  const formatDate = useFormatDate()
  const key = TITLE_KEYS[row.type]
  const title = key ? t(key) : row.title
  const unread = row.readAt === null
  const body = (
    <>
      <span
        aria-hidden
        className={cn(
          'mt-1.5 size-2 shrink-0 rounded-full',
          unread ? 'bg-primary' : 'bg-muted-foreground/30',
        )}
      />
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="flex items-baseline justify-between gap-2">
          <span className={cn('truncate', unread && 'font-medium')}>{title}</span>
          <time dateTime={row.createdAt} className="shrink-0 text-xs text-muted-foreground">
            {formatDate(row.createdAt, true)}
          </time>
        </span>
        {organizationName && (
          <span className="truncate text-xs text-muted-foreground">{organizationName}</span>
        )}
        <span className="line-clamp-3 text-sm text-muted-foreground">{row.message}</span>
      </span>
    </>
  )
  const classes = cn(
    'flex w-full gap-2.5 rounded-md px-2 py-2 text-left text-sm',
    unread && 'bg-accent/50',
    fadeRead && !unread && 'opacity-60',
  )
  if (!onOpen) return <div className={classes}>{body}</div>
  return (
    <button
      type="button"
      onClick={onOpen}
      className={cn(
        classes,
        'transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50',
      )}
    >
      {body}
    </button>
  )
}
