import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { ExternalLink, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { useAgentsConfirm } from '@/api/generated/agents/agents'
import {
  getDocumentsDocumentQueryKey,
  getDocumentsFileUrl,
  getDocumentsListQueryKey,
  useDocumentsDocument,
} from '@/api/generated/documents/documents'
import type { DocumentOut } from '@/api/generated/model'
import { DocumentLine } from '@/components/documents/document-line'
import { Alert, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import { Skeleton } from '@/components/ui/skeleton'
import { isRunning } from '@/lib/documents'
import { errorMessage } from '@/lib/errors'
import { useRefreshEntries } from '@/lib/ghg/api'

const ERRORS = ['too_long', 'unreadable', 'stopped', 'failed'] as const
type ReadError = (typeof ERRORS)[number]

const BACK =
  'rounded-sm text-sm text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 pointer-coarse:min-h-11'

/** One bill beside the entries read from it. Nothing is saved until the person confirms.
 * `onBack` returns to where it was opened when that is not the list's page. */
export function DocumentReview({
  documentId,
  onBack,
}: {
  documentId: string
  onBack?: () => void
}) {
  const t = useTranslations('documents.review')
  const tc = useTranslations('app.common')
  const te = useTranslations('app.error')
  const queryClient = useQueryClient()
  const refreshEntries = useRefreshEntries()
  const query = useDocumentsDocument(documentId, {
    query: { refetchInterval: (q) => (q.state.data && isRunning(q.state.data) ? 2500 : false) },
  })
  const refresh = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: getDocumentsDocumentQueryKey(documentId) }),
      queryClient.invalidateQueries({ queryKey: getDocumentsListQueryKey() }),
    ])
  const confirm = useAgentsConfirm({
    mutation: {
      onSuccess: ({ result }) => {
        const added = result.outcomes.filter((o) => o.status === 'confirmed').length
        const failed = result.outcomes.length - added
        if (added) toast.success(t('confirmed', { count: added }))
        if (failed) toast.error(t('someFailed', { count: failed }))
      },
      onError: (error) => toast.error(errorMessage(error, tc('somethingWrong'))),
      onSettled: () => Promise.all([refresh(), refreshEntries()]),
    },
  })

  const document = query.data
  const back = onBack ? (
    <button type="button" className={BACK} onClick={onBack}>
      {t('backToFiles')}
    </button>
  ) : (
    <Link to="/documents" className={BACK}>
      {t('back')}
    </Link>
  )
  if (query.isError) {
    return (
      <>
        {back}
        <Empty>
          <EmptyDescription>{errorMessage(query.error, tc('loadFailed'))}</EmptyDescription>
          <Button variant="outline" onClick={() => void query.refetch()}>
            {te('retry')}
          </Button>
        </Empty>
      </>
    )
  }
  const ready = document?.mine
    ? document.lines.flatMap((l) => (l.state === 'ready' && l.actionId ? [l.actionId] : []))
    : []
  const facts = document
    ? [
        document.supplier,
        document.invoiceNumber && t('invoice', { number: document.invoiceNumber }),
      ]
        .filter(Boolean)
        .join(', ')
    : ''

  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          {back}
          {document ? (
            <h1 className="text-xl font-medium tracking-[-0.01em] [overflow-wrap:anywhere]">
              {document.fileName}
            </h1>
          ) : (
            <Skeleton className="mt-1 h-6 w-64 max-w-full" />
          )}
          {facts && <p className="text-sm text-muted-foreground">{facts}</p>}
        </div>
        {ready.length > 0 && (
          <Button
            pending={confirm.isPending}
            onClick={() => confirm.mutate({ data: { ids: ready } })}
          >
            {t('confirm', { count: ready.length })}
          </Button>
        )}
      </div>
      {document?.repeated && (
        <Alert className="mb-4 text-warning">
          <TriangleAlert />
          <AlertTitle>
            {document.repeatName ? t('repeat', { name: document.repeatName }) : t('repeatUnnamed')}
          </AlertTitle>
        </Alert>
      )}
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        {document ? (
          <DocumentFile key={document.id} document={document} />
        ) : (
          <Skeleton className="h-[60svh] w-full rounded-xl" />
        )}
        {document ? <Lines document={document} onChanged={refresh} /> : <LinesSkeleton />}
      </div>
    </>
  )
}

/** The file itself. Its link is signed anew on every read, so the first one stays: a new
 * address would reload the bill while the person reads it. */
function DocumentFile({ document }: { document: DocumentOut }) {
  const t = useTranslations('documents.review')
  const [url] = useState(document.fileUrl)
  return (
    <section aria-label={t('file')} className="grid gap-2 lg:sticky lg:top-4">
      {document.contentType === 'application/pdf' ? (
        <iframe
          src={url}
          title={document.fileName}
          className="h-[60svh] w-full rounded-xl border bg-muted lg:h-[78svh]"
        />
      ) : (
        <img
          src={url}
          alt={document.fileName}
          className="max-h-[78svh] w-full rounded-xl border bg-muted object-contain"
        />
      )}
      <Button
        variant="ghost"
        size="sm"
        className="justify-self-start"
        nativeButton={false}
        render={<a href={getDocumentsFileUrl(document.id)} target="_blank" rel="noreferrer" />}
      >
        <ExternalLink data-icon="inline-start" />
        {t('openFile')}
      </Button>
    </section>
  )
}

function Lines({
  document,
  onChanged,
}: {
  document: DocumentOut
  onChanged: () => Promise<unknown>
}) {
  const t = useTranslations('documents.review')
  if (isRunning(document)) {
    return (
      <div aria-live="polite">
        <p className="mb-4 text-sm font-medium">
          {t(document.status === 'queued' ? 'waiting' : 'reading')}
        </p>
        <LinesSkeleton />
      </div>
    )
  }
  if (document.status === 'failed') {
    const code = ERRORS.find((e) => e === document.error) ?? ('failed' satisfies ReadError)
    return (
      <Alert variant="destructive">
        <TriangleAlert />
        <AlertTitle>{t(`errors.${code}`)}</AlertTitle>
      </Alert>
    )
  }
  if (!document.lines.length) {
    return (
      <Empty className="border">
        <EmptyDescription>{t('noLines')}</EmptyDescription>
      </Empty>
    )
  }
  return (
    <ul className="divide-y rounded-xl border bg-card">
      {document.lines.map((line) => (
        <DocumentLine key={line.id} line={line} mine={document.mine} onChanged={onChanged} />
      ))}
    </ul>
  )
}

function LinesSkeleton() {
  return (
    <div className="grid gap-px rounded-xl border bg-card" aria-hidden>
      {[0, 1].map((row) => (
        <div key={row} className="grid gap-3 p-4">
          <Skeleton className="h-5 w-48" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-3/4" />
        </div>
      ))}
    </div>
  )
}
