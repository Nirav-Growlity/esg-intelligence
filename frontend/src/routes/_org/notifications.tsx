import { useInfiniteQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { Bell } from 'lucide-react'
import { useTranslations } from 'use-intl'

import {
  getNotificationsInboxQueryKey,
  notificationsInbox,
  useNotificationsMarkRead,
} from '@/api/generated/notifications/notifications'
import { NotificationItem } from '@/components/notifications/notification-item'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { PAGE_SIZE, userLink } from '@/lib/notifications'

export const Route = createFileRoute('/_org/notifications')({ component: NotificationsPage })

/** Every notification of the signed-in user, 20 at a time (NotificationsPageClient.tsx). */
function NotificationsPage() {
  const t = useTranslations('notifications')
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const params = { limit: String(PAGE_SIZE) }
  const pages = useInfiniteQuery({
    queryKey: [...getNotificationsInboxQueryKey(params), 'all'],
    queryFn: ({ pageParam }) => notificationsInbox({ ...params, cursor: pageParam }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.nextCursor,
  })
  const markRead = useNotificationsMarkRead({
    mutation: {
      onSuccess: () =>
        queryClient.invalidateQueries({ queryKey: getNotificationsInboxQueryKey().slice(0, 1) }),
    },
  })
  // A later page can repeat a row a newer one pushed down (NotificationsProvider.tsx:65-81).
  const seen = new Set<string>()
  const items = (pages.data?.pages ?? []).flatMap((page) =>
    page.items.filter((row) => (seen.has(row.id) ? false : (seen.add(row.id), true))),
  )

  return (
    <>
      <PageHeader title={t('title')} />
      <Card className="gap-0 p-1">
        {pages.isPending ? (
          <p className="px-3 py-10 text-center text-sm text-muted-foreground">{t('loading')}</p>
        ) : items.length === 0 ? (
          <div className="flex flex-col items-center gap-2 px-3 py-10 text-sm text-muted-foreground">
            <Bell className="size-5" aria-hidden />
            {t('emptyFound')}
          </div>
        ) : (
          items.map((row) => {
            const link = userLink(row)
            return (
              <NotificationItem
                key={row.id}
                row={row}
                onOpen={() => {
                  if (row.readAt === null) markRead.mutate({ data: { id: row.id } })
                  if (link) void navigate({ to: link })
                }}
              />
            )
          })
        )}
      </Card>
      {pages.hasNextPage && (
        <div className="mt-4 flex justify-center">
          <Button
            variant="outline"
            disabled={pages.isFetchingNextPage}
            onClick={() => void pages.fetchNextPage()}
          >
            {t('loadMore')}
          </Button>
        </div>
      )}
    </>
  )
}
