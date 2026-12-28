import { useId, useState } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import { NumberInput } from '@/components/ghg/number-input'
import { SearchSelect } from '@/components/search-select'
import { type Option, SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { FIRST_ENTRY_YEAR } from '@/lib/ghg/place'
import { calendarNow } from '@/lib/period'
import { type DayOrder, financialYear, readAmount, readDate } from '@/lib/sheets/cells'
import { LEAVE_OUT, type SheetSite } from '@/lib/sheets/rows'
import { type Question, shownFirst } from '@/lib/sheets/work'
import { cn } from '@/lib/utils'

/** What the file leaves open and what was filled in for it, each with its answer. */
export function QuestionList({
  id,
  questions,
  sites,
  onAnswer,
  onAll,
}: {
  /** The answers' boxes are `id` with their place in the list. */
  id: string
  questions: readonly Question[]
  sites: readonly SheetSite[]
  onAnswer: (key: string, value: string | null) => void
  onAll?: () => void
}) {
  const t = useTranslations('assistant.addData.check')
  const [all, setAll] = useState(false)
  const shown = all ? questions : questions.slice(0, shownFirst(questions))
  return (
    <div className="rounded-xl border bg-card">
      <ul className="divide-y">
        {shown.map((question, n) => (
          <Row
            key={question.key}
            id={`${id}-${n}`}
            question={question}
            sites={sites}
            onAnswer={(value) => onAnswer(question.key, value)}
          />
        ))}
      </ul>
      {shown.length < questions.length && (
        <div className="border-t p-1.5">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setAll(true)
              onAll?.()
            }}
          >
            {t('more', { count: questions.length - shown.length })}
          </Button>
        </div>
      )}
    </div>
  )
}

function Row({
  id,
  question,
  sites,
  onAnswer,
}: {
  id: string
  question: Question
  sites: readonly SheetSite[]
  onAnswer: (value: string | null) => void
}) {
  const t = useTranslations('assistant.addData')
  const detail = useId()
  const { kind, text, of, field, from, years, example, rows, value } = question
  const title =
    kind === 'filled'
      ? t('check.filled')
      : kind === 'word' && !text
        ? of
          ? t('check.nothingFor', { name: of })
          : t('check.nothing')
        : (example?.text ?? text)
  const about = {
    site: t('check.site'),
    year: t('check.year'),
    month: t('check.month'),
    order: t('check.date'),
    mark: t('check.amount'),
    weight: t('check.weight'),
    trips: t('check.distance'),
    count: t('check.eachRow'),
    filled: '',
    word: field ?? '',
  }[kind]
  return (
    <li className="grid grid-cols-[minmax(0,1fr)] items-center gap-x-4 gap-y-1.5 px-3 py-2.5 sm:grid-cols-[minmax(0,1fr)_18rem] lg:grid-cols-[minmax(0,1fr)_26rem]">
      <div className="min-w-0 [overflow-wrap:anywhere]">
        <label
          htmlFor={id}
          className={cn('font-medium', kind === 'word' && !text && 'text-muted-foreground')}
        >
          {title}
          <span className="sr-only">, {about}</span>
        </label>
        <p id={detail} className="text-xs text-muted-foreground tabular-nums">
          {[
            about,
            example && text,
            years && text && of,
            years,
            from && t(from === 'site' ? 'check.fromSite' : 'check.fromHeading'),
            t('rows', { count: rows }),
          ]
            .filter(Boolean)
            .join(', ')}
        </p>
      </div>
      <div
        className={cn(
          'min-w-0',
          value === null &&
            '[&_[data-slot=input]]:border-warning [&_[data-slot=input]]:bg-warning/10 [&_button]:border-warning [&_button]:bg-warning/10',
        )}
      >
        <Answer id={id} question={question} sites={sites} onAnswer={onAnswer} />
      </div>
    </li>
  )
}

