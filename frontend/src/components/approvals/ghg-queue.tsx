import { Check, Paperclip, X } from 'lucide-react'
import { type ReactNode, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useFormatter, useTranslations } from 'use-intl'

import { useApprovalsDecideGhg, useApprovalsGhgQueue } from '@/api/generated/approvals/approvals'
import type { QueueItem } from '@/api/generated/model'
import { Pager } from '@/components/pager'
import { SimpleSelect } from '@/components/simple-select'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { effectiveState } from '@/lib/access'
import { EMPTY, type HistoryField, historyColumns, historyFields } from '@/lib/approvals/history'
import { useQuestionForm, useRefreshQueue } from '@/lib/approvals/queries'
import {
  canDecideAll,
  countByStatus,
  type Decision,
  decisionEntries,
  emissionTotal,
  inMethodology,
  isSelectable,
  itemKey,
  matchesFilters,
  methodologies,
  pageCount,
  pageItems,
  PAGE_SIZE,
  PROTOCOL_TABLE,
  questionGroups,
  type ScopeFilter,
  scopeOptions,
  selectionState,
  sharedStatus,
  type StatusFilter,
  toggleAll,
  toggleOne,
} from '@/lib/approvals/queue'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'
import { useReportNumber } from '@/lib/ghg/api'
import { useStepNames } from '@/lib/ghg/use-step-names'
import { pulse } from '@/lib/motion'
import { useFeatures } from '@/lib/session'
import { cn } from '@/lib/utils'

import { DecisionDialog, TextDialog } from './decision-dialog'
import { StatusBadge, type Tone } from './status'

const STATUSES: StatusFilter[] = ['review', 'approved', 'rejected']
const STATUS_TONES: Record<string, Tone> = {
  review: 'warning',
  approved: 'success',
  rejected: 'danger',
}
const SCOPE_KEYS: Record<ScopeFilter, string> = {
  'Scope 1': 'scope1',
  'Scope 2': 'scope2',
  scope3_defra: 'scope3Defra',
  scope3_protocol: 'scope3Protocol',
}

export interface QueuePeriod {
  year: number
  month: number | null
}

/** One site's GHG rows for review (GhgApprovalQueue.tsx): filters, totals, the selected
 * question's rows with their answers, and approve or reject per row or in bulk. */
