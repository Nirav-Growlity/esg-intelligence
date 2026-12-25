import { useEffect, useMemo, useRef, useState } from 'react'
import { useTranslations } from 'use-intl'

import { SearchSelect } from '@/components/search-select'
import { type Option, SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { Field, FieldError, FieldLabel } from '@/components/ui/field'
import { effectiveState } from '@/lib/access'
import { focusField } from '@/lib/errors'
import { useProtocolMetadata } from '@/lib/ghg/api'
import type { FormField } from '@/lib/ghg/form-engine'
import { hasBulkImport } from '@/lib/ghg/protocol'
import { CATEGORIES, featureFor, isProtocol, QUESTIONS } from '@/lib/ghg/questions'
import { useStepNames } from '@/lib/ghg/use-step-names'
import { useFeatures } from '@/lib/session'
import type { Sheet } from '@/lib/sheets/file'
import {
  examplesOf,
  headingOf,
  type Layout,
  otherUnits,
  PLACES,
  scaledColumns,
  unnamedMonths,
} from '@/lib/sheets/layout'
import type { ReadDetail, Work } from '@/lib/sheets/work'
import { cn } from '@/lib/utils'

import { Lines, Problem, StepFrame } from './sheet-steps'
import { useWhy } from './use-why'

// The Transmission & Distribution entry is made from its electricity entry, never by hand.
const CODES = [...QUESTIONS, ...CATEGORIES].map((q) => q.code).filter((code) => code !== 'Q17')

const PLACE_NAMES = {
  '@site': 'site',
  '@date': 'date',
  '@from': 'from',
  '@to': 'to',
  '@month': 'month',
  '@year': 'year',
  '@month_amount': 'monthAmount',
} as const

/** Rows whose place in the sheet can be the headings'. */
const HEADING_ROWS = 20

const letterOf = (at: number): string =>
  (at >= 26 ? letterOf(Math.floor(at / 26) - 1) : '') + String.fromCharCode(65 + (at % 26))

/** What one read of a sheet is about and which of its columns fill what. */
export function ReadColumns({
  read,
  work,
  onBack,
}: {
  read: ReadDetail
  work: Work
  onBack: () => void
}) {
  const t = useTranslations('assistant.addData.columns')
  const tq = useTranslations('ghg.questions')
  const features = useFeatures()
  const why = useWhy()
  const { id, code, methodology, fields, sheet, loading } = read
  const protocol = isProtocol(code)
  const metadata = useProtocolMetadata(read.formYear, protocol)
  const { methodologyName } = useStepNames(read.formYear, protocol)
  const methods = (metadata.data?.find((c) => c.code === code)?.methodologies ?? []).filter((m) =>
    hasBulkImport(code, m.value),
  )

  // The person's columns count once they say so. Another entry type brings new ones.
  const [from, setFrom] = useState(read.layout)
  const [layout, setLayout] = useState(read.layout)
  const [tried, setTried] = useState(false)
  if (read.layout !== from) {
    setFrom(read.layout)
    setLayout(read.layout)
    setTried(false)
  }

  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => title.current?.focus(), [])

  const uses = layout?.uses ?? []
  const isAmountMissing =
    !uses.includes('@month_amount') &&
    !fields.some((f) => f.type === 'number' && uses.includes(f.id)) &&
    !(uses.includes('origin_airport') && uses.includes('destination_airport'))

  const useThem = () => {
    setTried(true)
    if (!layout) return
    const bad = [
      ...scaledColumns(sheet, layout, fields),
      ...otherUnits(sheet, layout, fields).keys(),
      ...unnamedMonths(sheet, layout),
    ]
    if (uses.includes('@month_amount') && !layout.monthAmountsFill) {
      focusField('sheet', 'fill')
      return
    }
    if (bad.length) {
      focusField('sheet', `column-${Math.min(...bad)}`)
      return
    }
    if (isAmountMissing) return
    if (layout !== read.layout) work.setLayout(id, layout)
    onBack()
  }

  return (
    <>
      <h2 ref={title} tabIndex={-1} className="text-base font-medium wrap-anywhere outline-none">
        {[read.file, read.sheetName].join(', ')}
      </h2>
      <StepFrame
        status={
          tried && isAmountMissing && layout ? (
            <p role="alert" className="text-destructive">
              {t('faults.amount')}
            </p>
          ) : null
        }
        actions={
          <>
            <Button variant="outline" onClick={onBack}>
              {t('back')}
            </Button>
            <Button disabled={loading || !layout || !fields.length} onClick={useThem}>
              {t('use')}
            </Button>
          </>
        }
      >
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field>
            <FieldLabel htmlFor="sheet-question">{t('question')}</FieldLabel>
            <SearchSelect
              id="sheet-question"
              value={code}
              options={CODES.filter(
                (c) => effectiveState(features, featureFor(c)) === 'enabled',
              ).map((c) => ({ value: c, label: tq(`${c as 'Q1'}.name`) }))}
              placeholder={t('chooseQuestion')}
              emptyText={t('noQuestions')}
              onChange={(next) => work.setQuestion(id, next)}
            />
          </Field>
          {protocol && (
            <Field>
              <FieldLabel htmlFor="sheet-method">{t('method')}</FieldLabel>
              <SimpleSelect
                id="sheet-method"
                value={methodology}
                options={methods.map((m) => ({
                  value: m.value,
                  label: methodologyName(code, m.value),
                }))}
                placeholder={t('chooseMethod')}
                onChange={(next) => work.setQuestion(id, code, next)}
              />
            </Field>
          )}
          {layout && <HeadingRow sheet={sheet} layout={layout} onLayout={setLayout} />}
        </div>
        {loading ? (
          <div className="grid gap-2">
            <p role="status" className="font-medium">
              {t('matching')}
            </p>
            <Lines count={5} />
          </div>
        ) : (
          read.why && (
            <Problem
              onRetry={
                ['columnsFailed', 'formFailed'].includes(read.why.why)
                  ? () => work.retry(id)
                  : undefined
              }
            >
              {read.why.why === 'columnsFailed' ? t('failed') : why(read.why)}
            </Problem>
          )
        )}
        {layout && fields.length > 0 && !loading && (
          <ColumnList
            sheet={sheet}
            layout={layout}
            fields={fields}
            tried={tried}
            onLayout={setLayout}
          />
        )}
      </StepFrame>
    </>
  )
}

