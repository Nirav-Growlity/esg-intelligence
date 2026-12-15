import { useFormatter, useTranslations } from 'use-intl'

import { SimpleSelect } from '@/components/simple-select'
import { calendarNow } from '@/lib/period'

/** Month and year; later months of this year are left out, as the server-side rule refuses
 * them. `firstYear` is the earliest year offered. */
export function PeriodPicker({
  month,
  year,
  firstYear,
  onChange,
}: {
  month: string
  year: string
  firstYear: number
  onChange: (next: { month: string; year: string }) => void
}) {
  const t = useTranslations('sites.period')
  const format = useFormatter()
  const now = calendarNow()
  const isCurrentYear = Number(year) === now.year
  const months = Array.from({ length: isCurrentYear ? now.month : 12 }, (_, i) => ({
    value: String(i + 1),
    label: format.dateTime(new Date(Date.UTC(2000, i, 15)), { month: 'long' }),
  }))
  const years = Array.from({ length: now.year - firstYear + 1 }, (_, i) => {
    const value = String(now.year - i)
    return { value, label: value }
  })
  // A financial-year link ("2025-26") keeps working; it shows as its own option.
  if (!years.some((y) => y.value === year)) years.unshift({ value: year, label: year })

  return (
    <div className="flex gap-2">
      <SimpleSelect
        aria-label={t('month')}
        value={month}
        options={months}
        onChange={(next) => onChange({ month: next, year })}
        className="w-36"
      />
      <SimpleSelect
        aria-label={t('year')}
        value={year}
        options={years}
        onChange={(next) => {
          const latest = Number(next) === now.year ? now.month : 12
          onChange({ month: String(Math.min(Number(month), latest)), year: next })
        }}
        className="w-28"
      />
    </div>
  )
}