function Answer({
  id,
  question: { kind, code, value, options = [], example },
  sites,
  onAnswer,
}: {
  id: string
  question: Question
  sites: readonly SheetSite[]
  onAnswer: (value: string | null) => void
}) {
  const t = useTranslations('assistant.addData.check')
  const years = useYears()
  const months = useMonthOptions()
  const dates = useDates()
  const box = { id, value: value ?? '', onChange: (next: string) => onAnswer(next || null) }
  switch (kind) {
    case 'word':
      return (
        <SearchSelect
          {...box}
          options={[...options, { value: LEAVE_OUT, label: t('leaveOut') }]}
          // Only a site belongs to no entry type.
          placeholder={t(code === undefined ? 'chooseSite' : 'choose')}
          emptyText={t('noOptions')}
        />
      )
    case 'site':
      return (
        <SearchSelect
          {...box}
          options={sites.map((site) => ({ value: site.id, label: site.name }))}
          placeholder={t('chooseSite')}
          emptyText={t('noSites')}
        />
      )
    case 'year':
      return (
        <SearchSelect
          {...box}
          options={years}
          placeholder={t('chooseYear')}
          emptyText={t('noYears')}
        />
      )
    case 'month':
      return <SimpleSelect {...box} options={months} placeholder={t('chooseMonth')} />
    case 'order':
      return (
        <SimpleSelect
          {...box}
          options={example ? dates(example) : []}
          placeholder={t('chooseDate')}
        />
      )
    case 'mark':
      return (
        <SimpleSelect
          {...box}
          options={(['.', ','] as const).map((mark) => {
            const amount = example ? Number(readAmount(example, new Set([mark]))) : NaN
            return {
              value: mark,
              label: t(Number.isInteger(amount) ? 'wholeAmount' : 'partAmount', {
                amount: String(amount),
              }),
            }
          })}
          placeholder={t('chooseAmount')}
        />
      )
    case 'weight':
      return (
        <SimpleSelect
          {...box}
          options={[
            { value: 'kg', label: t('kilograms') },
            { value: 'tonnes', label: t('tonnes') },
          ]}
          placeholder={t('chooseUnit')}
        />
      )
    case 'trips':
      return (
        <SimpleSelect
          {...box}
          options={[
            { value: 'each', label: t('tripsEach') },
            { value: 'all', label: t('tripsAll') },
          ]}
          placeholder={t('chooseTrips')}
        />
      )
    case 'filled':
      return (
        <SimpleSelect
          {...box}
          options={[
            { value: 'add', label: t('filledAdd') },
            { value: 'leave', label: t('filledLeave') },
          ]}
          placeholder={t('chooseFilled')}
        />
      )
    case 'count':
      return (
        <NumberInput
          id={id}
          value={value === null ? null : Number(value)}
          disabled={false}
          invalid={false}
          onChange={(next) => onAnswer(next === null ? null : String(next))}
        />
      )
  }
}

/** The calendar years and the April to March years since the first with a form. */
function useYears(): Option[] {
  const t = useTranslations('assistant.addData.check')
  const now = calendarNow()
  return Array.from({ length: now.year - FIRST_ENTRY_YEAR + 1 }, (_, i) => {
    const year = now.year - i
    const spanning = {
      value: financialYear(year),
      label: t('financialYear', { from: String(year), to: String(year + 1) }),
    }
    const plain = { value: String(year), label: String(year) }
    return year === now.year && now.month < 4 ? [plain] : [plain, spanning]
  }).flat()
}

function useMonthOptions(): Option[] {
  const format = useFormatter()
  return Array.from({ length: 12 }, (_, n) => ({
    value: String(n + 1),
    label: format.dateTime(new Date(Date.UTC(2000, n, 15)), { month: 'long', timeZone: 'UTC' }),
  }))
}

/** Whether 03/04/2026 is in April or in March, by one of the sheet's own dates. */
function useDates() {
  const format = useFormatter()
  return (example: NonNullable<Question['example']>): Option[] =>
    (['day', 'month'] as const).map((order: DayOrder) => {
      const month = readDate(example, order)
      const day = Number(example.text.split(/[/.-]/).at(order === 'day' ? 0 : 1))
      return {
        value: order,
        label: month
          ? format.dateTime(new Date(Date.UTC(month.year, month.month - 1, day)), {
              dateStyle: 'long',
              timeZone: 'UTC',
            })
          : example.text,
      }
    })
}
