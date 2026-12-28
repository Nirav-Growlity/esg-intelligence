import { ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { useFormatter, useNow, useTranslations } from 'use-intl'

import type { LogFilters, LogRow } from '@/api/generated/model'
import { PageHeader } from '@/components/page-header'
import { Pager } from '@/components/pager'
import { Button } from '@/components/ui/button'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { actionTone, type AuditSearch, groupRows, type RowGroup } from '@/lib/audit'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'
import { cn } from '@/lib/utils'

import { hasPersonPanel, type OpenLog, PAGE_SIZE, useLogs, useOptions, type Variant } from './api'
import { ArchiveNote } from './archive-note'
import { DetailDrawer } from './detail-drawer'
import { type Chip, useChips } from './chips'
import { AuditFilters, FilterChips, QuickViews } from './filters'
import { type AuditLabels, useAuditLabels } from './labels'
import { PersonPanel } from './person-panel'
import { LogSplit } from './split'
import { StaffFilters } from './staff-filters'
import { Tag } from './tag'

const MAX_FIELDS = 4
// Text-sized link buttons inside table cells: the registry link variant without its box.
const INLINE_LINK =
  'h-auto justify-start rounded-sm p-0 text-left whitespace-normal text-foreground focus-visible:underline'
const TONE = {
  destructive: 'bg-destructive',
  success: 'bg-success',
  primary: 'bg-primary',
} as const

interface Props {
  variant: Variant
  /** Left out where the page already has a title (the Settings window). */
  title?: string
  /** Only this organization's log (a customer's History): no organization filter or column. */
  orgId?: string
  search: AuditSearch
  onSearch: (next: AuditSearch) => void
}

function logParams(variant: Variant, search: AuditSearch): LogFilters {
  const { page, ...filters } = search
  if (variant === 'org') {
    delete filters.orgId
    delete filters.platformOnly
  }
  return { ...filters, page: page ?? 1, limit: PAGE_SIZE }
}

/** One explorer for Audit Logs, Growlity Audit Logs and Admin Logs (audit.md, Screens). */
export function AuditExplorer({ variant, title, orgId, search, onSearch }: Props) {
  const t = useTranslations('audit')
  const tc = useTranslations('app.common')
  const [openLog, setOpenLog] = useState<OpenLog | null>(null)
  const [personId, setPersonId] = useState<string | null>(null)

  const scoped = orgId ? { ...search, orgId, platformOnly: undefined } : search
  const params = logParams(variant, scoped)
  const logs = useLogs(variant, params)
  const options = useOptions(variant, {
    from: search.from,
    to: search.to,
    ...(variant !== 'org' && { orgId: scoped.orgId, platformOnly: scoped.platformOnly }),
  })
  const chips = useChips(search, options.data)

  const page = params.page ?? 1
  const pages = Math.max(1, Math.ceil((logs.data?.total ?? 0) / PAGE_SIZE))
  const rows = logs.data?.rows ?? []
  const groups = groupRows(rows)
  // A save that runs past the page end continues on the next page, so its group is fetched whole.
  const lastMayContinue = rows.length === PAGE_SIZE && page < pages

  const addFilter = (patch: AuditSearch) => onSearch({ ...search, ...patch, page: undefined })
  const removeChip = (chip: Chip) => onSearch({ ...search, ...chip.remove, page: undefined })
  const onPerson = (row: LogRow) => {
    if (!row.actorId) return
    if (hasPersonPanel(variant)) setPersonId(row.actorId)
    else addFilter({ actorId: [row.actorId] })
  }

  const columns = orgId ? 6 : 7

  return (
    <div>
      {title && <PageHeader title={title} />}
      <QuickViews search={search} onChange={onSearch} />
      {variant === 'org' ? (
        <>
          <AuditFilters search={search} options={options.data} onChange={onSearch} />
          <FilterChips chips={chips} onRemove={removeChip} onClear={() => onSearch({})} />
        </>
      ) : (
        <StaffFilters
          variant={variant}
          orgId={orgId}
          search={search}
          options={options.data}
          chips={chips}
          onChange={onSearch}
        />
      )}
      <ArchiveNote
        variant={variant}
        archive={logs.data?.archive}
        search={scoped}
        onPickYear={(patch) => onSearch({ ...search, ...patch })}
      />

      {variant === 'org' ? (
        // The org's log keeps a list on the left and the chosen change beside it (ADR 0035).
        <LogSplit
          view={JSON.stringify(params)}
          logs={logs}
          groups={groups}
          lastMayContinue={lastMayContinue}
          empty={<EmptyState chips={chips} onRemove={removeChip} onClear={() => onSearch({})} />}
          onPerson={onPerson}
          onFilter={addFilter}
        />
      ) : (
        <div className="rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-28">{t('tableHeaders.when')}</TableHead>
                <TableHead>{t('tableHeaders.who')}</TableHead>
                <TableHead>{t('tableHeaders.action')}</TableHead>
                <TableHead className="min-w-64">{t('tableHeaders.summary')}</TableHead>
                {!orgId && <TableHead>{t('tableHeaders.organization')}</TableHead>}
                <TableHead>{t('tableHeaders.site')}</TableHead>
                <TableHead>{t('tableHeaders.changed')}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody
              className={cn(
                'transition-opacity',
                logs.isPlaceholderData && logs.isFetching && 'opacity-60',
              )}
            >
              {logs.isPending ? (
                <TableSkeleton columns={columns} rows={8} plain />
              ) : logs.error ? (
                <TableMessage columns={columns}>
                  {errorMessage(logs.error, tc('loadFailed'))}
                </TableMessage>
              ) : !rows.length ? (
                <TableMessage columns={columns}>
                  <EmptyState chips={chips} onRemove={removeChip} onClear={() => onSearch({})} />
                </TableMessage>
              ) : (
                groups.map((group, index) => (
                  <GroupRows
                    key={group.rows[0].id}
                    variant={variant}
                    group={group}
                    hideOrg={!!orgId}
                    fetchWhole={lastMayContinue && index === groups.length - 1}
                    onOpen={(row) => setOpenLog({ id: row.id, archiveId: row.archiveId ?? null })}
                    onPerson={onPerson}
                    onFilter={addFilter}
                  />
                ))
              )}
            </TableBody>
          </Table>
        </div>
      )}
      <Pager
        page={page}
        pages={pages}
        onPage={(next) => onSearch({ ...search, page: next > 1 ? next : undefined })}
      />

      <DetailDrawer
        variant={variant}
        log={openLog}
        onClose={() => setOpenLog(null)}
        onFilter={addFilter}
      />
      {hasPersonPanel(variant) && (
        <PersonPanel
          variant={variant}
          actorId={personId}
          search={scoped}
          onClose={() => setPersonId(null)}
          onShowAll={(actorId) => {
            setPersonId(null)
            addFilter({ actorId: [actorId] })
          }}
        />
      )}
    </div>
  )
}

function EmptyState({
  chips,
  onRemove,
  onClear,
}: {
  chips: Chip[]
  onRemove: (chip: Chip) => void
  onClear: () => void
}) {
  const t = useTranslations('audit')
  return (
    <div className="grid justify-items-center gap-3">
      <p>{t('emptyState')}</p>
      {!!chips.length && (
        <div className="flex flex-wrap justify-center gap-2">
          {chips.slice(0, 3).map((chip) => (
            <Button key={chip.key} variant="outline" size="sm" onClick={() => onRemove(chip)}>
              {t('removeSpecificFilter', { filter: chip.label })}
            </Button>
          ))}
          <Button variant="ghost" size="sm" onClick={onClear}>
            {t('clearFilters')}
          </Button>
        </div>
      )}
    </div>
  )
}

interface RowHandlers {
  hideOrg: boolean
  onOpen: (row: LogRow) => void
  onPerson: (row: LogRow) => void
  onFilter: (patch: AuditSearch) => void
}

function GroupRows({
  variant,
  group,
  fetchWhole,
  ...handlers
}: RowHandlers & { variant: Variant; group: RowGroup; fetchWhole: boolean }) {
  const t = useTranslations('audit')
  const [open, setOpen] = useState(false)
  const whole = useLogs(variant, { requestId: group.requestId, limit: 100 }, open && fetchWhole)
  const rows = open && fetchWhole && whole.data ? whole.data.rows : group.rows
  const [first, ...rest] = group.rows

  if (!group.requestId || (group.rows.length === 1 && !fetchWhole)) {
    return <LogLine row={first} {...handlers} />
  }
  return (
    <>
      <LogLine
        row={first}
        {...handlers}
        toggle={
          rest.length > 0 || fetchWhole ? (
            <Button
              variant="secondary"
              size="xs"
              aria-expanded={open}
              aria-label={open ? t('collapseGroup') : t('expandGroup')}
              onClick={(e) => {
                e.stopPropagation()
                setOpen(!open)
              }}
              className="gap-0.5 rounded-full bg-muted text-muted-foreground hover:text-foreground"
            >
              <ChevronRight
                className={cn(
                  'size-3.5 transition-transform duration-200 ease-in-out',
                  open && 'rotate-90',
                )}
                aria-hidden
              />
              {rest.length > 0 ? t('moreCount', { count: rest.length }) : '…'}
            </Button>
          ) : null
        }
      />
      {open &&
        rows
          .filter((row) => row.id !== first.id)
          .map((row) => <LogLine key={row.id} row={row} nested {...handlers} />)}
    </>
  )
}

function LogLine({
  row,
  nested,
  toggle,
  hideOrg,
  onOpen,
  onPerson,
  onFilter,
}: RowHandlers & {
  row: LogRow
  nested?: boolean
  toggle?: React.ReactNode
}) {
  const t = useTranslations('audit')
  const labels = useAuditLabels()
  const format = useFormatter()
  const formatDate = useFormatDate()
  const when = new Date(row.actionAt)
  const now = useNow({ updateInterval: 60_000 })

  return (
    <TableRow
      className={cn('cursor-pointer align-top', nested && 'bg-muted/40')}
      onClick={() => onOpen(row)}
    >
      <TableCell
        className="whitespace-nowrap text-muted-foreground tabular-nums"
        title={formatDate(row.actionAt, true)}
      >
        <time dateTime={row.actionAt}>{format.relativeTime(when, now)}</time>
      </TableCell>
      <TableCell className="max-w-48">
        <Who row={row} labels={labels} onPerson={onPerson} />
      </TableCell>
      <TableCell className="whitespace-nowrap">
        <span className="inline-flex items-center gap-2">
          <span aria-hidden className={cn('size-2 rounded-full', TONE[actionTone(row.action)])} />
          {labels.action(row.action)}
        </span>
      </TableCell>
      <TableCell className={cn(nested && 'pl-8')}>
        <div className="flex flex-wrap items-center gap-1.5">
          <Button
            variant="link"
            className={cn(INLINE_LINK, 'font-medium text-pretty')}
            aria-label={t('openDetails', { summary: row.summary })}
            onClick={(e) => {
              e.stopPropagation()
              onOpen(row)
            }}
          >
            {row.summary}
          </Button>
          {toggle}
        </div>
        <div className="mt-1 flex flex-wrap gap-1">
          <Tag onClick={() => onFilter({ module: [row.module] })}>{labels.module(row.module)}</Tag>
          {row.quesLabel && row.quesCode && (
            <Tag onClick={() => onFilter({ quesCode: [row.quesCode] })}>{row.quesLabel}</Tag>
          )}
          {row.source && row.source !== 'web' && (
            <Tag onClick={() => onFilter({ source: [row.source] })}>
              {labels.source(row.source)}
            </Tag>
          )}
        </div>
      </TableCell>
      {!hideOrg && (
        <TableCell className="max-w-40 truncate">
          {row.orgName ?? <span className="text-muted-foreground">{t('platform')}</span>}
        </TableCell>
      )}
      <TableCell className="max-w-40 truncate">{row.siteName ?? ''}</TableCell>
      <TableCell className="max-w-56 text-muted-foreground">
        <ChangedFields fields={row.changedFields ?? []} labels={labels} />
      </TableCell>
    </TableRow>
  )
}

function Who({
  row,
  labels,
  onPerson,
}: {
  row: LogRow
  labels: AuditLabels
  onPerson: (row: LogRow) => void
}) {
  const t = useTranslations('audit')
  const name = row.actorName ?? '—'
  return (
    <div className="min-w-0">
      {row.actorId ? (
        <Button
          variant="link"
          className={cn(INLINE_LINK, 'max-w-full truncate font-normal')}
          onClick={(e) => {
            e.stopPropagation()
            onPerson(row)
          }}
        >
          {row.impersonatorName ? `${row.impersonatorName} ${t('drawer.as')} ${name}` : name}
        </Button>
      ) : (
        <span>{name}</span>
      )}
      {row.actorRole && (
        <span className="block truncate text-xs text-muted-foreground">
          {labels.role(row.actorRole)}
        </span>
      )}
      {row.agentName && (
        <span className="block truncate text-xs text-muted-foreground">
          {t('drawer.viaAgent', { agent: row.agentName })}
        </span>
      )}
    </div>
  )
}

function ChangedFields({ fields, labels }: { fields: string[]; labels: AuditLabels }) {
  const t = useTranslations('audit')
  if (!fields.length) return null
  const shown = fields.slice(0, MAX_FIELDS).map(labels.field).join(', ')
  const more = fields.length - MAX_FIELDS
  return (
    <span className="line-clamp-2">
      {shown}
      {more > 0 && <span className="whitespace-nowrap"> {t('moreCount', { count: more })}</span>}
    </span>
  )
}
