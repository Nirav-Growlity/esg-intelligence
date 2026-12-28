import { Link } from '@tanstack/react-router'
import { useTranslations } from 'use-intl'

import { useDocumentsList } from '@/api/generated/documents/documents'
import type { DocumentRow } from '@/api/generated/model'
import { StatusBadge } from '@/components/approvals/status'
import { DocumentUpload } from '@/components/documents/document-upload'
import { PageHeader } from '@/components/page-header'
import { TableMessage, TableSkeleton } from '@/components/table-states'
import { Spinner } from '@/components/ui/spinner'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { isRunning } from '@/lib/documents'
import { errorMessage } from '@/lib/errors'
import { useFormatDate } from '@/lib/format'
import { useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

const COLUMNS = 5

export function DocumentList() {
  const t = useTranslations('documents')
  const enabled = useSession().org?.documentsEnabled ?? false
  return (
    <>
      <PageHeader title={t('title')} />
      {enabled && <DocumentUpload />}
      <DocumentTable />
    </>
  )
}

const FILE_LINK =
  'rounded-sm font-medium [overflow-wrap:anywhere] text-primary underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 pointer-coarse:min-h-11'

/** The bills this person sent (an org admin sees everyone's), newest first. `onOpen` shows one in
 * place of its page. */
export function DocumentTable({ onOpen }: { onOpen?: (id: string) => void }) {
  const t = useTranslations('documents')
  const tc = useTranslations('app.common')
  const formatDate = useFormatDate()
  const enabled = useSession().org?.documentsEnabled ?? false
  const list = useDocumentsList({
    query: {
      refetchInterval: (query) => (query.state.data?.items.some(isRunning) ? 3000 : false),
    },
  })
  const rows = list.data?.items ?? []
  return (
    <div className="overflow-x-auto rounded-xl border bg-card">
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/50 hover:bg-muted/50">
            <TableHead>{t('columns.file')}</TableHead>
            <TableHead>{t('columns.supplier')}</TableHead>
            <TableHead>{t('columns.status')}</TableHead>
            <TableHead>{t('columns.sentBy')}</TableHead>
            <TableHead>{t('columns.added')}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {list.isPending ? (
            <TableSkeleton columns={COLUMNS} />
          ) : list.isError ? (
            <TableMessage columns={COLUMNS}>
              {errorMessage(list.error, tc('loadFailed'))}
            </TableMessage>
          ) : !rows.length ? (
            <TableMessage columns={COLUMNS}>{enabled ? t('empty') : t('off')}</TableMessage>
          ) : (
            rows.map((row) => (
              <TableRow key={row.id}>
                <TableCell className="max-w-80 min-w-48 whitespace-normal">
                  {onOpen ? (
                    <button
                      type="button"
                      className={cn(FILE_LINK, 'text-left')}
                      onClick={() => onOpen(row.id)}
                    >
                      {row.fileName}
                    </button>
                  ) : (
                    <Link
                      to="/documents/$documentId"
                      params={{ documentId: row.id }}
                      className={FILE_LINK}
                    >
                      {row.fileName}
                    </Link>
                  )}
                </TableCell>
                <TableCell>{row.supplier}</TableCell>
                <TableCell>
                  <DocumentStatus row={row} />
                </TableCell>
                <TableCell>{row.sentBy}</TableCell>
                <TableCell className="whitespace-nowrap">{formatDate(row.createdAt)}</TableCell>
              </TableRow>
            ))
          )}
        </TableBody>
      </Table>
    </div>
  )
}

function DocumentStatus({ row }: { row: DocumentRow }) {
  const t = useTranslations('documents.statuses')
  if (isRunning(row)) {
    return (
      <span className="inline-flex items-center gap-2 text-muted-foreground">
        <Spinner className="size-3.5" aria-hidden />
        {t(row.status as 'queued' | 'reading')}
      </span>
    )
  }
  if (row.status === 'failed') return <StatusBadge tone="danger">{t('failed')}</StatusBadge>
  if (row.open || row.ready) {
    return (
      <span className="inline-flex flex-wrap gap-1.5">
        {row.open > 0 && <StatusBadge tone="warning">{t('open', { count: row.open })}</StatusBadge>}
        {row.ready > 0 && (
          <StatusBadge tone="primary">{t('ready', { count: row.ready })}</StatusBadge>
        )}
      </span>
    )
  }
  if (row.confirmed) {
    return <StatusBadge tone="success">{t('confirmed', { count: row.confirmed })}</StatusBadge>
  }
  return <StatusBadge tone="muted">{t(row.dismissed ? 'done' : 'none')}</StatusBadge>
}
