import { useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { toast } from 'sonner'
import { useTranslations } from 'use-intl'
import { useStore } from 'zustand'

import { ApiError } from '@/api/fetcher'
import {
  assistantRememberSheetAnswers,
  assistantSheetAnswers,
  assistantSheetColumns,
  assistantSheetQuestion,
  assistantSheetWords,
} from '@/api/generated/assistant/assistant'
import { useGeoCountries } from '@/api/generated/geo/geo'
import { ghgFilledMonths } from '@/api/generated/ghg/ghg'
import { useSitesList } from '@/api/generated/sites/sites'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription } from '@/components/ui/empty'
import { Progress } from '@/components/ui/progress'
import { closeSheets, openAddData, type SheetFile } from '@/lib/assistant/add-data'
import { errorMessage, focusField } from '@/lib/errors'
import { useEnglishCountries } from '@/lib/geo'
import { distanceKm } from '@/lib/ghg/airports'
import { formConfigQuery, formMethodologies, useRefreshEntries } from '@/lib/ghg/api'
import { hasBulkImport } from '@/lib/ghg/protocol'
import { calendarNow } from '@/lib/period'
import { useSession } from '@/lib/session'
import { MAX_COLUMNS, MAX_ROWS, SHEET_TYPES } from '@/lib/sheets/file'
import type { SheetSite } from '@/lib/sheets/rows'
import { createWork, type WorkFile, type WorkState } from '@/lib/sheets/work'

import { ReadColumns } from './sheet-columns'
import { Folded, GroupList, LeftOut } from './sheet-groups'
import { QuestionList } from './sheet-questions'
import { ReadRows } from './sheet-rows'
import { Lines, Problem, StepFrame } from './sheet-steps'

const BACK =
  'justify-self-start rounded-sm text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-50 pointer-coarse:min-h-11'

const FAILED = ['failed', 'columnsFailed', 'formFailed']

/** Spreadsheets on their way to entries: all their sheets on one screen (ADR 0041). */
export function SheetFlow({
  files,
  onLeave,
  onDone,
}: {
  files: readonly SheetFile[]
  onLeave: () => void
  onDone: () => void
}) {
  const tc = useTranslations('app.common')
  const siteList = useSitesList()
  const countries = useEnglishCountries()
  // A form can ask for the site's country, by its English name.
  const geo = useGeoCountries({ lang: 'en' }, { query: { staleTime: Infinity } })
  const sites = useMemo<SheetSite[] | null>(
    () =>
      siteList.data && (countries.size || geo.isError)
        ? siteList.data.items.map(({ id, name, country }) => ({
            id,
            name,
            country: countries.get(country) ?? '',
          }))
        : null,
    [siteList.data, countries, geo.isError],
  )
  if (siteList.isError) {
    return (
      <Problem onRetry={() => void siteList.refetch()}>
        {errorMessage(siteList.error, tc('loadFailed'))}
      </Problem>
    )
  }
  if (!sites) return <Lines />
  return <SheetWork files={files} sites={sites} onLeave={onLeave} onDone={onDone} />
}

