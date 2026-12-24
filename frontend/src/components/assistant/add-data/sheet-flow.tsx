import { useQuery, useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { ApiError } from '@/api/fetcher'
import {
  assistantSheetColumns,
  assistantSheetQuestion,
  assistantSheetWords,
} from '@/api/generated/assistant/assistant'
import { useSitesList } from '@/api/generated/sites/sites'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { SearchSelect } from '@/components/search-select'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { effectiveState } from '@/lib/access'
import { Announce, type SheetStep, STEPS } from '@/lib/assistant/sheet-steps'
import { errorMessage, focusField } from '@/lib/errors'
import { useEnglishCountries } from '@/lib/geo'
import { distanceKm } from '@/lib/ghg/airports'
import { formConfigQuery, useProtocolMetadata } from '@/lib/ghg/api'
import { applyAirportDistance } from '@/lib/ghg/bulk'
import { newRow } from '@/lib/ghg/bulk-rows'
import type { FormConfig, FormField } from '@/lib/ghg/form-engine'
import { FIRST_ENTRY_YEAR } from '@/lib/ghg/place'
import { hasBulkImport } from '@/lib/ghg/protocol'
import { CATEGORIES, featureFor, isProtocol, QUESTIONS } from '@/lib/ghg/questions'
import { useStepNames } from '@/lib/ghg/use-step-names'
import { calendarNow } from '@/lib/period'
import { useFeatures, useSession } from '@/lib/session'
import type { DayOrder, Mark } from '@/lib/sheets/cells'
import { MAX_COLUMNS, MAX_ROWS, openFile, type Sheet, SheetFileError } from '@/lib/sheets/file'
import {
  datesOrder,
  emptyLayout,
  entriesOf,
  fieldsToMatch,
  type Layout,
  layoutFrom,
  missing,
  otherUnits,
  sampleOf,
  scaledColumns,
  type SheetEntry,
  sheetFields,
  undecidedAmount,
  undecidedDate,
  unnamedMonths,
  withUnits,
  yearInTitles,
} from '@/lib/sheets/layout'
import { buildRows, type Choices, sheetGrid, type SheetSite } from '@/lib/sheets/rows'
import { suggest } from '@/lib/sheets/suggest'

import {
  ColumnList,
  HeadingRow,
  MarkField,
  MonthField,
  OrderField,
  YearField,
} from './sheet-columns'
import { SheetEntries, type YearRows } from './sheet-entries'
import { Problem, Reading, StepFrame, StepList } from './sheet-steps'
import { WordList } from './sheet-words'

// The Transmission & Distribution entry is made from its electricity entry, never by hand.
const CODES = [...QUESTIONS, ...CATEGORIES].map((q) => q.code).filter((code) => code !== 'Q17')

/** What an answer of Claude's is kept for: as long as the file is open. */
const ONCE = { staleTime: Infinity, retry: false, refetchOnWindowFocus: false } as const

/** More different names than this in a list's column: it is the wrong column. */
const MAX_NAMES = 200

const BACK =
  'justify-self-start rounded-sm text-muted-foreground underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 disabled:pointer-events-none disabled:opacity-50 pointer-coarse:min-h-11'

/** A spreadsheet on its way to entries: its columns, then its names, then the entries. */
export function SheetFlow({
  id,
  file,
  siteId,
  onLeave,
  onDone,
}: {
  id: string
  file: File
  /** The site chosen when it was added, for rows that name none. */
  siteId: string
  onLeave: () => void
  onDone: () => void
}) {
  const t = useTranslations('assistant.addData')
  const [step, setStep] = useState<SheetStep>('columns')
  const [saving, setSaving] = useState(false)
  const [leaving, setLeaving] = useState(false)
  const [name, setName] = useState('')
  const opened = useQuery({
    ...ONCE,
    queryKey: ['sheet', id, 'file'],
    queryFn: () => openFile(file),
    networkMode: 'always',
  })
  const sheets = opened.data ?? []
  const sheet = sheets.length === 1 ? sheets[0] : sheets.find((s) => s.name === name)

  // The button that was pressed goes with its step, so the focus moves to the file's name.
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => heading.current?.focus(), [step])
  const [wait, setWait] = useState('')

  // Only a reload loses the work: the window keeps it while it is closed.
  useEffect(() => {
    if (step === 'columns') return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [step])

  const picker = sheets.length > 1 && (
    <Field>
      <FieldLabel htmlFor="sheet-name">{t('columns.sheet')}</FieldLabel>
      <SimpleSelect
        id="sheet-name"
        value={sheet?.name ?? ''}
        options={sheets.map((s) => ({
          value: s.name,
          label: t('columns.sheetRows', { name: s.name, count: s.rows.length }),
        }))}
        placeholder={t('columns.chooseSheet')}
        onChange={setName}
      />
    </Field>
  )

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div className="grid min-w-0">
          <button
            type="button"
            className={BACK}
            disabled={saving}
            onClick={() => (step === 'columns' ? onLeave() : setLeaving(true))}
          >
            {t('back')}
          </button>
          <h2
            ref={heading}
            tabIndex={-1}
            className="text-xl font-medium tracking-[-0.01em] [overflow-wrap:anywhere] outline-none"
          >
            {file.name}
          </h2>
        </div>
        <StepList step={step} />
      </div>
      <p role="status" className="sr-only">
        {wait ||
          `${t('steps.of', { step: STEPS.indexOf(step) + 1, count: STEPS.length })}: ${t(`steps.${step}`)}`}
      </p>
      <Announce value={setWait}>
        {opened.isPending ? (
          <Reading text={t('file.opening')} />
        ) : opened.isError ? (
          <Problem>{fileProblem(opened.error, t)}</Problem>
        ) : sheet ? (
          <SheetWork
            key={sheet.name}
            id={`${id}/${sheet.name}`}
            sheet={sheet}
            fileName={file.name}
            siteId={siteId}
            picker={picker}
            step={step}
            onStep={setStep}
            onSaving={setSaving}
            onDone={onDone}
          />
        ) : (
          <div className="max-w-sm">{picker}</div>
        )}
      </Announce>
      <ConfirmDialog
        open={leaving}
        onOpenChange={setLeaving}
        title={t('leave.title')}
        body={t('leave.body')}
        confirmLabel={t('leave.confirm')}
        onConfirm={() => {
          onLeave()
          return Promise.resolve(true)
        }}
      />
    </div>
  )
}

