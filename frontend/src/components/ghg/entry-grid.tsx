import {
  createColumnHelper,
  createPaginatedRowModel,
  rowPaginationFeature,
  type RowSelectionState,
  rowSelectionFeature,
  tableFeatures,
  useTable,
} from '@tanstack/react-table'
import { FileDown, History, Link2, Pencil, Trash2 } from 'lucide-react'
import { type ReactNode, useMemo, useState } from 'react'
import { toast } from 'sonner'
import { useFormatter, useTranslations } from 'use-intl'

import {
  getGhgEntryDocumentUrl,
  ghgBulkDeleteEntries,
  ghgDeleteEntry,
} from '@/api/generated/ghg/ghg'
import type { EntryRow } from '@/api/generated/model'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { Pager } from '@/components/pager'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Badge } from '@/components/ui/badge'
import { Button, buttonVariants } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Spinner } from '@/components/ui/spinner'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { errorMessage } from '@/lib/errors'
import { useRefreshEntries, useReportNumber } from '@/lib/ghg/api'
import { asText, type FormConfig, type FormField, selectText } from '@/lib/ghg/form-engine'
import { factorColumns, forMethodology } from '@/lib/ghg/protocol'
import type { Step } from '@/lib/ghg/questions'
import { useFormatDate } from '@/lib/format'
import { cn } from '@/lib/utils'

const features = tableFeatures({
  rowSelectionFeature,
  rowPaginationFeature,
  paginatedRowModel: createPaginatedRowModel(),
})
const helper = createColumnHelper<typeof features, EntryRow>()
const PAGE_SIZE = 10

const isRemark = (f: FormField) =>
  f.label?.toLowerCase() === 'remarks' || f.id.endsWith('remarks') || f.id.endsWith('remark')

/** The answer columns of the grid; a category's only its methodology's
 * (AssessmentEntriesGridV2.tsx:276-336). */
function gridFields(config: FormConfig, methodology?: string): FormField[] {
  return config.fields.filter(
    (f) =>
      f.visibility?.showInEntryTable !== false &&
      (!methodology || forMethodology(f, methodology)) &&
      f.id !== 'methodology' &&
      !isRemark(f) &&
      f.type !== 'file' &&
      f.type !== 'widget' &&
      f.type !== 'hidden' &&
      f.id !== 'supporting_document' &&
      f.id !== 'supporting_document_url',
  )
}

const inReview = (row: EntryRow) => row.approvalStatus === 'review'

const hasDocuments = (config: FormConfig) =>
  config.fields.some(
    (f) =>
      f.type === 'file' || f.id === 'supporting_document' || f.id === 'supporting_document_url',
  )

// AssessmentEntriesGridV2.tsx:463: a link typed into the form counts when it looks like one.
const looksLikeUrl = (text: string) => {
  const s = text.toLowerCase()
  return (
    s.startsWith('http') ||
    s.startsWith('www') ||
    ['drive.google.com', '.com', '.co', '.org', '.net', '.io', 'sharepoint.com'].some((part) =>
      s.includes(part),
    )
  )
}

/** The stored file to download, else a link from the form, else nothing
 * (AssessmentEntriesGridV2.tsx:424-490). */
function DocumentCell({ row }: { row: EntryRow }) {
  const t = useTranslations('ghg.grid')
  if (row.fileKey) {
    const name = row.fileName ?? ''
    return (
      <Tooltip>
        <TooltipTrigger
          render={
            <a
              href={getGhgEntryDocumentUrl(row.id)}
              aria-label={t('download', { name })}
              className={cn(buttonVariants({ variant: 'ghost', size: 'icon-sm' }), 'text-primary')}
            />
          }
        >
          <FileDown className="size-4" />
        </TooltipTrigger>
        <TooltipContent>{name}</TooltipContent>
      </Tooltip>
    )
  }
  const info = row.info
  const typed = info.supporting_document_url || info.supporting_document || info.supporting_doc
  if (typeof typed === 'string' && looksLikeUrl(typed)) {
    return (
      <a
        href={typed.startsWith('http') ? typed : `https://${typed}`}
        target="_blank"
        rel="noreferrer"
        aria-label={typed}
        className={cn(buttonVariants({ variant: 'ghost', size: 'icon-sm' }), 'text-primary')}
      >
        <Link2 className="size-4" />
      </a>
    )
  }
  return '-'
}

