import { Link, useNavigate } from '@tanstack/react-router'
import { ArrowRight, Check, Database, FileUp, Send, Trash2 } from 'lucide-react'
import { useId, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import {
  useFactorsApprove,
  useFactorsCatalog,
  useFactorsDiscard,
  useFactorsEditDraft,
  useFactorsPublish,
  useFactorsSetDiff,
  useFactorsSetRows,
  useFactorsSets,
} from '@/api/generated/factors/factors'
import type { DraftSummary, Row } from '@/api/generated/model'
import { EmptyState } from '@/components/admin/empty-state'
import { Facts } from '@/components/admin/facts'
import { PageBar } from '@/components/admin/page-bar'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { DraftChanges } from '@/components/factors/draft-changes'
import { DraftOrigin, DraftStatus } from '@/components/factors/draft-status'
import { type FactorEdit, FactorTable } from '@/components/factors/factor-table'
import { useRefreshFactors } from '@/components/factors/hooks'
import { ImportDialog } from '@/components/factors/import-dialog'
import { SetSkeleton } from '@/components/factors/question-page'
import { Button, buttonVariants } from '@/components/ui/button'
import { errorMessage } from '@/lib/errors'
import { FACTOR_STEPS, type FactorStep, type Method, openingYear } from '@/lib/factors'
import { useSession } from '@/lib/session'
import { cn } from '@/lib/utils'

const NEXT = 'max-sm:order-3 max-sm:ml-auto'

/** A question's open draft on its way to being published: edit it, check and approve it,
 * publish it (ADR 0039). */
export function DraftSteps({
  method,
  code,
  asked,
  step,
}: {
  method: Method
  code: string
  /** The year in the link. */
  asked: number | undefined
  step: FactorStep
}) {
  const t = useTranslations('factors')
  const tc = useTranslations('app.common')
  const catalog = useFactorsCatalog({ method })
  const title = catalog.data?.questions.find((question) => question.code === code)?.title
  const year = openingYear(catalog.data?.years ?? [], asked, new Date())
  const sets = useFactorsSets(
    { method, questionCode: code, year: year ?? 0 },
    { query: { enabled: title !== undefined && year !== undefined } },
  )
  const problem = catalog.error ?? sets.error
  const unknown = catalog.isSuccess && (title === undefined || year === undefined)
  if (problem || unknown || (sets.isSuccess && !sets.data.draft)) {
    return (
      <EmptyState
        icon={Database}
        title={
          problem
            ? errorMessage(problem, tc('loadFailed'))
            : t(unknown ? 'notFound' : 'draft.noneOpen')
        }
        action={
          <Link
            to={unknown ? '/admin/emission-factors' : '/admin/emission-factors/$question'}
            params={{ question: code }}
            search={{ method, year }}
            className={buttonVariants()}
          >
            {unknown || title === undefined ? t('title') : t('questionOption', { code, title })}
          </Link>
        }
      />
    )
  }
  const draft = sets.data?.draft
  if (!draft || title === undefined) return <SetSkeleton heading />
  return (
    <DraftTask
      key={draft.id}
      draft={draft}
      method={method}
      code={code}
      title={title}
      // Only an approved draft can be published; an edit takes its approval back.
      step={step === 'publish' && draft.status !== 'approved' ? 'check' : step}
    />
  )
}

function DraftTask({
  draft,
  method,
  code,
  title,
  step,
}: {
  draft: DraftSummary
  method: Method
  code: string
  title: string
  step: FactorStep
}) {
  const t = useTranslations('factors')
  const tc = useTranslations('app.common')
  const navigate = useNavigate()
  const refresh = useRefreshFactors()
  const grants = useSession().staff?.grants ?? []
  const manages = grants.includes('emission_factors.manage')
  const approves = grants.includes('emission_factors.approve')
  const diff = useFactorsSetDiff(draft.id)
  const approve = useFactorsApprove()
  const publish = useFactorsPublish()
  const discard = useFactorsDiscard()
  const [publishing, setPublishing] = useState(false)
  const [discarding, setDiscarding] = useState(false)
  const reasonId = useId()
  const { year, revision } = draft
  const approved = draft.status === 'approved'
  // The server refuses the maker too (ADR 0013); this only says so before the press.
  const blocked = draft.youWorkedOnIt
  const search = { method, year }
  const toStep = (next: FactorStep) =>
    navigate({
      to: '/admin/emission-factors/$question/$step',
      params: { question: code, step: next },
      search,
    })
  const toQuestion = () =>
    navigate({ to: '/admin/emission-factors/$question', params: { question: code }, search })

  /** Where to go is asked for only when the action worked. */
  const run = async (
    action: () => Promise<unknown>,
    done: string,
    after: () => Promise<void>,
  ): Promise<boolean> => {
    try {
      await action()
      toast.success(done)
      await after()
      return true
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
      await refresh()
      return false
    }
  }
  const data = { draftId: draft.id }
  const approveNow = () =>
    run(
      () => approve.mutateAsync({ data }),
      t('draft.approved'),
      async () => {
        await refresh()
        await toStep('publish')
      },
    )
  // The draft is gone after these two, so the page is left before the lists are asked again.
  const leave = async () => {
    await toQuestion()
    await refresh()
  }

  const decides = approves && step !== 'edit'
  return (
    <>
      <header className="mb-6 flex flex-wrap items-start justify-between gap-x-8 gap-y-4 border-b pb-5">
        <div className="grid min-w-0 flex-[1_1_20rem] gap-1">
          <h1 className="text-xl font-medium tracking-[-0.01em] text-pretty">
            {t('draft.heading', { question: code, year, revision })}
          </h1>
          <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-sm">
            <span className="font-medium">{title}</span>
            <DraftStatus status={draft.status} />
            <DraftOrigin draft={draft} />
          </div>
        </div>
        <Steps current={step} approved={approved} code={code} search={search} />
      </header>

      <div className="mb-6">
        {step === 'edit' ? (
          <EditStep draftId={draft.id} manages={manages} imports={manages && method === 'defra'} />
        ) : (
          <div className="grid gap-8">
            {step === 'publish' && (
              <div className="rounded-xl border bg-card p-4">
                <Facts
                  layout="grid"
                  items={[
                    { label: t('question'), value: t('questionOption', { code, title }) },
                    { label: t('year'), value: String(year) },
                    { label: t('draft.revision'), value: String(revision) },
                    {
                      label: t('draft.factorsChanged'),
                      value: diff.data && String(diff.data.changed.length),
                    },
                    {
                      label: t('draft.over'),
                      value:
                        diff.data && String(diff.data.changed.filter(({ warn }) => warn).length),
                    },
                    {
                      label: t('changes.choicesWithoutFactors'),
                      value:
                        diff.data?.choicesWithoutFactors &&
                        String(diff.data.choicesWithoutFactors.length),
                    },
                    {
                      label: t('draft.contributorsLabel'),
                      value: draft.contributors.map(({ name }) => name).join(', '),
                    },
                    { label: t('draft.approvedByLabel'), value: draft.approvedBy?.name },
                  ]}
                />
              </div>
            )}
            <DraftChanges draftId={draft.id} />
          </div>
        )}
      </div>

      <PageBar label={t('draft.actions')}>
        {manages && (
          <Button
            variant="destructive"
            className="max-sm:order-3"
            onClick={() => setDiscarding(true)}
          >
            <Trash2 data-icon="inline-start" />
            {t('draft.discard')}
          </Button>
        )}
        <span
          id={reasonId}
          className="text-sm text-muted-foreground tabular-nums max-sm:order-1 max-sm:mr-auto sm:ml-auto"
        >
          {decides && blocked
            ? t('draft.workedOnIt')
            : diff.data && t('overview.changes', { count: diff.data.changed.length })}
        </span>
        <Link
          to="/admin/emission-factors/$question"
          params={{ question: code }}
          search={search}
          className={buttonVariants({ variant: 'ghost', className: 'max-sm:order-1' })}
        >
          {tc('close')}
        </Link>
        {/* On phones the draft's own two actions take the second row. */}
        <span aria-hidden className="order-2 h-0 basis-full sm:hidden" />
        {step === 'edit' && (
          <Link
            to="/admin/emission-factors/$question/$step"
            params={{ question: code, step: 'check' }}
            search={search}
            className={buttonVariants({ className: NEXT })}
          >
            {t('draft.checkChanges')}
            <ArrowRight data-icon="inline-end" />
          </Link>
        )}
        {step === 'check' && approved && (
          <Link
            to="/admin/emission-factors/$question/$step"
            params={{ question: code, step: 'publish' }}
            search={search}
            className={buttonVariants({ className: NEXT })}
          >
            {tc('next')}
            <ArrowRight data-icon="inline-end" />
          </Link>
        )}
        {step === 'check' && !approved && approves && (
          <Button
            className={NEXT}
            disabled={blocked}
            aria-describedby={blocked ? reasonId : undefined}
            pending={approve.isPending}
            onClick={() => void approveNow()}
          >
            <Check data-icon="inline-start" />
            {approve.isPending ? t('draft.approving') : t('draft.approve')}
          </Button>
        )}
        {step === 'publish' && approves && (
          <Button
            className={NEXT}
            disabled={blocked}
            aria-describedby={blocked ? reasonId : undefined}
            onClick={() => setPublishing(true)}
          >
            <Send data-icon="inline-start" />
            {t('draft.publish')}
          </Button>
        )}
      </PageBar>

      <ConfirmDialog
        open={publishing}
        onOpenChange={setPublishing}
        title={t('draft.publishTitle', { question: code, year, revision })}
        body={t('draft.publishBody')}
        confirmLabel={t('draft.publish')}
        busyLabel={t('draft.publishing')}
        variant="default"
        onConfirm={() => run(() => publish.mutateAsync({ data }), t('draft.published'), leave)}
      />
      <ConfirmDialog
        open={discarding}
        onOpenChange={setDiscarding}
        title={t('draft.discardTitle')}
        confirmLabel={t('draft.discard')}
        busyLabel={t('draft.discarding')}
        onConfirm={() => run(() => discard.mutateAsync({ data }), t('draft.discarded'), leave)}
      />
    </>
  )
}

function EditStep({
  draftId,
  manages,
  imports,
}: {
  draftId: string
  manages: boolean
  imports: boolean
}) {
  const t = useTranslations('factors')
  const tc = useTranslations('app.common')
  const refresh = useRefreshFactors()
  const rows = useFactorsSetRows(draftId)
  const edit = useFactorsEditDraft()
  const [importing, setImporting] = useState(false)

  const save = async (row: Row, change: FactorEdit) => {
    try {
      await edit.mutateAsync({
        data: {
          draftId,
          changes: [
            {
              contextKey: row.contextKey,
              unitKey: row.unitKey,
              sourceKey: row.sourceKey,
              ...change,
            },
          ],
        },
      })
      toast.success('factor' in change ? t('edit.factorSaved') : t('edit.nameSaved'))
      await refresh()
      return true
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
      return false
    }
  }

  return (
    <>
      <FactorTable
        columns={rows.data?.columns ?? []}
        rows={rows.data?.rows}
        loading={rows.isPending}
        error={rows.isError ? errorMessage(rows.error, tc('loadFailed')) : undefined}
        onSave={manages ? save : undefined}
        toolbar={
          imports && (
            <Button variant="outline" onClick={() => setImporting(true)}>
              <FileUp data-icon="inline-start" />
              {t('import.button')}
            </Button>
          )
        }
      />
      {imports && <ImportDialog open={importing} onOpenChange={setImporting} />}
    </>
  )
}

/** The three steps: done, open, and to come. Publishing opens with the approval. */
function Steps({
  current,
  approved,
  code,
  search,
}: {
  current: FactorStep
  approved: boolean
  code: string
  search: { method: Method; year: number }
}) {
  const t = useTranslations('factors.steps')
  const at = FACTOR_STEPS.indexOf(current)
  return (
    <nav aria-label={t('label')}>
      <ol className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm sm:gap-x-8">
        {FACTOR_STEPS.map((step, index) => {
          const open = step === current
          const done = !open && (approved ? step !== 'publish' : index < at)
          const mark = (
            <span
              aria-hidden
              className={cn(
                'grid size-5 shrink-0 place-items-center rounded-full border text-xs tabular-nums',
                open && 'border-primary bg-primary text-primary-foreground',
                done && 'border-transparent bg-accent text-accent-foreground',
              )}
            >
              {done ? <Check className="size-3" /> : index + 1}
            </span>
          )
          const className = 'flex min-h-8 items-center gap-2 rounded-md'
          return (
            <li key={step}>
              {step === 'publish' && !approved ? (
                <span aria-disabled className={cn(className, 'text-muted-foreground')}>
                  {mark}
                  {t(step)}
                </span>
              ) : (
                <Link
                  to="/admin/emission-factors/$question/$step"
                  params={{ question: code, step }}
                  search={search}
                  aria-current={open ? 'step' : undefined}
                  className={cn(
                    className,
                    'outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50',
                    open ? 'font-medium' : 'text-muted-foreground',
                  )}
                >
                  {mark}
                  {t(step)}
                </Link>
              )}
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
