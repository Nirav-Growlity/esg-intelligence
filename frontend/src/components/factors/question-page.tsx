import { Link, useNavigate } from '@tanstack/react-router'
import { ArrowRight, ChevronLeft, ChevronRight, Database, FilePlus2 } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useTranslations } from 'use-intl'

import { useFactorsCatalog, useFactorsSets } from '@/api/generated/factors/factors'
import type { DraftSummary, Question } from '@/api/generated/model'
import { EmptyState } from '@/components/admin/empty-state'
import { CeaSection } from '@/components/factors/cea-section'
import { DraftOrigin, DraftStatus } from '@/components/factors/draft-status'
import { YearPicker } from '@/components/factors/factor-filters'
import { NewDraftDialog } from '@/components/factors/new-draft-dialog'
import { PublishedSet } from '@/components/factors/published-set'
import { Button, buttonVariants } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { TableSkeleton } from '@/components/table-states'
import { errorMessage } from '@/lib/errors'
import { type FactorSearch, openingStep, openingYear } from '@/lib/factors'
import { useSession } from '@/lib/session'

// The CEA rows belong to Q4 and show for any year (factors.md, edge case 26).
const CEA_QUESTION = 'Q4'

/** One question's factors for a year: the published set, and the way into its open draft. */
export function QuestionPage({
  code,
  search,
  onSearch,
}: {
  code: string
  search: FactorSearch
  onSearch: (next: FactorSearch) => void
}) {
  const t = useTranslations('factors')
  const tc = useTranslations('app.common')
  const navigate = useNavigate()
  const manages = (useSession().staff?.grants ?? []).includes('emission_factors.manage')
  const { method } = search
  const catalog = useFactorsCatalog({ method })
  const questions = catalog.data?.questions ?? []
  const at = questions.findIndex((question) => question.code === code)
  const question = questions.at(at)
  const year = openingYear(catalog.data?.years ?? [], search.year, new Date())
  const known = at >= 0 && year !== undefined
  const sets = useFactorsSets(
    { method, questionCode: code, year: year ?? 0 },
    { query: { enabled: known } },
  )
  const [starting, setStarting] = useState(false)

  if (catalog.isError || (catalog.isSuccess && !known)) {
    return (
      <EmptyState
        icon={Database}
        title={catalog.isError ? errorMessage(catalog.error, tc('loadFailed')) : t('notFound')}
        action={
          <Link to="/admin/emission-factors" search={{ method }} className={buttonVariants()}>
            {t('title')}
          </Link>
        }
      />
    )
  }
  if (!known || !question) return <SetSkeleton heading />

  const draft = sets.data?.draft ?? null
  const cea = code === CEA_QUESTION && method === 'defra'
  const published = sets.isError ? (
    <p role="alert" className="rounded-xl border p-4 text-sm text-destructive">
      {errorMessage(sets.error, tc('loadFailed'))}
    </p>
  ) : !sets.data ? (
    <SetSkeleton />
  ) : (
    <div className="grid animate-reveal gap-6">
      {draft && <DraftLine draft={draft} code={code} search={{ method, year }} manages={manages} />}
      <PublishedSet
        key={`${method}-${code}-${year}`}
        year={year}
        inEffect={sets.data.inEffect}
        fromYear={sets.data.fromYear}
      />
    </div>
  )

  return (
    <>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div className="grid min-w-0 gap-0.5">
          <h1 className="text-xl font-medium tracking-[-0.01em] text-pretty">
            {t('questionOption', { code, title: question.title })}
          </h1>
          <p className="text-sm text-muted-foreground">{t(`methods.${method}`)}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <YearPicker
            year={year}
            years={catalog.data?.years ?? []}
            onChange={(next) => onSearch({ ...search, year: next })}
          />
          <StepLink label={tc('previous')} to={questions[at - 1]} search={{ method, year }}>
            <ChevronLeft />
          </StepLink>
          <StepLink label={tc('next')} to={questions[at + 1]} search={{ method, year }}>
            <ChevronRight />
          </StepLink>
          {manages && sets.isSuccess && !draft && (
            <Button onClick={() => setStarting(true)}>
              <FilePlus2 data-icon="inline-start" />
              {t('newDraft.button')}
            </Button>
          )}
        </div>
      </div>
      {cea ? (
        <Tabs
          value={search.tab ?? 'published'}
          onValueChange={(tab) =>
            onSearch({ method, year, tab: tab === 'cea' ? 'cea' : undefined })
          }
        >
          <TabsList variant="line">
            <TabsTrigger value="published" className="px-2">
              {t('overview.published')}
            </TabsTrigger>
            <TabsTrigger value="cea" className="px-2">
              {t('cea.title')}
            </TabsTrigger>
          </TabsList>
          <TabsContent value="published" className="pt-4">
            {published}
          </TabsContent>
          <TabsContent value="cea" className="pt-4">
            <CeaSection canManage={manages} />
          </TabsContent>
        </Tabs>
      ) : (
        published
      )}
      {manages && (
        <NewDraftDialog
          open={starting}
          onOpenChange={setStarting}
          method={method}
          question={code}
          year={year}
          onStarted={() =>
            void navigate({
              to: '/admin/emission-factors/$question/$step',
              params: { question: code, step: 'edit' },
              search: { method, year },
            })
          }
        />
      )}
    </>
  )
}

