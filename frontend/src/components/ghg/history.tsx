import { useState } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import { useGhgEntryRevisions, useGhgQuestionRevisions } from '@/api/generated/ghg/ghg'
import type { EntryRow, Revision } from '@/api/generated/model'
import { Pager } from '@/components/pager'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { Skeleton } from '@/components/ui/skeleton'
import type { FormConfig, Values } from '@/lib/ghg/form-engine'
import { type FieldChange, fieldChanges, snapshotRows } from '@/lib/ghg/revisions'
import { cn } from '@/lib/utils'

const PAGE_SIZE = 20

/** A snapshot without the audit's own `_meta` block. */
function answers(snapshot: unknown): Values {
  if (!snapshot || typeof snapshot !== 'object') return {}
  const rest = { ...(snapshot as Values) }
  delete rest._meta
  return rest
}

function usePeriodLabel() {
  const format = useFormatter()
  return (month: number, year: number) =>
    format.dateTime(new Date(Date.UTC(year, month - 1, 15)), {
      month: 'long',
      year: 'numeric',
      timeZone: 'UTC',
    })
}

/** Every change to the question's entries of the month, 20 a page; a category's only those of
 * the methodology (E10). */
export function QuestionHistory({
  open,
  onClose,
  siteId,
  code,
  methodology,
  month,
  year,
  config,
}: {
  open: boolean
  onClose: () => void
  siteId: string
  code: string
  methodology?: string
  month: number
  year: number
  config: FormConfig | undefined
}) {
  const t = useTranslations('ghg')
  const period = usePeriodLabel()
  const [page, setPage] = useState(1)
  const query = useGhgQuestionRevisions(
    {
      questionCode: code,
      month: String(month),
      year: String(year),
      siteId,
      page,
      ...(methodology ? { methodology } : {}),
    },
    { query: { enabled: open } },
  )
  const data = query.data
  const pages = data ? Math.ceil(data.total / PAGE_SIZE) : 0
  return (
    <Sheet open={open} onOpenChange={(next) => !next && onClose()}>
      <SheetContent className="w-full gap-0 overflow-y-auto sm:max-w-xl">
        <SheetHeader className="border-b">
          <SheetTitle>{t('history.questionTitle')}</SheetTitle>
          <SheetDescription>
            {t(`questions.${code}.title`)} • {period(month, year)}
          </SheetDescription>
        </SheetHeader>
        <div className="grid gap-3 p-4">
          <Body query={query} empty={!data?.revisions.length}>
            <p className="text-sm text-muted-foreground tabular-nums">
              {t('history.total', { count: data?.total ?? 0 })}
            </p>
            <ol className="grid gap-3">
              {data?.revisions.map((revision) => (
                <RevisionItem
                  key={revision.id}
                  revision={revision}
                  config={config}
                  year={year}
                  showEntry
                />
              ))}
            </ol>
            <Pager page={page} pages={pages} onPage={setPage} />
          </Body>
        </div>
      </SheetContent>
    </Sheet>
  )
}

/** One entry's timeline: changes with their diffs, approval decisions and comments (E9). */
export function RowHistory({
  entry,
  onClose,
  code,
  config,
}: {
  entry: EntryRow | null
  onClose: () => void
  code: string
  config: FormConfig | undefined
}) {
  const t = useTranslations('ghg')
  const period = usePeriodLabel()
  const query = useGhgEntryRevisions(
    entry?.id ?? '',
    { questionCode: code },
    { query: { enabled: entry !== null } },
  )
  const data = query.data
  const [expanded, setExpanded] = useState<string | null>(null)
  return (
    <Sheet open={entry !== null} onOpenChange={(next) => !next && onClose()}>
      <SheetContent className="w-full gap-0 overflow-y-auto sm:max-w-xl">
        <SheetHeader className="border-b">
          <SheetTitle>{t('history.rowTitle', { id: shortId(entry?.id) })}</SheetTitle>
          {entry && (
            <SheetDescription>
              {t(`questions.${code}.title`)} • {period(entry.month, entry.year)}
            </SheetDescription>
          )}
        </SheetHeader>
        <div className="grid gap-3 p-4">
          <Body query={query} empty={!data?.revisions.length}>
            <p className="text-sm text-muted-foreground tabular-nums">
              {t('history.rowTotal', { count: data?.total ?? 0 })}
            </p>
            <ol className="grid gap-3">
              {data?.revisions.map((revision) => (
                <RevisionItem
                  key={revision.id}
                  revision={revision}
                  config={config}
                  year={entry?.year ?? new Date().getFullYear()}
                  expanded={expanded === revision.id}
                  onToggle={() => setExpanded(expanded === revision.id ? null : revision.id)}
                />
              ))}
            </ol>
          </Body>
        </div>
      </SheetContent>
    </Sheet>
  )
}

