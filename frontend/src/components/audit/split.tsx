import { ChevronRight } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useFormatter, useNow, useTranslations } from 'use-intl'

import type { LogRow } from '@/api/generated/model'
import { PersonAvatar } from '@/components/person-avatar'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { useIsWide } from '@/hooks/use-wide'
import type { AuditSearch, RowGroup } from '@/lib/audit'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'
import { cn } from '@/lib/utils'

import { type OpenLog, useLogs } from './api'
import { DetailDrawer, LogDetails } from './detail-drawer'
import { useAuditLabels } from './labels'
import { Tag } from './tag'

const place = (row: LogRow): OpenLog => ({ id: row.id, archiveId: row.archiveId ?? null })

/** The org's log as a list with the chosen change beside it. Without room for both, choosing one
 * opens it in the drawer. */
export function LogSplit({
  view,
  logs,
  groups,
  lastMayContinue,
  empty,
  onPerson,
  onFilter,
}: {
  /** The filters and page the list was asked for. */
  view: string
  logs: ReturnType<typeof useLogs>
  groups: RowGroup[]
  /** The last group may go on over the page, so opening it fetches it whole. */
  lastMayContinue: boolean
  empty: ReactNode
  onPerson: (row: LogRow) => void
  onFilter: (patch: AuditSearch) => void
}) {
  const tc = useTranslations('app.common')
  const wide = useIsWide()
  const [picked, setPicked] = useState<{ row: LogRow; view: string; opened: boolean } | null>(null)
  // Each view starts on its first change and stays on the one being read when a refresh brings
  // newer changes in. While the next view loads, the last one stays.
  const first = groups.at(0)?.rows[0]
  if (first && !logs.isPlaceholderData && picked?.view !== view) {
    setPicked({ row: first, view, opened: false })
  }
  const shown = picked?.row
  const drawn = picked?.opened ? picked.row : null
  // A row clicked while the next view loads still belongs to the last one.
  const choose = (row: LogRow) =>
    setPicked({ row, view: logs.isPlaceholderData ? (picked?.view ?? view) : view, opened: true })
  const closeDrawer = () => setPicked(picked && { ...picked, opened: false })

  if (logs.isPending) {
    return (
      <div className="grid gap-4 lg:grid-cols-2" aria-hidden>
        <div className="grid gap-1">
          {Array.from({ length: 8 }, (_, i) => (
            <Skeleton key={i} className="h-13 rounded-lg" />
          ))}
        </div>
        <Skeleton className="hidden rounded-xl lg:block" />
      </div>
    )
  }
  if (logs.error) {
    return <p className="text-destructive">{errorMessage(logs.error, tc('loadFailed'))}</p>
  }
  if (!groups.length) {
    return (
      <div className="rounded-xl border bg-card px-4 py-10 text-center text-muted-foreground">
        {empty}
      </div>
    )
  }
  return (
    <div className="grid items-start gap-5 text-sm lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
      <ul
        className={cn(
          'grid min-w-0 gap-0.5 transition-opacity',
          logs.isPlaceholderData && logs.isFetching && 'opacity-60',
        )}
      >
        {groups.map((group, index) => (
          <GroupItem
            key={group.rows[0].id}
            group={group}
            fetchWhole={lastMayContinue && index === groups.length - 1}
            current={wide ? shown?.id : undefined}
            onChoose={choose}
          />
        ))}
      </ul>
      {wide && shown ? (
        <div className="sticky top-(--sticky-top,4.25rem) rounded-xl border bg-card p-4">
          <Facts row={shown} onPerson={onPerson} onFilter={onFilter} />
          <LogDetails variant="org" log={place(shown)} onFilter={onFilter} />
        </div>
      ) : (
        <DetailDrawer
          variant="org"
          log={drawn && place(drawn)}
          onClose={closeDrawer}
          onFilter={onFilter}
        >
          {drawn && (
            <Facts
              row={drawn}
              onPerson={(row) => {
                closeDrawer()
                onPerson(row)
              }}
              onFilter={(patch) => {
                closeDrawer()
                onFilter(patch)
              }}
            />
          )}
        </DetailDrawer>
      )}
    </div>
  )
}

