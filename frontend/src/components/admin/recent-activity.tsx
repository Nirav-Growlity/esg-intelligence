import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useFormatter, useNow, useTranslations } from 'use-intl'

import type { LogRow } from '@/api/generated/model'
import { type OpenLog, useLogs, type Variant } from '@/components/audit/api'
import { DetailDrawer } from '@/components/audit/detail-drawer'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { actionTone, type AuditSearch, groupRows } from '@/lib/audit'
import { useFormatDate } from '@/lib/format'
import { useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

const TONE = {
  destructive: 'bg-destructive',
  success: 'bg-success',
  primary: 'bg-primary',
} as const

/** The latest changes to one organization from the logs this person may read, folded by save.
 * Each opens in the log's own drawer. */
export function RecentActivity({
  orgId,
  count,
  onFilter,
}: {
  orgId: string
  count: number
  /** A filter picked inside the drawer, with the log it belongs to. */
  onFilter: (log: 'growlity' | 'admin', patch: AuditSearch) => void
}) {
  const t = useTranslations('admin.customer')
  const ta = useTranslations('audit')
  const tc = useTranslations('app.common')
  const format = useFormatter()
  const formatDate = useFormatDate()
  const now = useNow({ updateInterval: 60_000 })
  const queryClient = useQueryClient()
  const grants = useSession().staff?.grants ?? []
  const reads = {
    growlity: grants.includes('audit_logs.view'),
    admin: grants.includes('admin_logs.view'),
  }
  // One save can write many rows, so a few more are asked for than are shown.
  const params = { orgId, page: 1, limit: 50 }
  const growlity = useLogs('growlity', params, reads.growlity)
  const admin = useLogs('admin', params, reads.admin)
  const [open, setOpen] = useState<{ variant: Variant; log: OpenLog } | null>(null)

  const logs = [reads.growlity && growlity, reads.admin && admin].filter((log) => !!log)
  if (!logs.length) return null
  if (logs.some((log) => log.isPending)) {
    return (
      <div aria-hidden className="grid gap-px overflow-hidden rounded-xl border">
        {Array.from({ length: Math.min(count, 4) }, (_, i) => (
          <Skeleton key={i} className="h-12.5 rounded-none" />
        ))}
      </div>
    )
  }
  if (logs.every((log) => log.isError)) {
    return (
      <div className="flex flex-wrap items-center gap-3 rounded-xl border bg-card p-4">
        <p role="alert" className="text-sm text-destructive">
          {tc('loadFailed')}
        </p>
        <Button
          variant="outline"
          size="sm"
          onClick={() => void queryClient.invalidateQueries({ queryKey: ['audit'] })}
        >
          {t('tryAgain')}
        </Button>
      </div>
    )
  }

  const seen = new Set<string>()
  const variantOf = new Map<string, Variant>()
  const rows: LogRow[] = []
  for (const [variant, log] of [
    ['growlity', growlity],
    ['admin', admin],
  ] as const) {
    for (const row of (reads[variant] && log.data?.rows) || []) {
      if (seen.has(row.id)) continue
      seen.add(row.id)
      variantOf.set(row.id, variant)
      rows.push(row)
    }
  }
  rows.sort((a, b) => b.actionAt.localeCompare(a.actionAt))
  const groups = groupRows(rows).slice(0, count)

  if (!groups.length) {
    return (
      <p className="rounded-xl border bg-card px-4 py-8 text-center text-sm text-muted-foreground">
        {t('noActivity')}
      </p>
    )
  }
  return (
    <>
      <ul className="divide-y overflow-hidden rounded-xl border bg-card">
        {groups.map(({ rows: [first, ...rest] }) => (
          <li key={first.id}>
            <button
              type="button"
              aria-label={ta('openDetails', { summary: first.summary })}
              onClick={() =>
                setOpen({
                  variant: variantOf.get(first.id) ?? 'growlity',
                  log: { id: first.id, archiveId: first.archiveId },
                })
              }
              className="flex min-h-12 w-full items-center gap-3 px-4 py-2 text-left text-sm transition-colors outline-none hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset"
            >
              <span
                aria-hidden
                className={cn('size-1.5 shrink-0 rounded-full', TONE[actionTone(first.action)])}
              />
              <span className="min-w-0 flex-1">
                <span className="block [overflow-wrap:anywhere]">
                  {first.summary}
                  {rest.length > 0 && (
                    <span className="text-muted-foreground">
                      {' '}
                      {ta('moreCount', { count: rest.length })}
                    </span>
                  )}
                </span>
                <span className="block text-xs text-muted-foreground">
                  {[first.actorName ?? '—', first.siteName].filter(Boolean).join(', ')}
                </span>
              </span>
              <time
                dateTime={first.actionAt}
                title={formatDate(first.actionAt, true)}
                className="shrink-0 text-xs whitespace-nowrap text-muted-foreground"
              >
                {format.relativeTime(new Date(first.actionAt), now)}
              </time>
            </button>
          </li>
        ))}
      </ul>
      <DetailDrawer
        variant={open?.variant ?? 'growlity'}
        log={open?.log ?? null}
        onClose={() => setOpen(null)}
        onFilter={(patch) => onFilter(open?.variant === 'admin' ? 'admin' : 'growlity', patch)}
      />
    </>
  )
}