const shortId = (id: string | null | undefined) => (id ? id.slice(-8) : '')

function Body({
  query,
  empty,
  children,
}: {
  query: { isPending: boolean; isError: boolean; refetch: () => unknown }
  empty: boolean
  children: React.ReactNode
}) {
  const t = useTranslations('ghg.history')
  if (query.isPending) {
    return (
      <div className="grid gap-3">
        <Skeleton className="h-5 w-1/3" />
        <div className="grid gap-3">
          {Array.from({ length: 3 }, (_, i) => (
            <div key={i} className="grid gap-3 rounded-xl border bg-card p-3">
              <div className="flex items-center gap-2">
                <Skeleton className="h-5 w-16 rounded-full" />
                <Skeleton className="ml-auto h-4 w-20" />
              </div>
              <div className="flex items-center gap-2.5">
                <Skeleton className="size-8 rounded-full" />
                <div className="grid gap-0.5">
                  <Skeleton className="h-4 w-32" />
                  <Skeleton className="h-4 w-44" />
                </div>
                <Skeleton className="ml-auto h-4 w-28" />
              </div>
              <Skeleton className="h-5 w-3/4" />
            </div>
          ))}
        </div>
      </div>
    )
  }
  if (query.isError) {
    return (
      <Empty className="p-3">
        <EmptyDescription>{t('failed')}</EmptyDescription>
        <Button variant="link" onClick={() => void query.refetch()}>
          {t('retry')}
        </Button>
      </Empty>
    )
  }
  if (empty) {
    return (
      <Empty className="p-3">
        <EmptyDescription>{t('none')}</EmptyDescription>
      </Empty>
    )
  }
  return <div className="grid animate-reveal gap-3">{children}</div>
}

function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean)
  if (!words.length) return '?'
  const first = words[0][0]
  const last = words.length > 1 ? words[words.length - 1][0] : ''
  return (first + last).toUpperCase()
}

