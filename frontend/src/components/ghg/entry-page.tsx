import { Link } from '@tanstack/react-router'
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
import { useGoToEntry } from '@/lib/ghg/use-go-to-entry'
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
import { effectiveState } from '@/lib/access'
import { errorMessage } from '@/lib/errors'
import { useEntryRows, useFormConfig, useScopeQuestions } from '@/lib/ghg/api'
import { hasBulkImport } from '@/lib/ghg/protocol'
import { isProtocol, nextWrapping, scopeOf, type Step } from '@/lib/ghg/questions'
import { useStepNames } from '@/lib/ghg/use-step-names'
import { useFeatures } from '@/lib/session'

// Entries go back to the year the old picker starts at.
const FIRST_YEAR = 2015

/** One question's, or one category methodology's, entries for a month (entries.md E1-E11):
 * the form, the month's rows, their history, bulk import, and the way through the scope. */
export function EntryPage({
  siteId,
  step,
  month,
  year,
}: {
  siteId: string
  step: Step
  month: number
  year: number
}) {
  const t = useTranslations('ghg')
  const tc = useTranslations('app.common')
  const goTo = useGoToEntry()
  const features = useFeatures()
  const { code, methodology } = step
  const scope = scopeOf(code)
  const names = useStepNames(year, isProtocol(code))
  const sites = useSitesList({ month, year })
  const site = sites.data?.items.find((s) => s.id === siteId)
  const config = useFormConfig(code, year, month)
  const rows = useEntryRows({ siteId, code, month, year, methodology })
  const progress = useScopeQuestions({ siteId, scope, month, year }).data?.progress
  const [editing, setEditing] = useState<EntryRow | null>(null)
  const [confirmEdit, setConfirmEdit] = useState<EntryRow | null>(null)
  const [questionHistory, setQuestionHistory] = useState(false)
  const [rowHistory, setRowHistory] = useState<EntryRow | null>(null)
  const [bulkOpen, setBulkOpen] = useState(false)
  const [skipping, setSkipping] = useState(false)
  const formRef = useRef<HTMLDivElement>(null)
  const bulkState = hasBulkImport(code, methodology)
    ? effectiveState(features, 'ghg.bulk_import')
    : 'hidden'
  const search = { month: String(month), year: String(year) }
  const title = names.title(step)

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
      void goTo(siteId, nextWrapping(code), search)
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
              <BreadcrumbPage>{names.name(step)}</BreadcrumbPage>
            </BreadcrumbItem>
          </BreadcrumbList>
        </Breadcrumb>
        <PeriodPicker
          month={String(month)}
          year={String(year)}
          firstYear={FIRST_YEAR}
          onChange={(next) => void goTo(siteId, step, next)}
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
            <QuestionMenu siteId={siteId} step={step} scope={scope} month={month} year={year} />
          </div>
        </aside>

        <div className="grid min-w-0 content-start gap-6">
          <Card ref={formRef} className="scroll-mt-20">
            {/* On a phone the actions go under the title instead of squeezing it. */}
            <CardHeader className="border-b max-sm:flex max-sm:flex-col max-sm:gap-3">
              <CardTitle className="text-base">{title}</CardTitle>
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
                <Button variant="outline" size="sm" pending={skipping} onClick={() => void skip()}>
                  {!skipping && <SkipForward />}
                  {t('page.skipNext')}
                </Button>
              </CardAction>
            </CardHeader>
            <CardContent>
              {config.isPending ? (
                <div className="grid gap-5">
                  <div className="grid gap-x-4 gap-y-4 sm:grid-cols-2 xl:grid-cols-3">
                    {Array.from({ length: 6 }, (_, i) => (
                      <div key={i} className="flex flex-col gap-2">
                        <Skeleton className="h-5 w-1/3" />
                        <Skeleton className="h-8 w-full" />
                      </div>
                    ))}
                  </div>
                  <div className="flex flex-wrap items-center justify-end gap-2 border-t pt-4">
                    <Skeleton className="mr-auto h-8 w-20" />
                    <Skeleton className="h-8 w-32" />
                    <Skeleton className="h-8 w-16" />
                  </div>
                </div>
              ) : config.isError ? (
                <Empty className="p-3">
                  <EmptyDescription>
                    {isProtocol(code)
                      ? t('page.protocolLoadFailed', { code })
                      : t('page.loadFailed', { code })}
                  </EmptyDescription>
                  <Button variant="link" onClick={() => void config.refetch()}>
                    {t('history.retry')}
                  </Button>
                </Empty>
              ) : (
                <div className="animate-reveal">
                  <EntryForm
                    key={editing?.id ?? 'new'}
                    config={config.data}
                    step={step}
                    siteId={siteId}
                    month={month}
                    year={year}
                    editing={editing}
                    onDone={() => setEditing(null)}
                  />
                </div>
              )}
            </CardContent>
          </Card>

          <EntryGrid
            config={config.data}
            step={step}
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

      <EntryFooter
        siteId={siteId}
        step={step}
        name={names.footerName(step)}
        month={month}
        year={year}
        rows={rows.data?.items}
      />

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
        methodology={methodology}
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
          methodology={methodology}
          month={month}
          year={year}
        />
      )}
    </>
  )
}