/** Who did it, opening their panel, and the tags that filter the list. */
function Facts({
  row,
  onPerson,
  onFilter,
}: {
  row: LogRow
  onPerson: (row: LogRow) => void
  onFilter: (patch: AuditSearch) => void
}) {
  const labels = useAuditLabels()
  const name = row.actorName ?? '—'
  const who = (
    <>
      <PersonAvatar name={name} />
      <span className="grid min-w-0 leading-tight">
        <span className="truncate font-medium">{name}</span>
        {row.actorRole && (
          <span className="truncate text-xs text-muted-foreground">
            {labels.role(row.actorRole)}
          </span>
        )}
      </span>
    </>
  )
  return (
    <div className="mb-4 grid gap-3 border-b pb-4">
      {row.actorId ? (
        <button
          type="button"
          onClick={() => onPerson(row)}
          className="-m-1.5 flex w-fit max-w-full items-center gap-2.5 rounded-lg p-1.5 pr-3 text-left outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {who}
        </button>
      ) : (
        <div className="flex items-center gap-2.5">{who}</div>
      )}
      <div className="flex flex-wrap gap-1">
        <Tag onClick={() => onFilter({ module: [row.module] })}>{labels.module(row.module)}</Tag>
        {row.quesLabel && row.quesCode && (
          <Tag onClick={() => onFilter({ quesCode: [row.quesCode] })}>{row.quesLabel}</Tag>
        )}
        {row.source && row.source !== 'web' && (
          <Tag onClick={() => onFilter({ source: [row.source] })}>{labels.source(row.source)}</Tag>
        )}
      </div>
    </div>
  )
}

function GroupItem({
  group,
  fetchWhole,
  current,
  onChoose,
}: {
  group: RowGroup
  fetchWhole: boolean
  current: string | undefined
  onChoose: (row: LogRow) => void
}) {
  const t = useTranslations('audit')
  const [open, setOpen] = useState(false)
  const whole = useLogs('org', { requestId: group.requestId, limit: 100 }, open && fetchWhole)
  const rows = open && fetchWhole && whole.data ? whole.data.rows : group.rows
  const [first, ...rest] = group.rows
  const folds = !!group.requestId && (rest.length > 0 || fetchWhole)
  return (
    <li>
      <div className="flex items-center gap-1">
        <LogItem row={first} current={first.id === current} onChoose={onChoose} />
        {folds && (
          <Button
            variant="secondary"
            size="sm"
            aria-expanded={open}
            aria-label={open ? t('collapseGroup') : t('expandGroup')}
            onClick={() => setOpen(!open)}
            className="gap-0.5 rounded-full bg-muted text-muted-foreground hover:text-foreground"
          >
            <ChevronRight
              className={cn('transition-transform duration-200 ease-in-out', open && 'rotate-90')}
              aria-hidden
            />
            {rest.length > 0 ? t('moreCount', { count: rest.length }) : '…'}
          </Button>
        )}
      </div>
      {folds && open && (
        <ul className="ml-5 grid gap-0.5 border-l pl-2">
          {rows
            .filter((row) => row.id !== first.id)
            .map((row) => (
              <li key={row.id}>
                <LogItem row={row} current={row.id === current} onChoose={onChoose} />
              </li>
            ))}
        </ul>
      )}
    </li>
  )
}

function LogItem({
  row,
  current,
  onChoose,
}: {
  row: LogRow
  current: boolean
  onChoose: (row: LogRow) => void
}) {
  const t = useTranslations('audit')
  const format = useFormatter()
  const formatDate = useFormatDate()
  const now = useNow({ updateInterval: 60_000 })
  const name = row.actorName ?? '—'
  return (
    <button
      type="button"
      aria-label={t('openDetails', { summary: row.summary })}
      aria-current={current ? 'true' : undefined}
      onClick={() => onChoose(row)}
      className="flex min-h-13 w-full min-w-0 items-center gap-3 rounded-lg px-2.5 py-1.5 text-left transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current=true]:bg-accent aria-[current=true]:text-accent-foreground"
    >
      <PersonAvatar name={name} size="sm" />
      <span className="grid min-w-0 flex-1 leading-snug">
        <span className="line-clamp-2 text-pretty">{row.summary}</span>
        <span className="flex min-w-0 gap-2 text-xs text-muted-foreground">
          <span className="truncate">
            {[
              row.impersonatorName ? `${row.impersonatorName} ${t('drawer.as')} ${name}` : name,
              row.siteName,
            ]
              .filter(Boolean)
              .join(', ')}
          </span>
          <time
            dateTime={row.actionAt}
            title={formatDate(row.actionAt, true)}
            className="ml-auto shrink-0 whitespace-nowrap tabular-nums"
          >
            {format.relativeTime(new Date(row.actionAt), now)}
          </time>
        </span>
      </span>
    </button>
  )
}