/** What each column of the sheet fills. */
function ColumnList({
  sheet,
  layout,
  fields,
  tried,
  onLayout,
}: {
  sheet: Sheet
  layout: Layout
  fields: readonly FormField[]
  /** The person asked to go on, so what is missing is pointed out. */
  tried: boolean
  onLayout: (layout: Layout) => void
}) {
  const t = useTranslations('assistant.addData.columns')
  const scaled = new Set(scaledColumns(sheet, layout, fields))
  const others = otherUnits(sheet, layout, fields)
  const unnamed = new Set(unnamedMonths(sheet, layout))
  const uses = useMemo<Option[]>(
    () => [
      { value: '', label: t('notUsed') },
      ...PLACES.map((place) => ({ value: place, label: t(`places.${PLACE_NAMES[place]}`) })),
      ...fields.map((f) => ({ value: f.id, label: f.label || f.id })),
    ],
    [fields, t],
  )
  const amounts = fields.filter((f) => f.type === 'number')
  const months = layout.uses.includes('@month_amount')

  const setUse = (at: number, use: string) =>
    onLayout({
      ...layout,
      // A field has one column; only the months' amounts stand in several.
      uses: layout.uses.map((held, c) =>
        c === at ? use : use && use !== '@month_amount' && held === use ? '' : held,
      ),
      monthAmountsFill:
        layout.monthAmountsFill ||
        (use === '@month_amount' && amounts.length === 1 ? amounts[0].id : ''),
    })

  const columns = layout.uses.flatMap((use, c) => {
    const heading = headingOf(sheet, layout, c)
    const examples = examplesOf(sheet, layout, c)
    return heading || examples.length || use ? [{ c, use, heading, examples }] : []
  })
  const missingFill = tried && months && !layout.monthAmountsFill

  return (
    <div className="grid gap-4">
      {months && (
        <Field className="sm:max-w-72" data-invalid={missingFill || undefined}>
          <FieldLabel htmlFor="sheet-fill">{t('fill')}</FieldLabel>
          <SimpleSelect
            id="sheet-fill"
            value={layout.monthAmountsFill}
            invalid={missingFill}
            options={amounts.map((f) => ({ value: f.id, label: f.label || f.id }))}
            placeholder={t('chooseFill')}
            onChange={(monthAmountsFill) => onLayout({ ...layout, monthAmountsFill })}
          />
          <FieldError errors={[missingFill ? { message: t('faults.fill') } : undefined]} />
        </Field>
      )}
      <div className="rounded-xl border bg-card">
        <div
          aria-hidden
          className={cn(ROW, 'hidden border-b bg-muted/50 py-2 text-muted-foreground sm:grid')}
        >
          <span>{t('column')}</span>
          <span>{t('examples')}</span>
          <span>{t('fills')}</span>
        </div>
        <ul className="divide-y">
          {columns.map(({ c, use, heading, examples }) => {
            const name = heading || t('unnamed', { letter: letterOf(c) })
            const other = others.get(c)
            const fault = scaled.has(c)
              ? t('faults.scaled')
              : other
                ? t('faults.otherUnit', other)
                : unnamed.has(c)
                  ? t('faults.unnamedMonth')
                  : null
            return (
              <li key={c} className={cn(ROW, 'py-2.5')}>
                <label
                  htmlFor={`sheet-column-${c}`}
                  className={cn(
                    'font-medium [overflow-wrap:anywhere]',
                    !use && 'text-muted-foreground',
                  )}
                >
                  {name}
                </label>
                <p className="line-clamp-2 [overflow-wrap:anywhere] text-muted-foreground tabular-nums">
                  {examples.join(', ')}
                </p>
                <Field data-invalid={Boolean(fault)}>
                  <SearchSelect
                    id={`sheet-column-${c}`}
                    value={use}
                    invalid={Boolean(fault)}
                    options={uses}
                    emptyText={t('notUsed')}
                    onChange={(next) => setUse(c, next)}
                  />
                  <FieldError errors={[fault ? { message: fault } : undefined]} />
                </Field>
              </li>
            )
          })}
        </ul>
      </div>
    </div>
  )
}

const ROW =
  'grid grid-cols-[minmax(0,1fr)] items-center gap-x-4 gap-y-1.5 px-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_15rem]'

/** Which of the sheet's rows holds the headings, for a reading that took the wrong one. */
function HeadingRow({
  sheet,
  layout,
  onLayout,
}: {
  sheet: Sheet
  layout: Layout
  onLayout: (layout: Layout) => void
}) {
  const t = useTranslations('assistant.addData.columns')
  return (
    <Field>
      <FieldLabel htmlFor="sheet-headings">{t('headings')}</FieldLabel>
      <SimpleSelect
        id="sheet-headings"
        value={String(layout.header)}
        options={[
          { value: '-1', label: t('noHeadings') },
          ...sheet.rows.slice(0, HEADING_ROWS).map((row, n) => ({
            value: String(n),
            label: t('headingRow', {
              row: row.number,
              text: row.cells
                .map((cell) => cell.text)
                .filter(Boolean)
                .slice(0, 4)
                .join(', '),
            }),
          })),
        ]}
        onChange={(next) => onLayout({ ...layout, header: Number(next) })}
      />
    </Field>
  )
}
