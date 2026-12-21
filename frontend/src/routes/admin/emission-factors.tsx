import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { FilePlus2, FileUp } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useTranslations } from 'use-intl'

import { useFactorsCatalog, useFactorsSets } from '@/api/generated/factors/factors'
import { CeaSection } from '@/components/factors/cea-section'
import { DraftPanel } from '@/components/factors/draft-panel'
import { FactorFilters } from '@/components/factors/factor-filters'
import { ImportDialog } from '@/components/factors/import-dialog'
import { NewDraftDialog } from '@/components/factors/new-draft-dialog'
import { PublishedSet } from '@/components/factors/published-set'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Empty, EmptyHeader, EmptyTitle } from '@/components/ui/empty'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { TableSkeleton } from '@/components/table-states'
import { errorMessage } from '@/lib/errors'
import { type FactorSearch, parseFactorSearch } from '@/lib/factors'
import { requireGrant, useSession } from '@/lib/session'

// The CEA rows belong to Q4 and show for any year (factors.md, edge case 26).
const CEA_QUESTION = 'Q4'
const SKELETON_COLUMNS = 5

export const Route = createFileRoute('/admin/emission-factors')({
  validateSearch: parseFactorSearch,
  beforeLoad: ({ context }) => requireGrant(context.queryClient, 'emission_factors.view'),
  component: EmissionFactorsPage,
})

function EmissionFactorsPage() {
  const t = useTranslations('factors')
  const tc = useTranslations('app.common')
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const grants = useSession().staff?.grants ?? []
  const canManage = grants.includes('emission_factors.manage')
  const canApprove = grants.includes('emission_factors.approve')
  const catalog = useFactorsCatalog({ method: search.method })
  const [starting, setStarting] = useState(false)
  const [importing, setImporting] = useState(false)

  // A code another method doesn't have reads as no question chosen.
  const question = catalog.data?.questions.find((q) => q.code === search.question)?.code
  const year =
    search.year !== undefined && catalog.data?.years.includes(search.year) ? search.year : undefined
  const sets = useFactorsSets(
    { method: search.method, questionCode: question ?? '', year: year ?? 0 },
    { query: { enabled: question !== undefined && year !== undefined } },
  )
  const draft = sets.data?.draft ?? null

  const setSearch = (next: { method?: FactorSearch['method']; question?: string; year?: string }) =>
    void navigate({
      search: (prev) => ({
        method: next.method ?? prev.method,
        question: next.question === undefined ? prev.question : next.question || undefined,
        year: next.year === undefined ? prev.year : next.year ? Number(next.year) : undefined,
      }),
      replace: true,
    })

  return (
    <>
      <PageHeader
        title={t('title')}
        actions={
          canManage && (
            <>
              {search.method === 'defra' && (
                <Button variant="outline" onClick={() => setImporting(true)}>
                  <FileUp data-icon="inline-start" />
                  {t('import.button')}
                </Button>
              )}
              {question && year !== undefined && sets.isSuccess && !draft && (
                <Button onClick={() => setStarting(true)}>
                  <FilePlus2 data-icon="inline-start" />
                  {t('newDraft.button')}
                </Button>
              )}
            </>
          )
        }
      />
      <FactorFilters
        method={search.method}
        question={question ?? ''}
        year={year === undefined ? '' : String(year)}
        catalog={catalog.data}
        onChange={setSearch}
      />
      <div className="grid gap-10">
        {catalog.isError ? (
          <Prompt>{errorMessage(catalog.error, tc('loadFailed'))}</Prompt>
        ) : catalog.isPending ? (
          <SetSkeleton />
        ) : year === undefined ? (
          <Prompt>{t('pickYear')}</Prompt>
        ) : !question ? (
          <Prompt>{t('pickQuestion')}</Prompt>
        ) : sets.isError ? (
          <Prompt>{errorMessage(sets.error, tc('loadFailed'))}</Prompt>
        ) : sets.isPending ? (
          <SetSkeleton />
        ) : (
          <div className="grid animate-reveal gap-10">
            {draft && (
              <DraftPanel
                key={draft.id}
                draft={draft}
                question={question}
                canManage={canManage}
                canApprove={canApprove}
              />
            )}
            <PublishedSet
              key={`${search.method}-${question}-${year}`}
              question={question}
              year={year}
              inEffect={sets.data.inEffect}
              fromYear={sets.data.fromYear}
            />
          </div>
        )}
        {question === CEA_QUESTION && search.method === 'defra' && (
          <CeaSection canManage={canManage} />
        )}
      </div>
      {canManage && question && year !== undefined && (
        <NewDraftDialog
          open={starting}
          onOpenChange={setStarting}
          method={search.method}
          question={question}
          year={year}
        />
      )}
      {canManage && <ImportDialog open={importing} onOpenChange={setImporting} />}
    </>
  )
}

/** The published set's title, search and table, so the set fades in where it will sit. */
function SetSkeleton() {
  return (
    <div className="grid gap-4">
      <div className="grid gap-1">
        <Skeleton className="h-6 w-56" />
        <Skeleton className="h-5 w-72" />
      </div>
      <div className="grid gap-3">
        <Skeleton className="h-8 w-full sm:w-72" />
        <div className="overflow-x-auto rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow className="bg-muted/50 hover:bg-muted/50">
                {Array.from({ length: SKELETON_COLUMNS }, (_, i) => (
                  <TableHead key={i}>
                    <Skeleton className="h-4 w-20" />
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableSkeleton columns={SKELETON_COLUMNS} />
            </TableBody>
          </Table>
        </div>
      </div>
    </div>
  )
}

function Prompt({ children }: { children: ReactNode }) {
  return (
    <Empty className="rounded-xl border border-dashed py-16">
      <EmptyHeader>
        <EmptyTitle>{children}</EmptyTitle>
      </EmptyHeader>
    </Empty>
  )
}