function StepLink({
  label,
  to,
  search,
  children,
}: {
  label: string
  to: Question | undefined
  search: FactorSearch
  children: ReactNode
}) {
  const t = useTranslations('factors')
  if (!to) {
    return (
      <Button variant="outline" size="icon" aria-label={label} disabled>
        {children}
      </Button>
    )
  }
  const name = t('questionOption', { code: to.code, title: to.title })
  return (
    <Link
      to="/admin/emission-factors/$question"
      params={{ question: to.code }}
      search={search}
      aria-label={`${label}: ${name}`}
      title={name}
      className={buttonVariants({ variant: 'outline', size: 'icon' })}
    >
      {children}
    </Link>
  )
}

function DraftLine({
  draft,
  code,
  search,
  manages,
}: {
  draft: DraftSummary
  code: string
  search: FactorSearch
  manages: boolean
}) {
  const t = useTranslations('factors')
  return (
    <section
      aria-label={t('draft.title')}
      className="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-xl border border-primary/30 bg-primary/[0.03] px-4 py-3 text-sm"
    >
      <span className="flex items-center gap-2 font-medium tabular-nums">
        <DraftStatus status={draft.status} />
        {t('revision', { revision: draft.revision })}
      </span>
      <span className="min-w-0 flex-[1_1_16rem]">
        <DraftOrigin draft={draft} />
      </span>
      <Link
        to="/admin/emission-factors/$question/$step"
        params={{ question: code, step: openingStep(draft.status, { manages }) }}
        search={search}
        className={buttonVariants()}
      >
        {t(manages ? 'draft.continue' : 'draft.open')}
        <ArrowRight data-icon="inline-end" />
      </Link>
    </section>
  )
}

/** A set where it will sit, with the page's heading above it until the question is known. */
export function SetSkeleton({ heading = false }: { heading?: boolean }) {
  return (
    <div aria-hidden className="grid gap-4">
      {heading && (
        <div className="mb-2 grid gap-1.5">
          <Skeleton className="h-7 w-72 max-w-full" />
          <Skeleton className="h-5 w-24" />
        </div>
      )}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Skeleton className="h-5 w-64" />
        <Skeleton className="h-8 w-full sm:w-64" />
      </div>
      <div className="overflow-hidden rounded-xl border bg-card">
        <Table>
          <TableBody>
            <TableSkeleton columns={5} plain />
          </TableBody>
        </Table>
      </div>
    </div>
  )
}
