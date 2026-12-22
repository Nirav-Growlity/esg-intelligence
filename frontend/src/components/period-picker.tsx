import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { useFormatter, useTranslations } from 'use-intl'

import { PeriodGrid, PeriodPanel } from '@/components/period-panel'
import { SimpleSelect } from '@/components/simple-select'
import { Button } from '@/components/ui/button'
import { ALL_MONTHS, calendarNow } from '@/lib/period'

/** Month and year; later months of this year can't be picked, as the server-side rule refuses
 * them. `firstYear` is the earliest year offered; `allMonths` names the choice of a whole
 * year, where the screen has one. */
export function PeriodPicker({
  month,
  year,
  firstYear,
  allMonths,
  onChange,
}: {
  month: string
  year: string
  firstYear: number
  allMonths?: string
  onChange: (next: { month: string; year: string }) => void
}) {
  const t = useTranslations('sites.period')
  const tc = useTranslations('app.common')
  const format = useFormatter()
  const now = calendarNow()
  const [open, setOpen] = useState(false)
  // The year whose months are on show; nothing changes until a month is picked.
  const [shown, setShown] = useState(year)
  const name = (value: number, style: 'long' | 'short') =>
    format.dateTime(new Date(Date.UTC(2000, value - 1, 15)), { month: style, timeZone: 'UTC' })
  const years = Array.from({ length: now.year - firstYear + 1 }, (_, i) => {
    const value = String(now.year - i)
    return { value, label: value }
  })
  // A financial-year link ("2025-26") keeps working; it shows as its own option.
  if (!years.some((y) => y.value === year)) years.unshift({ value: year, label: year })
  const at = years.findIndex((y) => y.value === shown)
  const latest = Number(shown) === now.year ? now.month : 12
  const pick = (next: string) => {
    onChange({ month: next, year: shown })
    setOpen(false)
  }

  return (
    <PeriodPanel
      label={t('month')}
      value={
        month === ALL_MONTHS
          ? `${allMonths ?? ''} ${year}`
          : /^\d{4}$/.test(year)
            ? format.dateTime(new Date(Date.UTC(Number(year), Number(month) - 1, 15)), {
                month: 'long',
                year: 'numeric',
                timeZone: 'UTC',
              })
            : `${name(Number(month), 'long')} ${year}`
      }
      open={open}
      className="w-72"
      onOpenChange={(next) => {
        setShown(year)
        setOpen(next)
      }}
    >
      <div className="flex items-center justify-between gap-2">
        <Button
          variant="ghost"
          size="icon"
          aria-label={tc('previous')}
          disabled={at >= years.length - 1}
          onClick={() => setShown(years[at + 1].value)}
        >
          <ChevronLeft />
        </Button>
        <SimpleSelect
          raised
          aria-label={t('year')}
          className="w-28"
          value={shown}
          options={years}
          onChange={setShown}
        />
        <Button
          variant="ghost"
          size="icon"
          aria-label={tc('next')}
          disabled={at <= 0}
          onClick={() => setShown(years[at - 1].value)}
        >
          <ChevronRight />
        </Button>
      </div>
      {allMonths && (
        <Button
          variant={month === ALL_MONTHS && shown === year ? 'default' : 'ghost'}
          aria-pressed={month === ALL_MONTHS && shown === year}
          onClick={() => pick(ALL_MONTHS)}
        >
          {allMonths}
        </Button>
      )}
      <PeriodGrid
        label={t('month')}
        value={shown === year ? month : ''}
        options={Array.from({ length: 12 }, (_, i) => ({
          value: String(i + 1),
          label: name(i + 1, 'short'),
          disabled: i + 1 > latest,
        }))}
        onPick={pick}
      />
    </PeriodPanel>
  )
}