/** The question's entries for the month: answers, source, factor, emission and status, with
 * history, edit and delete per row and a bulk delete mode. */
export function EntryGrid({
  config,
  step,
  year,
  rows,
  loading,
  error,
  editingId,
  onEdit,
  onHistory,
  onDeleted,
}: {
  config: FormConfig | undefined
  step: Step
  year: number
  rows: EntryRow[] | undefined
  loading: boolean
  error: boolean
  editingId: string | null
  onEdit: (row: EntryRow) => void
  onHistory: (row: EntryRow) => void
  onDeleted: (ids: string[]) => void
}) {
  const t = useTranslations('ghg.grid')
  const tc = useTranslations('app.common')
  const format = useFormatter()
  const formatDate = useFormatDate()
  const number = useReportNumber()
  const refresh = useRefreshEntries()
  const [bulk, setBulk] = useState(false)
  const [selection, setSelection] = useState<RowSelectionState>({})
  const [confirmBulk, setConfirmBulk] = useState(false)
  const [deleting, setDeleting] = useState<EntryRow | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const { code, methodology } = step
  const data = useMemo(() => rows ?? [], [rows])
  const withStatus = data.some((row) => row.approvalStatus !== null)
  const shown = factorColumns(code, data)

  const columns = useMemo(() => {
    if (!config) return []
    // A category's form repeats ids across methodologies, so columns are keyed by position.
    const answer = (field: FormField, index: number) =>
      helper.display({
        id: `field-${index}-${field.id}`,
        header: field.visibility?.table?.columnHeaderLabel?.trim() || field.label || field.id,
        cell: ({ row }) => {
          const info = row.original.info
          const value = info[field.id]
          if (field.type === 'select') return selectText(config, field, info, year)
          if (value === null || value === undefined || value === '') return '-'
          if (field.type === 'number') return number(value)
          if (field.type === 'url') {
            const href = /^http/i.test(asText(value)) ? asText(value) : `https://${asText(value)}`
            return (
              <a href={href} target="_blank" rel="noreferrer" className="text-primary underline">
                {asText(value)}
              </a>
            )
          }
          return asText(value)
        },
      })
    return [
      ...(bulk
        ? [
            helper.display({
              id: 'select',
              header: ({ table }) => (
                <Checkbox
                  aria-label={t('selectAll')}
                  checked={table.getIsAllRowsSelected()}
                  indeterminate={table.getIsSomeRowsSelected() && !table.getIsAllRowsSelected()}
                  onCheckedChange={(checked) => table.toggleAllRowsSelected(checked)}
                />
              ),
              cell: ({ row }) => (
                <Checkbox
                  aria-label={t('selectRow')}
                  checked={row.getIsSelected()}
                  disabled={!row.getCanSelect()}
                  onCheckedChange={(checked) => row.toggleSelected(checked)}
                />
              ),
            }),
          ]
        : []),
      helper.display({
        id: 'date',
        header: t('date'),
        cell: ({ row }) => formatDate(row.original.createdAt),
      }),
      helper.display({
        id: 'period',
        header: t('period'),
        cell: ({ row }) =>
          format.dateTime(new Date(Date.UTC(row.original.year, row.original.month - 1, 15)), {
            month: 'long',
            year: 'numeric',
            timeZone: 'UTC',
          }),
      }),
      ...(withStatus
        ? [
            helper.display({
              id: 'status',
              header: t('status'),
              cell: ({ row }) => <StatusBadge row={row.original} />,
            }),
          ]
        : []),
      ...gridFields(config, methodology).map(answer),
      ...(shown.source
        ? [
            helper.display({
              id: 'source',
              header: t('source'),
              cell: ({ row }) => {
                const info = row.original.info
                return asText(info.emissionSourceLabel || info.emissionSource || '-')
              },
            }),
          ]
        : []),
      ...(shown.factor
        ? [
            helper.display({
              id: 'factor',
              header: t('factor'),
              cell: ({ row }) => number(row.original.info.emissionFactor),
            }),
          ]
        : []),
      helper.display({
        id: 'emission',
        header: code.startsWith('Q19') ? t('avoided') : t('emissions'),
        cell: ({ row }) => number(row.original.info.emissions ?? row.original.emission ?? 0),
      }),
      ...(hasDocuments(config)
        ? [
            helper.display({
              id: 'document',
              header: t('document'),
              cell: ({ row }) => <DocumentCell row={row.original} />,
            }),
          ]
        : []),
      helper.display({
        id: 'remarks',
        header: t('remarks'),
        cell: ({ row }) => {
          const info = row.original.info
          const key = Object.keys(info).find(
            (k) => (k.endsWith('remarks') || k.endsWith('remark')) && info[k],
          )
          return key ? String(info[key]) : '-'
        },
      }),
      helper.display({
        id: 'actions',
        header: t('actions'),
        cell: ({ row }) => {
          const review = inReview(row.original)
          return (
            <div className="flex justify-end gap-0.5">
              <RowAction label={t('history')} onClick={() => onHistory(row.original)}>
                <History />
              </RowAction>
              <RowAction
                label={review ? t('waiting') : tc('edit')}
                disabled={review}
                onClick={() => onEdit(row.original)}
              >
                <Pencil />
              </RowAction>
              <RowAction
                label={review ? t('waiting') : tc('delete')}
                disabled={review || busyId === row.original.id}
                destructive
                onClick={() => setDeleting(row.original)}
              >
                {busyId === row.original.id ? <Spinner /> : <Trash2 />}
              </RowAction>
            </div>
          )
        },
      }),
    ]
  }, [
    config,
    bulk,
    withStatus,
    shown.source,
    shown.factor,
    methodology,
    code,
    year,
    t,
    tc,
    format,
    formatDate,
    number,
    busyId,
    onEdit,
    onHistory,
  ])

  const [pagination, setPagination] = useState({ pageIndex: 0, pageSize: PAGE_SIZE })
  const table = useTable({
    features,
    columns,
    data,
    getRowId: (row) => row.id,
    enableRowSelection: (row) => !inReview(row.original),
    state: { rowSelection: selection, pagination },
    onRowSelectionChange: setSelection,
    onPaginationChange: setPagination,
  })

  const leaveBulk = () => {
    setBulk(false)
    setSelection({})
  }

  const deleteOne = async (row: EntryRow) => {
    setBusyId(row.id)
    try {
      await ghgDeleteEntry({ entryId: row.id, questionCode: code }, { dryRun: false })
      toast.success(t('deleted'))
      onDeleted([row.id])
      await refresh()
    } catch (err) {
      toast.error(errorMessage(err, tc('somethingWrong')))
    } finally {
      setBusyId(null)
    }
  }

  const deleteSelected = async () => {
    const ids = table.getSelectedRowIds()
    try {
      await ghgBulkDeleteEntries({ entryIds: ids, questionCode: code }, { dryRun: false })
      toast.success(t('bulkDeleted'))
      onDeleted(ids)
      leaveBulk()
      await refresh()
      return true
    } catch (err) {
      toast.error(errorMessage(err, tc('somethingWrong')))
      return false
    }
  }

  const selected = table.getSelectedRowIds().length
  const columnCount = table.getAllLeafColumns().length

  return (
    <section className="grid gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm text-muted-foreground tabular-nums">
          {t('showing', { count: data.length })}
        </span>
        <div className="flex-1" />
        {data.length > 0 &&
          (bulk ? (
            <>
              <Button variant="ghost" size="sm" onClick={leaveBulk}>
                {tc('cancel')}
              </Button>
              <Button
                variant="destructive"
                size="sm"
                onClick={() => (selected ? setConfirmBulk(true) : toast.warning(t('selectOne')))}
              >
                <Trash2 data-icon="inline-start" />
                {selected ? t('deleteCount', { count: selected }) : tc('delete')}
              </Button>
            </>
          ) : (
            <Button variant="outline" size="sm" onClick={() => setBulk(true)}>
              {t('bulkDelete')}
            </Button>
          ))}
      </div>
      <div className="overflow-x-auto rounded-[14px] border bg-card">
        <Table>
          <TableHeader>
            {table.getHeaderGroups().map((group) => (
              <TableRow key={group.id} className="bg-muted/50 hover:bg-muted/50">
                {group.headers.map((header) => (
                  <TableHead
                    key={header.id}
                    className={cn(
                      'whitespace-nowrap',
                      header.column.id === 'actions' && 'sticky right-0 bg-muted text-right',
                      header.column.id === 'select' && 'w-10',
                    )}
                  >
                    <table.FlexRender header={header} />
                  </TableHead>
                ))}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {loading || !config ? (
              <TableSkeleton columns={Math.max(columnCount, 6)} rows={3} />
            ) : error ? (
              <TableMessage columns={columnCount}>{tc('loadFailed')}</TableMessage>
            ) : !data.length ? (
              <TableMessage columns={columnCount}>{t('empty')}</TableMessage>
            ) : (
              table.getRowModel().rows.map((row) => (
                <TableRow
                  key={row.id}
                  data-state={row.getIsSelected() ? 'selected' : undefined}
                  className={cn(row.id === editingId && 'bg-accent/60 hover:bg-accent/60')}
                >
                  {row.getAllCells().map((cell) => (
                    <TableCell
                      key={cell.id}
                      className={cn(
                        'max-w-64 truncate',
                        ['emission', 'factor'].includes(cell.column.id) &&
                          'text-right tabular-nums',
                        cell.column.id === 'actions' && 'sticky right-0 bg-card',
                      )}
                    >
                      <table.FlexRender cell={cell} />
                    </TableCell>
                  ))}
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
      <Pager
        page={pagination.pageIndex + 1}
        pages={Math.ceil(data.length / PAGE_SIZE)}
        onPage={(page) => setPagination((p) => ({ ...p, pageIndex: page - 1 }))}
      />
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={t('deleteTitle')}
        body={t('deleteBody')}
        warning={t('deleteWarning')}
        confirmLabel={tc('delete')}
        onConfirm={() => {
          // The dialog closes at once; the row's button spins while the delete runs.
          if (deleting) void deleteOne(deleting)
          return Promise.resolve(true)
        }}
      />
      <ConfirmDialog
        open={confirmBulk}
        onOpenChange={setConfirmBulk}
        title={t('bulkTitle')}
        body={t('bulkBody', { count: selected })}
        warning={t('bulkWarning')}
        confirmLabel={t('bulkConfirm')}
        onConfirm={deleteSelected}
      />
    </section>
  )
}

function StatusBadge({ row }: { row: EntryRow }) {
  const t = useTranslations('ghg.grid.statuses')
  const status = row.approvalStatus
  if (status !== 'review' && status !== 'approved' && status !== 'rejected') return '—'
  return (
    <Badge
      variant="outline"
      title={row.approvalComment || t(status)}
      className={cn(
        'font-normal',
        status === 'review' && 'border-warning/40 text-warning',
        status === 'approved' && 'border-success/40 text-success',
        status === 'rejected' && 'border-destructive/40 text-destructive',
      )}
    >
      {t(status)}
    </Badge>
  )
}

function RowAction({
  label,
  onClick,
  disabled,
  destructive,
  children,
}: {
  label: string
  onClick: () => void
  disabled?: boolean
  destructive?: boolean
  children: ReactNode
}) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={label}
            disabled={disabled}
            onClick={onClick}
            className={destructive ? 'text-destructive hover:text-destructive' : undefined}
          />
        }
      >
        {children}
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  )
}
