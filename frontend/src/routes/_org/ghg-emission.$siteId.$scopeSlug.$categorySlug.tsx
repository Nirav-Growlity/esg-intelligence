import { createFileRoute, Link, redirect, useNavigate } from '@tanstack/react-router'
import { FileSpreadsheet, History, Lock, SkipForward } from 'lucide-react'
import { useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'

import { ghgSkipEntry } from '@/api/generated/ghg/ghg'
import type { EntryRow } from '@/api/generated/model'
import { useSitesList } from '@/api/generated/sites/sites'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { BulkImport } from '@/components/ghg/bulk-import'
import { EntryFooter } from '@/components/ghg/entry-footer'
import { EntryForm } from '@/components/ghg/entry-form'
import { EntryGrid } from '@/components/ghg/entry-grid'
import { QuestionHistory, RowHistory } from '@/components/ghg/history'
import { QuestionMenu, ScopeTabs } from '@/components/ghg/scope-nav'
import { PeriodPicker } from '@/components/period-picker'
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '@/components/ui/breadcrumb'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { Spinner } from '@/components/ui/spinner'
import { effectiveState } from '@/lib/access'
import { errorMessage } from '@/lib/errors'
import { useEntryRows, useFormConfig, useScopeQuestions } from '@/lib/ghg/api'
import { entryParams, featureFor, fromSlugs, nextWrapping, type Scope } from '@/lib/ghg/questions'
import { entryPeriod, parsePeriodSearch } from '@/lib/period'
import { featuresQuery, useFeatures } from '@/lib/session'

// Entries go back to the year the old picker starts at.
const FIRST_YEAR = 2015

/** A site's entries for one question and month (entries.md E1-E11): the form, the month's
 * rows, their history, bulk import, and the way through the scope's questions. */
export const Route = createFileRoute('/_org/ghg-emission/$siteId/$scopeSlug/$categorySlug')({
  validateSearch: parsePeriodSearch,
  beforeLoad: async ({ context, params, search }) => {
    const q = fromSlugs(params.scopeSlug, params.categorySlug)
    const features = await context.queryClient.query(featuresQuery)
    if (effectiveState(features, featureFor(q.code)) !== 'enabled') {
      throw redirect({ to: '/feature-unavailable' })
    }
    const period = entryPeriod(search)
    const canonical = entryParams(params.siteId, q.code)
    if (
      period.redirect ||
      canonical.scopeSlug !== params.scopeSlug ||
      canonical.categorySlug !== params.categorySlug
    ) {
      throw redirect({
        to: '/ghg-emission/$siteId/$scopeSlug/$categorySlug',
        params: canonical,
        search: { month: String(period.month), year: String(period.year) },
        replace: true,
      })
    }
    return { code: q.code, scope: q.scope }
  },
  component: EntryPage,
})

function EntryPage() {
  const { siteId } = Route.useParams()
  const { code, scope } = Route.useRouteContext()
  const { month, year } = entryPeriod(Route.useSearch())
  // A new question or month starts clean: no row in edit, no drawer open.
  return (
    <EntryPageBody
      key={`${code}-${year}-${month}`}
      siteId={siteId}
      code={code}
      scope={scope}
      month={month}
      year={year}
    />
  )
}

function EntryPageBody({
  siteId,
  code,
  scope,
  month,
  year,
}: {
  siteId: string
  code: string
  scope: Scope
  month: number
  year: number
}) {
  const t = useTranslations('ghg')
  const tc = useTranslations('app.common')
  const navigate = useNavigate()
  const features = useFeatures()
  const sites = useSitesList({ month, year })
  const site = sites.data?.items.find((s) => s.id === siteId)
  const config = useFormConfig(code, year, month)
  const rows = useEntryRows({ siteId, code, month, year })
  const progress = useScopeQuestions({ siteId, scope, month, year }).data?.progress
  const [editing, setEditing] = useState<EntryRow | null>(null)
  const [confirmEdit, setConfirmEdit] = useState<EntryRow | null>(null)
  const [questionHistory, setQuestionHistory] = useState(false)
  const [rowHistory, setRowHistory] = useState<EntryRow | null>(null)
  const [bulkOpen, setBulkOpen] = useState(false)
  const [skipping, setSkipping] = useState(false)
  const formRef = useRef<HTMLDivElement>(null)
  const bulkState = effectiveState(features, 'ghg.bulk_import')
  const search = { month: String(month), year: String(year) }

  const startEdit = (row: EntryRow) => {
    setEditing(row)
    formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const skip = async () => {
    setSkipping(true)
    try {
      await ghgSkipEntry(
        { siteId, month: String(month), year: String(year), questionCode: code, remark: null },
        { dryRun: false },
      )
      toast.success(t('page.skipped'))
      void navigate({
        to: '/ghg-emission/$siteId/$scopeSlug/$categorySlug',
        params: entryParams(siteId, nextWrapping(code).code),
        search,
      })
    } catch (error) {
      toast.error(errorMessage(error, tc('somethingWrong')))
    } finally {
      setSkipping(false)
    }
  }

  if (sites.isSuccess && !site) {
    return (
      <Empty className="p-6">
        <EmptyDescription>{t('page.siteMissing')}</EmptyDescription>
      </Empty>
    )
  }

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <Breadcrumb>
          <BreadcrumbList>
            <BreadcrumbItem>
              <BreadcrumbLink render={<Link to="/sites" search={search} />}>
                {site?.name ?? t('page.sites')}
              </BreadcrumbLink>
            </BreadcrumbItem>
            <BreadcrumbSeparator />
            <BreadcrumbItem>{t(`scopes.${scope}`)}</BreadcrumbItem>
            <BreadcrumbSeparator />
            <BreadcrumbItem>
              <BreadcrumbPage>{t(`questions.${code}.name`)}</BreadcrumbPage>
            </BreadcrumbItem>
          </BreadcrumbList>
        </Breadcrumb>
        <PeriodPicker
          month={String(month)}
          year={String(year)}
          firstYear={FIRST_YEAR}
          onChange={(next) =>
            void navigate({
              to: '/ghg-emission/$siteId/$scopeSlug/$categorySlug',
              params: entryParams(siteId, code),
              search: next,
            })
          }
        />
      </div>

      <div className="mb-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <ScopeTabs siteId={siteId} scope={scope} month={month} year={year} />
        {progress && progress.total > 0 && (
          <div className="flex w-full items-center gap-3 sm:w-64">
            <Progress
              value={(progress.answered / progress.total) * 100}
              aria-label={t('page.progressLabel')}
              className="flex-1"
            />
            <span className="shrink-0 text-sm text-muted-foreground tabular-nums">
              {t('page.progress', { answered: progress.answered, total: progress.total })}
            </span>
          </div>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-[15rem_minmax(0,1fr)]">
        <aside className="hidden lg:block">
          <div className="sticky top-20">
            <QuestionMenu siteId={siteId} code={code} scope={scope} month={month} year={year} />
          </div>
        </aside>

        <div className="grid min-w-0 content-start gap-6">
          <Card ref={formRef} className="scroll-mt-20">
            <CardHeader className="border-b">
              <CardTitle className="text-base">{t(`questions.${code}.title`)}</CardTitle>
              <CardAction className="flex flex-wrap gap-2">
                {bulkState !== 'hidden' && (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      bulkState === 'locked'
                        ? toast.info(t('page.bulkImportLocked'))
                        : setBulkOpen(true)
                    }
                  >
                    {bulkState === 'locked' ? <Lock /> : <FileSpreadsheet />}
                    {t('page.bulkImport')}
                  </Button>
                )}
                <Button variant="outline" size="sm" onClick={() => setQuestionHistory(true)}>
                  <History />
                  {t('page.viewHistory')}
                </Button>
                <Button variant="outline" size="sm" disabled={skipping} onClick={() => void skip()}>
                  {skipping ? <Spinner /> : <SkipForward />}
                  {t('page.skipNext')}
                </Button>
              </CardAction>
            </CardHeader>
            <CardContent>
              {config.isPending ? (
                <div className="grid gap-4 sm:grid-cols-2">
                  {Array.from({ length: 4 }, (_, i) => (
                    <Skeleton key={i} className="h-9 w-full" />
                  ))}
                </div>
              ) : config.isError ? (
                <Empty className="p-3">
                  <EmptyDescription>{t('page.loadFailed', { code })}</EmptyDescription>
                  <Button variant="link" onClick={() => void config.refetch()}>
                    {t('history.retry')}
                  </Button>
                </Empty>
              ) : (
                <EntryForm
                  key={editing?.id ?? 'new'}
                  config={config.data}
                  code={code}
                  siteId={siteId}
                  month={month}
                  year={year}
                  editing={editing}
                  onDone={() => setEditing(null)}
                />
              )}
            </CardContent>
          </Card>

          <EntryGrid
            config={config.data}
            code={code}
            year={year}
            rows={rows.data?.items}
            loading={rows.isPending}
            error={rows.isError}
            editingId={editing?.id ?? null}
            onEdit={(row) =>
              row.approvalStatus === 'approved' ? setConfirmEdit(row) : startEdit(row)
            }
            onHistory={setRowHistory}
            onDeleted={(ids) => {
              if (editing && ids.includes(editing.id)) setEditing(null)
            }}
          />
        </div>
      </div>

      <EntryFooter siteId={siteId} code={code} month={month} year={year} rows={rows.data?.items} />

      <ConfirmDialog
        open={confirmEdit !== null}
        onOpenChange={(open) => !open && setConfirmEdit(null)}
        title={t('form.editTitle')}
        body={t('form.editBody')}
        confirmLabel={t('form.editConfirm')}
        variant="default"
        onConfirm={() => {
          if (confirmEdit) startEdit(confirmEdit)
          setConfirmEdit(null)
          return Promise.resolve(true)
        }}
      />
      <QuestionHistory
        open={questionHistory}
        onClose={() => setQuestionHistory(false)}
        siteId={siteId}
        code={code}
        month={month}
        year={year}
        config={config.data}
      />
      <RowHistory
        entry={rowHistory}
        onClose={() => setRowHistory(null)}
        code={code}
        config={config.data}
      />
      {bulkState === 'enabled' && (
        <BulkImport
          open={bulkOpen}
          onClose={() => setBulkOpen(false)}
          siteId={siteId}
          code={code}
          month={month}
          year={year}
        />
      )}
    </>
  )
}