function fileProblem(error: unknown, t: ReturnType<typeof useTranslations<'assistant.addData'>>) {
  const fault = error instanceof SheetFileError ? error.fault : 'unreadable'
  switch (fault) {
    case 'tooWide':
      return t('file.tooWide', { columns: MAX_COLUMNS })
    case 'tooLong':
      return t('file.tooLong', { rows: MAX_ROWS })
    default:
      return t(`file.${fault}`)
  }
}

/** What the columns gave, for the two steps after them. */
interface Prepared {
  code: string
  methodology: string | undefined
  layout: Layout
  fields: FormField[]
  siteId: string
  entries: SheetEntry[]
  grids: Map<number, FormConfig>
  totals: number[]
  hidden: number[]
  empty: number[]
}

function SheetWork({
  id,
  sheet,
  fileName,
  siteId,
  picker,
  step,
  onStep,
  onSaving,
  onDone,
}: {
  id: string
  sheet: Sheet
  fileName: string
  siteId: string
  picker: ReactNode
  step: SheetStep
  onStep: (step: SheetStep) => void
  onSaving: (saving: boolean) => void
  onDone: () => void
}) {
  const t = useTranslations('assistant.addData')
  const tq = useTranslations('ghg.questions')
  const tb = useTranslations('ghg.bulk')
  const tc = useTranslations('app.common')
  const queryClient = useQueryClient()
  const features = useFeatures()
  const session = useSession()
  const siteList = useSitesList()
  const countries = useEnglishCountries()
  const sites = useMemo<SheetSite[]>(
    () =>
      (siteList.data?.items ?? []).map(({ id: siteOf, name, country }) => ({
        id: siteOf,
        name,
        country: countries.get(country) ?? '',
      })),
    [siteList.data, countries],
  )

  // Which entries
  const asked = useQuery({
    ...ONCE,
    queryKey: ['sheet', id, 'question'],
    queryFn: () => assistantSheetQuestion(sampleOf(sheet, fileName)),
  })
  const [picked, setPicked] = useState<{ code: string; methodology: string } | null>(null)
  const code = picked?.code ?? asked.data?.questionCode ?? ''
  const protocol = isProtocol(code)

  // What holds for every row
  const [given, setGiven] = useState<{ site?: string; year?: string; month: string }>({ month: '' })
  const [orderGiven, setOrderGiven] = useState<DayOrder | ''>('')
  const [markGiven, setMarkGiven] = useState<Mark | ''>('')
  const [edits, setEdits] = useState<Layout | null>(null)
  const titled = yearInTitles(sheet, edits ?? emptyLayout(sheet), fileName)
  const formYear = Math.min(
    Number.parseInt(given.year ?? titled ?? session.org?.measurementYear ?? '', 10) ||
      calendarNow().year,
    calendarNow().year,
  )

  const { methodologyName } = useStepNames(formYear, protocol)
  const metadata = useProtocolMetadata(formYear, protocol)
  const methods = (metadata.data?.find((c) => c.code === code)?.methodologies ?? []).filter((m) =>
    hasBulkImport(code, m.value),
  )
  const wanted = picked?.methodology ?? asked.data?.methodology ?? ''
  const methodology = protocol && methods.some((m) => m.value === wanted) ? wanted : ''

  // Its form, and which column fills what
  const form = useQuery({
    ...formConfigQuery(code, formYear, undefined, true),
    enabled: Boolean(code) && (!protocol || Boolean(methodology)),
  })
  const fields = useMemo(
    () => (form.data ? sheetFields(form.data, methodology || undefined) : []),
    [form.data, methodology],
  )
  const columns = useQuery({
    ...ONCE,
    queryKey: ['sheet', id, 'columns', code, methodology],
    queryFn: () =>
      assistantSheetColumns({
        sample: sampleOf(sheet, fileName),
        question: code,
        fields: form.data ? fieldsToMatch(form.data, fields.slice(0, 60), formYear) : [],
      }),
    enabled: fields.length > 0,
  })
  const unmatched = columns.isError || Boolean(columns.data?.error)
  const layout = useMemo(
    () =>
      edits ??
      (columns.data && !columns.data.error
        ? layoutFrom(columns.data, sheet, fields)
        : unmatched
          ? emptyLayout(sheet)
          : null),
    [edits, columns.data, unmatched, sheet, fields],
  )

  const open = layout ? missing(sheet, layout) : { site: false, year: false, month: false }
  const site = given.site ?? (siteId || (sites.length === 1 ? sites[0].id : ''))
  const year = given.year ?? (layout && yearInTitles(sheet, layout, fileName)) ?? ''
  const order = layout ? datesOrder(sheet, layout) : 'day'
  const undecided = layout && order === 'either' ? undecidedDate(sheet, layout) : undefined

  const twoWays = layout ? undecidedAmount(sheet, layout, fields) : undefined

  const [tried, setTried] = useState(false)
  const [refusal, setRefusal] = useState<string | null>(null)
  const [working, setWorking] = useState(false)
  const noForm = form.error instanceof ApiError && form.error.status === 404
  const used = (use: string) => layout?.uses.includes(use) ?? false
  const faults = {
    question: !code,
    method: protocol && !methodology,
    site: open.site && !site,
    year: noForm || (open.year && !year),
    month: open.month && !given.month,
    order: order === 'either' && !orderGiven,
    mark: Boolean(twoWays) && !markGiven,
    fill: used('@month_amount') && !layout?.monthAmountsFill,
    amount:
      layout !== null &&
      !used('@month_amount') &&
      !fields.some((f) => f.type === 'number' && used(f.id)) &&
      !(used('origin_airport') && used('destination_airport')),
  }
  const faultOf = (key: keyof typeof faults) =>
    tried && faults[key] ? t(`columns.faults.${key}`) : undefined

  // The names
  const [prepared, setPrepared] = useState<Prepared | null>(null)
  const [choices, setChoices] = useState<Choices>(new Map())
  const [chosen, setChosen] = useState<ReadonlySet<string>>(new Set())
  const [suggestFailed, setSuggestFailed] = useState(false)
  const build = useCallback(
    (from: Prepared, known: Choices) =>
      buildRows({
        entries: from.entries,
        grids: from.grids,
        layout: from.layout,
        sites,
        siteId: from.siteId,
        methodology: from.methodology,
        choices: known,
      }),
    [sites],
  )
  const built = useMemo(
    () => (prepared && step !== 'columns' ? build(prepared, choices) : null),
    [prepared, build, choices, step],
  )
  const words = built?.words ?? []

  // The entries
  const [rows, setRows] = useState<YearRows>(new Map())
  const [formless, setFormless] = useState<number[]>([])
  const [touched, setTouched] = useState(false)
  const [added, setAdded] = useState(false)
  const [returning, setReturning] = useState(false)

  const alive = useRef(true)
  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
    }
  }, [])

  const toEntries = async (from: Prepared, known: Choices) => {
    const made = build(from, known)
    const flights = ['origin_airport', 'destination_airport'].every((f) =>
      from.layout.uses.includes(f),
    )
    const byYear = await Promise.all(
      [...made.rows].map(async ([y, list]) => {
        const values = await Promise.all(
          list.map((r) =>
            flights ? applyAirportDistance(r.values, distanceKm) : Promise.resolve(r.values),
          ),
        )
        return [y, values.map((v, n) => newRow(v, list[n].row))] as const
      }),
    )
    if (!alive.current) return
    setRows(new Map(byYear))
    setFormless(made.formless)
    setTouched(false)
    onStep('entries')
  }

  const fromColumns = async () => {
    setTried(true)
    setRefusal(null)
    const bad = layout
      ? [
          ...scaledColumns(sheet, layout, fields),
          ...otherUnits(sheet, layout, fields).keys(),
          ...unnamedMonths(sheet, layout),
        ]
      : []
    const fault =
      Object.entries(faults).find(([, wrong]) => wrong)?.[0] ??
      (bad.length ? `column-${Math.min(...bad)}` : undefined)
    if (fault) {
      focusField('sheet', fault)
      return
    }
    if (!layout) return
    const full = withUnits(sheet, layout, fields)
    const { entries, totals, hidden, empty } = entriesOf(sheet, full, fields, {
      year,
      month: given.month,
      order: order === 'either' ? orderGiven || 'day' : order,
      mark: markGiven || undefined,
    })
    if (!entries.length) {
      setRefusal(t('columns.faults.noEntries'))
      return
    }
    setWorking(true)
    try {
      const grids = new Map<number, FormConfig>()
      const labels = {
        site: t('columns.site'),
        year: tb('columns.year'),
        month: tb('columns.month'),
      }
      const inRange = new Set(
        entries
          .map((e) => e.year ?? formYear)
          .filter((y) => y >= FIRST_ENTRY_YEAR && y <= calendarNow().year),
      )
      await Promise.all(
        [...inRange].map(async (y) => {
          try {
            const config = await queryClient.query(formConfigQuery(code, y, undefined, true))
            grids.set(y, sheetGrid(config, sites, y, labels, methodology || undefined))
          } catch (error) {
            // A year without a form: its rows are listed as left out.
            if (!(error instanceof ApiError && error.status === 404)) throw error
          }
        }),
      )
      if (!grids.size) {
        setRefusal(t('columns.faults.noYear'))
        return
      }
      const next: Prepared = {
        code,
        methodology: methodology || undefined,
        layout: full,
        fields,
        siteId: site,
        entries,
        grids,
        totals,
        hidden,
        empty,
      }
      const named = build(next, choices).words
      for (const { field } of named) {
        const count = named.filter((word) => word.field.id === field.id).length
        if (count > MAX_NAMES) {
          setRefusal(t('columns.faults.tooManyNames', { field: field.label || field.id, count }))
          return
        }
      }
      const found = await suggest(
        (known) => build(next, known).words,
        choices,
        (data) => assistantSheetWords(data),
      )
      if (!alive.current) return
      setPrepared(next)
      setChoices(found.choices)
      setSuggestFailed(found.failed)
      if (build(next, found.choices).words.length) onStep('words')
      else await toEntries(next, found.choices)
    } catch (error) {
      setRefusal(errorMessage(error, tc('somethingWrong')))
    } finally {
      setWorking(false)
    }
  }

  const choose = (key: string, value: string | null) => {
    const known = new Map(choices).set(key, value)
    setChoices(known)
    setChosen(new Set(chosen).add(key))
    if (!prepared) return
    // A new fuel brings its own units.
    void suggest(
      (next) => build(prepared, next).words,
      known,
      (data) => assistantSheetWords(data),
    ).then((found) => {
      if (alive.current) setChoices((now) => new Map([...found.choices, ...now]))
    })
  }

  const change = useCallback((next: (rows: YearRows) => YearRows) => {
    setTouched(true)
    setRows(next)
  }, [])

  if (step === 'entries' && prepared) {
    const back = () => onStep(words.length ? 'words' : 'columns')
    return (
      <>
        <SheetEntries
          id={id}
          code={prepared.code}
          methodology={prepared.methodology}
          grids={prepared.grids}
          rows={rows}
          amounts={prepared.fields.filter(
            (f) =>
              f.type === 'number' &&
              (prepared.layout.uses.includes(f.id) || prepared.layout.monthAmountsFill === f.id),
          )}
          leftOut={{ ...prepared, formless }}
          onRows={change}
          onSaving={onSaving}
          onAdded={() => setAdded(true)}
          onBack={added ? undefined : touched ? () => setReturning(true) : back}
          onDone={onDone}
        />
        <ConfirmDialog
          open={returning}
          onOpenChange={setReturning}
          title={t(words.length ? 'redo.title' : 'redo.columnsTitle')}
          body={t('redo.body')}
          confirmLabel={t('redo.confirm')}
          onConfirm={() => {
            back()
            return Promise.resolve(true)
          }}
        />
      </>
    )
  }

  if (step === 'words' && prepared) {
    const left = words.filter((word) => word.value === null).length
    const next = async () => {
      setWorking(true)
      await toEntries(prepared, choices)
      setWorking(false)
    }
    return (
      <StepFrame
        busy={working}
        status={left ? t('words.left', { count: left }) : t('words.allDone')}
        actions={
          <>
            <Button variant="outline" disabled={working} onClick={() => onStep('columns')}>
              {t('words.back')}
            </Button>
            <Button pending={working} onClick={() => void next()}>
              {t(working ? 'words.working' : 'words.next')}
            </Button>
          </>
        }
      >
        <WordList words={words} chosen={chosen} failed={suggestFailed} onChoose={choose} />
      </StepFrame>
    )
  }

  if (asked.isPending) {
    return (
      <>
        {picker && <div className="max-w-sm">{picker}</div>}
        <Reading text={t('columns.reading')} />
      </>
    )
  }

  const pick = (next: { code: string; methodology: string }) => {
    setPicked(next)
    setEdits(null)
    setTried(false)
    setRefusal(null)
  }
  const edit = (next: Layout) => {
    setEdits(next)
    setRefusal(null)
  }
  const reading = Boolean(code) && !layout && !form.isError && (!protocol || Boolean(methodology))
  if (siteList.isError) {
    return (
      <Problem onRetry={() => void siteList.refetch()}>
        {errorMessage(siteList.error, tc('loadFailed'))}
      </Problem>
    )
  }
  return (
    <StepFrame
      busy={working}
      status={
        refusal || faultOf('amount') ? (
          <p role="alert" className="text-destructive">
            {refusal ?? faultOf('amount')}
          </p>
        ) : null
      }
      actions={
        <Button
          pending={working}
          disabled={reading || siteList.isPending || (form.isError && !noForm)}
          onClick={() => void fromColumns()}
        >
          {t(working ? 'columns.working' : 'columns.next')}
        </Button>
      }
    >
      {(asked.isError || asked.data.error) && !picked && (
        <Problem onRetry={() => void asked.refetch()}>
          {asked.isError
            ? errorMessage(asked.error, t('columns.questionFailed'))
            : t('columns.questionFailed')}
        </Problem>
      )}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {picker}
        <Field data-invalid={Boolean(faultOf('question'))}>
          <FieldLabel htmlFor="sheet-question">{t('columns.question')}</FieldLabel>
          <SearchSelect
            id="sheet-question"
            value={code}
            invalid={Boolean(faultOf('question'))}
            options={CODES.filter((c) => effectiveState(features, featureFor(c)) === 'enabled').map(
              (c) => ({ value: c, label: tq(`${c as 'Q1'}.name`) }),
            )}
            placeholder={t('columns.chooseQuestion')}
            emptyText={t('columns.noQuestions')}
            onChange={(next) => pick({ code: next, methodology: '' })}
          />
          <FieldError
            errors={[faultOf('question') ? { message: faultOf('question') } : undefined]}
          />
        </Field>
        {protocol && (
          <Field data-invalid={Boolean(faultOf('method'))}>
            <FieldLabel htmlFor="sheet-method">{t('columns.method')}</FieldLabel>
            <SimpleSelect
              id="sheet-method"
              value={methodology}
              invalid={Boolean(faultOf('method'))}
              options={methods.map((m) => ({
                value: m.value,
                label: methodologyName(code, m.value),
              }))}
              placeholder={t('columns.chooseMethod')}
              onChange={(next) => pick({ code, methodology: next })}
            />
            <FieldError errors={[faultOf('method') ? { message: faultOf('method') } : undefined]} />
          </Field>
        )}
        {layout && open.site && (
          <Field data-invalid={Boolean(faultOf('site'))}>
            <FieldLabel htmlFor="sheet-site">{t('columns.site')}</FieldLabel>
            <SearchSelect
              id="sheet-site"
              value={site}
              invalid={Boolean(faultOf('site'))}
              options={sites.map((s) => ({ value: s.id, label: s.name }))}
              placeholder={t('columns.chooseSite')}
              emptyText={t('columns.noSites')}
              onChange={(next) => setGiven({ ...given, site: next })}
            />
            <FieldError errors={[faultOf('site') ? { message: faultOf('site') } : undefined]} />
          </Field>
        )}
        {layout && open.month && (
          <MonthField
            value={given.month}
            fault={faultOf('month')}
            onChange={(month) => setGiven({ ...given, month })}
          />
        )}
        {((layout && open.year) || noForm) && (
          <YearField
            value={year}
            fault={noForm ? t('columns.noForm', { year: String(formYear) }) : faultOf('year')}
            onChange={(next) => setGiven({ ...given, year: next })}
          />
        )}
        {undecided && (
          <OrderField
            example={undecided}
            value={orderGiven}
            fault={faultOf('order')}
            onChange={setOrderGiven}
          />
        )}
        {twoWays && (
          <MarkField
            example={twoWays}
            value={markGiven}
            fault={faultOf('mark')}
            onChange={setMarkGiven}
          />
        )}
        {layout && <HeadingRow sheet={sheet} layout={layout} onLayout={edit} />}
      </div>
      {form.isError && !noForm && (
        <Problem onRetry={() => void form.refetch()}>
          {errorMessage(form.error, tc('loadFailed'))}
        </Problem>
      )}
      {protocol && metadata.isError && (
        <Problem onRetry={() => void metadata.refetch()}>
          {errorMessage(metadata.error, tc('loadFailed'))}
        </Problem>
      )}
      {unmatched && !edits && (
        <Problem onRetry={() => void columns.refetch()}>
          {columns.isError
            ? errorMessage(columns.error, t('columns.columnsFailed'))
            : t('columns.columnsFailed')}
        </Problem>
      )}
      {reading && <Reading text={t('columns.matching')} />}
      {layout && fields.length > 0 && (
        <ColumnList sheet={sheet} layout={layout} fields={fields} tried={tried} onLayout={edit} />
      )}
    </StepFrame>
  )
}