export function GhgQueue({
  siteId,
  siteName,
  period,
}: {
  siteId: string | null
  siteName: string
  period: QueuePeriod
}) {
  const t = useTranslations('approvals.ghg')
  const format = useFormatter()
  const formatDate = useFormatDate()
  const report = useReportNumber()
  const features = useFeatures()
  const protocolOn = effectiveState(features, 'ghg.scope3.protocol') === 'enabled'
  // Category names need the year's GHG Protocol metadata only when the org has it.
  const names = useStepNames(period.year, protocolOn)
  const refresh = useRefreshQueue()
  const decide = useApprovalsDecideGhg()
  const totalsRef = useRef<HTMLElement>(null)

  const [scopeChoice, setScopeChoice] = useState<ScopeFilter>('Scope 1')
  const [status, setStatus] = useState<StatusFilter>('review')
  const [methodologyChoice, setMethodologyChoice] = useState('all')
  const [questionChoice, setQuestionChoice] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [dialog, setDialog] = useState<{ decision: Decision; targets: QueueItem[] } | null>(null)
  const [text, setText] = useState<{ title: string; content: string } | null>(null)

  const queue = useApprovalsGhgQueue(
    {
      year: String(period.year),
      month: period.month === null ? undefined : String(period.month),
      status,
      siteId: siteId ?? undefined,
    },
    { query: { enabled: siteId !== null } },
  )
  // A new load starts over on the first page with nothing selected, as today's screen does.
  const [loaded, setLoaded] = useState(queue.data)
  if (queue.data !== loaded) {
    setLoaded(queue.data)
    setPage(1)
    setSelected(new Set())
  }

  const options = scopeOptions({
    defra: effectiveState(features, 'ghg.scope3.defra') === 'enabled',
    protocol: protocolOn,
  })
  const scope = options.includes(scopeChoice) ? scopeChoice : options[0]
  const items = queue.data?.items ?? []
  const groups = questionGroups(items.filter((i) => matchesFilters(i, scope, status)))
  const group = groups.find((g) => g.key === questionChoice) ?? groups.at(0) ?? null
  const methods = methodologies(group)
  const methodology = methods.includes(methodologyChoice) ? methodologyChoice : 'all'
  const showMethodology = scope === 'scope3_protocol' && group?.sourceTable === PROTOCOL_TABLE
  const rows = group?.items.filter((i) => inMethodology(i, methodology)) ?? []
  const form = useQuestionForm(group?.code ?? null, period.year)
  const details = new Map(
    rows.map((row) => [itemKey(row), historyFields(row, form.data, (n) => report(n))]),
  )
  const columns = historyColumns([...details.values()])
  const counts = countByStatus(rows)
  const picked = rows.filter((r) => selected.has(itemKey(r)))
  const selectable = rows.filter(isSelectable)
  const headerState = selectionState(selected, rows)
  const decisionColumn = rows.some((r) => r.approvalStatus !== 'approved')
  const pages = pageCount(rows.length)
  const current = Math.min(page, pages)
  const shown = pageItems(rows, current)
  const start = rows.length ? (current - 1) * PAGE_SIZE + 1 : 0
  const total = emissionTotal(rows)
  const groupStatus = sharedStatus(rows)
  const monthName = (month: number) =>
    format.dateTime(new Date(Date.UTC(2020, month - 1, 15)), { month: 'long', timeZone: 'UTC' })
  const periodText = period.month === null ? t('allMonths') : monthName(period.month)
  const questionName = (code: string) => names.name({ code })
  const statusText = (value: string) =>
    t.has(`statuses.${value}`) ? t(`statuses.${value}`) : value

  const resetPage = () => setPage(1)
  const resetFilters = () => {
    setScopeChoice('Scope 1')
    setStatus('review')
    setMethodologyChoice('all')
    setQuestionChoice('')
    resetPage()
  }

  const submit = async (reason: string) => {
    if (!dialog) return false
    try {
      await decide.mutateAsync({
        data: { decision: dialog.decision, entries: decisionEntries(dialog.targets), reason },
      })
      toast.success(dialog.decision === 'approve' ? t('toasts.approved') : t('toasts.rejected'))
      pulse(totalsRef.current)
      setDialog(null)
      await refresh()
      return true
    } catch (error) {
      toast.error(errorMessage(error, t('toasts.unableToSave')))
      return false
    }
  }

  const columnTitle = (field: HistoryField) => {
    switch (field.kind) {
      case 'methodology':
        return t('table.methodology')
      case 'source':
        return t('table.source')
      case 'factor':
        return t('table.emissionFactor')
      case 'emission':
        return t('table.ghgEmissions')
      case 'file':
        return t('table.supportingDocs')
      case 'remarks':
        return t('table.remarks')
      default:
        return field.label
    }
  }

  const rowContext = (row: QueueItem) =>
    `${row.questionCode}, ${monthName(row.month)} ${row.year}, ${row.siteName}`

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <FilterSelect id="queue-scope" label={t('filters.scope')}>
          <SimpleSelect
            id="queue-scope"
            value={scope}
            onChange={(next) => {
              setScopeChoice(next as ScopeFilter)
              setQuestionChoice('')
              setMethodologyChoice('all')
              resetPage()
            }}
            options={options.map((o) => ({ value: o, label: t(`filters.${SCOPE_KEYS[o]}`) }))}
          />
        </FilterSelect>
        <FilterSelect id="queue-status" label={t('filters.approvalStatus')}>
          <SimpleSelect
            id="queue-status"
            value={status}
            onChange={(next) => {
              setStatus(next as StatusFilter)
              resetPage()
            }}
            options={STATUSES.map((s) => ({ value: s, label: statusText(s) }))}
          />
        </FilterSelect>
        <FilterSelect id="queue-question" label={t('filters.question')} wide>
          <SimpleSelect
            id="queue-question"
            value={group?.key ?? ''}
            placeholder={t('filters.question')}
            disabled={!groups.length}
            onChange={(next) => {
              setQuestionChoice(next)
              resetPage()
            }}
            options={groups.map((g) => ({ value: g.key, label: questionName(g.code) }))}
          />
        </FilterSelect>
        {showMethodology && (
          <FilterSelect id="queue-methodology" label={t('filters.methodology')} wide>
            <SimpleSelect
              id="queue-methodology"
              value={methodology}
              onChange={(next) => {
                setMethodologyChoice(next)
                resetPage()
              }}
              options={[
                { value: 'all', label: t('filters.allMethodologies') },
                ...methods.map((m) => ({
                  value: m,
                  label: names.methodologyName(group.code, m),
                })),
              ]}
            />
          </FilterSelect>
        )}
        <Button variant="ghost" size="sm" className="mb-0.5" onClick={resetFilters}>
          {t('filters.reset')}
        </Button>
      </div>

      <section
        ref={totalsRef}
        aria-label={t('totals.title')}
        className="grid grid-cols-3 divide-x rounded-xl border bg-card"
      >
        {(
          [
            ['awaitingReview', counts.review, 'text-warning'],
            ['accepted', counts.approved, 'text-success'],
            ['rejected', counts.rejected, 'text-destructive'],
          ] as const
        ).map(([key, value, color]) => (
          <div key={key} className="flex items-baseline justify-between gap-3 px-4 py-3">
            <span className="text-xs text-muted-foreground">{t(`totals.${key}`)}</span>
            <span className={cn('text-lg font-medium tabular-nums', color)}>
              {format.number(value)}
            </span>
          </div>
        ))}
      </section>

      {picked.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-primary/30 bg-primary/5 px-3 py-2">
          <span role="status" aria-live="polite" className="text-sm font-medium">
            {t('selection.count', { count: picked.length })}
          </span>
          <div className="flex gap-2">
            <Button
              size="sm"
              disabled={decide.isPending || !canDecideAll(picked, 'approve')}
              onClick={() => setDialog({ decision: 'approve', targets: picked })}
            >
              <Check data-icon="inline-start" />
              {t('selection.approve')}
            </Button>
            <Button
              size="sm"
              variant="destructive"
              disabled={decide.isPending || !canDecideAll(picked, 'reject')}
              onClick={() => setDialog({ decision: 'reject', targets: picked })}
            >
              <X data-icon="inline-start" />
              {t('selection.reject')}
            </Button>
          </div>
        </div>
      )}

      <div className="overflow-hidden rounded-xl border bg-card">
        {queue.isError ? (
          <p role="alert" className="p-4 text-sm text-destructive">
            {errorMessage(queue.error, t('loadFailed'))}
          </p>
        ) : siteId !== null && queue.isPending ? (
          <div aria-hidden>
            <div className="grid gap-1 border-b p-4">
              <Skeleton className="h-4 w-48" />
              <Skeleton className="h-6 w-72 max-w-full" />
            </div>
            <div className="flex items-center justify-between gap-2 border-b bg-muted/40 px-4 py-2">
              <Skeleton className="h-5 w-28" />
              <Skeleton className="h-4 w-20" />
            </div>
            <Table>
              <TableBody>
                <TableSkeleton columns={8} rows={6} />
              </TableBody>
            </Table>
          </div>
        ) : !group ? (
          <Empty className="animate-reveal py-10">
            <EmptyHeader>
              <EmptyMedia variant="icon" className="text-success">
                <Check aria-hidden />
              </EmptyMedia>
              <EmptyTitle>{t('empty.title')}</EmptyTitle>
              <EmptyDescription>{t('empty.body')}</EmptyDescription>
            </EmptyHeader>
          </Empty>
        ) : (
          <div className="animate-reveal">
            <div className="flex flex-col gap-3 border-b p-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="grid min-w-0 gap-1">
                <p className="text-xs text-muted-foreground">
                  {period.year} / {periodText} / {siteName} / {group.scope}
                </p>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-base font-medium">
                    <span className="text-muted-foreground tabular-nums">{group.code}</span>{' '}
                    {questionName(group.code)}
                  </h2>
                  <Badge variant="outline" className="font-normal">
                    {group.sourceTable === PROTOCOL_TABLE
                      ? t('families.protocol')
                      : t('families.defra')}
                  </Badge>
                  <StatusBadge
                    tone={groupStatus ? (STATUS_TONES[groupStatus] ?? 'outline') : 'muted'}
                  >
                    {groupStatus ? statusText(groupStatus) : t('statuses.mixed')}
                  </StatusBadge>
                </div>
              </div>
              <div className="flex shrink-0 items-baseline justify-between gap-6 border-t pt-3 sm:border-t-0 sm:border-l sm:pt-0 sm:pl-6">
                <span className="text-xs text-muted-foreground">{t('totalEmissions')}</span>
                <span className="text-sm font-medium tabular-nums">
                  {total === null
                    ? EMPTY
                    : `${format.number(total, { maximumFractionDigits: 3 })} ${t('unit')}`}
                </span>
              </div>
            </div>
            <div className="flex items-center justify-between gap-2 border-b bg-muted/40 px-4 py-2">
              <span className="text-sm font-medium">{t('table.title')}</span>
              <span className="text-xs text-muted-foreground tabular-nums">
                {t('table.range', {
                  start,
                  end: Math.min(current * PAGE_SIZE, rows.length),
                  total: rows.length,
                })}
              </span>
            </div>
            <div className="overflow-x-auto">
              <Table className="min-w-max">
                <TableCaption className="sr-only">
                  {t('table.caption', {
                    question: `${group.code} ${questionName(group.code)}`,
                    scope: group.scope,
                    period: `${periodText} ${period.year}`,
                    site: siteName,
                  })}
                </TableCaption>
                <TableHeader>
                  <TableRow className="hover:bg-transparent">
                    {selectable.length > 0 && (
                      <TableHead className="w-10">
                        <Checkbox
                          aria-label={t('table.selectAll', { count: selectable.length })}
                          checked={headerState === 'all'}
                          indeterminate={headerState === 'some'}
                          onCheckedChange={() => setSelected((s) => toggleAll(s, rows))}
                        />
                      </TableHead>
                    )}
                    <TableHead>{t('table.date')}</TableHead>
                    <TableHead>{t('table.entryPeriod')}</TableHead>
                    <TableHead>{t('table.site')}</TableHead>
                    {columns.map((column) => (
                      <TableHead key={column.key} className="whitespace-nowrap">
                        {columnTitle(column)}
                      </TableHead>
                    ))}
                    <TableHead>{t('table.status')}</TableHead>
                    <TableHead>{t('table.comment')}</TableHead>
                    {decisionColumn && (
                      <TableHead className="text-right">{t('table.action')}</TableHead>
                    )}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {shown.map((row, index) => {
                    const number = (current - 1) * PAGE_SIZE + index + 1
                    const values = new Map((details.get(itemKey(row)) ?? []).map((f) => [f.key, f]))
                    return (
                      <TableRow
                        key={itemKey(row)}
                        data-state={selected.has(itemKey(row)) ? 'selected' : undefined}
                      >
                        {selectable.length > 0 && (
                          <TableCell>
                            {isSelectable(row) && (
                              <Checkbox
                                aria-label={t('table.selectRow', {
                                  row: number,
                                  context: rowContext(row),
                                })}
                                checked={selected.has(itemKey(row))}
                                onCheckedChange={(checked) =>
                                  setSelected((s) => toggleOne(s, row, checked))
                                }
                              />
                            )}
                          </TableCell>
                        )}
                        <TableCell className="whitespace-nowrap tabular-nums">
                          {formatDate(row.createdAt) || EMPTY}
                        </TableCell>
                        <TableCell className="whitespace-nowrap">
                          {monthName(row.month)} - {row.year}
                        </TableCell>
                        <TableCell className="whitespace-nowrap">{row.siteName}</TableCell>
                        {columns.map((column) => (
                          <TableCell key={column.key} className="max-w-64 whitespace-nowrap">
                            <DetailValue
                              field={values.get(column.key)}
                              onView={(content) => setText({ title: t('table.remarks'), content })}
                            />
                          </TableCell>
                        ))}
                        <TableCell>
                          <StatusBadge tone={STATUS_TONES[row.approvalStatus] ?? 'outline'}>
                            {statusText(row.approvalStatus)}
                          </StatusBadge>
                        </TableCell>
                        <TableCell className="whitespace-nowrap text-muted-foreground">
                          {row.approvalComment ? (
                            <Button
                              variant="link"
                              size="sm"
                              className="h-auto p-0"
                              onClick={() =>
                                setText({
                                  title:
                                    row.approvalStatus === 'approved'
                                      ? t('dialog.commentLabel')
                                      : t('dialog.reasonLabel'),
                                  content: row.approvalComment ?? '',
                                })
                              }
                            >
                              {t('table.view')}
                            </Button>
                          ) : (
                            EMPTY
                          )}
                        </TableCell>
                        {decisionColumn && (
                          <TableCell>
                            {row.approvalStatus === 'approved' ? (
                              <span className="block text-right text-muted-foreground">
                                {EMPTY}
                              </span>
                            ) : (
                              <div className="flex justify-end gap-1.5">
                                <Button
                                  size="sm"
                                  disabled={!row.canApprove || decide.isPending}
                                  aria-label={t('table.approveRow', {
                                    row: number,
                                    context: rowContext(row),
                                  })}
                                  onClick={() => setDialog({ decision: 'approve', targets: [row] })}
                                >
                                  {t('table.approve')}
                                </Button>
                                <Button
                                  size="sm"
                                  variant="destructive"
                                  disabled={!row.canReject || decide.isPending}
                                  aria-label={t('table.rejectRow', {
                                    row: number,
                                    context: rowContext(row),
                                  })}
                                  onClick={() => setDialog({ decision: 'reject', targets: [row] })}
                                >
                                  {t('table.reject')}
                                </Button>
                              </div>
                            )}
                          </TableCell>
                        )}
                      </TableRow>
                    )
                  })}
                  {!shown.length && (
                    <TableMessage columns={6 + columns.length}>{t('empty.body')}</TableMessage>
                  )}
                </TableBody>
              </Table>
            </div>
            <div className="px-4 pb-3">
              <Pager page={current} pages={pages} onPage={setPage} />
            </div>
          </div>
        )}
      </div>

      <DecisionDialog
        decision={dialog?.decision ?? null}
        count={dialog?.targets.length ?? 0}
        onClose={() => setDialog(null)}
        onConfirm={submit}
      />
      <TextDialog text={text} onClose={() => setText(null)} />
    </div>
  )
}

function FilterSelect({
  id,
  label,
  wide,
  children,
}: {
  id: string
  label: string
  wide?: boolean
  children: ReactNode
}) {
  return (
    <div className={cn('grid gap-1.5', wide ? 'w-full sm:w-72' : 'w-full sm:w-48')}>
      <Label htmlFor={id} className="text-xs font-medium text-muted-foreground">
        {label}
      </Label>
      {children}
    </div>
  )
}

function DetailValue({
  field,
  onView,
}: {
  field: HistoryField | undefined
  onView: (content: string) => void
}) {
  const t = useTranslations('approvals.ghg.table')
  if (!field) return EMPTY
  if (field.kind === 'remarks' && field.value !== EMPTY) {
    return (
      <Button variant="link" size="sm" className="h-auto p-0" onClick={() => onView(field.value)}>
        {t('view')}
      </Button>
    )
  }
  if (field.kind === 'file' && field.value === '') {
    return (
      <span className="inline-flex items-center gap-1">
        <Paperclip className="size-3.5 text-muted-foreground" aria-hidden />
        {t('attached')}
      </span>
    )
  }
  return <span className="block truncate">{field.value}</span>
}