function RevisionItem({
  revision,
  config,
  year,
  showEntry,
  expanded,
  onToggle,
}: {
  revision: Revision
  config: FormConfig | undefined
  year: number
  showEntry?: boolean
  expanded?: boolean
  onToggle?: () => void
}) {
  const t = useTranslations('ghg.history')
  const tr = useTranslations('app.roles')
  const format = useFormatter()
  const at = new Date(revision.at)
  const before = answers(revision.before)
  const after = answers(revision.after)
  const fmt = {
    number: (n: number) => format.number(n, { maximumFractionDigits: 20 }),
  }
  const changes =
    config && revision.action === 'update' ? fieldChanges(config, before, after, year, fmt) : []
  const changeLabel = (c: FieldChange | { label: string; computed?: FieldChange['computed'] }) =>
    c.computed ? t(c.computed) : c.label
  const role = revision.actorRole || 'user'
  const actionKey = (
    [
      'insert',
      'update',
      'delete',
      'ghg_approval_approved',
      'ghg_approval_rejected',
      'ghg_approval_self_override',
    ] as const
  ).find((a) => a === revision.action)
  const status = after.approval_status
  const reason = after.approval_comment || after.override_reason
  const name = revision.actorName || t('unknownUser')

  return (
    <li className="grid gap-3 rounded-xl border bg-card p-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge
          variant="outline"
          className={cn(
            'font-normal',
            revision.action === 'delete' && 'border-destructive/40 text-destructive',
            revision.action === 'insert' && 'border-success/40 text-success',
          )}
        >
          {actionKey ? t(`actions.${actionKey}`) : revision.action}
        </Badge>
        {showEntry && revision.entryId && (
          <span className="text-xs text-muted-foreground tabular-nums">
            {t('entry', { id: shortId(revision.entryId) })}
          </span>
        )}
        <span className="ml-auto text-xs text-muted-foreground">
          {format.relativeTime(at, new Date())}
        </span>
      </div>
      <div className="flex items-center gap-2.5">
        <Avatar className="size-8">
          <AvatarFallback className="text-xs">{initials(revision.actorName)}</AvatarFallback>
        </Avatar>
        <div className="grid min-w-0 text-sm">
          <span className="truncate font-medium">{name}</span>
          <span className="truncate text-xs text-muted-foreground">
            {tr.has(role) ? tr(role) : role} • {revision.actorEmail}
          </span>
        </div>
        <time
          dateTime={revision.at}
          className="ml-auto shrink-0 text-xs text-muted-foreground tabular-nums"
        >
          {format.dateTime(at, {
            month: 'short',
            day: 'numeric',
            year: 'numeric',
            hour: 'numeric',
            minute: '2-digit',
          })}
        </time>
      </div>

      {revision.action === 'insert' && <p className="text-sm">{t('created')}</p>}
      {revision.action === 'delete' && <p className="text-sm">{t('deleted')}</p>}
      {revision.action === 'update' &&
        changes.length > 0 &&
        (onToggle ? (
          <Button variant="link" className="h-auto justify-self-start p-0" onClick={onToggle}>
            {expanded ? t('hideChanges') : t('changed', { count: changes.length })}
          </Button>
        ) : (
          <p className="text-sm">
            {t('changedFields', {
              count: changes.length,
              labels: changes.map(changeLabel).join(', '),
            })}
          </p>
        ))}
      {revision.action === 'insert' && onToggle && config && (
        <Button variant="link" className="h-auto justify-self-start p-0" onClick={onToggle}>
          {expanded ? t('hideDetails') : t('viewEntry')}
        </Button>
      )}

      {expanded && revision.action === 'update' && (
        <ul className="grid gap-2">
          {changes.map((change) => (
            <li key={change.computed ?? change.label} className="grid gap-1.5">
              <div className="flex items-center gap-2 text-sm font-medium">
                {changeLabel(change)}
                <Badge variant="secondary" className="font-normal">
                  {t(change.kind)}
                </Badge>
              </div>
              <div className="grid grid-cols-2 gap-2 text-sm">
                <ChangeValue label={t('before')} value={change.before} />
                <ChangeValue label={t('after')} value={change.after} />
              </div>
            </li>
          ))}
        </ul>
      )}
      {expanded && revision.action === 'insert' && config && (
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
          {snapshotRows(config, after, year, fmt).map((row) => (
            <div key={row.computed ?? row.label} className="contents">
              <dt className="text-muted-foreground">{changeLabel(row)}</dt>
              <dd className="min-w-0 break-words">{row.value}</dd>
            </div>
          ))}
        </dl>
      )}

      {typeof status === 'string' && status && (
        <div className="grid gap-0.5 rounded-md bg-muted px-3 py-2 text-sm">
          <span>{t('approvalStatus', { status })}</span>
          {typeof reason === 'string' && reason && <span>{t('reason', { reason })}</span>}
        </div>
      )}
    </li>
  )
}

function ChangeValue({ label, value }: { label: string; value: string }) {
  const t = useTranslations('ghg.history')
  return (
    <div className="grid gap-0.5 rounded-md bg-muted px-2.5 py-1.5">
      <span className="text-xs text-muted-foreground">{label}</span>
      {value === '-' ? (
        <span className="text-muted-foreground">{t('empty')}</span>
      ) : (
        <span className="break-words">{value}</span>
      )}
    </div>
  )
}