function SheetWork({
  files,
  sites,
  onLeave,
  onDone,
}: {
  files: readonly SheetFile[]
  sites: readonly SheetSite[]
  onLeave: () => void
  onDone: () => void
}) {
  const t = useTranslations('assistant.addData')
  const tb = useTranslations('ghg.bulk')
  const queryClient = useQueryClient()
  const session = useSession()
  const refresh = useRefreshEntries()

  const [work] = useState(() =>
    createWork({
      question: (sample) => assistantSheetQuestion(sample),
      columns: (data) => assistantSheetColumns(data),
      words: (data) => assistantSheetWords(data),
      form: async (code, year) => {
        try {
          return await queryClient.query(formConfigQuery(code, year, undefined, true))
        } catch (error) {
          if (error instanceof ApiError && error.status === 404) return null
          throw error
        }
      },
      methods: async (code, year) => {
        const methods = await formMethodologies(queryClient, code, year)
        if (!methods) throw new Error('No methods')
        return methods.map((m) => m.value).filter((value) => hasBulkImport(code, value))
      },
      filled: async (code, year) => (await ghgFilledMonths({ questionCode: code, year })).items,
      distance: distanceKm,
      remembered: async () => (await assistantSheetAnswers()).items,
      remember: (answers) => assistantRememberSheetAnswers({ answers }, { dryRun: false }),
      sites,
      year: Number(session.org?.measurementYear) || calendarNow().year,
      labels: {
        site: t('check.site'),
        year: tb('columns.year'),
        month: tb('columns.month'),
        remark: ({ file, sheet, rows }) => t('remark', { file, sheet, count: rows }),
      },
    }),
  )
  useEffect(() => {
    work.live(true)
    return () => work.live(false)
  }, [work])
  useEffect(() => work.addFiles(files), [work, files])
  const state = useStore(work.store)
  const { phase, groups, questions, matched, details } = state

  // From the first batch on, what is left is put right row by row.
  useEffect(() => {
    if (phase !== 'check') closeSheets()
    if (phase === 'done') onDone()
  }, [phase, onDone])

  // Only a reload loses the work: the window keeps it while it is closed.
  const hasWork = groups.length > 0 && phase !== 'done'
  useEffect(() => {
    if (!hasWork) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [hasWork])

  const [view, setView] = useState<{ kind: 'columns' | 'rows'; id: string } | null>(null)
  const read = view ? details.get(view.id) : undefined
  const isThere =
    view?.kind === 'columns' ? phase === 'check' : groups.some((group) => group.id === view?.id)
  const shown = view && read && isThere ? { ...view, read } : null

  // Going to a sheet's columns or rows and back keeps the place on the screen.
  const heading = useRef<HTMLHeadingElement>(null)
  const opener = useRef<Element | null>(null)
  const isOverview = shown === null
  useEffect(() => {
    if (!isOverview) return
    const from = opener.current
    if (from instanceof HTMLElement && from.isConnected) from.focus()
    else heading.current?.focus()
  }, [isOverview])
  const open = (kind: 'columns' | 'rows', id: string, from: Element | null = null) => {
    opener.current = from
    setView({ kind, id })
  }

  const [leaving, setLeaving] = useState(false)
  const [redoing, setRedoing] = useState<string | null>(null)
  const picker = useRef<HTMLInputElement>(null)

  const add = async () => {
    const first = questions.findIndex((question) => question.value === null)
    if (first >= 0) {
      focusField('sheet-answer', String(first))
      return
    }
    if (!state.ready) {
      toast.error(t('entries.fixFirst'))
      return
    }
    const { added, refused, stopped } = await work.add()
    if (stopped) {
      toast.error(
        stopped.unsure ? t('entries.unsure') : errorMessage(stopped.error, t('entries.stopped')),
      )
    }
    if (added) {
      toast.success(t('entries.added', { count: added }))
      void refresh()
    }
    if (refused) toast.error(t('entries.refused', { count: refused }))
  }

  const isAdding = phase === 'adding'
  const failed = state.outSheets.filter((sheet) => FAILED.includes(sheet.why.why))
  const unmatched = groups.filter((group) => group.namesFailed)
  const hasLeftOut = state.outSheets.length > 0 || state.outRows.length > 0
  return (
    <>
      <div hidden={!isOverview} className="flex min-h-0 flex-1 flex-col gap-4">
        <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
          <div className="grid min-w-0">
            <button
              type="button"
              className={BACK}
              disabled={isAdding}
              onClick={() => (hasWork ? setLeaving(true) : onLeave())}
            >
              {t('back')}
            </button>
            <h2
              ref={heading}
              tabIndex={-1}
              className="text-xl font-medium tracking-[-0.01em] [overflow-wrap:anywhere] outline-none"
            >
              {files.length === 1 ? files[0].file.name : t('files', { count: files.length })}
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            {state.rows > 0 && (
              <span className="text-muted-foreground tabular-nums">
                {t('rows', { count: state.rows })}
              </span>
            )}
            {phase === 'check' && (
              <>
                <Button variant="outline" size="sm" onClick={() => picker.current?.click()}>
                  <Plus />
                  {t('another')}
                </Button>
                <input
                  ref={picker}
                  type="file"
                  multiple
                  hidden
                  accept={SHEET_TYPES.join(',')}
                  aria-label={t('another')}
                  onChange={(event) => {
                    openAddData([...(event.target.files ?? [])])
                    // The same file can be chosen again.
                    event.target.value = ''
                  }}
                />
              </>
            )}
          </div>
        </div>
        <StepFrame
          busy={isAdding}
          status={<Status state={state} />}
          actions={
            (groups.length > 0 || state.reading) && (
              <Button
                pending={isAdding}
                disabled={Boolean(state.reading) || state.checking || state.checkFailed}
                aria-disabled={state.open.length > 0 || !state.ready || undefined}
                onClick={() => void add()}
                className="tabular-nums"
              >
                {state.saving
                  ? t('entries.adding', state.saving)
                  : t('entries.add', { count: state.ready })}
              </Button>
            )
          }
        >
          {state.files.map(
            (file) =>
              file.fault && <FileProblem key={file.id} name={file.name} fault={file.fault} />,
          )}
          {state.reading && <ReadingBar reading={state.reading} />}
          {state.saving && (
            <Progress
              value={(state.saving.done / state.saving.count) * 100}
              aria-label={t('entries.adding', state.saving)}
            />
          )}
          {failed.length > 0 && (
            <Problem onRetry={() => failed.forEach((s) => work.retry(s.readId ?? s.tableId))}>
              {t('out.failed', { count: failed.length })}
            </Problem>
          )}
          {unmatched.length > 0 && phase === 'check' && (
            <Problem onRetry={() => unmatched.forEach((group) => work.retry(group.id))}>
              {t('check.failed')}
            </Problem>
          )}
          {state.checkFailed && (
            <Problem onRetry={work.checkAgain}>{t('entries.checkFailed')}</Problem>
          )}
          {questions.length > 0 && (
            <section aria-labelledby="sheet-check" className="grid gap-2">
              <h3 id="sheet-check" className="font-medium">
                {t('check.title')}
              </h3>
              <QuestionList
                id="sheet-answer"
                questions={questions}
                onAll={work.seeAll}
                sites={sites}
                onAnswer={work.answer}
              />
            </section>
          )}
          {groups.length > 0 ? (
            <section aria-labelledby="sheet-entries" className="grid gap-2">
              <h3 id="sheet-entries" className="font-medium">
                {t('entries.title')}
              </h3>
              <GroupList
                groups={groups}
                phase={phase}
                onTick={work.tick}
                // Other columns make other entries, so the person's own changes go.
                onColumns={({ id, edited }, from) =>
                  edited ? setRedoing(id) : open('columns', id, from)
                }
                onRows={({ id }, from) => open('rows', id, from)}
              />
            </section>
          ) : state.reading ? (
            <Lines />
          ) : (
            hasLeftOut && (
              <Empty className="border">
                <EmptyDescription>{t('entries.none')}</EmptyDescription>
              </Empty>
            )
          )}
          {matched.length > 0 && (
            <Folded
              title={t('check.matched')}
              summary={t('check.count', { count: matched.length })}
            >
              <QuestionList
                id="sheet-matched"
                questions={matched}
                sites={sites}
                onAnswer={work.answer}
              />
            </Folded>
          )}
          {hasLeftOut && (
            <LeftOut
              sheets={state.outSheets}
              rows={state.outRows}
              isOnly={!groups.length && !state.reading}
              onRetry={work.retry}
              onColumns={(id, from) => open('columns', id, from)}
              onRead={({ tableId }) => {
                const id = work.readAnyway(tableId)
                if (id) open('columns', id)
              }}
            />
          )}
        </StepFrame>
      </div>
      {shown?.kind === 'columns' && (
        <ReadColumns key={shown.id} read={shown.read} work={work} onBack={() => setView(null)} />
      )}
      {shown?.kind === 'rows' && (
        <ReadRows
          key={shown.id}
          read={shown.read}
          canUndo={phase === 'check'}
          work={work}
          onBack={() => setView(null)}
        />
      )}
      <ConfirmDialog
        open={leaving}
        onOpenChange={setLeaving}
        title={t('leave.title', { count: files.length })}
        body={t('leave.body')}
        confirmLabel={t('leave.confirm')}
        onConfirm={() => {
          onLeave()
          return Promise.resolve(true)
        }}
      />
      <ConfirmDialog
        open={redoing !== null}
        onOpenChange={(next) => !next && setRedoing(null)}
        title={t('columns.redo.title')}
        body={t('columns.redo.body')}
        confirmLabel={t('columns.redo.confirm')}
        onConfirm={() => {
          if (redoing) open('columns', redoing)
          return Promise.resolve(true)
        }}
      />
    </>
  )
}

/** What stands between the person and the entries. It is the one line that is read out. */
function Status({ state }: { state: WorkState }) {
  const t = useTranslations('assistant.addData')
  const { reading, saving, checking, open, issues, ready } = state
  const text = saving
    ? t('entries.adding', saving)
    : reading
      ? t('reading.now')
      : open.length
        ? t('entries.missing', { count: open.length })
        : checking
          ? t('entries.checking')
          : issues
            ? t('entries.issues', { count: issues })
            : ready
              ? t('entries.ready')
              : ''
  return <p role="status">{text}</p>
}

function ReadingBar({ reading }: { reading: NonNullable<WorkState['reading']> }) {
  const t = useTranslations('assistant.addData.reading')
  const { done, count } = reading
  const label = count ? t('progress', { done, count }) : t('now')
  return (
    <div className="grid gap-2">
      <p className="font-medium tabular-nums">{label}</p>
      <Progress value={count ? (done / count) * 100 : null} aria-label={label} />
    </div>
  )
}

function FileProblem({ name, fault }: { name: string; fault: NonNullable<WorkFile['fault']> }) {
  const t = useTranslations('assistant.addData.file')
  const problem =
    fault === 'tooWide'
      ? t('tooWide', { columns: MAX_COLUMNS })
      : fault === 'tooLong'
        ? t('tooLong', { rows: MAX_ROWS })
        : t(fault)
  return (
    <Problem>
      <span className="font-medium">{name}</span>: {problem}
    </Problem>
  )
}
