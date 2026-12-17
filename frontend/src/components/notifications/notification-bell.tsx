import { useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { Bell } from 'lucide-react'
import { useState } from 'react'
import { useTranslations } from 'use-intl'

import {
  getNotificationsAdminQueryKey,
  getNotificationsInboxQueryKey,
  useNotificationsAdmin,
  useNotificationsAdminClear,
  useNotificationsAdminMarkRead,
  useNotificationsClear,
  useNotificationsInbox,
  useNotificationsMarkRead,
} from '@/api/generated/notifications/notifications'
import { NotificationItem } from '@/components/notifications/notification-item'
import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { badgeText } from '@/lib/approvals/counts'
import { adminLink, INBOX_REFRESH_MS, PAGE_SIZE, userLink } from '@/lib/notifications'
import { cn } from '@/lib/utils'

const POLL = {
  refetchInterval: INBOX_REFRESH_MS,
  refetchIntervalInBackground: false,
} as const

function BellButton({ unread, tone }: { unread: number; tone: 'brand' | 'alert' }) {
  const t = useTranslations('notifications')
  const text = badgeText(unread)
  return (
    <PopoverTrigger
      render={
        <Button
          variant="ghost"
          size="icon"
          aria-label={t('open', { count: unread })}
          className="relative text-muted-foreground"
        />
      }
    >
      <Bell className="size-4" aria-hidden />
      {text && (
        <span
          aria-hidden
          className={cn(
            'absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[10px] leading-none font-medium tabular-nums',
            tone === 'alert' ? 'bg-destructive text-white' : 'bg-primary text-primary-foreground',
          )}
        >
          {text}
        </span>
      )}
    </PopoverTrigger>
  )
}

function Panel({
  heading,
  actions,
  children,
  footer,
}: {
  heading: string
  actions?: React.ReactNode
  children: React.ReactNode
  footer?: React.ReactNode
}) {
  return (
    <PopoverContent align="end" className="w-88 gap-0 p-0">
      <div className="flex h-10 items-center justify-between gap-2 border-b px-3">
        <span className="font-medium">{heading}</span>
        <div className="flex items-center gap-1">{actions}</div>
      </div>
      <div className="max-h-[280px] overflow-y-auto p-1">{children}</div>
      {footer && <div className="border-t p-1">{footer}</div>}
    </PopoverContent>
  )
}

function Empty({ text }: { text: string }) {
  return (
    <div className="flex flex-col items-center gap-2 px-3 py-8 text-sm text-muted-foreground">
      <Bell className="size-5" aria-hidden />
      {text}
    </div>
  )
}

/** The bell in an organization user's header (NotificationBell.tsx). */
export function NotificationBell() {
  const t = useTranslations('notifications')
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const inbox = useNotificationsInbox(
    { limit: String(PAGE_SIZE) },
    { query: { ...POLL, refetchOnWindowFocus: true } },
  )
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: getNotificationsInboxQueryKey().slice(0, 1) })
  const markRead = useNotificationsMarkRead({ mutation: { onSuccess: refresh } })
  const clear = useNotificationsClear({ mutation: { onSuccess: refresh } })
  const items = inbox.data?.items ?? []
  const unread = inbox.data?.unreadCount ?? 0

  return (
    <Popover
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        if (next) void inbox.refetch()
      }}
    >
      <BellButton unread={unread} tone="brand" />
      <Panel
        heading={t('title')}
        actions={
          items.length > 0 ? (
            <Button
              variant="ghost"
              size="xs"
              disabled={clear.isPending}
              onClick={() => clear.mutate({ data: {} })}
            >
              {t('clearAll')}
            </Button>
          ) : unread > 0 ? (
            <span className="text-xs text-muted-foreground">{t('unread', { count: unread })}</span>
          ) : null
        }
        footer={
          <Button
            variant="ghost"
            size="sm"
            className="w-full"
            render={<Link to="/notifications" onClick={() => setOpen(false)} />}
          >
            {t('viewAll')}
          </Button>
        }
      >
        {inbox.isPending ? (
          <p className="px-3 py-8 text-center text-sm text-muted-foreground">{t('loading')}</p>
        ) : items.length === 0 ? (
          <Empty text={t('empty')} />
        ) : (
          items.map((row) => {
            const link = userLink(row)
            return (
              <NotificationItem
                key={row.id}
                row={row}
                onOpen={() => {
                  if (row.readAt === null) markRead.mutate({ data: { id: row.id } })
                  if (!link) return
                  setOpen(false)
                  void navigate({ to: link })
                }}
              />
            )
          })
        )}
      </Panel>
    </Popover>
  )
}

/** The Super Admin's bell in the staff header (AdminNotificationBell.tsx): the first 20 rows,
 * read ones faded, a link to Admin Logs and Clear all. */
export function AdminNotificationBell() {
  const t = useTranslations('notifications')
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const inbox = useNotificationsAdmin({ limit: String(PAGE_SIZE) }, { query: POLL })
  const refresh = () =>
    queryClient.invalidateQueries({ queryKey: getNotificationsAdminQueryKey().slice(0, 1) })
  const markRead = useNotificationsAdminMarkRead({ mutation: { onSuccess: refresh } })
  const clear = useNotificationsAdminClear({ mutation: { onSuccess: refresh } })
  const items = inbox.data?.items ?? []

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <BellButton unread={inbox.data?.unreadCount ?? 0} tone="alert" />
      <Panel
        heading={t('title')}
        actions={
          <>
            <Button
              variant="ghost"
              size="xs"
              render={<Link to="/admin/admin-logs" onClick={() => setOpen(false)} />}
            >
              {t('adminLogs')}
            </Button>
            {items.length > 0 && (
              <Button
                variant="ghost"
                size="xs"
                disabled={clear.isPending}
                onClick={() => clear.mutate({ data: {} })}
              >
                {t('clearAll')}
              </Button>
            )}
          </>
        }
      >
        {inbox.isPending ? (
          <p className="px-3 py-8 text-center text-sm text-muted-foreground">{t('loading')}</p>
        ) : items.length === 0 ? (
          <Empty text={t('adminEmpty')} />
        ) : (
          items.map((row) => (
            <NotificationItem
              key={row.id}
              row={row}
              organizationName={row.organizationName}
              fadeRead
              onOpen={() => {
                markRead.mutate({ data: { id: row.id } })
                setOpen(false)
                void navigate({ href: adminLink(row) })
              }}
            />
          ))
        )}
      </Panel>
    </Popover>
  )
}
